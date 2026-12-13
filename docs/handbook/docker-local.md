# Môi trường Docker dev: hệ thống NAPAS và hai ngân hàng thành viên tách biệt

**Đã triển khai**, cập nhật 13/12/2026. Môi trường dev của bài tập lớn gồm **ba deployment Docker Compose độc lập**:
hệ thống NAPAS và mỗi ngân hàng thành viên một deployment riêng. Các bên không dùng chung network, volume hay image;
chỉ gọi nhau qua cổng đã publish trên host, giống hai tổ chức kết nối qua mạng ngoài. Secret dev cố định nằm trong file cấu hình,
chỉ dùng cho dữ liệu giả.

| Deployment | File | Project / network | Cổng publish | Thành phần |
| --- | --- | --- | --- | --- |
| NAPAS | [deploy/napas/compose.yaml](../../deploy/napas/compose.yaml) | `napas` / `napas_core` | 38000 gateway, 38030 cổng thành viên + vận hành | migrate, participants, gateway, switching, worker, frontend, admin (tools) |
| BANK_A | [deploy/bank/compose.yaml](../../deploy/bank/compose.yaml) + [bank-a.env](../../deploy/bank/bank-a.env) | `napas-bank-a` / `napas-bank-a_default` | 38110 | seed, bank, reconciler, onboard (tools) |
| BANK_B | cùng compose + [bank-b.env](../../deploy/bank/bank-b.env) | `napas-bank-b` / `napas-bank-b_default` | 38120 | như BANK_A |

Participants, switching và worker của NAPAS **không publish cổng**; ngân hàng chỉ thấy gateway và cổng thành viên.
Image NAPAS ([deploy/napas/Dockerfile](../../deploy/napas/Dockerfile)) không chứa mã ngân hàng;
image ngân hàng ([deploy/bank/Dockerfile](../../deploy/bank/Dockerfile)) chỉ chứa `src_demo`.

## Chạy và dừng

```bash
deploy/up.sh                 # dựng NAPAS, onboarding và dựng từng ngân hàng theo đúng thứ tự
deploy/down.sh               # dừng ba deployment, giữ dữ liệu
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

## Kết nối giữa các deployment

Mỗi cổng publish bind hai địa chỉ: `127.0.0.1` (trình duyệt trên máy dev) và IP bridge Docker của host (`HOST_BRIDGE_IP`,
ví dụ `172.17.0.1`, trên máy dev hiện tại là `10.0.0.1`). Container của deployment khác gọi qua `host.docker.internal`
(`extra_hosts: host-gateway`) tới IP bridge; cổng không mở ra card mạng ngoài.

| Bên gọi | Đích | Xác thực |
| --- | --- | --- |
| Ngân hàng → gateway `:38000` | Gửi lệnh, tra status | Chữ ký `LOCAL_ED25519_V1` bằng khóa của ngân hàng |
| Ngân hàng (onboard) → cổng thành viên `:38030/api/member` | Nhận khóa, chứng minh sở hữu | Phiên thành viên + Origin |
| Switching/worker → ngân hàng nhận `:38110`/`:38120` | Lệnh ghi có | `X-Switch-Key` riêng từng ngân hàng (`NAPAS_SWITCHING_BANK_KEYS`) |
| Trong NAPAS (network `napas_core`) | gateway ↔ participants ↔ switching | Lookup key riêng gateway/switching, internal key |

Mạng nội bộ NAPAS dev chưa có TLS nên gateway đặt rõ `NAPAS_PARTICIPANTS_ALLOW_PRIVATE_HTTP=true`;
mặc định ngoài Docker vẫn bắt buộc HTTPS ngoài loopback ([setup gateway](../services/gateway/handbook/setup.md)).

## Địa chỉ và tài khoản dev

| Thành phần | Địa chỉ | Tài khoản dev |
| --- | --- | --- |
| BANK_A (khách hàng) | `http://localhost:38110` | `alice` (100001), `carol` (100002), mật khẩu `Demo@12345` |
| BANK_B (khách hàng) | `http://localhost:38120` | `bob` (200001), `dave` (200002), mật khẩu `Demo@12345` |
| Cổng thành viên NAPAS | `http://localhost:38030` | `BANK_A` / `Member-A@12345`, `BANK_B` / `Member-B@12345` |
| Vận hành NAPAS | `http://localhost:38030/operator` | `operator` / `Operator@12345` |
| Gateway | `http://localhost:38000` | Chỉ nhận lệnh ký của thành viên ACTIVE |

Mở bằng `localhost` (không dùng `127.0.0.1`) vì Origin của cổng thành viên/vận hành là `http://localhost:38030`.
BANK_A và BANK_B khác origin nên mở cùng trình duyệt được. Khi làm việc qua SSH/VS Code Remote cần forward các cổng trên.

## Kịch bản thử

1. Đăng nhập `alice` tại BANK_A, chuyển 150.000 VND tới BANK_B, tài khoản `200001`, tên `Trần Bình`.
   Lệnh hiển thị “NAPAS đã tiếp nhận”, tiền bị giữ chỗ.
2. Worker NAPAS xử lý, gọi adapter BANK_B ghi có. Vài giây sau, reconciler BANK_A đọc status ký: lệnh “Thành công”, sổ BANK_A giảm.
   Đăng nhập `bob` tại BANK_B thấy số dư tăng và mục “Tiền đến”.
3. Gửi tới tài khoản `999999`: BANK_B từ chối `ACCOUNT_NOT_FOUND`, BANK_A giải phóng giữ chỗ.
4. Đình chỉ BANK_B bằng `admin status BANK_B SUSPENDED`: gateway từ chối lệnh mới tới BANK_B (422);
   lệnh đã được gateway nhận trước đó thành `REJECTED` (`RECEIVER_NOT_ACTIVE`) tại switching, BANK_A giải phóng tiền.
   Kích hoạt lại bằng `admin status BANK_B ACTIVE`.
5. Dừng container `bank` của BANK_B rồi chuyển tiền: lệnh treo, tiền giữ; khởi động lại thì worker retry cùng payment và hoàn tất,
   BANK_B ghi có đúng một lần.
6. Mở `/operator`, xem lệnh và lý do, chốt kỳ bù trừ, nạp tiền giả và quyết toán local (luồng 3, 4 đang chờ rà soát).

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

Luồng thanh toán giữa các deployment: [sequence thanh toán](../services/switching/handbook/modules/payments/sequence-thanh-toan.puml).

## Hướng mở rộng (dự kiến, chưa triển khai)

Tách deployment là bước chuẩn bị cho bài toán scale của NAPAS: thêm ngân hàng chỉ cần một env file mới, một mục trong
`NAPAS_SWITCHING_BANK_ENDPOINTS`/`BANK_KEYS` và onboarding; readiness của switching không phụ thuộc ngân hàng nào.
Gateway, switching và worker không giữ trạng thái trong tiến trình, worker đã có lease/fencing để chạy nhiều bản.
Điểm nghẽn hiện tại là SQLite dùng chung trên một volume: chưa thể scale ngang qua nhiều máy cho tới khi chọn DBMS production
(chưa quyết định) và kiểm chứng lại các transaction `BEGIN IMMEDIATE`.

## Giới hạn

- Secret dev cố định, không TLS nội bộ, không HSM; volume `bank-keys` chứa khóa riêng giả của từng ngân hàng.
- Legacy unsigned không dùng trong môi trường này; ngân hàng chỉ chốt ghi nợ qua status có chữ ký.
- Không tuyên bố RTGS/finality; quyết toán chỉ là sổ giả local.
