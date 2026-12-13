# Ngân hàng participant mô phỏng

**Đã triển khai**, cập nhật 10/12/2026. Ứng dụng web FastAPI tại `src_demo/`, project uv `napas-bank-demo`.
Đây là ngân hàng giả lập gửi lệnh tới gateway; **không phải** service `participants` quản lý thành viên tại trung tâm.
Chỉ dùng tài khoản và tiền giả. Không kết nối ngân hàng thật.

**Cập nhật 13/12/2026:** có adapter thực thi tiền giả qua switching, sau bước nhận gateway.
Xem [setup switching](../docs/services/switching/handbook/setup.md) và [hợp đồng API](../docs/handbook/backend-frontend-integration.md).
`BANK_DEMO_SWITCH_KEY` tối thiểu 32 ký tự, chỉ nằm server; `/internal/switch/executions`
chống trùng bền vững, khớp lệnh gốc và ghi nợ/ghi có trong cùng transaction kho giả.
`payment_status` bổ sung ACCEPTED/REJECTED; `status` cũ vẫn mô tả gateway.
ACCEPTED trừ sổ gửi/cộng sổ nhận và bỏ hold; REJECTED chỉ bỏ hold, không đổi sổ.
Lệnh chưa có execution vẫn giữ tiền. Không tự giải phóng UNKNOWN vì timeout.

## Chạy demo

Từ gốc repository, Python 3.12:

```powershell
uv sync --locked --all-packages
uv run --locked --directory src_demo python main.py --seed
uv run --locked --directory src_demo python main.py
```

Mở `http://127.0.0.1:8010`. Seed lặp lại không ghi đè số dư, mật khẩu hoặc lịch sử.
Để có bộ dữ liệu mới, đặt `BANK_DEMO_DATABASE_PATH` tới một tệp demo mới rồi seed; không có API reset/xóa hàng loạt.

| Ngân hàng | Người dùng | Tài khoản | Số dư sổ ban đầu |
| --- | --- | --- | --- |
| `BANK_A` | `alice` | `100001` | 10.000.000 VND |
| `BANK_A` | `carol` | `100002` | 3.000.000 VND |
| `BANK_B` | `bob` | `200001` | 5.000.000 VND |

Mật khẩu công khai **chỉ cho dữ liệu demo** của cả ba người dùng: `Demo@12345`.
Chọn đúng ngân hàng khi đăng nhập. Có thể dùng cửa sổ ẩn danh hoặc trình duyệt khác để mở đồng thời BANK_A và BANK_B;
hai tab cùng origin dùng chung cookie phiên.

## Kết nối gateway thật

Demo gọi `POST /v1/gateway/message` qua HTTP từ backend. Cần chạy gateway và migration của nó trước:

```powershell
# Dùng URL database phát triển riêng, chỉ chứa dữ liệu giả.
$env:NAPAS_DATABASE_URL = 'sqlite:///napas-local.db'
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked --directory services/gateway python main.py
```

Chạy demo ở terminal khác. Cấu hình mặc định gọi gateway tại `http://127.0.0.1:8000`.
Không có API giả thay cho gateway; gateway chưa chạy thì lệnh được ghi `UNKNOWN` và giữ tiền.
Gateway mặc định bắt buộc chữ ký local và tra cứu ACTIVE/current key ở participants.
BANK_A/BANK_B là mã demo, không tự đăng ký/kích hoạt: phải onboarding thành viên, nhận khóa, chứng minh sở hữu khóa,
được kích hoạt ACTIVE và cấu hình signer phía server. Gateway cần `NAPAS_PARTICIPANTS_LOOKUP_KEY` khớp lookup key của participants.
Caller unsigned cũ sẽ nhận lỗi xác thực/cấu hình và giữ UNKNOWN; không được hiển thị đã chuyển thành công.
Chỉ với fixture/kiểm tra ingress legacy trên loopback, dữ liệu giả, mới đặt rõ `NAPAS_LOCAL_SIGNED_INGRESS=false`
ở gateway. Đây là **demo UNSIGNED không an toàn**, không phải xác thực ngân hàng và không dùng dữ liệu thật;
gateway vẫn tra cứu participants và yêu cầu cả hai ngân hàng ACTIVE. Bên nhận không ACTIVE trả 422, demo ghi `REJECTED` và giải phóng giữ chỗ;
participants không phản hồi trả 503, demo giữ `UNKNOWN` và giữ tiền ([kịch bản tích hợp](tests/integration_local.py)).

Có thể sao chép `.env.example` thành `.env` trong `src_demo/`. Biến môi trường ưu tiên hơn tệp này.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `BANK_DEMO_DATABASE_PATH` | `src_demo/demo.db` (đường dẫn tuyệt đối từ mã nguồn) | Kho SQLite riêng của demo, tuyệt đối không trỏ vào DB NAPAS hoặc dữ liệu thật |
| `BANK_DEMO_GATEWAY_URL` | `http://127.0.0.1:8000` | Base URL gateway; chỉ cấu hình phía server, không nhận URL từ browser |
| `BANK_DEMO_GATEWAY_TIMEOUT` | `5` giây, tối đa 60 | Giới hạn timeout cho các thao tác HTTP của httpx |
| `BANK_DEMO_HOST`, `BANK_DEMO_PORT` | `127.0.0.1`, `8010` | Địa chỉ/cổng demo |
| `BANK_DEMO_SECURE_COOKIE` | `false` | Cho phép cookie trên HTTP loopback; cần true khi dùng HTTPS |

Nếu đặt đường dẫn DB tùy chỉnh, tạo trước thư mục cha; nên dùng đường dẫn tuyệt đối.
Demo không đọc `NAPAS_DATABASE_URL`, không import code gateway/participants và không dùng migration toàn cục cho kho ngân hàng giả.

## Chức năng và trạng thái tiền

Đăng nhập → xem tài khoản của mình → chọn người nhận ở ngân hàng còn lại → nhập số tiền nguyên VND dương → gửi → xem lịch sử.
Danh bạ demo chỉ cung cấp ngân hàng, số tài khoản và tên người nhận, không lộ số dư hoặc thông tin đăng nhập của họ.
Không hỗ trợ chuyển nội bộ ngân hàng trong phiên bản này. Lịch sử chỉ gồm tối đa 100 lệnh gần nhất của người đăng nhập.

**Số dư khả dụng = số dư sổ − tổng tiền đang giữ chỗ.** Khi chỉ gửi gateway, demo chưa trừ sổ/ghi có;
người nhận giữ nguyên số dư khi ngân hàng gửi nhận HTTP 201. Chỉ execution qua switching mới có tác động sổ giả.

| Trạng thái lệnh demo | Ý nghĩa | Tiền giữ chỗ |
| --- | --- | --- |
| `SUBMITTING` | Đã lưu ý định, đang gửi; nếu kéo dài sau crash cần đối soát | Giữ |
| `RECEIVED` | Gateway xác nhận hồ sơ `RECEIVED`, verification `PENDING` | Giữ |
| `UNKNOWN` | Timeout, lỗi mạng, 5xx hoặc phản hồi sai hợp đồng; chưa rõ có nhận hay chưa | Giữ |
| `REJECTED` | Gateway trả 413/415/422, từ chối ở bước định dạng theo hợp đồng hiện tại | Giải phóng |

Không có trạng thái “chuyển thành công” hoặc “đã quyết toán” giả. Không có nút tự giải phóng `UNKNOWN`/`SUBMITTING`,
không tự retry gửi sang gateway. Cần bổ sung đối soát/tra cứu kết quả trước khi xử lý các lệnh treo.

## Pipeline, lưu trữ và chống trùng

`main.py` xử lý HTTP/auth; `banking.py` điều phối chuyển tiền; `store.py` sở hữu truy vấn/kho demo;
`security.py` xử lý hash; `gateway.py` tạo XML và HTTP client; `web/` là HTML/CSS/JavaScript không có thư viện ngoài.

1. Kiểm tra phiên, CSRF và dữ liệu. Backend xác định người dùng/ngân hàng từ phiên; không tin danh tính từ body.
2. `BEGIN IMMEDIATE` khóa ghi SQLite: kiểm tra `request_id` của người dùng, quyền tài khoản, người nhận và số dư khả dụng.
3. Ghi lệnh `SUBMITTING`, giữ chỗ nguyên tử rồi commit trước khi gọi HTTP; không giữ DB lock trong lúc chờ gateway.
4. Tạo XML `pacs.008.001.08`, một giao dịch VND, MsgId dài 33 ký tự; ElementTree escape dữ liệu XML.
   Gửi header `X-Participant-ID`, nonce ngẫu nhiên, timestamp Unix milliseconds và content type XML.
5. Đọc đúng hợp đồng 201/`RECEIVED`/`PENDING`, kiểm tra UUID receipt, loại message và MsgId; lưu kết quả bằng transaction riêng.

Kho demo có `users`, `accounts`, `sessions`, `transfers`; khóa ngoại bật cho mỗi connection.
Tiền lưu integer, không dùng float. Unique `(user_id, request_id)` và transaction khóa ghi bảo vệ retry/cạnh tranh trong kho demo này.
Gửi lại cùng mã và nội dung trả cùng lệnh, không giữ thêm tiền hoặc gọi gateway lần hai; khác nội dung trả 409.
Browser giữ mã ý định trong sessionStorage, tái dùng khi nội dung không đổi; nút “Tạo lệnh mới” tạo ý định khác.
Mã chống trùng không thay thế chống replay/idempotency tại gateway, vốn chưa triển khai.

Nếu crash sau giữ chỗ nhưng trước ghi kết quả HTTP, lệnh vẫn `SUBMITTING`. Nếu response mất sau commit,
tải lại lịch sử trước khi tạo ý định mới. Việc giữ tiền có chủ đích để tránh chi tiêu lại khi chưa rõ kết quả.

## Auth, API và giới hạn bảo mật

Mật khẩu lưu scrypt (salt ngẫu nhiên, N=16384, r=8, p=1). Token phiên ngẫu nhiên lưu hash SHA-256 trong DB,
cookie HttpOnly/SameSite=Strict, hết hạn sau 8 giờ; đăng nhập thay phiên cũ và đăng xuất xóa phiên phía server.
Các thao tác sau đăng nhập cần header CSRF từ phiên; POST khác Origin bị từ chối. Không bật CORS.
UI hiển thị dữ liệu bằng textContent, không chèn HTML từ nội dung người dùng; CSP chỉ cho tài nguyên cùng origin.

| API | Quyền / nội dung |
| --- | --- |
| `POST /api/login` | `bank`, `username`, `password`; trả phiên công khai và CSRF, token phiên chỉ trong cookie |
| `GET /api/session` | Phiên đang đăng nhập |
| `POST /api/logout` | Phiên + CSRF |
| `GET /api/accounts` | Sổ/giữ chỗ/khả dụng của chính mình |
| `GET /api/recipients` | Danh bạ ở ngân hàng khác |
| `GET /api/transfers` | Lịch sử lệnh của chính mình |
| `POST /api/transfers` | Phiên + CSRF; UUID `request_id`, `account_id`, ngân hàng/số tài khoản nhận, integer `amount`, `memo` ≤140 ký tự |

Transfer API trả 200 với lệnh và trạng thái demo, không dùng 200 để khẳng định thanh toán thành công.
Lỗi: 401 sai/chưa đăng nhập; 403 sai CSRF/Origin; 404 tài khoản gửi không thuộc người dùng;
409 thiếu tiền hoặc request_id khác nội dung; 422 dữ liệu sai; 503 kho demo lỗi. Không trả exception SQL/gateway thô.

Chưa có MFA, rate limit đăng nhập, IAM, TLS termination, khóa ký giao dịch hoặc mã hóa DB. Tài khoản demo được công khai và chỉ chạy local.
Browser không giữ private key hoặc khóa quản trị. Signer Ed25519 local opt-in dùng `BANK_DEMO_SIGNING_KEY_FILES`
(JSON map bank → file PEM phía server), đọc lại mỗi lần, lỗi cấu hình giữ UNKNOWN và không gửi unsigned.
Xem [profile LOCAL_ED25519_V1](../docs/services/gateway/handbook/modules/ingress/profile-local-ed25519.md)
để bật gateway/secured switching và lấy khóa từ quy trình thành viên; không giả giao thức ngân hàng thật.
Không dùng ứng dụng này như core banking hoặc mở trực tiếp ra Internet. SQLite một kho trên một máy; không dùng để benchmark hệ thống ngân hàng phân tán.

## Kiểm thử và bằng chứng

```powershell
uv run --locked --directory src_demo python -m unittest discover -s tests -v
uv run --locked --directory src_demo python tests/integration_local.py
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services src_demo
```

9 kiểm thử demo đã đạt: auth/đúng ngân hàng, hết hạn/đăng xuất, CSRF/Origin, ownership kể cả cùng ngân hàng,
tiền/đầu vào, retry/conflict, cạnh tranh cùng lệnh và tranh chấp số dư, giữ tiền khi crash/unknown và seed lặp.
Kiểm thử HTTP gateway client có mock cho timeout/5xx/sai response; không coi chúng là tích hợp thật.

`tests/integration_local.py` đã chạy HTTP thật với hai tiến trình bank demo và gateway hiện có:
seed/migrate **chỉ hai DB tạm**, XML qua XSD thật, DB gateway có đúng một receipt sau retry,
trạng thái `RECEIVED/PENDING`, giữ tiền đúng; sau đó dừng gateway kiểm tra `UNKNOWN`.
Script tự dọn tiến trình/kho tạm; `--serve` giữ UI sau kiểm tra để xem bằng browser, Ctrl+C để dọn.
Đã xem UI bằng Orca browser: đăng nhập, số dư/giữ chỗ, lịch sử tiếp nhận, tạo lệnh khi gateway mất kết nối và cập nhật đúng số dư.
Chưa kiểm tra ngân hàng thật, HSM, xác minh thành viên, thanh toán, quyết toán hoặc triển khai nhiều máy.
