# Setup và kiểm tra service participants

**Đã triển khai**, cập nhật 13/12/2026. Chạy các lệnh từ gốc `napas-python`.

## Cấu hình

Gateway dùng `NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY` (32–512 ký tự) riêng cho
[tra cứu trạng thái/public key nội bộ](modules/membership/api-tra-cuu-noi-bo.md), không dùng khóa admin.
Sinh secret ngẫu nhiên ngoài Git, cấp cùng giá trị cho `NAPAS_PARTICIPANTS_LOOKUP_KEY` phía gateway;
không đưa vào frontend hoặc proxy thành viên, HTTPS ngoài loopback. Thiếu cấu hình thì lookup trả 503.
Switching dùng `NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY` riêng (header `X-Switching-Key`), cấp cùng giá trị cho
`NAPAS_SWITCHING_PARTICIPANTS_LOOKUP_KEY`. Settlement dùng `NAPAS_PARTICIPANTS_SETTLEMENT_LOOKUP_KEY` (header `X-Settlement-Key`),
cấp cùng giá trị cho `NAPAS_SETTLEMENT_PARTICIPANTS_LOOKUP_KEY`. Nếu một lookup key bằng admin key hoặc hai lookup key trùng nhau, khởi tạo Settings thất bại.

Python 3.12, dependency khóa chung trong `uv.lock`; không thêm framework mới ngoài các dependency đã có trong workspace.
Service dùng `cryptography` để sinh cặp khóa ký Ed25519 khi phê duyệt; `uv sync` cài phiên bản đã khóa.

```powershell
uv sync --all-packages --locked
Copy-Item services/participants/.env.example services/participants/.env
```

Cấu hình tập trung tại `services/participants/core/settings.py`, đọc biến môi trường trước tệp `.env` trong service.

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `NAPAS_PARTICIPANTS_HOST` | `127.0.0.1` | Địa chỉ lắng nghe |
| `NAPAS_PARTICIPANTS_PORT` | `8001` | Cổng service, khác gateway |
| `NAPAS_PARTICIPANTS_ADMIN_KEY` | Chưa đặt | Secret 32–512 ký tự; thiếu thì API nghiệp vụ trả 503 |

Tự sinh khóa quản trị cục bộ cho phiên terminal, không đưa giá trị thật vào Git:

```powershell
$env:NAPAS_PARTICIPANTS_ADMIN_KEY = uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"
```

API quản trị yêu cầu `X-Admin-Key`; API `/v1/member/*` (trừ cấp credentials) dùng cookie phiên riêng của thành viên.
Xem [cấu hình portal, secret giao khóa và cấp tài khoản](modules/membership/api-cong-thanh-vien.md).
Stack dev dùng OpenBao Transit có [runbook riêng](kms-local.md); thiếu cả OpenBao/AES thì mặc định không duyệt hồ sơ.
Khóa này chỉ dành cho quản trị, không phải khóa ký giao dịch hoặc credential của ngân hàng.
Nếu phục vụ ngoài localhost, cần HTTPS và cơ chế quản lý credential phù hợp; chưa triển khai IAM/mTLS.

## Database và chạy service

URL dùng `NAPAS_DATABASE_URL` hoặc `database/.env` chung, không đọc URL từ `.env` của service.
Không có database mặc định; chỉ hỗ trợ PostgreSQL. Ví dụ dưới đây dùng database dev riêng với dữ liệu giả:

```powershell
$env:NAPAS_DATABASE_URL = 'postgresql+psycopg://napas@127.0.0.1:55433/napas_dev'
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked --directory services/participants python main.py
```

Gateway, participants, switching và settlement dùng cùng database toàn cục; ghi của participants giữ khóa advisory phạm vi `participants`.
Không gọi `create_all()` khi khởi động. Xem [migration chung](../../../handbook/du-lieu-va-migration.md).

## Ví dụ tiếp nhận và phê duyệt hồ sơ

Sau khi service chạy, mở terminal thứ hai, đặt cùng khóa quản trị đã cấu hình cho service rồi gọi:

```powershell
$headers = @{ 'X-Admin-Key' = $env:NAPAS_PARTICIPANTS_ADMIN_KEY }
$body = @{
    legal_name = 'Ngân hàng thử nghiệm A'
    registration_number = 'DEMO-REG-001'
    representative_name = 'Đại diện thử nghiệm'
    technical_contact_name = 'Kỹ thuật thử nghiệm'
    technical_contact_email = 'technical@example.test'
    document_refs = @('demo/registration.pdf')
} | ConvertTo-Json
$application = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8001/v1/membership-applications' -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
$decision = @{ participant_code = 'BANK-A'; reason = 'Hồ sơ thử nghiệm hợp lệ.' } | ConvertTo-Json
$participant = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8001/v1/membership-applications/$($application.id)/approve" -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($decision))
$participant | Select-Object id, code, status, public_key
```

Kết quả thành viên có `status=INACTIVE`. Chỉ dùng hồ sơ giả; tham chiếu tài liệu trong ví dụ không trỏ tới file thật.
`$participant.private_key` là null khi bật OpenBao hoặc AES; thành viên tự nhận qua portal. Nhánh admin PEM chỉ có khi opt-in riêng và không có escrow: không in `$participant`
hoặc ghi response body vào log. Dùng HTTPS khi vượt khỏi localhost. GET danh sách/chi tiết chỉ trả public key;
private key chỉ giữ bản mã chờ nhận khi bật escrow; không lấy lại được nếu mất response sau commit. Không tự sinh lại khóa thành viên cũ.
Trước khi kích hoạt, cấp mật khẩu thành viên, để thành viên nhận khóa và
[chứng minh sở hữu khóa](modules/membership/api-cong-thanh-vien.md#chứng-minh-sở-hữu-khóa-ed25519); kích hoạt sớm trả 409.
Thao tác kích hoạt/tạm khóa và các lỗi được mô tả trong [luồng API](modules/membership/api-quan-ly-thanh-vien.md).

## Kiểm tra

- `GET /health`: HTTP 200, `status`, `service`, timestamp UTC; không yêu cầu khóa.
- `GET /ready`: HTTP 200 nếu khóa quản trị đã đặt và truy vấn bảng `participants` thành công; ngược lại 503, không lộ lỗi DB.
- `/docs`: OpenAPI để tra cứu API. Header quản trị nhập theo từng operation.

```powershell
uv run --locked --directory services/participants python -m unittest discover -s tests -v
uv run --locked --only-group database python -m unittest discover -s database/tests -v
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services demo/src_bank
```

Chạy kiểm thử từng service bằng tiến trình riêng vì các ứng dụng phẳng đều dùng tên module `main`, `core`, `modules`, `common`.
Kiểm thử tạo database PostgreSQL tạm qua `NAPAS_TEST_DATABASE_URL` rồi chạy migration; không đọc/ghi database đang sử dụng.
Kiểm thử khóa bao phủ ký/xác minh, public key gắn thành viên, thiếu quyền, duyệt trùng, lỗi crypto và rollback commit;
kiểm thử migration xác nhận thành viên cũ không bị đổi dữ liệu khi thêm cột public key.
Chưa áp dụng migration trên database thật hoặc kiểm thử với HSM/gateway qua mạng.
Khi cache uv của máy không truy cập được, dùng biến phiên terminal theo [setup workspace](../../../handbook/setup.md).
