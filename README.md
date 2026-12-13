# napas-python

Project Python mô phỏng nghiệp vụ chuyển tiền liên ngân hàng, quản lý bằng uv workspace. Member đầu tiên là [gateway](services/gateway/README.md).
Đã thêm [participants](services/participants/README.md) để quản lý hồ sơ đăng ký và vòng đời thành viên, chạy riêng tại cổng 8001.
Xem [setup participants](docs/services/participants/handbook/setup.md) để cấu hình khóa quản trị và database.
Đã có [ngân hàng participant demo](src_demo/README.md): web đăng nhập, số dư, gửi lệnh liên ngân hàng và lịch sử, chạy riêng cổng 8010.

## Chạy project

Project sử dụng Python 3.12, được chỉ định trong `.python-version`.

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/gateway python main.py
```

Lệnh chạy mở HTTP server FastAPI/Uvicorn tại `http://127.0.0.1:8000`, có `GET /health`, `GET /ready` và `POST /v1/gateway/message` cho validation XML/header.
Xem [luồng ingress](docs/services/gateway/handbook/modules/ingress/api-nhan-message.md); đã lưu hồ sơ tiếp nhận sau validation; chưa xác thực nguồn gửi, chuyển tiếp hoặc xử lý thanh toán. Chạy migration trước khi gọi ingress để tạo bảng hồ sơ; xem [database](database/README.md).
Ingress yêu cầu participants sẵn sàng, URL/credential lookup riêng và mã sender/receiver trong mọi giao dịch đều ACTIVE.
Xem [cấu hình gateway](docs/services/gateway/handbook/setup.md); trạng thái ACTIVE của mã tự khai chưa xác thực người gửi.
Chỉ tạo thư mục và package khi bắt đầu viết code thực sự cần dùng, không setup trước các module rỗng.

Cấu hình chung nằm tại `services/gateway/core/settings.py`, sử dụng `pydantic-settings` và `python-dotenv`.
Có thể sao chép `services/gateway/.env.example` thành `services/gateway/.env`; xem [hướng dẫn cấu hình](docs/services/gateway/handbook/setup.md#cấu-hình-ứng-dụng).

Alembic toàn cục nằm trong `database/`, giữ một chuỗi migration cho cả gateway và participants; revision được tổ chức theo service/module.
Xem [dữ liệu và migration](docs/handbook/du-lieu-va-migration.md).
Chuyển mạch, xác thực chữ ký và xử lý thanh toán chưa triển khai.

## Cấu trúc

- `services/gateway/`: ứng dụng gateway không đóng gói; chứa `main.py`, `core/` và `modules/`.
- `services/participants/`: ứng dụng quản lý thành viên không đóng gói; chứa hồ sơ đăng ký, phê duyệt và lịch sử trạng thái.
- `docs/business/`: tài liệu phân tích nghiệp vụ.
- `docs/handbook/`: kiến trúc workspace, setup và quy ước chung.
- `docs/services/<ten-service>/handbook/`: kiến trúc, setup, dữ liệu và từng luồng API riêng của service.
- `AGENTS.md`: hướng dẫn làm việc và cập nhật tài liệu trong repository.
- `pyproject.toml`: cấu hình workspace và công cụ phát triển dùng chung.
- `services/gateway/pyproject.toml`: dependency và lệnh chạy của member gateway.
- `uv.lock`: phiên bản dependencies được khóa.
- `database/`: cấu hình database toàn cục, Alembic và revision theo service/module; xem [hướng dẫn](database/README.md).

## Tài liệu nghiệp vụ

- [Phân tích toàn cục](docs/business/global-interbank-payment-analysis.md).
- [Core banking Việt Nam và chuẩn giao tiếp](docs/business/core-banking-vietnam-and-integration-standards.md).
- [Ba bước chuyển tiền liên ngân hàng](docs/business/interbank-transfer-three-stages.md).
- [Các tác nhân tham gia](docs/business/interbank-transfer-actors.md).

## Quy ước phát triển

Xem [Mục lục tài liệu](docs/README.md), [Handbook](docs/handbook/README.md),
[Setup và kiểm tra](docs/services/gateway/handbook/setup.md) và [Quy ước viết mã và tài liệu](docs/handbook/quy-uoc-code.md).

Khi thêm API, module hoặc setup, cập nhật handbook liên quan trong cùng thay đổi; ghi rõ trạng thái đã triển khai hoặc dự kiến.

[API thành viên](docs/services/participants/handbook/modules/membership/api-cong-thanh-vien.md) dùng phiên đăng nhập riêng và bàn giao khóa một lần qua participants.
Escrow dev có [OpenBao Transit local](docs/services/participants/handbook/kms-local.md), giữ nguyên API tải khóa một lần; thiếu KMS/AES mặc định từ chối duyệt.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run python -m compileall -q database services
```
