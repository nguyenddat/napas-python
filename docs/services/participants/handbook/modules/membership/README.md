# Module quản lý hồ sơ và thành viên

**Đã triển khai**, cập nhật 12/12/2026.

Quản trị viên tiếp nhận hồ sơ thay ngân hàng, duyệt hoặc từ chối; hồ sơ được duyệt tạo thành viên `INACTIVE`.
Thành viên claim khóa hoặc nhận PEM từ admin trong chế độ opt-in, rồi ký challenge Ed25519 theo phiên để chứng minh sở hữu;
quản trị kích hoạt sau proof.
Ngoại lệ ACTIVE/SUSPENDED có sẵn tại `.06` được giữ riêng, không ghi proven; xem [dữ liệu](du-lieu.md).
Phê duyệt mới sinh Ed25519, giữ escrow bằng OpenBao Transit hoặc AES tương thích để chính thành viên nhận một lần.
Thiếu cấu hình mặc định trả 503; nhánh PEM cho admin chỉ có với opt-in riêng. Xem [runbook KMS](../../kms-local.md).
Kích hoạt, tạm khóa, mở lại và chấm dứt tham gia là các thao tác riêng, luôn có lý do và lịch sử.

- [Luồng API](api-quan-ly-thanh-vien.md).
- [Tra cứu trạng thái nội bộ cho gateway](api-tra-cuu-noi-bo.md).
- [Cổng thành viên, cấp tài khoản và giao khóa](api-cong-thanh-vien.md).
- [Dữ liệu và transaction](du-lieu.md).
- [Setup service](../../setup.md).

Chưa có cổng tự đăng ký, upload/kiểm chứng tài liệu, yêu cầu bổ sung hồ sơ, quyền theo từng sản phẩm hoặc tích hợp cấp khóa HSM.
`document_refs` chỉ lưu mã tham chiếu tài liệu do quản trị viên cung cấp, service không tải hoặc đọc tài liệu đó.
