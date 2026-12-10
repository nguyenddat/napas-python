# napas-python

Project Python mô phỏng nghiệp vụ chuyển tiền liên ngân hàng, quản lý bằng uv workspace. Member đầu tiên là [gateway](services/gateway/README.md).

## Chạy project

Project sử dụng Python 3.12, được chỉ định trong `.python-version`.

```powershell
uv sync --all-packages --locked
uv run --locked --package napas-gateway napas-gateway
```

Lệnh chạy hiện in thông báo khởi tạo project. Các module nghiệp vụ sẽ được phát triển sau khi hoàn thành phân tích bài toán.
Chỉ tạo thư mục và package khi bắt đầu viết code thực sự cần dùng, không setup trước các module rỗng.

Cấu hình chung nằm tại `services/gateway/gateway/core/settings.py`, sử dụng `pydantic-settings` và `python-dotenv`.
Có thể sao chép `services/gateway/.env.example` thành `services/gateway/.env`; xem [hướng dẫn cấu hình](docs/services/gateway/handbook/setup.md#cấu-hình-ứng-dụng).

Đã có Alembic với baseline của service gateway; revision được tổ chức theo thư mục module và ID phiên bản.
Xem [dữ liệu và migration](docs/services/gateway/handbook/du-lieu-va-migration.md).
Thiết kế [switching — tiếp nhận, xác thực và chuyển mạch](docs/services/switching/handbook/README.md) đang ở giai đoạn thiết kế dữ liệu.

## Cấu trúc

- `services/gateway/gateway/`: package Python của ứng dụng.
- `docs/business/`: tài liệu phân tích nghiệp vụ.
- `docs/handbook/`: kiến trúc workspace, setup và quy ước chung.
- `docs/services/<ten-service>/handbook/`: kiến trúc, setup, dữ liệu và từng luồng API riêng của service.
- `docs/reports/`: báo cáo theo yêu cầu tại một thời điểm.
- `AGENTS.md`: hướng dẫn làm việc và cập nhật tài liệu trong repository.
- `pyproject.toml`: cấu hình workspace và công cụ phát triển dùng chung.
- `services/gateway/pyproject.toml`: dependency và lệnh chạy của member gateway.
- `uv.lock`: phiên bản dependencies được khóa.
- `services/gateway/alembic.ini` và `services/gateway/gateway/migrations/`: cấu hình, template và lịch sử migration theo module.

## Tài liệu nghiệp vụ

- [Phân tích toàn cục](docs/business/global-interbank-payment-analysis.md).
- [Core banking Việt Nam và chuẩn giao tiếp](docs/business/core-banking-vietnam-and-integration-standards.md).
- [Ba bước chuyển tiền liên ngân hàng](docs/business/interbank-transfer-three-stages.md).
- [Các tác nhân tham gia](docs/business/interbank-transfer-actors.md).

## Quy ước phát triển

Xem [Mục lục tài liệu](docs/README.md), [Handbook](docs/handbook/README.md),
[Setup và kiểm tra](docs/services/gateway/handbook/setup.md) và [Quy ước viết mã và tài liệu](docs/handbook/quy-uoc-code.md).

Khi thêm API, module hoặc setup, cập nhật handbook liên quan trong cùng thay đổi; ghi rõ trạng thái đã triển khai hoặc dự kiến.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run python -m compileall -q services
```
