# Môi trường Docker dev: hệ thống NAPAS và năm ngân hàng thành viên tách biệt

**Đã triển khai**, cập nhật 14/12/2026. Môi trường dev của bài tập lớn gồm **sáu deployment Docker Compose độc lập**:
hệ thống NAPAS và mỗi ngân hàng thành viên một deployment riêng. Các ngân hàng dùng cùng image nhưng tách mạng và volume. Các bên
chỉ gọi nhau qua cổng đã publish trên host, giống hai tổ chức kết nối qua mạng ngoài. Secret dev cố định nằm trong file cấu hình,
chỉ dùng cho dữ liệu giả.

Khi thêm ngân hàng nhận, khai báo tuyến và khóa adapter ở Switching, triển khai lại Switching và kích hoạt thành viên.
Các ngân hàng đã ký tự [đồng bộ danh bạ](../services/gateway/handbook/modules/ingress/api-danh-ba-ngan-hang.md)
mỗi 5 phút. Đối chiếu `GET /api/bank` ở cổng từng ngân hàng sau khi hoàn tất onboarding.

| Deployment | File | Project / network | Cổng publish | Thành phần |
| --- | --- | --- | --- | --- |
| NAPAS | [deploy/napas/compose.yaml](../../deploy/napas/compose.yaml) | `napas` / `napas_core` | 38000 gateway, 38030 cổng thành viên + vận hành | postgres, migrate, participants, gateway, switching, worker, settlement, auto-cutoff (profile `auto-clearing`), auto-settle (profile `auto-settlement`), frontend, admin (tools) |
| BANK_A | [deploy/bank/compose.yaml](../../deploy/bank/compose.yaml) + [bank-a.env](../../deploy/bank/bank-a.env) | `napas-bank-a` / `napas-bank-a_default` | 38110 | postgres, seed, bank, reconciler, onboard (tools) |
| BANK_B | cùng compose + [bank-b.env](../../deploy/bank/bank-b.env) | `napas-bank-b` / `napas-bank-b_default` | 38120 | như BANK_A |
| BANK_C | cùng compose + [bank-c.env](../../deploy/bank/bank-c.env) | `napas-bank-c` / `napas-bank-c_default` | 38130 | như BANK_A |
| BANK_D | cùng compose + [bank-d.env](../../deploy/bank/bank-d.env) | `napas-bank-d` / `napas-bank-d_default` | 38140 | như BANK_A |
| BANK_E | cùng compose + [bank-e.env](../../deploy/bank/bank-e.env) | `napas-bank-e` / `napas-bank-e_default` | 38150 | như BANK_A |

Participants, switching, worker và settlement của NAPAS **không publish cổng**; ngân hàng chỉ thấy gateway và cổng thành viên.
Database toàn cục là service `postgres` (PostgreSQL 18, volume `postgres-data`, chỉ trên network `core`, không publish cổng);
`migrate` chờ `postgres` healthy rồi chạy Alembic tới head. Mật khẩu PostgreSQL trong compose là secret dev cố định.
Volume `napas_central-data` của bản SQLite cũ không còn được mount; có thể xóa thủ công khi không cần đối chiếu nữa.
Mỗi ngân hàng có PostgreSQL 18 riêng trong volume `bank-postgres`. [Khởi tạo và kiểm tra kho ngân hàng](../../demo/src_bank/README.md#dữ-liệu-mẫu-của-ngân-hàng).
Image NAPAS ([deploy/napas/Dockerfile](../../deploy/napas/Dockerfile)) không chứa mã ngân hàng;
image ngân hàng ([deploy/bank/Dockerfile](../../deploy/bank/Dockerfile)) chỉ chứa `demo/src_bank`; giao diện React `demo/src_bank/ui` được build trong stage Node riêng, image chạy không chứa Node.

Để thao tác hai ngân hàng cùng lúc, xem [hướng dẫn trang demo cổng 38100](../../demo/src_bank/README.md#thao-tác-hai-ngân-hàng-trên-một-trang).

## Chỉ chạy năm ngân hàng bên ngoài k3s

Chạy từ gốc dự án trong Ubuntu. Mỗi ứng dụng phục vụ cả giao diện và API. Chuyển tiền liên ngân hàng
cần trung tâm NAPAS đang chạy và các thành viên đã kích hoạt.

```bash
export HOST_BRIDGE_IP=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')
docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-a.env build bank
for b in a b c d e; do
  docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-$b.env up -d --no-build --wait bank reconciler
done
```

## Chạy và dừng

```bash
deploy/up.sh                 # dựng NAPAS, onboarding và dựng từng ngân hàng theo đúng thứ tự
NAPAS_AUTO_CLEARING=1 NAPAS_AUTO_CUTOFF_INTERVAL=120 deploy/up.sh   # thêm chốt phiên bù trừ tự động (opt-in)
NAPAS_AUTO_SETTLEMENT=1 NAPAS_AUTO_SETTLE_INTERVAL=30 deploy/up.sh  # thêm quyết toán tự động theo FIFO (opt-in, có thể kết hợp)
deploy/down.sh               # dừng sáu deployment, giữ dữ liệu
deploy/down.sh --volumes     # xóa toàn bộ dữ liệu dev; lần sau onboarding lại từ đầu
```

`up.sh` chạy lại an toàn: phê duyệt, nhận khóa và kích hoạt đều kiểm tra trạng thái trước.
Lệnh thao tác từng phần (cần biến `HOST_BRIDGE_IP`, `up.sh` tự tính):

```bash
export HOST_BRIDGE_IP=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')
docker compose -f deploy/napas/compose.yaml logs -f worker switching gateway
docker compose -f deploy/napas/compose.yaml run --rm admin show BANK_B
docker compose -f deploy/napas/compose.yaml run --rm admin status BANK_B SUSPENDED --reason "Thử đình chỉ"
docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-b.env stop bank   # giả lập BANK_B sập
docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-b.env logs -f reconciler
```

Docker dev không có lịch dọn `idempotency_records` (k3s dùng CronJob); bản ghi quá hạn 7 ngày đã được coi là chưa có,
khi cần giải phóng dung lượng thì chạy tay
`docker compose -f deploy/napas/compose.yaml run --rm --entrypoint python migrate ops/napas/idempotency_purge.py`
(xem [Idempotency-Key](idempotency.md)).

## Kết nối giữa các deployment

Mỗi cổng publish bind hai địa chỉ: `127.0.0.1` (trình duyệt trên máy dev) và IP bridge Docker của host (`HOST_BRIDGE_IP`,
ví dụ `172.17.0.1`, trên máy dev hiện tại là `10.0.0.1`). Container của deployment khác gọi qua `host.docker.internal`
(`extra_hosts: host-gateway`) tới IP bridge; cổng không mở ra card mạng ngoài.

| Bên gọi | Đích | Xác thực |
| --- | --- | --- |
| Ngân hàng → gateway `:38000` | Gửi lệnh, tra status | Chữ ký `LOCAL_ED25519` envelope V2 bằng khóa của ngân hàng; lệnh ghi kèm `Idempotency-Key` |
| Ngân hàng (onboard) → cổng thành viên `:38030/api/member` | Nhận khóa, chứng minh sở hữu | Phiên thành viên + Origin |
| Switching/worker → ngân hàng nhận `:38110` đến `:38150` (bước 10) | Lệnh ghi có | `X-Switch-Key` riêng từng ngân hàng (`NAPAS_SWITCHING_BANK_KEYS`) |
| Trong NAPAS (network `napas_core`) | gateway ↔ participants ↔ switching ↔ settlement | Lookup key riêng gateway/switching/settlement, internal key, feed key, gateway key của settlement |

Mạng nội bộ NAPAS dev chưa có TLS nên gateway đặt rõ `NAPAS_PARTICIPANTS_ALLOW_PRIVATE_HTTP=true`;
mặc định ngoài Docker vẫn bắt buộc HTTPS ngoài loopback ([setup gateway](../services/gateway/handbook/setup.md)).

## Địa chỉ và tài khoản dev

| Thành phần | Địa chỉ | Tài khoản dev |
| --- | --- | --- |
| BANK_A | `http://localhost:38110` | `0967231469`, `0867226364`, `0392035115`, vận hành `ops`, mật khẩu `1` |
| BANK_B | `http://localhost:38120` | `0967231469`, `0867226364`, `0392035115`, vận hành `ops`, mật khẩu `1` |
| BANK_C | `http://localhost:38130` | `0967231469`, `0867226364`, `0392035115`, vận hành `ops`, mật khẩu `1` |
| BANK_D | `http://localhost:38140` | `0967231469`, `0867226364`, `0392035115`, vận hành `ops`, mật khẩu `1` |
| BANK_E | `http://localhost:38150` | `0967231469`, `0867226364`, `0392035115`, vận hành `ops`, mật khẩu `1` |
| Cổng thành viên NAPAS | `http://localhost:38030` | `BANK_A` / `Member-A@12345`, `BANK_B` / `Member-B@12345` |
| Vận hành NAPAS | `http://localhost:38030/operator` | `operator` / `Operator@12345` |
| Gateway | `http://localhost:38000` | Chỉ nhận lệnh ký của thành viên ACTIVE |

Mở bằng `localhost` (không dùng `127.0.0.1`) vì Origin của cổng thành viên/vận hành là `http://localhost:38030`.
Các ngân hàng có cookie phiên riêng theo mã và khác origin nên mở cùng trình duyệt được. Khi làm việc qua SSH/VS Code Remote cần forward các cổng trên.

## Kịch bản thử

1. Đăng nhập `0967231469` tại BANK_A, chuyển 150.000 VND tới BANK_B, tài khoản `0867226364`, tên `NGUYEN DINH DAT`.
   Lệnh hiển thị “NAPAS đã tiếp nhận”, tiền bị giữ chỗ.
2. Worker NAPAS xử lý, gọi adapter BANK_B ghi có. Vài giây sau, reconciler BANK_A đọc status ký: lệnh “Thành công”, sổ BANK_A giảm.
   Đăng nhập `0867226364` tại BANK_B thấy số dư tăng và mục “Tiền đến”.
3. Gửi tới tài khoản `999999`: BANK_B từ chối `ACCOUNT_NOT_FOUND`, BANK_A giải phóng giữ chỗ.
4. Đình chỉ BANK_B bằng `admin status BANK_B SUSPENDED`: gateway từ chối lệnh mới tới BANK_B (422);
   lệnh đã được gateway nhận trước đó thành `REJECTED` (`RECEIVER_NOT_ACTIVE`) tại switching, BANK_A giải phóng tiền.
   Kích hoạt lại bằng `admin status BANK_B ACTIVE`.
5. Dừng container `bank` của BANK_B rồi chuyển tiền: lệnh treo, tiền giữ; khởi động lại thì worker retry cùng payment và hoàn tất,
   BANK_B ghi có đúng một lần.
6. Mở `/operator`, xem lệnh và lý do, bấm “Chốt phiên bù trừ” (luồng 3): kỳ hiển thị ngày làm việc, số phiên, nghĩa vụ từng ngân hàng
   và phần chuyển phiên sau. Đăng nhập `ops` / `1` tại BANK_A/BANK_B để xem báo cáo bù trừ của ngân hàng qua API ký gateway.
7. Nạp tiền giả và quyết toán local (luồng 4, **đã duyệt gate 15/12/2026**): khu “Hàng đợi quyết toán (FIFO)” chỉ cho quyết toán kỳ CLEARED cũ nhất;
   thiếu nguồn hiển thị số phải trả/có/thiếu của từng ngân hàng, kỳ vẫn chờ và lần thử được lưu ở “20 lần thử quyết toán gần nhất”.
   Nạp thêm rồi bấm lại (hoặc để worker `auto-settle` tự thử ở chu kỳ sau). Xem [luồng API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md).

8. Ngân hàng B trả lời chậm kéo dài (demo trên giao diện, thêm 15/12/2026): khởi động lại `bank` của BANK_B với
   `BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY=8 BANK_DEMO_FAULT_DELAY_REPLAYS=true` (cả lần gửi lại cũng trễ hơn hạn chờ 5 giây).
   Chuyển 500.000 VND từ A sang B trên trang 38100: B ghi có ngay, màn hình A khóa ở “Đang chờ xác nhận” (chỉ có nút Thoát),
   bảng “Lệnh gần đây” ở `/operator` hiện “Chưa rõ kết quả”. Khởi động lại `bank` của BANK_B với độ trễ 0 trong vòng khoảng 4 phút:
   lần gửi lại kế tiếp nhận kết quả cũ, A thành công, B chỉ được cộng một lần.

Kịch bản 1–5 và màn hình vận hành đã được kiểm tra tự động trên chính các deployment này ngày 13/12/2026.

## Onboarding giữa hai tổ chức

```plantuml
@startuml
autonumber
actor "up.sh" as U
box "Deployment NAPAS (network napas_core)"
participant "admin (tools)" as AD
participant "participants" as P
participant "frontend\n:38030" as F
participant "gateway\n:38000" as G
end box
box "Deployment BANK_X (network riêng)"
participant "onboard (tools)" as O
database "volume bank-keys" as K
participant "bank + reconciler\n:381x0" as B
end box

U -> AD: register BANK_X --password (X-Admin-Key, nội bộ NAPAS)
AD -> P: tạo/dùng lại hồ sơ PENDING, approve, cấp mật khẩu cổng
P --> AD: thành viên INACTIVE, khóa riêng trong escrow AES dev
U -> B: up seed, bank, reconciler (kho riêng, chưa có khóa)
U -> O: run onboard
O -> F: POST /api/member/login qua host.docker.internal:38030 (Origin cổng)
F -> P: chuyển tiếp phiên thành viên
O -> F: POST /api/member/private-key (một lần)
F -> P: giao PEM, đánh dấu đã nhận
O -> K: ghi /keys/BANK_X.pem (0600)
O -> F: key-challenge, ký Ed25519, key-registration
F -> P: lưu bằng chứng sở hữu khóa
U -> AD: activate BANK_X
AD -> P: PATCH ACTIVE (409 nếu chưa có bằng chứng)
B -> G: từ đây gửi lệnh ký và tra status ký bằng /keys/BANK_X.pem
note over U,B: Lỗi bất kỳ làm up.sh dừng; chạy lại tiếp tục từ bước còn thiếu.\nPEM đã nhận nằm trong volume ngân hàng, không qua NAPAS lần hai.
@enduml
```

Luồng thanh toán giữa các deployment: [sequence thanh toán](../services/switching/handbook/modules/payments/sequence-thanh-toan.puml);
bù trừ: [sequence chốt phiên](../services/settlement/handbook/modules/clearing/sequence-chot-phien.puml),
quyết toán: [sequence quyết toán](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml),
[báo cáo thành viên](../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.puml).

## Hướng mở rộng (dự kiến, chưa triển khai)

Tách deployment là bước chuẩn bị cho bài toán scale của NAPAS: thêm ngân hàng chỉ cần một env file mới, một mục trong
`NAPAS_SWITCHING_BANK_ENDPOINTS`/`BANK_KEYS` và onboarding; readiness của switching không phụ thuộc ngân hàng nào.
Gateway, switching, settlement và worker không giữ trạng thái trong tiến trình, worker đã có lease/fencing để chạy nhiều bản;
settlement là service riêng nên scale/triển khai độc lập với switching. Hiện mọi service NAPAS dùng chung một image
(`napas-system:dev`); tách image theo service là bước dự kiến tiếp theo.
Database đã là PostgreSQL nên các service có thể chạy nhiều bản; khóa ghi đã thu hẹp theo ngân hàng/lệnh.
Phiên bản chạy nhiều bản thật với nginx, HPA và KEDA nằm ở [Kubernetes và nginx](kubernetes-nginx.md) (`deploy/k8s`,
dùng chung cổng 38000/38030 nên thay thế deployment NAPAS Docker này khi chạy). Chưa có replication/HA hoặc pooler.

## Giới hạn

- Secret dev cố định, không TLS nội bộ, không HSM; volume `bank-keys` chứa khóa riêng giả của từng ngân hàng.
- Legacy unsigned không dùng trong môi trường này; ngân hàng chỉ chốt ghi nợ qua status có chữ ký.
- Không tuyên bố RTGS/finality; quyết toán chỉ là sổ giả local.
