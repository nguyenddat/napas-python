# Tài liệu theo service

Mỗi service có thư mục `docs/services/<ten-service>/` riêng.
Bên trong tiếp tục dùng handbook, tài liệu dữ liệu và file riêng cho từng luồng API như quy ước hiện tại.
Tài liệu nghiệp vụ toàn hệ thống, quy ước chung và workspace nằm ở cấp `docs/`.

| Service | Trạng thái | Tài liệu |
| --- | --- | --- |
| `gateway` | Đã có health, ingress validation/ghi hồ sơ và ORM; chưa xử lý thanh toán | [Handbook](gateway/handbook/README.md) |
| `participants` | Đã có hồ sơ đăng ký, phê duyệt/từ chối, thành viên và lịch sử trạng thái; chưa tích hợp HSM/gateway | [Handbook](participants/handbook/README.md) |
| `switching` | Đã có payment, bù trừ, quyết toán sổ giả và phiên operator; local SQLite, chưa RTGS | [Handbook](switching/handbook/README.md) |
