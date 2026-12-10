# Module health của participants

**Đã triển khai**, cập nhật 10/12/2026.

Module có cấu trúc phẳng `modules/health/routes.py` vì chỉ phục vụ probe, không sở hữu dữ liệu nghiệp vụ.
`GET /health` kiểm tra tiến trình; `GET /ready` kiểm tra khóa quản trị đã được cấu hình và có thể truy vấn bảng thành viên.

- [Luồng health và readiness](api-health.md).
- [Setup service](../../setup.md).

Readiness khác gateway: gateway hiện chưa kiểm tra DB, còn participants đã truy vấn DB trước khi báo sẵn sàng.
