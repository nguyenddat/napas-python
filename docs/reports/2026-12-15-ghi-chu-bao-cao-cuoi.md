# Ghi chú soạn báo cáo cuối kỳ (nội bộ, không thuộc báo cáo)

Tài liệu cho người soạn báo cáo tại [final_reports](final_reports/main_reports.md). Báo cáo gửi giảng viên đọc,
nên **không** đưa vào báo cáo đường dẫn file, liên kết tới mã nguồn/tài liệu trong repository hay định danh code;
các liên kết nội bộ dưới đây chỉ để người soạn tra cứu tư liệu.

## Nguyên tắc viết

- Trình bày theo mạch bài toán → yêu cầu → thiết kế → hiện thực → kiểm chứng → hạn chế; mỗi khẳng định dựa trên kết quả kiểm thử hoặc nguồn bên ngoài.
- Phân biệt **đã triển khai**, **dự kiến** và **ngoài phạm vi**. Hệ thống là mô phỏng: không kết nối NAPAS/NHNN thật,
  không có tính cuối cùng của quyết toán về pháp lý, dữ liệu là dữ liệu giả.
- Số liệu (số test, tải, failover) lấy từ [checklist bằng chứng](2026-12-13-business-flow-checklist.md) và handbook;
  ghi rõ môi trường đo (một máy dev, k3s một node), không suy rộng thành năng lực production.
- Viết khái niệm bằng lời thay cho tên biến, tên bảng, tên file, mã revision; trạng thái nghiệp vụ (ACTIVE, ACCEPTED…) viết thường, không đặt trong khối code.
- Sơ đồ dùng lại nội dung PlantUML đã có trong `docs/` nhưng vẽ lại/copy vào `final_reports/assets/diagrams/`;
  ảnh từ nguồn ngoài lưu `final_reports/assets/figures/`, ghi nguồn và giấy phép trong `final_reports/assets/README.md`.
- Trích nguồn bên ngoài bằng số [n] và danh mục tham khảo cuối chương; chỉ dùng số liệu đã kiểm tra trên trang gốc.

## Dự kiến độ dài

| Chương | Trang |
| --- | --- |
| 1 Giới thiệu | 6–7 (đã viết) |
| 2 Phân tích nghiệp vụ | 6 |
| 3 Yêu cầu | 5 |
| 4 Kiến trúc | 7 |
| 5–8 Bốn luồng | 4–5 mỗi chương |
| 9 Triển khai | 5 |
| 10 Kiểm thử | 8 |
| 11 Kết luận | 2 |

## Tư liệu theo chương

| Chương | Tư liệu trong repository |
| --- | --- |
| 1 | [Phân tích toàn cục](../business/global-interbank-payment-analysis.md), [AGENTS.md](../../AGENTS.md) (thứ tự luồng) |
| 2 | [Ba bước](../business/interbank-transfer-three-stages.md), [tác nhân](../business/interbank-transfer-actors.md), [core banking và chuẩn giao tiếp](../business/core-banking-vietnam-and-integration-standards.md), [schema pacs.008](../services/gateway/handbook/modules/ingress/schema-pacs008.md) |
| 3 | [Phân tích toàn cục mục 4, 9–11](../business/global-interbank-payment-analysis.md) |
| 4 | [Kiến trúc](../handbook/kien-truc.md), [dữ liệu và migration](../handbook/du-lieu-va-migration.md), [Idempotency-Key](../handbook/idempotency.md), [tích hợp backend–frontend](../handbook/backend-frontend-integration.md), [profile ký](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md) |
| 5 | [Handbook luồng 1](../handbook/luong-1-xac-thuc-thanh-vien.md); sơ đồ [quản lý thành viên](../services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.puml), [đăng ký khóa](../services/participants/handbook/modules/membership/sequence-dang-ky-khoa.puml), [tiếp nhận lệnh](../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml) |
| 6 | [Bàn giao tự động](../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md), [ngân hàng demo](../../src_demo/README.md); sơ đồ [thanh toán](../services/switching/handbook/modules/payments/sequence-thanh-toan.puml), [outbox worker](../services/gateway/handbook/modules/ingress/sequence-outbox-worker.puml), [phục hồi worker](../services/gateway/handbook/modules/ingress/sequence-phuc-hoi-worker.puml) |
| 7 | [API chốt phiên](../services/settlement/handbook/modules/clearing/api-chot-phien-bu-tru.md); sơ đồ [chốt phiên](../services/settlement/handbook/modules/clearing/sequence-chot-phien.puml), [báo cáo bù trừ](../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.puml) |
| 8 | [API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md); sơ đồ [quyết toán](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml) |
| 9 | [Docker local](../handbook/docker-local.md), [Kubernetes/nginx](../handbook/kubernetes-nginx.md), [PostgreSQL HA](../handbook/postgresql-ha.md) |
| 10 | [Kịch bản E2E](../handbook/kiem-thu-e2e.md), [checklist bằng chứng](2026-12-13-business-flow-checklist.md), [coverage sơ đồ](2026-12-13-sequence-diagrams.md), [số liệu Kubernetes](../handbook/kubernetes-nginx.md#kiểm-chứng), [failover](../handbook/postgresql-ha.md) |
| Phụ lục A | [Setup](../handbook/setup.md), [kịch bản E2E](../handbook/kiem-thu-e2e.md) |

Số liệu kiểm thử tại thời điểm lập dàn ý (HEAD 9e36a5e): unit test gateway 43, participants 53, switching 21, settlement 15,
ngân hàng demo 25, database 14; E2E luồng 1 49/49, luồng 2 23, luồng 3 26, luồng 4 45, chịu lỗi 23 kiểm tra đạt.
Chạy lại trên phiên bản chốt trước khi đưa vào chương 10.
