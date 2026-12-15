# Setup và kiểm tra project

## Xác thực mặc định và tương thích demo legacy

`NAPAS_LOCAL_SIGNED_INGRESS=true` mặc định: để nhận message cần member ACTIVE/public key hiện hành,
signer Ed25519 đúng phía ngân hàng, `NAPAS_PARTICIPANTS_URL`/`NAPAS_PARTICIPANTS_LOOKUP_KEY` phía gateway.
Gateway không giữ admin key participants; lookup key là credential chỉ đọc riêng.
Đặt `NAPAS_INTERNAL_KEY` để readiness và API receipt có cấu hình đầy đủ; không ghi key thật vào source.
401 là thiếu/sai identity/signature/freshness, 503 là thiếu cấu hình hoặc dependency chưa dùng được;
readiness trả 503 khi thiếu bảng/key/participants. Health vẫn chỉ liveness.
Xem [luồng 1](../../../handbook/luong-1-xac-thuc-thanh-vien.md) và
[profile ký](modules/ingress/profile-local-ed25519.md) cho chính xác bytes được ký.

**Ảnh hưởng tương thích:** unsigned caller trước đây nhận RECEIVED sẽ bị từ chối ở entrypoint mặc định.
Fixture legacy phải đặt rõ `NAPAS_LOCAL_SIGNED_INGRESS=false`: chỉ demo UNSIGNED không an toàn,
loopback và dữ liệu giả, không dùng như bank authentication. Cấu hình false đã có trong `.env` cũ vẫn là opt-out rõ ràng;
kiểm tra lại `.env` khi chuyển sang luồng xác thực, không coi đổi default là tự bảo vệ cấu hình cũ.

**Trạng thái:** đã triển khai uv workspace với member `services/gateway`, FastAPI, Uvicorn, lxml, Ruff, EditorConfig, Pydantic Settings; Alembic toàn cục đặt tại `database/`.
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

Cấu hình tập trung tại `services/gateway/core/settings.py`, dùng `BaseSettings` từ `pydantic-settings`.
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
| `NAPAS_HOST` | Địa chỉ bind khi chạy `python main.py` | `127.0.0.1` |
| `NAPAS_PORT` | Số nguyên từ 1 đến 65535 | `8000` |
| `NAPAS_INGRESS_MAX_BODY_BYTES` | Số nguyên dương, giới hạn byte body XML thực nhận | `1048576` |
| `NAPAS_PARTICIPANTS_URL` | Base URL nội bộ, HTTPS ngoài loopback, không userinfo/path/query/fragment | Không có |
| `NAPAS_PARTICIPANTS_LOOKUP_KEY` | Secret riêng 32–512 ký tự, khớp `NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY` phía participants | Không có |
| `NAPAS_PARTICIPANTS_TIMEOUT_SECONDS` | Deadline tổng mọi mã trong request, lớn hơn 0 và tối đa 10 giây | `3` |
| `NAPAS_PARTICIPANTS_CONNECT_TIMEOUT_SECONDS` | Hạn kết nối mỗi lượt (tối đa 3 lượt khi chưa kết nối được, trong deadline tổng) | `0.5` |
| `NAPAS_PARTICIPANTS_ALLOW_PRIVATE_HTTP` | Opt-in cho HTTP tới host không phải loopback, chỉ dùng trong mạng Docker dev nội bộ | `false` |

Trước khi gọi ingress, chạy participants; hai ngân hàng phải nhận khóa, chứng minh sở hữu khóa và được kích hoạt ACTIVE.
Secret lookup phải sinh ngẫu nhiên, khác admin key, đặt ngoài Git; gateway không nhận quyền quản trị hoặc credential OpenBao.
Không expose route `/internal/v1/participants/{code}` qua proxy thành viên. Ngoài loopback dùng HTTPS với CA được tin cậy;
ngoại lệ duy nhất là [môi trường Docker dev](../../../handbook/docker-local.md) đặt rõ `NAPAS_PARTICIPANTS_ALLOW_PRIVATE_HTTP=true`.
Thiếu URL/secret trả 503 `PARTICIPANT_LOOKUP_NOT_CONFIGURED`, participants lỗi trả 503 `PARTICIPANT_LOOKUP_UNAVAILABLE`, không lưu receipt.
Readiness tra cứu mã thăm dò `READINESS-PROBE` để kiểm tra cấu hình/credential/kết nối; health chỉ là liveness.
Xem [hợp đồng và các lỗi](modules/ingress/api-nhan-message.md).

Thứ tự ưu tiên cho các nguồn đang dùng: tham số khởi tạo `Settings(...)` → biến môi trường hệ thống → `.env` → mặc định.
Giá trị không hợp lệ gây `pydantic.ValidationError` khi khởi tạo cấu hình.
`main.py` dùng `app_name`, `debug` để tạo FastAPI và `host`, `port`, `log_level` khi chạy Uvicorn.
`environment` vẫn là cấu hình nền; chưa có logic phân nhánh theo môi trường.

Sử dụng trong mã:

```python
from core.settings import base_directory, get_settings

settings = get_settings()
data_file = base_directory / "data" / "example.json"
```

Ghép đường dẫn bằng toán tử `/` của `Path`; ví dụ trên chỉ tạo đối tượng đường dẫn, không tự tạo thư mục hoặc tệp.
`base_directory` được xác định trong mã, không phải trường cấu hình có thể ghi đè bằng biến môi trường.

`get_settings()` tạo cấu hình ở lần gọi đầu tiên và lưu lại trong tiến trình.
Sau khi sửa môi trường hoặc `.env`, khởi động lại tiến trình để đọc cấu hình mới.
Khi kiểm tra trong cùng tiến trình, có thể gọi `get_settings.cache_clear()` rồi đọc lại.
Import `core.settings` không tự tạo cấu hình hoặc thay đổi `os.environ`.
Import `main` khởi tạo FastAPI và kiểm tra cấu hình; cấu hình không hợp lệ làm ứng dụng dừng khởi động.
Cấu hình database nằm riêng tại `database/settings.py`, đọc `database/.env` hoặc `NAPAS_DATABASE_URL`; không dùng `.env` của gateway cho migration.

Kiểm tra đọc cấu hình từ gốc repository:

```powershell
uv run --locked --directory services/gateway python -c "from core.settings import get_settings; print(get_settings().app_name)"
```

Tham khảo: [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
và [python-dotenv](https://bbc2.github.io/python-dotenv/).

## Migration theo module

Alembic toàn cục nằm trong `database/`, baseline `a10d00000001`, head `a10d00000002` tạo bảng `ingress_receipts`.
Chạy từ gốc repository:

```powershell
uv run --locked alembic -c database/alembic.ini heads
uv run --locked alembic -c database/alembic.ini history --verbose
```

Hai lệnh trên không cần URL database. Lệnh upgrade/downgrade dùng `NAPAS_DATABASE_URL` hoặc `database/.env`, độc lập với cấu hình gateway.
Xem [dữ liệu và migration](../../../handbook/du-lieu-va-migration.md) để biết cách tạo revision đúng module, chạy migration và giới hạn autogenerate.

## Chạy HTTP server

```powershell
uv run --locked --directory services/gateway python main.py
```

Gateway cần cấu hình database và chạy migration trước khi nhận message hợp lệ:

```powershell
$env:NAPAS_DATABASE_URL = 'postgresql+psycopg://napas@127.0.0.1:55433/napas_dev'
uv run --locked alembic -c database/alembic.ini upgrade head
```

Database toàn cục chỉ hỗ trợ PostgreSQL; URL khác PostgreSQL bị từ chối. Ví dụ dùng database dev riêng chứa dữ liệu mô phỏng.
Kiểm thử cần thêm `NAPAS_TEST_DATABASE_URL`; xem [dữ liệu và migration](../../../handbook/du-lieu-va-migration.md#kiểm-chứng).
Có thể đặt URL tại `database/.env`; service và Alembic cùng đọc cấu hình này.
Thiếu URL, bảng hoặc DB không truy cập được thì ingress trả HTTP 503; không tự tạo bảng khi startup.

Lệnh mở HTTP server tại `http://127.0.0.1:8000`; dừng bằng Ctrl+C.
Gateway là ứng dụng không đóng gói (`tool.uv.package = false`), không cài entrypoint `napas-gateway` hoặc build wheel.
`--directory` đưa thư mục làm việc tới service để import trực tiếp `core`, `modules` và `main`.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Có tài liệu OpenAPI tại `/docs` và `/openapi.json` theo FastAPI.
Xem [luồng health](modules/health/api-health.md) để biết ý nghĩa và giới hạn từng probe.

## Ruff và kiểm tra biên dịch

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services
```

Ruff sử dụng `line-length = 150`, `target-version = "py312"` và bật `E501` cùng các nhóm `E4`, `E7`, `E9`, `F`, `I`.
Lệnh `ruff format --check` chỉ kiểm tra định dạng. Để áp dụng định dạng, dùng:

```powershell
uv run --locked ruff format .
```

Khi có thêm thư mục mã Python như `tests/` hoặc `scripts/`, mở rộng phạm vi biên dịch tới các thư mục đó.
Đã có kiểm thử HTTP/validation/ORM/transaction ingress; chưa có bộ kiểm thử nghiệp vụ chuyển tiền; kiểm tra lint và compile không chứng minh hành vi chuyển tiền đã được triển khai.

## UTF-8 và tiếng Việt

`.editorconfig` khai báo UTF-8 và ký tự xuống dòng cuối tệp. Trình soạn thảo cần hỗ trợ EditorConfig để áp dụng tự động.
Đọc/ghi tệp văn bản trong Python bằng `encoding="utf-8"`; khi đọc bằng PowerShell dùng `Get-Content -Encoding utf8`.
Xem yêu cầu kiểm tra encoding và đọc lại nội dung tại [quy ước code](../../../handbook/quy-uoc-code.md).

## Phạm vi chưa setup

Đã có HTTP server, health, ingress validation và ghi hồ sơ. Chưa có xác thực ngân hàng, broker, DBMS production, Docker hoặc kết nối ngân hàng.
Khi bổ sung thành phần nào, tài liệu setup tương ứng phải ghi rõ cấu hình, lệnh chạy, cách xác nhận hoạt động và giới hạn hiện tại.

## Workspace

Xem [setup workspace](../../../handbook/setup.md) để thêm service và quản lý dependency chung.

## Tham khảo HTTP

- [FastAPI — ứng dụng đầu tiên](https://fastapi.tiangolo.com/tutorial/first-steps/).
- [uv — ứng dụng không đóng gói](https://docs.astral.sh/uv/concepts/projects/config/#project-packaging).

## Kiểm thử ingress

```powershell
uv run --locked --directory services/gateway python -m unittest discover -s tests -v
```

`httpx` thuộc nhóm dev ở gốc, dùng cho kiểm thử ASGI; lxml thuộc dependency chạy của gateway để kiểm tra XML/XSD.
Ví dụ request và header nằm tại [luồng nhận message](modules/ingress/api-nhan-message.md).
