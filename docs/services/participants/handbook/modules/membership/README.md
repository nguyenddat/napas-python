# Module quản lý hồ sơ và thành viên

**Đã triển khai**, cập nhật 13/12/2026.

Quản trị viên tiếp nhận hồ sơ thay ngân hàng, duyệt hoặc từ chối; hồ sơ được duyệt tạo thành viên `INACTIVE`.
Phê duyệt mới sinh Ed25519, giữ escrow bằng OpenBao Transit hoặc AES tương thích để chính thành viên nhận một lần.
Thiếu cấu hình mặc định trả 503; nhánh PEM cho admin chỉ có với opt-in riêng. Xem [runbook KMS](../../kms-local.md).
Kích hoạt, tạm khóa, mở lại và chấm dứt tham gia là các thao tác riêng, luôn có lý do và lịch sử.
Kích hoạt `ACTIVE` yêu cầu thành viên đã chứng minh sở hữu khóa hiện hành; gateway đọc trạng thái/public key qua credential tra cứu riêng.

- [Luồng API](api-quan-ly-thanh-vien.md).
- [Danh bạ thành viên đang hoạt động](../../../../gateway/handbook/modules/ingress/api-danh-ba-ngan-hang.md) qua `GET /internal/v1/participants`, chỉ dành cho Switching.
- [Cổng thành viên, cấp tài khoản, giao khóa và chứng minh sở hữu khóa](api-cong-thanh-vien.md).
- [Tra cứu nội bộ cho gateway](api-tra-cuu-noi-bo.md).
- [Dữ liệu và transaction](du-lieu.md).
- [Setup service](../../setup.md).
- Biểu đồ tiền đề: [quản lý hồ sơ/khóa](sequence-quan-ly-thanh-vien.puml),
  [phiên thành viên](sequence-phien-thanh-vien.puml), [nhận khóa một lần](sequence-ban-giao-khoa.puml),
  [chứng minh sở hữu khóa](sequence-dang-ky-khoa.puml).

Chưa có cổng tự đăng ký, upload/kiểm chứng tài liệu, yêu cầu bổ sung hồ sơ, quyền theo từng sản phẩm hoặc tích hợp cấp khóa HSM.
`document_refs` chỉ lưu mã tham chiếu tài liệu do quản trị viên cung cấp, service không tải hoặc đọc tài liệu đó.
