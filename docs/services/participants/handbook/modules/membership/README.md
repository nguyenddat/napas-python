# Module quản lý hồ sơ và thành viên

**Đã triển khai**, cập nhật 10/12/2026.

Quản trị viên tiếp nhận hồ sơ thay ngân hàng, duyệt hoặc từ chối; hồ sơ được duyệt tạo thành viên `INACTIVE`.
Kích hoạt, tạm khóa, mở lại và chấm dứt tham gia là các thao tác riêng, luôn có lý do và lịch sử.

- [Luồng API](api-quan-ly-thanh-vien.md).
- [Dữ liệu và transaction](du-lieu.md).
- [Setup service](../../setup.md).

Chưa có cổng tự đăng ký, upload/kiểm chứng tài liệu, yêu cầu bổ sung hồ sơ, quyền theo từng sản phẩm hoặc tích hợp cấp khóa HSM.
`document_refs` chỉ lưu mã tham chiếu tài liệu do quản trị viên cung cấp, service không tải hoặc đọc tài liệu đó.
