# PostgreSQL sẵn sàng cao: 1 primary + 2 standby

**Trạng thái (15/12/2026):** **đã triển khai** trong Kubernetes (`deploy/k8s`), operator CloudNativePG 1.30.3, PostgreSQL 18.
Đã thử failover dưới tải trên cụm kind 4 node (xóa pod primary, dừng hẳn node chứa primary) và chạy lại trên k3s một node
của máy dev; số liệu ở mục [Kiểm chứng](#kiểm-chứng). Backup/khôi phục về thời điểm (PITR) là bước kế tiếp (**dự kiến**).
Docker Compose dev (`deploy/napas`) vẫn dùng một PostgreSQL, không có failover.

## Thiết kế: tầng dữ liệu riêng, mọi app server dùng chung

Không đặt mỗi app server một database. App server (gateway, participants, switching, settlement, worker) **không giữ trạng thái**:
mọi pod của cùng service đọc/ghi một database logic duy nhất, nhờ vậy HPA thêm/bớt pod tự do và pod nào xử lý request cũng được.

Nếu mỗi app server có database riêng thì các database phải đồng bộ **hai chiều** (multi-master). Với NAPAS điều đó phá vỡ các bất biến:

| Bất biến | Vì sao cần một nguồn ghi duy nhất |
| --- | --- |
| Nonce và MsgId duy nhất theo ngân hàng gửi | Hai pod ở hai database cùng nhận một MsgId thì cả hai đều thấy "chưa có", tạo hai receipt |
| Một payment cho một ý định, lease outbox có fencing | Khóa dòng `FOR UPDATE SKIP LOCKED` và token lease chỉ có nghĩa trong một database |
| Sequence feed bù trừ liên tục, không lỗ hổng | Gán `MAX + 1` dưới khóa `switching:clearing-sequence`; hai nơi gán độc lập sẽ trùng số |
| Khóa advisory `pg_advisory_xact_lock` | Khóa chỉ tồn tại trong một server PostgreSQL |

Vì vậy tách **tầng dữ liệu riêng** và nhân bản **một chiều** bên trong tầng đó: chỉ primary nhận ghi, hai standby nhận WAL từ primary
(streaming replication do PostgreSQL thực hiện, ứng dụng không tự đồng bộ). Khi primary chết, một standby được thăng cấp
và mọi app server tự chuyển sang qua cùng một địa chỉ Service. Ứng dụng không cần biết đang có mấy bản dữ liệu.
Đây cũng là quyết định đã chốt từ đầu: [một database toàn cục dùng chung](du-lieu-va-migration.md).

Về vị trí vật lý: 3 instance nằm trên 3 node khác nhau (bắt buộc trong `base`), tách khỏi tải ứng dụng bằng request CPU/RAM riêng.
Production nên dành node riêng cho database (taint/toleration) để tải ứng dụng không tranh CPU với primary.

## Quyết định

| Vấn đề | Quyết định | Lý do |
| --- | --- | --- |
| Cơ chế failover | Operator CloudNativePG | Chuẩn trên Kubernetes: tự bầu primary mới, Service `-rw` luôn trỏ primary, chống hai primary cùng ghi bằng lease; tự viết script promote dễ gây split-brain |
| Replication | Đồng bộ quorum `ANY 1` trong 2 standby, `dataDurability: required` | Commit chỉ trả về khi ít nhất 1 standby đã ghi WAL bền vững: mất primary không mất giao dịch đã trả 201 (RPO = 0); mất 1 standby vẫn ghi được |
| Chọn standby khi failover | `failoverQuorum: true` | Chỉ thăng cấp standby chắc chắn có mọi giao dịch đã xác nhận |
| Lease primary | Mặc định 15 giây | Primary chết đột ngột: standby chờ lease cũ hết hạn rồi mới nhận ghi (chống hai primary). Rút ngắn trên máy bão hòa CPU dễ làm primary tự mất lease |
| Operator | 2 bản, leader election, khác node | Operator là bên ra quyết định failover; xem [phát hiện khi dừng node](#kiểm-chứng) |
| Kết nối ứng dụng | `napas-db-rw` cho ghi/đọc; KEDA đọc `napas-db-r` | `-rw` luôn là primary hiện tại; KEDA chỉ đếm backlog nên đọc instance bất kỳ |
| Backup | **Dự kiến** ở bước sau (kho object + WAL archive + PITR) | Replication không thay được backup: lệnh xóa nhầm cũng được nhân bản ngay |

Manifest: [postgres.yaml](../../deploy/k8s/base/postgres.yaml), patch operator [cnpg-operator-ha.yaml](../../deploy/k8s/k3s/cnpg-operator-ha.yaml).

## Ghi đồng bộ và failover

```plantuml
@startuml
title Ghi một receipt với replication đồng bộ quorum — đã triển khai
participant "gateway pod" as G
participant "Service napas-db-rw" as RW
database "primary\nnapas-db-N" as P
database "standby 1" as S1
database "standby 2" as S2
G -> RW: BEGIN; khóa sender+nonce, sender+MsgId; INSERT receipt/handoff
RW -> P: chuyển tới primary hiện tại
G -> P: COMMIT
P -> S1: gửi WAL
P -> S2: gửi WAL
S1 --> P: đã ghi bền vững (flush)
note right of P: ANY 1: đủ một standby xác nhận là commit xong;\nstandby còn lại có thể chậm hơn
P --> G: COMMIT OK
G --> G: trả 201 RECEIVED/PENDING cho ngân hàng
alt Cả hai standby không phản hồi
  P -> P: COMMIT chờ (dataDurability: required)\nkhông hạ xuống bất đồng bộ âm thầm
end
@enduml
```

```plantuml
@startuml
title Primary chết: failover tự động — đã triển khai
participant "gateway/switching pod" as A
participant "Service napas-db-rw" as RW
database "primary cũ" as P
database "standby được chọn" as S
participant "Operator CNPG\n(leader)" as O
participant "Kubernetes Lease\nprimary" as L
== Primary chết (pod bị xóa hoặc node dừng) ==
A -> P: lệnh trên kết nối cũ
P --x A: RST (pod xóa) hoặc không ACK (node chết):\ntcp_user_timeout 10 s / keepalive cắt kết nối
A --> A: transaction lỗi → 503 (không ghi receipt), ngân hàng gửi lại
O -> O: phát hiện primary không khỏe (pod xóa ~1 s; node chết ~12 s)
O -> S: chọn standby có đủ giao dịch đã xác nhận (failoverQuorum)
S -> L: xin lease primary; chờ lease cũ hết hạn (≤ 15 s)
L --> S: cấp lease
S -> S: promote, timeline mới
O -> RW: gắn nhãn primary mới → Service trỏ sang
A -> RW: pool_pre_ping bỏ kết nối hỏng, mở kết nối mới
RW -> S: ghi tiếp tục
== Primary cũ quay lại ==
P -> P: pg_rewind theo timeline mới, nhập lại làm standby
@enduml
```

## Thay đổi phía ứng dụng và Kubernetes

| Vấn đề phát hiện | Sửa |
| --- | --- |
| Node primary chết không gửi RST: kết nối cũ trong pool treo tới timeout TCP của hệ điều hành (hàng phút) | [database/session.py](../../database/session.py): `connect_timeout` 5 s, keepalive (phát hiện sau ~11 s), `tcp_user_timeout` 10 s; `pool_pre_ping` bỏ kết nối hỏng |
| `readinessProbe` gọi `/ready` (có kiểm tra DB): khi DB failover mọi pod cùng rời load balancer, nginx trả 502 và hồi phục chậm thêm chu kỳ probe + DNS | `startupProbe` dùng `/ready` (pod mới chỉ nhận traffic khi DB sẵn sàng); `readinessProbe` dùng `/health`; lỗi DB trả 503 fail closed |
| Operator 1 bản nằm cùng node với primary: dừng node thì không còn ai failover | Operator 2 bản, leader election, khác node, toleration 30 giây |
| Job migration chạy trước khi operator tạo vai trò KEDA | [k8s_grants.py](../../ops/napas/k8s_grants.py) thoát lỗi để Job thử lại thay vì bỏ qua quyền |

Mọi lỗi trong lúc failover là từ chối trước hoặc trong transaction (fail closed): không có receipt/payment nửa vời.
Trường hợp commit đã xong nhưng mất kết nối trước khi trả phản hồi (kết quả không chắc chắn), ngân hàng gửi lại
cùng MsgId và nhận lại đúng receipt cũ (idempotency của gateway).

## Vận hành

```bash
export KUBECONFIG=~/.kube/k3s-napas.yaml
kubectl -n napas get cluster napas-db                       # số instance sẵn sàng, primary hiện tại
kubectl -n napas get pods -l cnpg.io/cluster=napas-db -L cnpg.io/instanceRole
kubectl -n napas exec <primary> -c postgres -- psql -Atc "select application_name, sync_state from pg_stat_replication"
deploy/k8s/restore-db.sh <file.dump>                        # khôi phục bản pg_dump vào primary (dừng service ghi trong lúc khôi phục)
```

`up.sh` nhận `NAPAS_RESTORE_DUMP=<file.dump>` để chuyển dữ liệu từ cụm cũ trước bước onboarding ngân hàng
(ngân hàng đã ACTIVE trong dữ liệu khôi phục giữ nguyên khóa).
`restore-db.sh` cũng đưa worker quyết toán tự động `settlement-autosettle` (opt-in) về 0 bản và không tự bật lại;
scale lại thủ công nếu cần (xem [Kubernetes và nginx](kubernetes-nginx.md#autoscale-và-chịu-lỗi)).

## Kiểm chứng

Load test: Job [loadtest](../../deploy/k8s/loadtest/job.yaml), 48 luồng, tùy chọn `--accepted-log` in MsgId của mọi lệnh nhận 201.
Sau mỗi lần chạy, đối chiếu từng MsgId với bảng `ingress_receipts` trên primary mới: lệnh đã nhận 201 mà không có trong DB là mất dữ liệu.

Trên cụm kind 4 node (3 worker/zone), mỗi instance một node:

| Kịch bản dưới tải | Gián đoạn ghi | Lỗi phía ngân hàng | Mất lệnh đã nhận 201 |
| --- | --- | --- | --- |
| Xóa cưỡng bức pod primary, readiness còn gọi DB | ~22 giây (chờ lease 16 giây) | 439 lỗi 503 + 15.415 lỗi 502 (mọi pod gateway rời LB) | 0 / 19.553 |
| Như trên, sau khi tách readiness khỏi DB | ~22 giây | 375 lỗi 503 / 20.272, không còn 502 | 0 / 19.897 |
| Dừng hẳn node chứa primary, operator 1 bản cùng node | **Không failover** trong hơn 2 phút | 3.545 lỗi 503 | 0 / 8.176 (dữ liệu còn đủ trên standby) |
| Dừng hẳn node chứa primary, operator 2 bản khác node | ~31 giây (phát hiện 12 giây + lease) | 1.147 lỗi 503 / 26.857 | 0 / 25.710; 3 lệnh kết quả không chắc chắn |
| Node trở lại | — | — | Primary cũ `pg_rewind` và nhập lại làm standby sau 37 giây |

Đồng bộ và bất đồng bộ trên cùng cụm, 150 giây, không sự cố: 148,6 req/s, p50 257 ms so với 151,3 req/s, p50 260 ms.
Các instance chung một máy nên độ trễ mạng giữa chúng dưới 1 ms; nút cổ chai là CPU, chi phí replication đồng bộ không đo được.
Production đặt instance ở các zone khác nhau sẽ cộng thêm một vòng mạng giữa zone cho mỗi commit.

Toàn vẹn sau mọi lần chạy trên kind: 319.500 handoff đều DELIVERED, mỗi receipt đúng một payment.
E2E trên DB HA (kind): luồng 1 42/42, luồng 2 14 PASS, luồng 3 `E2E_CLEARING=PASS`.

Trên k3s một node (môi trường hiện tại), sau khi chuyển dữ liệu từ kind bằng `NAPAS_RESTORE_DUMP`:

| Kiểm tra | Kết quả |
| --- | --- |
| Khôi phục dữ liệu kind → k3s | Số dòng 17 bảng khớp; alembic `a10d00000013`; hai ngân hàng giữ trạng thái ACTIVE và khóa cũ (không onboarding lại) |
| Cụm DB | 3/3 instance, `synchronous_standby_names = ANY 1 (...)`, hai standby `quorum`; KEDA chỉ có SELECT trên outbox |
| E2E | Luồng 1 42/42; luồng 2 14 PASS; luồng 3 24 PASS, `E2E_CLEARING=PASS` |
| Xóa cưỡng bức pod primary giữa load test (48 luồng, 180 giây) | Ghi gián đoạn ~23 giây; 307 lỗi 503 / 33.217 request; **0 / 32.910** lệnh nhận 201 bị mất, không có kết quả không chắc chắn; instance cũ nhập lại làm standby sau ~51 giây |
| Autoscale trong cùng lần chạy | HPA gateway 3 → 10, participants → 6; KEDA worker → 10 |
| Toàn vẹn | 397.410 handoff DELIVERED, mỗi receipt đúng một payment |

## Giới hạn

- **k3s một node:** overlay `k3s` chuyển anti-affinity thành "ưu tiên" nên cả 3 instance và 2 bản operator nằm chung máy.
  Failover vẫn bảo vệ khi pod/tiến trình primary chết, **không** bảo vệ khi cả máy chết. Kịch bản mất node chỉ kiểm chứng trên kind.
- Chưa có backup/PITR: replication không chống được xóa nhầm hoặc hỏng dữ liệu logic.
- Hai standby cùng hỏng thì ghi bị chặn (đánh đổi có chủ ý để không mất giao dịch đã xác nhận).
- Gián đoạn ghi khi primary chết đột ngột ~20–30 giây (lease 15 giây + phát hiện); switchover có kiểm soát nhả lease ngay (chưa đo).
- KEDA và metrics-server chạy 1 bản: khi chết, số pod giữ nguyên tới khi chúng chạy lại (không ảnh hưởng dữ liệu).
