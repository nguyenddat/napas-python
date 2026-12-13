# Gateway

Member uv `napas-gateway`, ứng dụng FastAPI/Uvicorn không đóng gói, dùng cấu trúc phẳng.
Đã có `GET /health`, `GET /ready`, `POST /v1/gateway/message` cho validation XML/header và ghi hồ sơ DB; ORM/migration dùng nền database chung.
Ingress chỉ ghi receipt khi mã debtor/creditor của mọi giao dịch khớp profile và tra cứu ACTIVE qua participants;
phải cấu hình URL/credential lookup riêng. Không xác thực chữ ký hoặc báo thanh toán thành công.
Chưa xác thực nguồn gửi hoặc xử lý thanh toán.

Chạy từ gốc repository:

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/gateway python main.py
```

HTTP server mặc định tại `http://127.0.0.1:8000`; đổi bằng `NAPAS_HOST` và `NAPAS_PORT`.

Xem [handbook gateway](../../docs/services/gateway/handbook/README.md)
và [setup](../../docs/services/gateway/handbook/setup.md).
