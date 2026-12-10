# Kiến trúc gateway

**Trạng thái:** đã có khung service; chưa triển khai nghiệp vụ.

```text
services/gateway/
├── pyproject.toml
├── alembic.ini
├── .env.example
└── gateway/
    ├── __init__.py
    ├── core/settings.py
    └── migrations/
```

Distribution và lệnh chạy là `napas-gateway`; package import là `gateway`.
`core/settings.py` đọc `.env` tại thư mục service, không phụ thuộc thư mục chạy lệnh.
Baseline Alembic giữ revision `a10d00000001` và chưa tạo bảng nghiệp vụ.

Gateway dự kiến tiếp nhận kết nối và thông điệp từ ngân hàng, kiểm tra nguồn gửi,
chống phát lại và chuyển tiếp thông điệp. Quản lý vòng đời lệnh, chống trùng nghiệp vụ,
định tuyến và điều phối giao dịch thuộc thiết kế switching, chưa triển khai trong gateway.
Ledger, bù trừ và quyết toán thuộc các service sở hữu nghiệp vụ tương ứng.

Khi có API: route xử lý HTTP, service xử lý nghiệp vụ, repository truy cập dữ liệu;
repository không tự commit. Mỗi luồng ghi rõ đầu vào/đầu ra, lỗi và transaction
trong file riêng theo [mẫu API](templates/api-flow.md).
