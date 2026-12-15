# Kubernetes, nginx và autoscale cho hệ thống NAPAS

**Trạng thái (15/12/2026):** **đã triển khai** manifest, script và thay đổi ứng dụng. Môi trường chạy hiện tại là
**k3s một node** cài trên máy dev ([Chạy](#chạy)). Các phép đo autoscale, mất node và rolling update dưới tải được thực hiện
trên cụm kind 4 node (24 CPU dùng chung một máy) trước khi chuyển sang k3s; manifest `base` không đổi giữa hai cụm.
Kết quả và giới hạn ở mục [Kiểm chứng](#kiểm-chứng). PostgreSQL 1 primary + 2 standby: [PostgreSQL HA](postgresql-ha.md);
backup là bước kế tiếp (**dự kiến**).

## Mục tiêu và phạm vi

NAPAS là điểm trung chuyển của mọi ngân hàng nên lưu lượng lớn và không được gián đoạn. Bước này giải quyết:

- **Tải ngang:** nhiều bản sao mỗi service, nginx L7 chia tải theo từng pod, autoscale theo tải thật.
- **Chịu lỗi tầng ứng dụng:** mất pod/node/zone, rolling update và drain node không làm rơi request đang xử lý.
- **Không tạo điểm nghẽn mới:** sửa các chỗ trong code khiến thêm pod cũng không tăng thông lượng.

Ngoài phạm vi (dự kiến ở bước sau): PostgreSQL standby/replication và backup; TLS/mTLS với ngân hàng; giám sát Prometheus.
Ngân hàng thành viên vẫn là deployment Docker riêng, ngoài cụm (giống tổ chức khác kết nối qua mạng).

## Quyết định

| Vấn đề | Quyết định | Lý do |
| --- | --- | --- |
| Load balancer L7 | nginx tự cấu hình (Deployment + ConfigMap `nginx.conf`) | ingress-nginx cộng đồng đã ngừng bảo trì từ 3/2026; tự cấu hình giải thích và kiểm soát được toàn bộ hành vi |
| Cụm dev | k3s một node trên máy dev (overlay `deploy/k8s/k3s`); trước đó kind 4 node để thử mất node/zone | k3s là Kubernetes gọn (một binary, có sẵn metrics-server, local-path, ServiceLB); manifest giữ nguyên |
| Autoscale service HTTP | HPA theo CPU (metrics-server) | Service HTTP đồng bộ, CPU phản ánh tải |
| Autoscale worker outbox | KEDA, scaler PostgreSQL theo số việc đến hạn | Worker chủ yếu chờ I/O, CPU không phản ánh hàng đợi |
| Probe | `startupProbe` gọi `/ready` (cấu hình + DB của chính service); `readinessProbe` gọi `/health`; `/ready/dependencies` cho giám sát | Không để phụ thuộc dùng chung (service phía sau, database) kéo mọi pod ra khỏi LB cùng lúc |

## Kiến trúc triển khai

```plantuml
@startuml
title Triển khai NAPAS trên Kubernetes (k3s dev; base nhiều node) — đã triển khai
skinparam componentStyle rectangle
actor "Ngân hàng A/B\n(Docker riêng, ngoài cụm)" as Bank
node "Host" {
  [Cổng 38000 / 38030] as HostPort
}
cloud "Cụm k3s — namespace napas" {
  node "Service nginx-public (LoadBalancer)\nServiceLB k3s, externalTrafficPolicy: Cluster" as NP
  package "Tầng L7 (HPA 2–6)" {
    [nginx ×N\nleast_conn theo pod\nrate limit theo ngân hàng] as Nginx
  }
  package "Service HTTP (HPA)" {
    [gateway ×3–10] as GW
    [participants ×2–6] as PT
    [switching ×2–8] as SW
    [settlement ×2–3] as ST
    [frontend ×2–4] as FE
  }
  package "Tiến trình nền" {
    [switching-worker ×1–10\n(KEDA theo backlog)] as WK
    [settlement-cutoff ×2\n(mã yêu cầu theo phiên)] as CO
    [settlement-autosettle ×0 (opt-in)\n(quyết toán FIFO, khóa settlement)] as AS
  }
  database "napas-db: 1 primary + 2 standby\n(CloudNativePG, Service napas-db-rw)" as DB
  [metrics-server] as MS
  [KEDA] as KEDA
}
Bank --> HostPort : HTTP ký LOCAL_ED25519 V2 + Idempotency-Key
HostPort --> NP
NP --> Nginx
Nginx --> GW : headless gateway-pods
Nginx --> FE : headless frontend-pods
GW --> PT : ClusterIP
SW --> GW : ClusterIP
SW --> PT
ST --> SW
FE --> PT
FE --> SW
FE --> ST
WK --> GW : claim outbox
WK --> Bank : adapter ghi có (IP bridge host)
SW --> Bank
GW --> DB
PT --> DB
SW --> DB
ST --> DB
AS --> DB
KEDA ..> DB : đếm backlog (vai trò chỉ đọc)
KEDA ..> WK : scale
MS ..> Nginx : CPU
@enduml
```

Gọi nội bộ giữa service dùng Service ClusterIP: mỗi lời gọi httpx mở kết nối mới nên kube-proxy chia đều theo kết nối
(SSLContext dùng chung mỗi tiến trình, xem [bảng sửa](#thay-đổi-ứng-dụng-để-scale-được)).
Tra cứu participants của gateway thử kết nối lại tối đa 3 lượt khi pod đích không phản hồi. Chỉ lưu lượng từ ngoài đi qua nginx. Mã nguồn manifest: [deploy/k8s](../../deploy/k8s/).

## nginx L7

Cấu hình: [nginx.conf](../../deploy/k8s/base/nginx/nginx.conf).

- **Chia tải theo pod:** upstream trỏ headless Service (`gateway-pods`, `frontend-pods`); tham số `resolve` (nginx ≥ 1.27.3)
  phân giải lại DNS mỗi 5 giây. Pod mới do autoscale và pod mất readiness được cập nhật mà không reload.
  `least_conn` hợp với request có thời gian xử lý khác nhau (gọi participants, ghi DB).
- **Chặn endpoint nội bộ:** chỉ mở `POST /v1/gateway/message|status|clearing-report|account-inquiry|participants` và `/health`;
  `receipts`, `handoffs`, `/ready*` trả 404 từ ngoài (chỉ gọi được qua ClusterIP).
- **Không gửi trùng lệnh tiền:** `proxy_next_upstream error timeout http_502 http_503` chỉ thử pod khác khi request
  chưa gửi được; POST đã gửi thì không thử lại (mặc định không có `non_idempotent`). Ngân hàng tự retry cùng nonce/MsgId,
  gateway trả cùng receipt (idempotent).
- **Bảo vệ quá tải:** `limit_req` theo `X-Participant-ID` (2000 r/s, burst 4000 cho message) và theo IP cho đăng nhập
  portal (50 r/s, burst 20); vượt trả 429. Body tối đa 1 MiB (trùng giới hạn gateway). Giá trị là mặc định dev.
- **Keep-alive tới pod:** `keepalive_timeout 3s` nhỏ hơn 5 giây của uvicorn để không tái sử dụng kết nối pod vừa đóng.
- **Truy vết:** sinh `X-Request-ID`, chuyển cho pod và trả về ngân hàng; access log JSON có ngân hàng, upstream, thời gian.

```plantuml
@startuml
title Request ngân hàng qua nginx khi pod lỗi và khi autoscale — đã triển khai
participant "Ngân hàng" as B
participant "nginx (pod bất kỳ)" as N
participant "gateway pod 1" as G1
participant "gateway pod 2" as G2
participant "participants (ClusterIP)" as P
database "PostgreSQL" as D
B -> N: POST /v1/gateway/message (X-Participant-ID, chữ ký)
N -> N: limit_req theo ngân hàng; vượt hạn mức → 429
alt pod 1 không kết nối được (crash/node chết)
  N -> G1: connect
  G1 --x N: lỗi kết nối / timeout 2 s
  N -> G2: chuyển request (chưa gửi tới pod nào)
else bình thường
  N -> G2: least_conn chọn pod ít kết nối
end
G2 -> P: tra cứu ACTIVE/public key (lookup key)
alt pod participants không kết nối được trong 0,5 s
  G2 -> P: kết nối lại (ClusterIP chọn pod khác; ≤ 3 lượt trong deadline 3 s)
end
P --> G2: 200
G2 -> D: BEGIN; khóa sender+nonce, sender+MsgId; ghi receipt/handoff; COMMIT
G2 --> N: 201 RECEIVED/PENDING
N --> B: 201 + X-Request-ID
note over N,G2: Nếu pod lỗi SAU khi đã nhận request: nginx trả 502, không gửi lại.\nNgân hàng retry cùng nonce/MsgId → cùng receipt, không tạo lệnh trùng.
@enduml
```

## Thay đổi ứng dụng để scale được

Khảo sát trước khi triển khai cho thấy thêm pod không tăng thông lượng nếu giữ nguyên code. Đã sửa:

| Điểm nghẽn trước | Sửa |
| --- | --- |
| Mọi ghi của gateway (ingest + claim outbox) xếp hàng sau một khóa `gateway` | Ingest chỉ khóa sender+nonce và sender+MsgId; outbox dùng khóa dòng `FOR UPDATE SKIP LOCKED` |
| Mọi ghi của switching sau một khóa `switching` | Khóa theo sender+MsgId, theo payment; khóa `switching:clearing-sequence` chỉ quanh bước gán sequence |
| Worker xử lý 1 việc rồi ngủ 1 giây (~1 lệnh/giây/worker) | Còn việc thì claim tiếp ngay; chỉ chờ khi rỗng/lỗi (`HANDOFF_WORKER_IDLE_SECONDS`) |
| `/ready` gọi cả service phía sau | `/ready` chỉ xét chính service; `/ready/dependencies` cho giám sát |
| Claim outbox quét toàn bảng | Revision `.13`: chỉ mục một phần cho PENDING/LEASED đến hạn |
| Pool DB mặc định, không giới hạn chờ | `NAPAS_DATABASE_POOL_SIZE/MAX_OVERFLOW/POOL_TIMEOUT`; hết kết nối trả 503 sau 5 giây |
| Đo trên kind: mỗi `httpx.Client` tự tạo SSLContext và nạp lại kho CA (~14 ms CPU), chiếm ~44% thời gian worker (5 lời gọi/lệnh) và có trên đường ingress | `common/http_client.py` mỗi service: SSLContext tạo một lần mỗi tiến trình; vẫn mở kết nối theo client nên cân bằng ClusterIP không đổi |
| Đo trên kind: worker một luồng chủ yếu chờ HTTP, 10 pod chỉ xả ~62 lệnh/giây | `NAPAS_SWITCHING_HANDOFF_WORKER_CONCURRENCY` (Kubernetes: 8 luồng/pod, nằm trong pool 9 kết nối) |
| Đo khi mất node: tra cứu participants chọn trúng pod chết, chờ hết deadline 3 giây rồi trả 503 | Hạn kết nối 0,5 giây, thử kết nối lại tối đa 3 lượt trong cùng deadline; chỉ khi chưa gửi được request |

CronJob [`idempotency-purge`](../../deploy/k8s/base/idempotency-purge.yaml) (03:17 giờ Việt Nam, `concurrencyPolicy: Forbid`)
xóa bản ghi `idempotency_records` quá hạn 7 ngày theo lô; xem [Idempotency-Key](idempotency.md).

Bất biến nghiệp vụ giữ nguyên: nonce/MsgId duy nhất theo ngân hàng gửi, UETR duy nhất toàn cục; một payment một ý định; sequence bù trừ cấp liên tục
và commit theo đúng thứ tự (feed không bỏ sót); fencing lease outbox. Unique constraint vẫn là lớp chặn cuối.
Chi tiết khóa: [dữ liệu và migration](du-lieu-va-migration.md#transaction-và-khóa-ghi-trên-postgresql).

## Autoscale và chịu lỗi

| Thành phần | Bản sao | Tín hiệu | Ghi chú |
| --- | --- | --- | --- |
| nginx | 2–6 | CPU 70% | Không trùng node (`DoNotSchedule` theo hostname) |
| gateway | 3–10 | CPU 70% | Điểm vào chính của ngân hàng |
| participants | 2–6 | CPU 70% | Chủ yếu tra cứu chỉ đọc |
| switching | 2–8 | CPU 70% | Gọi adapter ngân hàng đồng bộ |
| settlement | 2–3 | CPU 70% | Tải thấp, chốt phiên tuần tự |
| frontend | 2–4 | CPU 70% | Cổng thành viên/vận hành |
| switching-worker | 1–10 | KEDA: 20 việc đến hạn/bản | Lease/fencing cho phép chạy song song |
| settlement-cutoff | 2 cố định | — | Mã yêu cầu xác định theo phiên: nhiều bản chỉ tạo một kỳ |
| settlement-autosettle | 0 cố định (opt-in) | — | Quyết toán tự động theo FIFO; bật thủ công, nhiều bản an toàn nhờ khóa ghi `settlement` + kiểm tra trạng thái kỳ |

Bật quyết toán tự động (luồng 4, đã duyệt gate 15/12/2026) bằng `kubectl -n napas scale deployment/settlement-autosettle --replicas=2`,
tắt bằng `--replicas=0`; pod chạy `settlement_worker.py` với `NAPAS_SETTLEMENT_AUTO_SETTLE_ENABLED=true`, chu kỳ 30 giây.
Vì có `replicas: 0` trong manifest, lần `kubectl apply` kế tiếp đưa về 0 — đúng ý opt-in, phải scale lại sau mỗi lần apply.
Xem [luồng API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md).

HPA tăng nhanh (tới 100% hoặc 4 pod mỗi 30 giây) và giảm chậm (ổn định 300 giây, tối đa 50%/phút) để tránh dao động.

**HPA/KEDA toàn quyền số bản sao:** manifest các Deployment có autoscale không khai báo `replicas`; chỉ `settlement-cutoff`
(cố định 2), `settlement-autosettle` (0, opt-in) và StatefulSet PostgreSQL giữ `replicas`. Nếu khai báo, mỗi lần `kubectl apply` sẽ đặt lại số bản sao
về giá trị trong file, ghi đè số pod autoscale đang giữ (đã gặp: gateway 10 → 3 sau một lần apply giữa đợt tải).
Deployment mới tạo bắt đầu với 1 bản rồi HPA nâng lên mức tối thiểu trong vòng ~15 giây.

Cụm tạo **trước** thay đổi này cần gỡ `replicas` khỏi annotation lần apply trước một lần, nếu không lần apply đầu tiên
sẽ xóa trường và đưa Deployment về 1 bản:

```bash
for d in gateway frontend participants switching switching-worker settlement nginx; do
  kubectl -n napas get deploy "$d" -o jsonpath='{.metadata.annotations.kubectl\.kubernetes\.io/last-applied-configuration}' \
    | python3 -c "import sys, json; d = json.load(sys.stdin); d['spec'].pop('replicas', None); print(json.dumps(d))" \
    | kubectl -n napas apply set-last-applied -f -
done
```

- **Rải bản sao:** `topologySpreadConstraints` theo zone và node; mất một node/zone còn bản ở nơi khác.
- **Gián đoạn tự nguyện:** PodDisruptionBudget `maxUnavailable: 1`; drain node/nâng cấp cụm luôn còn bản phục vụ.
- **Rolling update:** `maxUnavailable: 0, maxSurge: 1`; bản cũ chỉ bị gỡ khi bản mới ready.
- **Mất node đột ngột (đo trên kind):** controller đánh dấu node NotReady sau `--node-monitor-grace-period=20s` (đặt cho cụm kind;
  mặc định 40–50 giây; k3s một node không có node khác để chuyển sang), endpoint của pod trên node đó bị gỡ ngay. Pod không trạng thái có toleration `not-ready/unreachable`
  30 giây (mặc định 300) nên bản thay thế được tạo trên node còn sống sau khoảng 50 giây thay vì hơn 5 phút.
  Rút ngắn grace period đổi lại nguy cơ báo nhầm khi kubelet chậm gia hạn lease (10 giây/lần); production chọn theo mạng thật.
- **Probe dưới tải (sửa 15/12/2026):** `/health` của cả bốn service là hàm `async`, chạy trên event loop. Trước đó participants,
  switching và settlement khai báo `/health` đồng bộ, tức là xếp hàng chung với các handler đồng bộ đang chờ DB/HTTP (thread pool
  40 luồng, pool DB 9 kết nối). Khi tải cao, probe quá hạn 3 giây: readiness gỡ pod khỏi Service, các pod còn lại gánh thêm tải,
  liveness giết pod (mã 137), gateway tra cứu participants quá hạn và trả 503. Trên cụm k3s đã thấy sự kiện
  `Readiness probe failed ... /health: context deadline exceeded` ở switching/settlement; lần đo k3d của nhóm có participants 1/6 pod sẵn sàng.
  Kiểm thử `tests/test_health.py` của từng service giữ hành vi: chiếm hết luồng handler, `/health` vẫn trả 200 trong 2 giây.
- **Dừng êm:** `preStop` chờ 6 giây (lớn hơn chu kỳ phân giải 5 giây của nginx) rồi mới gửi SIGTERM; uvicorn hoàn tất request
  đang xử lý. Worker có 150 giây (lớn hơn lease 120 giây) để xong việc đang giữ; nếu bị giết, lease hết hạn và worker khác nhận lại.

```plantuml
@startuml
title Autoscale và dừng pod an toàn — đã triển khai
participant "metrics-server" as M
participant "HPA" as H
participant "KEDA" as K
database "PostgreSQL" as D
participant "Deployment" as Dep
participant "Pod mới" as New
participant "nginx" as N
participant "Pod cũ" as Old
== Tăng tải ==
M -> H: CPU trung bình > 70%
H -> Dep: tăng replicas (≤ maxReplicas)
K -> D: SELECT count(*) việc outbox đến hạn (vai trò chỉ đọc)
K -> Dep: switching-worker = ceil(backlog / 20)
Dep -> New: tạo pod (rải theo zone/node)
New -> New: startupProbe /ready (DB + cấu hình); sau đó readiness/liveness /health\n(async, trả lời ngay cả khi mọi luồng handler đang bận)
N -> N: phân giải lại headless Service (≤ 5 s) → thêm pod mới
== Giảm tải / rolling update / drain ==
Dep -> Old: xóa pod (PDB: còn ≥ 1 bản)
Old -> Old: gỡ khỏi Endpoints; preStop sleep 6 s
N -> N: phân giải lại → ngừng gửi request mới tới pod cũ
Old -> Old: SIGTERM; uvicorn hoàn tất request đang xử lý
@enduml
```

```plantuml
@startuml
title Mất một node khi đang tải (đã triển khai, đo trên kind)
participant "Ngân hàng" as B
participant "nginx" as N
participant "gateway (node còn sống)" as G
participant "participants\n(ClusterIP, 1/2 pod trên node chết)" as P
participant "Control plane" as C
participant "switching-worker" as W
database "PostgreSQL\n(node khác)" as D
== t = 0: node dừng đột ngột ==
B -> N: POST message
N -> G: pod gateway trên node chết: lỗi kết nối → chuyển pod khác (chưa gửi)
G -> P: tra cứu; trúng pod chết → hết hạn kết nối 0,5 s
G -> P: kết nối lại (≤ 3 lượt trong deadline 3 s)
alt cả 3 lượt trúng pod chết hoặc hết deadline
  G --> N: 503 PARTICIPANT_LOOKUP_UNAVAILABLE (không ghi receipt)
  N --> B: 503; ngân hàng gửi lại sau
else
  G -> D: ghi receipt/handoff; COMMIT
  G --> B: 201 RECEIVED/PENDING
end
note over W,D: Worker trên node chết mất lease đang giữ;\nsau 120 s lease hết hạn, worker khác claim lại cùng receipt (fencing token mới).
== t ≈ 15–20 s ==
C -> C: node NotReady; gỡ endpoint mọi pod trên node
== t ≈ 50 s ==
C -> C: hết toleration 30 s → xóa pod; Deployment tạo bản thay thế trên node còn sống
C -> N: pod mới ready → nginx phân giải lại headless Service
@enduml
```

## Dung lượng kết nối PostgreSQL

Chỉ primary nhận kết nối ứng dụng (qua `napas-db-rw`). Mỗi pod mở tối đa `pool_size + max_overflow` = 5 + 4 = 9 kết nối (worker 8 luồng, mỗi luồng tối đa một kết nối). Tổng bản sao tối đa dùng DB là 38
(gateway 10, participants 6, switching 8, settlement 3, worker 10, cutoff 2 cố định), tối đa ≈ 342 kết nối;
bật `settlement-autosettle` 2 bản thêm tối đa 18 (≈ 360, thực tế mỗi bản một luồng nên chỉ dùng 1 kết nối mỗi lúc);
PostgreSQL đặt `max_connections=400`, còn chỗ cho migration, KEDA và quản trị. Tăng `maxReplicas` phải tính lại;
khi vượt vài trăm kết nối cần pooler (PgBouncer chế độ transaction: khóa `pg_advisory_xact_lock` theo transaction
vẫn đúng; psycopg cần tắt prepared statement tự động hoặc dùng PgBouncer ≥ 1.21).

## Chạy

Cài k3s một lần (cần sudo). Máy dev dùng chung ổ đĩa đã gần đầy với image Docker của dự án khác, nên k3s dùng containerd
riêng (không đụng kho image Docker), nới ngưỡng dọn image/đuổi pod của kubelet và kéo image NAPAS từ registry local `127.0.0.1:15000`:

```bash
sudo mkdir -p /etc/rancher/k3s
sudo tee /etc/rancher/k3s/config.yaml >/dev/null <<'EOF'
disable: [traefik]
write-kubeconfig-mode: "0600"
kubelet-arg:
  - "eviction-hard=imagefs.available<1%,nodefs.available<1%"
  - "image-gc-high-threshold=100"
  - "image-gc-low-threshold=99"
EOF
sudo tee /etc/rancher/k3s/registries.yaml >/dev/null <<'EOF'
mirrors:
  "localhost:15000":
    endpoint: ["http://127.0.0.1:15000"]
EOF
curl -sfL https://get.k3s.io | sudo INSTALL_K3S_VERSION=v1.37.3+k3s1 sh -
mkdir -p ~/.kube
sudo cat /etc/rancher/k3s/k3s.yaml | sed 's/: default$/: k3s-napas/' > ~/.kube/k3s-napas.yaml
chmod 600 ~/.kube/k3s-napas.yaml
```

Traefik tắt vì đã có nginx tự cấu hình. Gỡ k3s: `sudo /usr/local/bin/k3s-uninstall.sh`. Sau đó không cần sudo:

```bash
deploy/k8s/up.sh            # registry local, KEDA + CloudNativePG, build/đẩy image, overlay k3s, migrate, onboarding năm ngân hàng Docker
KUBECONFIG=~/.kube/k3s-napas.yaml kubectl -n napas get pods,hpa,scaledobject,cluster
deploy/k8s/down.sh          # xóa namespace napas (gồm 3 instance PostgreSQL); quay lại Docker bằng deploy/up.sh
```

`NAPAS_RESTORE_DUMP=<file.dump> deploy/k8s/up.sh` khôi phục dữ liệu từ bản `pg_dump` trước bước onboarding
(đã dùng để chuyển dữ liệu kind → k3s). Với database mới, script xóa volume khóa giả `bank-keys` của ngân hàng chưa đăng ký
để ngân hàng nhận khóa mới (sổ tài khoản `bank-postgres` giữ nguyên); ngân hàng đã ACTIVE giữ nguyên khóa.
Phiên bản đặt qua `KEDA_VERSION` (mặc định 2.21.1), `CNPG_VERSION` (mặc định 1.30.3).

### Quan sát cụm bằng Headlamp (add-on tùy chọn, chỉ đọc)

**Đã triển khai** 15/12/2026 tại [deploy/k8s/addons/headlamp](../../deploy/k8s/addons/headlamp/). Headlamp (giao diện web
Kubernetes của Kubernetes SIGs) dùng để xem node, deployment, pod, HPA, ScaledObject KEDA và cụm CloudNativePG khi chạy thực nghiệm.
Không nằm trong `up.sh`/`down.sh`, không ảnh hưởng namespace `napas`.

- Namespace riêng `headlamp`, Service chỉ `ClusterIP`; truy cập bằng `kubectl port-forward` vào loopback, không NodePort/Ingress.
- ServiceAccount của pod Headlamp không được gắn quyền. Người xem đăng nhập bằng token tạm của ServiceAccount `headlamp-viewer`:
  ClusterRole `view` có sẵn cộng quyền đọc node, metrics, KEDA, CloudNativePG; không có quyền ghi, không đọc Secret.
- Image `ghcr.io/headlamp-k8s/headlamp:v0.46.0`, chạy non-root, filesystem chỉ đọc.

```bash
export KUBECONFIG=~/.kube/k3s-napas.yaml
kubectl apply -k deploy/k8s/addons/headlamp                       # cài hoặc cập nhật
kubectl -n headlamp rollout status deployment/headlamp
kubectl -n headlamp port-forward svc/headlamp 38200:80            # mở http://localhost:38200
kubectl -n headlamp create token headlamp-viewer --duration=8h    # dán token vào màn hình đăng nhập
kubectl delete -k deploy/k8s/addons/headlamp                      # gỡ
```

Token chỉ in ra terminal, hết hạn theo `--duration`; không lưu vào tệp, không đưa vào tài liệu hay ảnh chụp.
Trong Headlamp chọn namespace `napas`: mục Nodes, Workloads → Deployments/Pods, Configuration → HPA hiện số bản sao
khi HPA/KEDA tăng giảm. Thu hồi sớm: xóa rồi tạo lại ServiceAccount `headlamp-viewer` (token cũ mất hiệu lực).

## Kiểm chứng

| Kiểm tra | Kết quả |
| --- | --- |
| Unit test gateway/switching/settlement/participants/database trên PostgreSQL | Đạt; thêm test claim song song SKIP LOCKED, sequence 1..N khi xử lý song song, readiness hai mức |
| `kubectl kustomize deploy/k8s/base` và `autoscaling-keda` | Đạt; chạy lại 15/12/2026 sau khi thêm `settlement-autosettle`: base 46 đối tượng, autoscaling-keda 2 |
| `nginx -t` với image `nginxinc/nginx-unprivileged:1.28-alpine` | Đạt |
| nginx + 3 upstream giả trên Docker | Chia đều 10/10/10; endpoint nội bộ 404; body > 1 MiB 413; đăng nhập dồn dập có 429; dừng đột ngột 1 pod: 1/40 request 502 rồi ổn định; thêm pod được nhận sau ~5 s |
| Cụm kind 4 node (trước khi chuyển k3s): rollout, pod rải đều 3 worker/zone, hai ngân hàng ACTIVE | Đạt |
| E2E trên cụm kind sau mọi thay đổi dưới đây: luồng 1 (runtime PostgreSQL), luồng 2, luồng 3 | Đạt: 42/42; 14 PASS; `E2E_CLEARING=PASS` (gồm kỳ tự động) |

Load test: Job [loadtest](../../deploy/k8s/loadtest/job.yaml) chạy [loadtest.py](../../ops/napas/loadtest.py)
48 luồng trong 240 giây, gửi pacs.008 có chữ ký qua Service nginx. Thành viên thử tải được tạo ngẫu nhiên; ngân hàng nhận
không có adapter nên switching từ chối ở bước cuối (đủ chặng gateway → outbox → worker → switching, không ghi sổ ngân hàng demo).
Để thử tải từ nhiều thành viên, truyền thêm `--pairs` khi chạy script, ví dụ `--concurrency 48 --duration 240 --pairs 4`.
Script phát yêu cầu HTTP bất đồng bộ và chia chúng vòng tròn cho các cặp. Mỗi cặp có ngân hàng gửi, ngân hàng nhận và khóa riêng.
Báo cáo ghi số yêu cầu đang chờ phản hồi cao nhất phía client, số yêu cầu mỗi giây tính cả thời gian chờ các phản hồi cuối, tỷ lệ HTTP 201 và độ trễ tiếp nhận.
Mọi pod chạy chung 24 CPU của một máy, nên số liệu là **so sánh tương đối**, không phải dung lượng production.

| Lần | Thay đổi so với lần trước | Kết quả ingress | Outbox / worker |
| --- | --- | --- | --- |
| 1 | Khóa gateway theo ngân hàng gửi | 19.562 request, 81,5 req/s, 5 lỗi 502 (một pod gateway thoát mã 139), p50 587 ms | HPA gateway 3→10 trong ~45 s, participants 2→6, KEDA worker 1→10 |
| 2 | Khóa sender+nonce, sender+MsgId | 49.515 request, 206,3 req/s, toàn bộ 201, p50 217 ms, p95 389 ms | Tồn ~36.600 PENDING: 10 worker chỉ xả ~62 lệnh/giây |
| 3 | SSLContext dùng chung, worker 8 luồng | 41.224 request, 171,8 req/s, toàn bộ 201, p50 190 ms, p95 716 ms | Tồn tối đa 1.610 rồi về 0 ngay trong lúc tải; xả backlog cũ ~195 lệnh/giây |

Lần 3 có thông lượng ingress thấp hơn lần 2 vì worker giờ thực sự xử lý kịp và dùng chung CPU của máy;
thông lượng **đầu-cuối** (đã giao cho switching) tăng từ ~62 lên ~170 lệnh/giây.

| Kịch bản dưới tải | Kết quả |
| --- | --- |
| Dừng đột ngột 1 node (`docker stop`) có 1 nginx, 3/10 gateway, 2/6 participants — trước khi sửa | 1.107 lỗi / 30.411 (3,6%): 28 lỗi kết nối tới nginx chết, 1.076 lỗi 503 do tra cứu participants trúng pod chết (chờ đủ 3 s) |
| Dừng 1 node có 1 nginx, 4/10 gateway, 2/6 participants, 4/10 worker — đã thêm thử kết nối 2 lượt + toleration 30 s | 1.386 lỗi / 36.021: 503 lỗi nhanh hơn (1 s) nhưng không ít hơn — node chỉ NotReady sau ~48 s, mỗi lượt vẫn 1/3 khả năng trúng pod chết |
| Dừng 1 node có 4/10 gateway, 3/6 participants, 4/10 worker — sau khi sửa đủ (3 lượt, grace 20 s, toleration 30 s) | **214 lỗi / 34.784 (0,6%)**, tập trung ~20 s đầu; node NotReady sau ~15 s, đủ bản thay thế ready sau ~53 s |
| Rolling restart đồng thời nginx, gateway, participants, worker giữa lúc tải | **37.291 request, 0 lỗi** |
| Apply manifest khi HPA đang giữ gateway = 6 (sau khi bỏ `replicas`) | Giữ nguyên 6, không restart pod; HPA tự đưa về 3 sau cửa sổ ổn định 300 giây. Trước khi gỡ annotation, dry-run cho thấy apply sẽ đặt về 1 |
| Toàn vẹn sau mọi lần chạy | 246.143 handoff đều DELIVERED, mỗi receipt đúng một payment (không trùng); 1.000 handoff được claim lại sau lease hết hạn/lỗi |

Mọi lỗi kể trên là từ chối trước khi ghi (fail closed): không receipt, không payment, ngân hàng gửi lại an toàn.

## Giới hạn

- **k3s một node:** mọi bản sao nằm chung máy; HPA vẫn tăng/giảm pod nhưng máy chết thì cả hệ thống dừng.
  Các kịch bản mất node ở trên đo trên kind 4 node; khi đó PostgreSQL còn một bản nên đã chọn node không chứa PostgreSQL.
  PostgreSQL 1 primary + 2 standby: [PostgreSQL HA](postgresql-ha.md).
- Lần chạy 1 có một pod gateway thoát mã 139 (segfault) chưa rõ nguyên nhân; đã bật `PYTHONFAULTHANDLER=1` trong image,
  các lần sau (hơn 200 nghìn request) không tái hiện. Chưa coi là đã khắc phục.
- Trong 15–20 giây đầu khi mất node, vẫn còn một phần nhỏ request lỗi (503 fail closed, hoặc lỗi kết nối nếu node có nginx);
  giảm tiếp cần outlier detection phía client/service mesh hoặc cache tra cứu thành viên — cache làm chậm hiệu lực đình chỉ, **chưa quyết định**.
- Mỗi request ingress vẫn tra cứu participants (không cache): participants chiếm ~1,5 CPU ở 200 req/s.
- ServiceLB của k3s mở cổng trên chính máy; production cần L4 load balancer/VIP (cloud LB, MetalLB + BGP) trước nginx.
- HTTP chưa TLS giữa ngân hàng và nginx (giống Docker dev); production cần TLS/mTLS và quản lý chứng chỉ.
- Mọi payment ACCEPTED vẫn tuần tự ở bước gán sequence (transaction ngắn).
- Switching gọi adapter ngân hàng đồng bộ: ngân hàng nhận chậm giữ thread của pod switching/worker.
- Pod chết đột ngột có thể làm request đang xử lý trên pod đó nhận 502; an toàn nhờ idempotency nhưng ngân hàng phải retry.
- Secret dev nằm trong manifest; production dùng kho bí mật.
