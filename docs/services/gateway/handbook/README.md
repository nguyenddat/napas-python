# Handbook gateway

**Đã triển khai:** member `services/gateway`, distribution `napas-gateway`, package `gateway`,
entrypoint mẫu, Pydantic Settings và baseline Alembic chưa tạo bảng nghiệp vụ.

**Dự kiến:** gateway là cửa vào kết nối ngân hàng, tiếp nhận và kiểm tra thông điệp,
xác thực nguồn gửi, chống phát lại và chuyển tiếp tới thành phần xử lý nghiệp vụ.
Chưa có API, mTLS, rate limit, kiểm tra chữ ký hoặc kết nối broker.

| Tài liệu | Nội dung |
| --- | --- |
| [Kiến trúc](kien-truc.md) | Phạm vi và cấu trúc service |
| [Setup](setup.md) | Cấu hình, lệnh chạy và kiểm tra |
| [Hành vi API](hanh-vi-api.md) | Quy ước mô tả từng luồng |
| [Dữ liệu và migration](du-lieu-va-migration.md) | Baseline và quy trình migration |
| [Mẫu luồng API](templates/api-flow.md) | Mẫu tiếp tục dùng khi có API |

Khi có module hoặc API, thêm tài liệu trong handbook này và cập nhật mục lục.
Áp dụng [quy ước chung](../../../handbook/quy-uoc-code.md).
