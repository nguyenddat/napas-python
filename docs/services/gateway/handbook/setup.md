# Setup và kiểm tra project

**Trạng thái:** đã triển khai uv workspace với member `services/gateway`, Ruff, EditorConfig, Pydantic Settings và Alembic với baseline chung.
**Ngày cập nhật:** 10/12/2026.

## Yêu cầu

- Cài `uv` và chạy lệnh từ gốc repository `napas-python`.
- `.python-version` chọn Python 3.12 cho môi trường phát triển; `pyproject.toml` khai báo phiên bản tối thiểu `>=3.12`.
- `uv.lock` ở gốc khóa dependency của toàn workspace; Ruff nằm trong nhóm phát triển `dev`.

## Đồng bộ môi trường

```powershell
uv sync --all-packages --locked
```

Lệnh tạo hoặc đồng bộ `.venv` chung ở gốc theo lockfile và cài tất cả member.
Dùng `uv sync --locked --package napas-gateway` khi chỉ cần dependency của gateway. Khi cần thêm dependency:

```powershell
uv add --package napas-gateway <ten-goi>
uv add --dev <ten-goi-phat-trien>
```

Dependency chạy thuộc `services/gateway/pyproject.toml`; công cụ phát triển thuộc nhóm `dev` ở gốc.
Thay `<ten-goi>` bằng tên gói thực tế. Các lệnh `uv add` cập nhật cả `pyproject.toml` và `uv.lock`.
Không chỉnh lockfile thủ công để giả lập kết quả giải dependency.

## Cache uv trên máy phát triển

Máy Windows đã được cấu hình `UV_CACHE_DIR=E:\uv-cache`. Khi kiểm tra ngày 10/12/2026, đường dẫn này không truy cập được.
Đường dẫn này là cấu hình của máy, không được ghi cố định vào cấu hình project.
Terminal đang mở trước khi thay đổi có thể chưa nhận giá trị mới; đặt biến cho phiên hiện tại hoặc mở terminal mới:

```powershell
$env:UV_CACHE_DIR = 'E:\uv-cache'
uv cache dir
```

Chỉ dùng đường dẫn trên khi ổ E tồn tại. Nếu uv báo lỗi truy cập cache, có thể dùng thư mục tạm cho phiên hiện tại:

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'napas-uv-cache'
uv cache dir
```

Đây là cách đã dùng để kiểm tra workspace; không thay đổi cấu hình cache của tài khoản. Máy khác có thể chọn đường dẫn phù hợp riêng.
Cache uv khác với `.venv` và thư mục cài Python; thay đổi cache không tự di chuyển hai thư mục này.

## Cấu hình ứng dụng

Cấu hình tập trung tại `services/gateway/gateway/core/settings.py`, dùng `BaseSettings` từ `pydantic-settings`.
Thư viện này dùng `python-dotenv` để đọc `.env`; không cần gọi thêm `load_dotenv()`.

Tạo tệp cấu hình cục bộ từ gốc repository:

```powershell
Copy-Item services/gateway/.env.example services/gateway/.env
```

`.env` nằm trong thư mục service và không bắt buộc: khi thiếu tệp, ứng dụng dùng biến môi trường và giá trị mặc định.
`base_directory` là biến `pathlib.Path` trỏ tới thư mục service `services/gateway`, được xác định từ vị trí `settings.py` theo vị trí package hiện tại.
Đường dẫn `.env` luôn là `base_directory / ".env"`, không phụ thuộc thư mục làm việc hiện tại.
Tệp được đọc bằng UTF-8; các khóa trong `.env` không thuộc `Settings` được bỏ qua.
`.gitignore` loại trừ `.env` và các biến thể, chỉ giữ `.env.example` làm mẫu không chứa secret.

| Biến môi trường | Kiểu/giá trị hợp lệ | Mặc định |
| --- | --- | --- |
| `NAPAS_APP_NAME` | Chuỗi không rỗng | `napas-gateway` |
| `NAPAS_ENVIRONMENT` | `development`, `test`, `staging`, `production` | `development` |
| `NAPAS_DEBUG` | Boolean, ví dụ `true` hoặc `false` | `false` |
| `NAPAS_LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` | `INFO` |
| `NAPAS_DATABASE_URL` | URL SQLAlchemy, đọc qua `SecretStr`; bắt buộc khi migration truy cập database | Chưa đặt |

Thứ tự ưu tiên cho các nguồn đang dùng: tham số khởi tạo `Settings(...)` → biến môi trường hệ thống → `.env` → mặc định.
Giá trị không hợp lệ gây `pydantic.ValidationError` khi khởi tạo cấu hình.
Các trường này mới là cấu hình nền; chưa có HTTP server hoặc hệ thống logging tự áp dụng chúng.

Sử dụng trong mã:

```python
from gateway.core.settings import base_directory, get_settings

settings = get_settings()
data_file = base_directory / "data" / "example.json"
```

Ghép đường dẫn bằng toán tử `/` của `Path`; ví dụ trên chỉ tạo đối tượng đường dẫn, không tự tạo thư mục hoặc tệp.
`base_directory` được xác định trong mã, không phải trường cấu hình có thể ghi đè bằng biến môi trường.

`get_settings()` tạo cấu hình ở lần gọi đầu tiên và lưu lại trong tiến trình.
Sau khi sửa môi trường hoặc `.env`, khởi động lại tiến trình để đọc cấu hình mới.
Khi kiểm tra trong cùng tiến trình, có thể gọi `get_settings.cache_clear()` rồi đọc lại.
Import module không tự tạo cấu hình hoặc thay đổi `os.environ`.
Không in toàn bộ cấu hình có URL database; chỉ truy cập giá trị thật của `SecretStr` khi mở kết nối cần thiết.

Kiểm tra đọc cấu hình từ gốc repository:

```powershell
uv run --locked --package napas-gateway python -c "from gateway.core.settings import get_settings; print(get_settings().app_name)"
```

Tham khảo: [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
và [python-dotenv](https://bbc2.github.io/python-dotenv/).

## Migration theo module

Alembic đã có baseline chung và đăng ký đường dẫn revision cho `gateway`.
Chạy từ gốc repository:

```powershell
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini heads
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini history --verbose
```

Hai lệnh trên không cần URL database. Lệnh upgrade/downgrade cần `NAPAS_DATABASE_URL` trỏ tới database riêng của NAPAS.
Xem [dữ liệu và migration](du-lieu-va-migration.md) để biết cách tạo revision đúng module, chạy migration và giới hạn autogenerate.

## Chạy ứng dụng mẫu

```powershell
uv run --locked --package napas-gateway napas-gateway
```

Kết quả hiện tại là thông báo `Hello from napas-gateway!`. Đây là entrypoint mẫu, chưa phải server API hoặc hệ thống chuyển tiền.

## Ruff và kiểm tra biên dịch

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q services
```

Ruff sử dụng `line-length = 150`, `target-version = "py312"` và bật `E501` cùng các nhóm `E4`, `E7`, `E9`, `F`, `I`.
Lệnh `ruff format --check` chỉ kiểm tra định dạng. Để áp dụng định dạng, dùng:

```powershell
uv run --locked ruff format .
```

Khi có thêm thư mục mã Python như `tests/` hoặc `scripts/`, mở rộng phạm vi biên dịch tới các thư mục đó.
Hiện chưa có bộ kiểm thử nghiệp vụ; kiểm tra lint và compile không chứng minh hành vi chuyển tiền đã được triển khai.

## UTF-8 và tiếng Việt

`.editorconfig` khai báo UTF-8 và ký tự xuống dòng cuối tệp. Trình soạn thảo cần hỗ trợ EditorConfig để áp dụng tự động.
Đọc/ghi tệp văn bản trong Python bằng `encoding="utf-8"`; khi đọc bằng PowerShell dùng `Get-Content -Encoding utf8`.
Xem yêu cầu kiểm tra encoding và đọc lại nội dung tại [quy ước code](../../../handbook/quy-uoc-code.md).

## Phạm vi chưa setup

Chưa có HTTP server, database production, model/bảng nghiệp vụ, Docker hoặc kết nối ngân hàng.
Khi bổ sung thành phần nào, tài liệu setup tương ứng phải ghi rõ cấu hình, lệnh chạy, cách xác nhận hoạt động và giới hạn hiện tại.

## Workspace

Xem [setup workspace](../../../handbook/setup.md) để thêm service và quản lý dependency chung.
