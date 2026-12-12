# Tài liệu theo service

Mỗi service có thư mục `docs/services/<ten-service>/` riêng.
Bên trong tiếp tục dùng handbook, tài liệu dữ liệu và file riêng cho từng luồng API như quy ước hiện tại.
Tài liệu nghiệp vụ toàn hệ thống, quy ước chung và workspace nằm ở cấp `docs/`.

| Service | Trạng thái | Tài liệu |
| --- | --- | --- |
| `gateway` | Đã có health, ingress validation/ghi hồ sơ và ORM; chưa xử lý thanh toán | [Handbook](gateway/handbook/README.md) |
| `participants` | Đã có hồ sơ đăng ký, phê duyệt/từ chối, thành viên và lịch sử trạng thái; chưa tích hợp HSM/gateway | [Handbook](participants/handbook/README.md) |
| `hsm` | Dự kiến, chưa có code | [Handbook](hsm/handbook/README.md) |
| `auth` | Dự kiến, chưa có code | [Handbook](auth/handbook/README.md) |
| `switch` | Dự kiến, chưa có code | [Handbook](switch/handbook/README.md) |
| `ledger` | Dự kiến, chưa có code | [Handbook](ledger/handbook/README.md) |
| `clearing` | Dự kiến, chưa có code | [Handbook](clearing/handbook/README.md) |
| `settlement` | Dự kiến, chưa có code | [Handbook](settlement/handbook/README.md) |
| `simulator` | Dự kiến, chưa có code; chỉ dùng khi chạy thử | [Handbook](simulator/handbook/README.md) |

Cách chia 3 pipeline (gateway – switching, bù trừ, quyết toán) thành các service: xem [tổng quan pipeline](tong-quan-pipeline.md).
Service dự kiến mới chỉ có một trang handbook; khi bắt đầu viết code, bổ sung kiến trúc, setup, module, dữ liệu và luồng API như gateway/participants.
