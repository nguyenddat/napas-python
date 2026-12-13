# Gateway

Member uv `napas-gateway`, ứng dụng FastAPI/Uvicorn không đóng gói, dùng cấu trúc phẳng.
Đã có `GET /health`, `GET /ready`, `POST /v1/gateway/message` cho validation XML/header và ghi hồ sơ DB; ORM/migration dùng nền database chung.
Mặc định bắt buộc Ed25519 local, sender ACTIVE/current key qua participants và replay checks trước commit receipt.
Xem [luồng 1](../../docs/handbook/luong-1-xac-thuc-thanh-vien.md); chưa khẳng định profile ngân hàng/NAPAS thật.
`NAPAS_LOCAL_SIGNED_INGRESS=false` chỉ là opt-out demo legacy UNSIGNED không an toàn, phải đặt rõ ràng.

Chạy từ gốc repository:

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/gateway python main.py
```

HTTP server mặc định tại `http://127.0.0.1:8000`; đổi bằng `NAPAS_HOST` và `NAPAS_PORT`.

Xem [handbook gateway](../../docs/services/gateway/handbook/README.md)
và [setup](../../docs/services/gateway/handbook/setup.md).
