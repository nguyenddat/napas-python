# Ngân hàng thành viên mô phỏng

**Đã triển khai**, cập nhật 13/12/2026. Ứng dụng web FastAPI tại `src_demo/`, project uv `napas-bank-demo`.
Đây là hệ thống của **một ngân hàng thành viên** gửi/nhận lệnh qua NAPAS; **không phải** service `participants` quản lý thành viên tại trung tâm.
Chỉ dùng tài khoản và tiền giả. Không kết nối ngân hàng thật. Không import code gateway/participants/switching; chỉ gọi NAPAS qua HTTP.

**Cập nhật 13/12/2026 (luồng 2):** mỗi tiến trình là đúng một ngân hàng (`BANK_DEMO_BANK_CODE`) với kho SQLite, khóa ký,
khóa kết nối NAPAS và cổng riêng. Chạy BANK_A và BANK_B là hai tiến trình (hoặc hai deployment Docker) độc lập.
Kho lược đồ cũ (một kho chung hai ngân hàng) bị từ chối khi seed; dùng tệp DB mới, không tự xóa dữ liệu cũ.

## Vai trò trong luồng thanh toán

| Vai trò | Thành phần | Mô tả |
| --- | --- | --- |
| Ngân hàng gửi | `banking.py`, `gateway.py` | Khách hàng tạo lệnh; giữ chỗ tiền, ký và gửi `pacs.008.001.08` tới gateway |
| Ngân hàng gửi | `reconciler.py` (tiến trình riêng) | Tra status có chữ ký qua gateway; ACCEPTED trừ sổ, REJECTED giải phóng giữ chỗ |
| Ngân hàng nhận | `switching.py` (`/internal/switch/credits`) | NAPAS gửi lệnh ghi có; kiểm tra tài khoản trong sổ riêng, ghi có chống trùng |
| Onboarding | `onboard.py` | Đăng nhập cổng thành viên NAPAS, nhận khóa một lần, chứng minh sở hữu khóa |

Biểu đồ đầy đủ: [sequence thanh toán](../docs/services/switching/handbook/modules/payments/sequence-thanh-toan.puml).

## Chạy demo

Cách nhanh nhất là Docker, mỗi ngân hàng một deployment: [môi trường Docker dev](../docs/handbook/docker-local.md).
Chạy tay từ gốc repository, Python 3.12, mỗi ngân hàng một bộ biến môi trường:

```powershell
uv sync --locked --all-packages
$env:BANK_DEMO_BANK_CODE = 'BANK_A'; $env:BANK_DEMO_PORT = '8010'
$env:BANK_DEMO_DATABASE_PATH = "$PWD/bank-a.db"
uv run --locked --directory src_demo python main.py --seed
uv run --locked --directory src_demo python main.py
```

| Ngân hàng | Người dùng | Tài khoản | Số dư sổ ban đầu |
| --- | --- | --- | --- |
| `BANK_A` | `alice` (Nguyễn An) | `100001` | 10.000.000 VND |
| `BANK_A` | `carol` (Lê Chi) | `100002` | 3.000.000 VND |
| `BANK_B` | `bob` (Trần Bình) | `200001` | 5.000.000 VND |
| `BANK_B` | `dave` (Phạm Dũng) | `200002` | 2.000.000 VND |

Mật khẩu công khai **chỉ cho dữ liệu demo**: `Demo@12345`. Seed lặp lại không ghi đè số dư, mật khẩu hoặc lịch sử;
kho ghi nhận mã ngân hàng sở hữu và từ chối seed bằng mã khác.

## Kết nối NAPAS

Gateway mặc định bắt buộc chữ ký `LOCAL_ED25519_V1` và tra cứu ACTIVE/current key ở participants.
Ngân hàng phải được NAPAS phê duyệt, nhận khóa, chứng minh sở hữu khóa và được kích hoạt ACTIVE:

1. NAPAS phê duyệt hồ sơ và cấp mật khẩu cổng thành viên (bàn giao ngoài hệ thống).
2. Ngân hàng chạy `python onboard.py`: đăng nhập cổng thành viên (`BANK_DEMO_PORTAL_URL`), nhận PEM một lần vào
   `BANK_DEMO_SIGNING_KEY_FILE` (quyền 0600, lần chạy lại dùng tệp đã có), ký challenge chứng minh sở hữu.
3. NAPAS kích hoạt ACTIVE. Từ đây gateway chấp nhận lệnh ký của ngân hàng.

NAPAS gọi adapter của ngân hàng bằng `X-Switch-Key` khớp `BANK_DEMO_SWITCH_KEY`; mỗi ngân hàng một khóa riêng,
NAPAS giữ cùng giá trị trong `NAPAS_SWITCHING_BANK_KEYS[mã]` và base URL trong `NAPAS_SWITCHING_BANK_ENDPOINTS[mã]`.

Chỉ với fixture/kiểm tra ingress legacy trên loopback, dữ liệu giả, mới đặt rõ `NAPAS_LOCAL_SIGNED_INGRESS=false` ở gateway.
Đây là **demo UNSIGNED không an toàn**; gateway vẫn yêu cầu cả hai ngân hàng ACTIVE. Bên nhận không ACTIVE trả 422, demo ghi `REJECTED`
và giải phóng giữ chỗ; participants không phản hồi trả 503, demo giữ `UNKNOWN` ([kịch bản tích hợp](tests/integration_local.py)).
Legacy unsigned không có status ký nên reconciler không chạy được; lệnh `RECEIVED` giữ chỗ tới khi đối soát ngoài hệ thống.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `BANK_DEMO_BANK_CODE`, `BANK_DEMO_BANK_NAME` | `BANK_A`, `Ngân hàng mô phỏng A` | Mã thành viên và tên hiển thị của tiến trình này |
| `BANK_DEMO_COUNTERPARTY_BANKS` | `["BANK_A","BANK_B"]` | Ngân hàng nhận được chọn (trừ chính mình) |
| `BANK_DEMO_DATABASE_PATH` | `src_demo/demo.db` | Kho SQLite riêng của ngân hàng này, không trỏ vào DB NAPAS hoặc kho ngân hàng khác |
| `BANK_DEMO_GATEWAY_URL` | `http://127.0.0.1:8000` | Base URL gateway; chỉ cấu hình phía server |
| `BANK_DEMO_GATEWAY_TIMEOUT` | `5` giây, tối đa 60 | Timeout HTTP tới gateway |
| `BANK_DEMO_SIGNING_KEY_FILE` | Không có | PEM Ed25519 phía server của ngân hàng, dùng ký lệnh và tra cứu status |
| `BANK_DEMO_SWITCH_KEY` | Không có | Khóa NAPAS dùng gọi adapter, 32–512 ký tự; thiếu thì adapter trả 503 |
| `BANK_DEMO_RECONCILE_INTERVAL` | `3` giây | Chu kỳ reconciler tra cứu status |
| `BANK_DEMO_PORTAL_URL`, `BANK_DEMO_PORTAL_ORIGIN`, `BANK_DEMO_MEMBER_PASSWORD` | Không có | Chỉ cho `onboard.py`: cổng thành viên NAPAS và mật khẩu được cấp |
| `BANK_DEMO_HOST`, `BANK_DEMO_PORT` | `127.0.0.1`, `8010` | Địa chỉ/cổng, vừa là giao diện khách hàng vừa là adapter NAPAS |
| `BANK_DEMO_SECURE_COOKIE` | `false` | Cho phép cookie trên HTTP loopback; cần true khi dùng HTTPS |

## Chức năng và trạng thái tiền

Đăng nhập → xem tài khoản → nhập ngân hàng nhận, số tài khoản, tên người nhận và số tiền nguyên VND → gửi → theo dõi lịch sử và tiền đến.
Ngân hàng gửi không biết sổ của ngân hàng nhận; tài khoản nhận sai bị ngân hàng nhận từ chối (`ACCOUNT_NOT_FOUND`) và tiền được giải phóng.
Không hỗ trợ chuyển nội bộ ngân hàng. Lịch sử và tiền đến gồm tối đa 100 mục gần nhất; giao diện tự làm mới mỗi 5 giây.

**Số dư khả dụng = số dư sổ − tổng tiền đang giữ chỗ của lệnh chưa có kết quả cuối.**

| Trạng thái gateway (`status`) | Kết quả NAPAS (`payment_status`) | Tiền |
| --- | --- | --- |
| `SUBMITTING` | — | Giữ; nếu kéo dài sau crash cần đối soát |
| `UNKNOWN` (không có receipt) | — | Giữ; không tự retry, không tự giải phóng |
| `REJECTED` (413/415/422 tại gateway) | — | Giải phóng |
| `RECEIVED` | chưa có (PROCESSING/UNKNOWN tại NAPAS) | Giữ, reconciler tra lại |
| `RECEIVED` | `ACCEPTED` | Trừ sổ đúng số đã giữ, hết giữ chỗ; người nhận đã được ghi có |
| `RECEIVED` | `REJECTED` (ví dụ tài khoản nhận sai, bên nhận bị đình chỉ) | Giải phóng, sổ không đổi |

`ACCEPTED` chưa phải quyết toán liên ngân hàng; quyết toán thuộc luồng 3, 4 tại NAPAS.

## Pipeline, lưu trữ và chống trùng

`main.py` HTTP/auth; `banking.py` điều phối chuyển tiền, chốt kết quả; `store.py` kho dữ liệu; `security.py` hash;
`gateway.py` tạo XML, ký và gọi gateway; `switching.py` adapter nhận lệnh ghi có; `reconciler.py`, `onboard.py` tiến trình riêng;
`web/` là HTML/CSS/JavaScript không có thư viện ngoài.

Gửi lệnh:

1. Kiểm tra phiên, CSRF và dữ liệu. Backend xác định người dùng từ phiên; không tin danh tính từ body.
2. `BEGIN IMMEDIATE`: kiểm tra `request_id`, quyền tài khoản, ngân hàng nhận nằm trong danh sách và số dư khả dụng.
3. Ghi lệnh `SUBMITTING`, giữ chỗ nguyên tử rồi commit trước khi gọi HTTP.
4. Tạo XML `pacs.008.001.08`, ký envelope bằng PEM của chính ngân hàng, gửi gateway; không tự retry.
5. Đọc đúng hợp đồng 201/`RECEIVED`/`PENDING`; lưu kết quả bằng transaction riêng.

Nhận lệnh ghi có (`POST /internal/switch/credits`):

1. Chỉ nhận lệnh có `destination_bank` là ngân hàng này và ngân hàng gửi khác ngân hàng này (sai trả 422).
2. `BEGIN IMMEDIATE`, chống trùng theo `payment_id` hoặc ngân hàng gửi/MsgId: cùng nội dung trả lại kết quả cũ, khác nội dung trả 409.
3. Tài khoản nhận tồn tại và trong hạn mức thì ghi có; ghi `incoming_credits` cùng transaction rồi trả `ACCEPTED/REJECTED` + `reference`.

Chốt kết quả (reconciler): chỉ lấy lệnh `RECEIVED` có receipt chưa có kết quả; gọi `POST /v1/gateway/status` có chữ ký;
`ACCEPTED/REJECTED` kèm `payment_id` thì `banking.finalize` ghi `transfer_outcomes` và trừ sổ (nếu ACCEPTED) trong một transaction khóa ghi,
chạy đồng thời vẫn chốt đúng một lần. Trạng thái khác hoặc lỗi mạng giữ nguyên.

Kho có `bank_meta`, `users`, `accounts`, `sessions`, `transfers`, `transfer_outcomes`, `incoming_credits`; khóa ngoại bật mỗi connection.
Tiền lưu integer, không dùng float. Browser giữ mã ý định trong sessionStorage, tái dùng khi nội dung không đổi.

## Auth, API và giới hạn bảo mật

Mật khẩu lưu scrypt (salt ngẫu nhiên, N=16384, r=8, p=1). Token phiên ngẫu nhiên lưu hash SHA-256 trong DB,
cookie HttpOnly/SameSite=Strict, hết hạn sau 8 giờ; đăng nhập thay phiên cũ và đăng xuất xóa phiên phía server.
Các thao tác sau đăng nhập cần header CSRF từ phiên; POST khác Origin bị từ chối. Không bật CORS.
UI hiển thị dữ liệu bằng textContent; CSP chỉ cho tài nguyên cùng origin.

| API | Quyền / nội dung |
| --- | --- |
| `GET /api/bank` | Công khai: mã, tên ngân hàng và danh sách ngân hàng nhận |
| `POST /api/login` | `username`, `password` của ngân hàng này; trả phiên công khai và CSRF |
| `GET /api/session`, `POST /api/logout` | Phiên (+ CSRF khi POST) |
| `GET /api/accounts` | Sổ/giữ chỗ/khả dụng của chính mình |
| `GET /api/transfers` | Lệnh đã gửi, kèm `payment_status`, `payment_id` khi đã chốt |
| `GET /api/incoming` | Tiền đến vào tài khoản của chính mình |
| `POST /api/transfers` | Phiên + CSRF; UUID `request_id`, `account_id`, `destination_bank`, `destination_number`, `recipient_name`, integer `amount`, `memo` ≤140 |
| `POST /internal/switch/credits`, `GET /internal/switch/ready` | Chỉ NAPAS, `X-Switch-Key` |

Lỗi: 401 sai/chưa đăng nhập; 403 sai CSRF/Origin; 404 tài khoản gửi không thuộc người dùng;
409 thiếu tiền hoặc request_id khác nội dung; 422 dữ liệu sai; 503 kho lỗi. Không trả exception SQL/gateway thô.

Chưa có MFA, rate limit đăng nhập, IAM, TLS, HSM hoặc mã hóa DB. Tài khoản demo công khai, chỉ chạy local.
Browser không giữ private key hoặc khóa NAPAS. Không dùng ứng dụng này như core banking hoặc mở ra Internet.

## Kiểm thử và bằng chứng

```powershell
uv run --locked --directory src_demo python -m unittest discover -s tests -v
uv run --locked --directory src_demo python tests/integration_local.py
uv run --locked python -m compileall -q database services src_demo ops
```

`test_demo.py`: auth chỉ trong ngân hàng này, hết hạn/đăng xuất, CSRF/Origin, ownership, đầu vào, retry/conflict,
cạnh tranh số dư, giữ tiền khi crash/unknown, seed lặp, kho thuộc một ngân hàng và từ chối lược đồ cũ, hợp đồng gateway.
`test_switching.py`: adapter ghi có (khóa sai, sai ngân hàng, đúng một lần khi đồng thời, 409 khác nội dung, tài khoản sai/vượt hạn mức),
status ký đúng envelope và gắn receipt, reconciler chốt ACCEPTED đúng một lần khi chạy đồng thời, REJECTED giải phóng,
trạng thái chưa cuối giữ tiền, lỗi signer không gửi unsigned.

`tests/integration_local.py` chạy HTTP thật với ngân hàng BANK_A, gateway và participants (legacy unsigned có chủ ý).
Luồng hai ngân hàng đầy đủ được kiểm tra bởi `services/switching/tests/integration_local.py` và kịch bản Docker.
Chưa kiểm tra ngân hàng thật, HSM, tra soát/hoàn trả hoặc triển khai nhiều máy.
