# Setup workspace

**Trạng thái:** đã triển khai uv workspace; có `services/gateway` và `services/participants`.

Chạy từ gốc repository bằng Python 3.12:

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/gateway python main.py
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services
```

`uv.lock` và `.venv` nằm tại gốc. Công cụ phát triển ở nhóm `dev`, dependency migration ở nhóm `database` tại root (cả hai được cài mặc định);
dependency chạy được khai báo trong `pyproject.toml` của từng service. Root đồng thời là package `napas-database`,
cung cấp cấu hình và engine DB chung; base ORM/audit/repository của gateway nằm trong `services/gateway/common/`; gateway khai báo dependency workspace tới package này.

```powershell
uv add --dev <ten-cong-cu>
uv add --group database <ten-goi-migration>
uv add --package napas-gateway <ten-goi>
```

Service mới có thư mục `services/<ten-service>/`, `pyproject.toml` và package Python riêng.
Mẫu `services/*` tự nhận member mới; chạy `uv lock` sau khi bổ sung member.
Các member dùng chung tập phiên bản dependency trong môi trường phát triển.
Chỉ thêm service khi có code thực sự cần triển khai.

Cấu hình máy hiện tại trỏ cache tới `E:\uv-cache` nhưng đường dẫn không truy cập được.
Có thể dùng cache tạm cho phiên terminal hiện tại:

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'napas-uv-cache'
```

Alembic tập trung tại `database/`; xem [dữ liệu và migration](du-lieu-va-migration.md).
Setup, cấu hình ứng dụng và kiểm tra riêng nằm trong
[handbook gateway](../services/gateway/handbook/setup.md).
Service quản lý thành viên chạy bằng `uv run --locked --directory services/participants python main.py` tại cổng 8001.
Thiết lập khóa quản trị riêng theo [setup participants](../services/participants/handbook/setup.md); chạy kiểm thử từng service bằng tiến trình riêng.
Tham khảo [uv workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/).
