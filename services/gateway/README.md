# Gateway

Member uv đầu tiên, distribution và lệnh chạy `napas-gateway`, package Python `gateway`.
Đã có entrypoint mẫu, settings và baseline Alembic; chưa triển khai API hoặc nghiệp vụ.

Chạy từ gốc repository:

```powershell
uv sync --all-packages --locked
uv run --locked --package napas-gateway napas-gateway
```

Xem [handbook gateway](../../docs/services/gateway/handbook/README.md)
và [setup](../../docs/services/gateway/handbook/setup.md).
