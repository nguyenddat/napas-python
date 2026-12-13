# Handbook gateway

**Đã triển khai:** member uv `services/gateway` tên `napas-gateway`, ứng dụng FastAPI/Uvicorn không đóng gói,
module health, ingress validation/ghi hồ sơ, Pydantic Settings và migration bảng `ingress_receipts`.

**Dự kiến:** gateway là cửa vào kết nối ngân hàng, tiếp nhận và kiểm tra thông điệp,
xác thực nguồn gửi, chống phát lại và chuyển tiếp tới thành phần xử lý nghiệp vụ.
Đã có API nhận và validation message. Đã lưu hồ sơ vào DB. Chưa có mTLS, rate limit, kiểm tra chữ ký hoặc kết nối broker.

| Tài liệu | Nội dung |
| --- | --- |
| [Kiến trúc](kien-truc.md) | Phạm vi và cấu trúc service |
| [Setup](setup.md) | Cấu hình, lệnh chạy và kiểm tra |
| [Hành vi API](hanh-vi-api.md) | Quy ước mô tả từng luồng |
| [Dữ liệu và migration](../../../handbook/du-lieu-va-migration.md) | Baseline và quy trình migration |
| [Mẫu luồng API](templates/api-flow.md) | Mẫu tiếp tục dùng khi có API |

## Module

| Module | Trạng thái | Tài liệu |
| --- | --- | --- |
| `health` | Đã triển khai `GET /health` và `GET /ready` | [Tổng quan](modules/health/README.md), [Luồng API](modules/health/api-health.md) |
| `ingress` | Xác thực ký local mặc định, validation, replay và ghi receipt; chưa chứng nhận rail thật | [Quyết định và phạm vi](modules/ingress/README.md), [Luồng API](modules/ingress/api-nhan-message.md), [Schema](modules/ingress/schema-pacs008.md), [So sánh phiên bản](modules/ingress/so-sanh-phien-ban-pacs008.md) |

Khi có module hoặc API, thêm tài liệu trong handbook này và cập nhật mục lục.
Áp dụng [quy ước chung](../../../handbook/quy-uoc-code.md).
