# Tài liệu napas-python

| Nhóm tài liệu | Nội dung |
| --- | --- |
| [Nghiệp vụ](business/README.md) | Tác nhân, ba bước chuyển tiền và quy tắc nghiệp vụ trước khi thiết kế triển khai |
| [Handbook chung](handbook/README.md) | Kiến trúc workspace, quy ước và setup chung |
| [Luồng 1: xác thực ngân hàng tại gateway](handbook/luong-1-xac-thuc-thanh-vien.md) | Tiền đề membership/key, chữ ký ngân hàng, replay và giới hạn local |
| [Checklist nghiệp vụ theo thứ tự](reports/2026-12-13-business-flow-checklist.md) | Gate gateway authentication → switching → clearing → settlement; bằng chứng riêng từng luồng |
| [Kiểm thử E2E](handbook/kiem-thu-e2e.md) | Kịch bản `ops/e2e/` theo bốn luồng và chịu lỗi, điều kiện chạy, tác động lên cụm dev |
| [Coverage sequence diagrams](reports/2026-12-13-sequence-diagrams.md) | Source PlantUML, SVG, render local và phần đang chờ gate |
| [Hợp đồng thanh toán local](handbook/backend-frontend-integration.md) | Switching, settlement (bù trừ, sổ quyết toán giả), trạng thái và API cho frontend |
| [Quyết toán local (luồng 4)](services/settlement/handbook/modules/settlement/api-quyet-toan.md) | Quyết toán FIFO, lịch sử lần thử, worker tự động opt-in, đối soát; đã duyệt gate 15/12/2026 |
| [Kubernetes, nginx và autoscale](handbook/kubernetes-nginx.md) | k3s dev (đo nhiều node trên kind), nginx L7, HPA/KEDA, thay đổi khóa ghi để scale và giới hạn sẵn sàng |
| [PostgreSQL HA](handbook/postgresql-ha.md) | Tầng dữ liệu dùng chung, 1 primary + 2 standby đồng bộ, failover tự động và kết quả thử dưới tải |
| [Idempotency-Key](handbook/idempotency.md) | Khóa idempotency cho mọi API ghi, lớp chống trùng nghiệp vụ MsgId/UETR, nonce chỉ chống replay |
| [Service](services/README.md) | Handbook, setup, dữ liệu, module và từng luồng API của mỗi service |
| [Ngân hàng demo](../demo/src_bank/README.md) | Ứng dụng participant giả lập, cách seed/chạy, API và giới hạn giữ tiền/chờ xử lý |
| [NHNN mô phỏng](../demo/src_NHNN/README.md) | Phạm vi dự kiến của hệ thống quyết toán độc lập |
| [Cổng thành viên](../frontend/README.md) | Frontend Next.js, đăng nhập thật, nhận khóa riêng một lần và kiểm tra Docker cô lập |
| [KMS dev](services/participants/handbook/kms-local.md) | OpenBao Transit, token hữu hạn, escrow tương thích, backup/restore và kiểm tra local |

Tài liệu mô tả code hiện có dùng trạng thái **đã triển khai**. Thiết kế chưa có code phải ghi **dự kiến**;
nội dung chưa được lựa chọn ghi **chưa quyết định**. Khi thay đổi code, cập nhật tài liệu liên quan trong cùng thay đổi.
