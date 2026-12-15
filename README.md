# napas-python

Project Python mô phỏng nghiệp vụ chuyển tiền liên ngân hàng, quản lý bằng uv workspace. Member đầu tiên là [gateway](services/gateway/README.md).
Đã thêm [participants](services/participants/README.md) để quản lý hồ sơ đăng ký và vòng đời thành viên, chạy riêng tại cổng 8001.
Xem [setup participants](docs/services/participants/handbook/setup.md) để cấu hình khóa quản trị và database.
Đã có [ngân hàng participant demo](demo/src_bank/README.md): web đăng nhập, số dư, gửi lệnh liên ngân hàng và lịch sử, chạy riêng cổng 8010.
[NHNN mô phỏng](demo/src_NHNN/README.md) hiện có tài liệu phạm vi. Quyết toán vẫn chạy trong `services/settlement`.

## Chạy project

Project sử dụng Python 3.12, được chỉ định trong `.python-version`.

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/gateway python main.py
```

Lệnh chạy mở HTTP server FastAPI/Uvicorn tại `http://127.0.0.1:8000`, có `GET /health`, `GET /ready` và `POST /v1/gateway/message` cho validation XML/header.
Xem [luồng 1 xác thực tại gateway](docs/handbook/luong-1-xac-thuc-thanh-vien.md): mặc định cần chữ ký local và sender ACTIVE/current key;
thiếu/sai xác thực từ chối, RECEIVED/PENDING vẫn chỉ là tiếp nhận. Chạy migration trên DB local mới trước khi gọi ingress; xem [database](database/README.md).
Chỉ tạo thư mục và package khi bắt đầu viết code thực sự cần dùng, không setup trước các module rỗng.

Cấu hình chung nằm tại `services/gateway/core/settings.py`, sử dụng `pydantic-settings` và `python-dotenv`.
Có thể sao chép `services/gateway/.env.example` thành `services/gateway/.env`; xem [hướng dẫn cấu hình](docs/services/gateway/handbook/setup.md#cấu-hình-ứng-dụng).

Alembic toàn cục nằm trong `database/`, giữ một chuỗi migration cho cả gateway và participants; revision được tổ chức theo service/module.
Xem [dữ liệu và migration](docs/handbook/du-lieu-va-migration.md).
Đã có [switching local](docs/services/switching/handbook/README.md): xử lý thanh toán giả, bù trừ và sổ quyết toán có nguồn,
chạy cổng 8002. [Handoff frontend](docs/handbook/backend-frontend-integration.md) mô tả phiên operator riêng và API.
Có [profile ký ingress local mặc định](docs/services/gateway/handbook/modules/ingress/profile-local-ed25519.md),
chưa có đặc tả xác thực ngân hàng thật hoặc quyết toán RTGS; gateway RECEIVED/PENDING vẫn chỉ là tiếp nhận.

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

[Cổng thành viên Next.js](frontend/README.md) nằm ngang cấp `services/`, dùng phiên đăng nhập riêng và bàn giao khóa một lần qua participants.
Escrow dev có [OpenBao Transit local](docs/services/participants/handbook/kms-local.md), giữ nguyên API tải khóa một lần; thiếu KMS/AES mặc định từ chối duyệt.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run python -m compileall -q database services
```
