# Setup workspace

**Trạng thái:** đã triển khai uv workspace; member hiện tại là `services/gateway`.

Chạy từ gốc repository bằng Python 3.12:

```powershell
uv sync --all-packages --locked
uv run --locked --package napas-gateway napas-gateway
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q services
```

`uv.lock` và `.venv` nằm tại gốc. Công cụ phát triển được khai báo ở nhóm `dev` của root;
dependency chạy được khai báo trong `pyproject.toml` của từng service.

```powershell
uv add --dev <ten-cong-cu>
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

Setup, cấu hình ứng dụng, migration và kiểm tra riêng nằm trong
[handbook gateway](../services/gateway/handbook/setup.md).
Tham khảo [uv workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/).
