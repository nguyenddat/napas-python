# Kiến trúc service participants

**Đã triển khai**, cập nhật 12/12/2026.

Service sở hữu hồ sơ đăng ký thành viên, quyết định phê duyệt/từ chối, danh bạ thành viên và lịch sử trạng thái.
Phê duyệt mới sinh Ed25519, lưu public key và mã hóa private key chờ nhận một lần qua portal bằng OpenBao Transit hoặc AES tương thích.
Thiếu cấu hình mặc định từ chối duyệt; nhánh admin PEM cần opt-in riêng. Xem [hợp đồng](modules/membership/api-cong-thanh-vien.md)
và [runbook KMS local](kms-local.md); đây không phải HSM phần cứng hoặc tích hợp xác thực gateway.
Hồ sơ tiếp nhận thông điệp `ingress_receipts` tiếp tục thuộc gateway; hai loại hồ sơ có vòng đời khác nhau.
Sau claim hoặc nhận PEM qua admin opt-in, thành viên ký challenge ngẫu nhiên theo phiên để đăng ký sở hữu một lần;
admin chỉ kích hoạt khi proof khớp public key.
Revision `.06` giữ ngoại lệ cho ACTIVE/SUSPENDED cũ mà không ghi bằng chứng giả; xem [dữ liệu](modules/membership/du-lieu.md).

```text
services/participants/
├── pyproject.toml
├── main.py
├── core/                  # Cấu hình và xác thực quản trị
├── common/                # Base ORM, repository, formatter và exception của service
├── modules/
│   ├── health/routes.py
│   └── membership/
│       ├── exceptions.py
│       ├── routes/membership.py
│       ├── schemas/membership.py
│       ├── services/membership.py
│       ├── repositories/membership.py
│       └── models/membership.py
└── tests/test_membership.py
```

Route xử lý HTTP và validation; service điều phối nghiệp vụ và transaction; repository thực hiện truy vấn, không commit.
Exception module kế thừa exception chung và được chuyển thành `detail.code`/`detail.message` tại entrypoint.
Base/audit/formatter giữ quy ước của gateway nhưng nằm độc lập trong service này, không import code của gateway.
Các bản base hiện nhỏ; khi thay đổi quy ước chung cần đối chiếu cả hai service, chưa tạo package common toàn workspace.

Database vẫn dùng chung, thông qua package workspace `napas-database`. Alembic đăng ký hai metadata độc lập tại
`database/metadata.py`, không import HTTP app hoặc settings của service. Revision nằm trong `database/migrations/versions/participants/membership/`.

**Đã triển khai:** gateway tra cứu trạng thái/public key qua HTTP nội bộ, credential chuyên dụng chỉ đọc;
ngân hàng gửi phải ACTIVE và ký Ed25519 bằng khóa hiện hành, ngân hàng nhận phải ACTIVE trước ghi receipt.
Kích hoạt yêu cầu thành viên chứng minh sở hữu khóa qua cổng thành viên.
**Chưa triển khai:** đăng ký khóa ký trong KMS/HSM, xoay/thu hồi khóa có version.
Chưa có kết nối HSM, chưa quản lý quyền theo từng dịch vụ thanh toán.

Khóa quản trị chung bảo vệ toàn bộ API nghiệp vụ, kể cả danh sách và chi tiết chứa thông tin hồ sơ.
Audit xác định vai trò `participants.admin`, chưa xác định danh tính từng cán bộ. Xem [giới hạn API](modules/membership/api-quan-ly-thanh-vien.md).
