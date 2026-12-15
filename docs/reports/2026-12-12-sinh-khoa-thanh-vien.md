# Sinh cặp khóa khi hoàn tất đăng ký thành viên

Đã triển khai cục bộ ngày 12/12/2026 trong `napas-python`, chưa commit, push hoặc triển khai.
Đăng ký hiện gồm nộp hồ sơ rồi phê duyệt; chỉ phê duyệt mới tạo thành viên, nên khóa được sinh tại bước này.

## Hợp đồng và transaction

`POST /v1/membership-applications/{id}/approve` giữ yêu cầu `X-Admin-Key`, body `participant_code`, `reason` và HTTP 201.
Response giữ toàn bộ trường thành viên ở cấp gốc, thêm `public_key` PEM SubjectPublicKeyInfo Ed25519 và
`private_key` PEM PKCS#8 không mã hóa; header `Cache-Control: no-store`.
Private key chỉ xuất hiện trong response phê duyệt thành công sau commit; không lưu vào ORM, DB, audit hoặc log.
Schema phê duyệt loại private key khỏi `repr`.

Service cập nhật hồ sơ có điều kiện, flush thành viên để kiểm tra unique trước khi sinh khóa,
gắn public key vào thành viên, ghi lịch sử và commit trong cùng transaction.
Lỗi sinh/xuất khóa trả 503 `MEMBERSHIP_KEY_GENERATION_FAILED` với thông báo chung và rollback toàn bộ;
lỗi lưu trữ/commit tiếp tục dùng xử lý hiện có. Duyệt lặp, hồ sơ từ chối, trùng mã/số đăng ký không gọi bộ sinh khóa.
Khóa chỉ tạo tạm trong bộ nhớ nếu sinh khóa xong nhưng ghi/commit sau đó thất bại; không có thành viên/khóa được lưu hoặc trả thành công.

GET danh sách/chi tiết thành viên và PATCH trạng thái thêm `public_key`, không có `private_key`.
Hồ sơ, lịch sử và các API đọc khác không trả private key. Không có endpoint lấy lại hoặc sinh lại khóa.
Migration `.04` nối `.03`, chỉ thêm `participants.public_key` Text nullable; thành viên cũ giữ nguyên dữ liệu và có null,
không backfill khóa hoặc thay đổi timestamp. Downgrade `.04 → .03` xóa public key nhưng giữ thành viên.

Dự án chưa có thuật toán/thư viện mật mã; đã thêm dependency runtime `cryptography>=51.0.1` bằng `uv add`,
lock phiên bản 51.0.1 cùng dependency gián tiếp cffi/pycparser.
Chọn Ed25519 và định dạng theo [tài liệu thư viện](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

## Tệp thay đổi thuộc tính năng này

- [Service phê duyệt](../../services/participants/modules/membership/services/membership.py).
- [Route và header chống cache](../../services/participants/modules/membership/routes/membership.py).
- [Schema response riêng cho phê duyệt](../../services/participants/modules/membership/schemas/membership.py).
- [ORM public key](../../services/participants/modules/membership/models/membership.py).
- [Exception crypto](../../services/participants/modules/membership/exceptions.py).
- [Dependency participants](../../services/participants/pyproject.toml) và [uv.lock](../../uv.lock).
- [Migration public key](../../database/migrations/versions/participants/membership/a10d00000004_add_participant_public_key.py).
- [Kiểm thử participants](../../services/participants/tests/test_membership.py).
- [Kiểm thử migration](../../database/tests/test_migrations.py).
- [Luồng API](../services/participants/handbook/modules/membership/api-quan-ly-thanh-vien.md).
- [Dữ liệu module](../services/participants/handbook/modules/membership/du-lieu.md).
- [Mục lục module](../services/participants/handbook/modules/membership/README.md).
- [Setup và ví dụ PowerShell](../services/participants/handbook/setup.md).
- [Kiến trúc participants](../services/participants/handbook/kien-truc.md).
- [Migration chung](../handbook/du-lieu-va-migration.md).
- [Kiến trúc workspace](../handbook/kien-truc.md).
- [README database](../../database/README.md).
- Báo cáo này.

Đã tìm tất cả nơi gọi phê duyệt/response trong repository; caller chạy thực tế là route và tests,
ví dụ PowerShell được sửa để không in private key. `demo/src_bank` không gọi đăng ký hoặc phê duyệt nên không cần đổi UI/demo.
Giữ các thay đổi có sẵn trong `AGENTS.md`, `README.md`, `docs/README.md`, `pyproject.toml` gốc và toàn bộ `demo/src_bank/`;
`uv.lock` giữ member demo đã tồn tại trước thay đổi và bổ sung dependency mật mã bằng uv.

## Lệnh và kết quả kiểm tra

Chạy từ gốc `napas-python`. Cache cấu hình sẵn `E:\uv-cache` không tồn tại nên lần `uv add` đầu dừng trước khi sửa;
các lệnh uv tiếp theo dùng biến phiên terminal dưới đây:

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'napas-uv-cache'
uv add --package napas-participants cryptography
uv run --locked --directory services/participants python -m unittest discover -s tests -v
uv run --locked --only-group database python -m unittest discover -s database/tests -v
uv run --locked --directory services/gateway python -m unittest discover -s tests -v
uv run --locked --directory demo/src_bank python -m unittest discover -s tests -v
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services demo/src_bank
uv run --locked alembic -c database/alembic.ini heads
git diff --check
```

Đạt 13 tests participants, 8 tests database, 16 tests gateway và 9 tests demo, tổng 46 tests.
Ruff check/format, compileall và diff check đạt; Alembic có một head `a10d00000004`.
Kiểm tra đọc UTF-8 nghiêm ngặt và các đích link Markdown tương đối của tài liệu thay đổi đạt.
Demo có cảnh báo có sẵn từ Starlette về httpx/TestClient; không đổi dependency demo trong tính năng này.

Tests mới kiểm tra ký/xác minh bằng khóa PEM vừa trả, nội dung sửa/khóa thành viên khác không xác minh được,
public key lưu đúng thành viên, không lộ private key trong DB/GET/PATCH/log,
không gọi sinh khóa khi thiếu quyền, validation sai, hồ sơ không tồn tại, đã từ chối, duyệt lại hoặc trùng định danh,
rollback khi lỗi sinh/public key/private key và rollback commit, bảo toàn hàng thành viên cũ qua migration.
Không in nội dung khóa trong báo cáo hoặc kết quả chạy đạt.

## Giới hạn bàn giao

Chỉ kiểm chứng ASGI và SQLite tạm, không chạy migration trên database đang sử dụng hoặc DBMS production;
chưa kiểm chứng cạnh tranh thực trên production, mạng HTTPS hoặc chính sách ghi log của proxy/APM.
Supervisor sẽ thực hiện review độc lập sau bàn giao.

Đã bỏ qua gateway authentication, replay, xoay khóa, HSM, settlement và mọi phần ngoài yêu cầu.
Rủi ro: mất response sau commit thì private key không lấy lại được; admin phải tiếp nhận qua HTTPS và lưu an toàn, không ghi response body vào log.
