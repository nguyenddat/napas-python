# Kiến trúc gateway

**Trạng thái:** đã có HTTP server FastAPI/Uvicorn, health, ingress validation và ghi hồ sơ; chưa triển khai nghiệp vụ thanh toán.

```text
services/gateway/
├── pyproject.toml
├── .env.example
├── main.py
├── core/settings.py
├── common/
├── modules/
│   ├── health/routes.py
│   └── ingress/
│       ├── exceptions.py
│       ├── routes/messages.py
│       ├── schemas/
│       ├── services/messages.py
│       ├── services/validation.py
│       ├── services/local_auth.py
│       ├── services/participants.py
│       ├── services/receipts.py
│       ├── models/receipt.py
│       └── repositories/receipts.py
└── tests/
```

Project uv tên `napas-gateway`, dùng `tool.uv.package = false`; không có package `gateway` lồng bên trong.
Chạy `uv run --locked --directory services/gateway python main.py` từ gốc workspace.
`main.py` tạo FastAPI, gắn router health/ingress và chạy Uvicorn khi được gọi trực tiếp.
Router nằm trong `modules/health/routes.py`; chưa cần lớp service/repository cho probe không có nghiệp vụ hoặc dữ liệu.
Đây là ngoại lệ chỉ dành cho module `health`, không phải mẫu tổ chức cho các module nghiệp vụ khác.
`core/settings.py` đọc `.env` tại thư mục service, không phụ thuộc thư mục chạy lệnh.
Alembic toàn cục nằm tại `database/` cùng cấp `services/`, giữ baseline `a10d00000001`; gateway không còn chứa migration.
Ingress đã có [route nhận và validation message](modules/ingress/api-nhan-message.md), schema header/response và parser theo XSD V08.
Đã có `models/receipt.py`, `repositories/receipts.py`, `services/receipts.py`.
Validation và transaction DB chạy trong thread pool; service sở hữu commit/rollback, repository chỉ flush.
`services/messages.py` điều phối validation → xác thực ký local → kiểm tra thành viên → ghi receipt.
Client HTTP đồng bộ trong `services/participants.py` (chạy trong thread pool) tra cứu trạng thái/public key trước khi mở transaction receipt;
deadline tổng, response giới hạn và credential chỉ đọc riêng, không dùng admin key; chỉ thử lại khi chưa kết nối được (tối đa 3 lượt trong deadline).
`services/local_auth.py` dùng public key tra cứu được để xác thực chữ ký ngân hàng gửi; trạng thái được đánh giá tại thời điểm lookup.
Base model/audit/repository, formatter và các nhóm app exception nằm trong `services/gateway/common/`; shared engine trong `database/` đọc cấu hình DB toàn cục.
Model dùng đường dẫn import đầy đủ theo source workspace để metadata thống nhất giữa API và Alembic.

Gateway dự kiến tiếp nhận kết nối và thông điệp từ ngân hàng, kiểm tra nguồn gửi,
chống phát lại và chuyển tiếp thông điệp. Quản lý vòng đời lệnh, chống trùng nghiệp vụ,
định tuyến và điều phối giao dịch thuộc thiết kế switching, chưa triển khai trong gateway.
Ledger, bù trừ và quyết toán thuộc các service sở hữu nghiệp vụ tương ứng.

Khi có API: route xử lý HTTP, service xử lý nghiệp vụ, repository truy cập dữ liệu;
repository không tự commit. Mỗi luồng ghi rõ đầu vào/đầu ra, lỗi và transaction
trong file riêng theo [mẫu API](templates/api-flow.md).

## Cấu trúc bên trong module

Riêng health dùng một file `routes.py` trực tiếp trong module vì chỉ trả trạng thái tiến trình.
Các module nghiệp vụ khác phân lớp theo trách nhiệm:

| Thành phần | Trách nhiệm |
| --- | --- |
| `routes/` | Đọc request, gọi nghiệp vụ và tạo HTTP response |
| `schemas/` | Cấu trúc và ràng buộc dữ liệu vào/ra |
| `services/` | Quy tắc và điều phối nghiệp vụ |
| `repositories/` | Truy cập dữ liệu; không tự commit |
| `models/` | Mô hình lưu trữ khi module sở hữu dữ liệu |

Chỉ tạo thành phần khi có code thực sự cần dùng; module không có HTTP hoặc lưu trữ không cần lớp tương ứng.
Vị trí `core/`, `modules/` trực tiếp dưới thư mục service chỉ là cách bố trí cấp service,
không thay thế cách phân lớp bên trong module.
