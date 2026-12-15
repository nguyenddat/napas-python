# Tài liệu theo service

Mỗi service có thư mục `docs/services/<ten-service>/` riêng.
Bên trong tiếp tục dùng handbook, tài liệu dữ liệu và file riêng cho từng luồng API như quy ước hiện tại.
Tài liệu nghiệp vụ toàn hệ thống, quy ước chung và workspace nằm ở cấp `docs/`.

| Service | Trạng thái | Tài liệu |
| --- | --- | --- |
| `gateway` | Đã có health, ingress validation/ghi hồ sơ và ORM; chưa xử lý thanh toán | [Handbook](gateway/handbook/README.md) |
| `participants` | Đã có hồ sơ đăng ký, phê duyệt/từ chối, thành viên và lịch sử trạng thái; chưa tích hợp HSM/gateway | [Handbook](participants/handbook/README.md) |
| `switching` | Đã có payment, phiên operator và feed ACCEPTED cho settlement; PostgreSQL local, chưa RTGS | [Handbook](switching/handbook/README.md) |
| `settlement` | Đã có chốt phiên bù trừ (thủ công/tự động opt-in), báo cáo thành viên, quyết toán sổ giả theo FIFO kèm lịch sử lần thử (thủ công/tự động opt-in, đã duyệt gate luồng 4); chưa RTGS | [Handbook](settlement/handbook/README.md) |
