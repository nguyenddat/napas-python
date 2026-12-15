# Ghi chú soạn báo cáo cuối kỳ (nội bộ, không thuộc báo cáo)

Tài liệu cho người soạn báo cáo tại [final_reports](final_reports/main_reports.md). Báo cáo gửi giảng viên đọc,
nên **không** đưa vào báo cáo đường dẫn file, liên kết tới mã nguồn/tài liệu trong repository hay định danh code;
các liên kết nội bộ dưới đây chỉ để người soạn tra cứu tư liệu.

Đề cương hiện hành nằm trong [mục lục làm việc](final_reports/main_reports.md), theo bố cục bảy phần của báo cáo mẫu. Bốn kịch bản KB-01–KB-04 và phần mở rộng được trình bày ở Phần 5.
Các bảng dự kiến độ dài, tư liệu theo chương và tiêu chí kiểm thử ở dưới giữ cách đánh số của đề cương 11 chương trước đó để tra cứu.

## Nguồn nội dung và xuất PDF

- Soạn và sửa trực tiếp trong [contents/](final_reports/contents/). Các tệp Markdown tại đây là nguồn nội dung duy nhất của báo cáo.
- [Trang bìa](final_reports/contents/bia.md) viết bằng HTML, được dựng riêng và chèn lên đầu PDF, không đánh số trang; mục lục vẫn là trang 1.
- [Phần đầu](final_reports/contents/phan_dau.md) đặt trước Chương 1. Giữ thứ tự bốn tiêu đề cấp 1 và cập nhật bảng viết tắt khi có thuật ngữ mới.
  Khi xuất PDF, công cụ tạo mục lục từ tiêu đề, danh mục hình và bảng từ chú thích in nghiêng dạng `*Hình 1.1. …*`, `*Bảng 2.1. …*`.
  Số trang và liên kết được cập nhật theo bản in.
- [main_reports.md](final_reports/main_reports.md) quản lý đề cương và tiến độ. Không đưa đề cương hay ghi chú nội bộ vào PDF.
- Ngay sau khi hoàn thành từng chương hoặc mỗi lần sửa, xóa nội dung báo cáo, xuất lại [toàn bộ PDF](final_reports/INT1405-20261-02_BaoCaoBTL_CacHeThongPhanTan_NAPAS.pdf)
  từ các tệp Markdown còn lại theo thứ tự số chương. Kiểm tra dấu tiếng Việt, ngắt trang, hình, bảng và liên kết trước khi gửi bản mới.

- Từ gốc repository, chạy `uv run --no-project docs/reports/final_reports/xuat_pdf.py` trên máy có Microsoft Edge và phông Times New Roman.

## Định dạng báo cáo

- Dùng Times New Roman cỡ 13 pt cho văn bản, tiêu đề, chú thích, bảng và số trang.
- Dùng Consolas cỡ 12 pt, khoảng cách dòng 1,1 và nền xám nhạt cho khối mã, lệnh và trích nhật ký trong PDF.
- Căn đều hai lề (Justify) cho toàn bộ đoạn văn, kể cả đoạn có chữ in nghiêng. Thụt đầu dòng 1,27 cm và căn trái dòng cuối.
  Tiêu đề, chú thích, ô bảng và danh mục tham khảo có cách căn riêng.
- Đánh số tiêu đề theo cấp như `1.`, `2.`, `2.1.`, `2.2.`, `2.2.1.` ngay trong Markdown.
- Đặt số trang ở góc dưới bên phải, đánh liên tục trên toàn báo cáo.
- Chỉ dùng trắng đen cho sơ đồ, biểu tượng và bảng: chữ, nét và mũi tên màu đen trên nền trắng, không tô màu nền
  (kể cả xanh nhạt hay xám nhạt). Phân biệt thành phần bằng nét liền/nét đứt, độ dày nét và chữ đậm.
- Không bao giờ đưa chú thích, chú giải hay câu giải thích vào trong hình. Trên hình chỉ có nhãn thành phần ngắn và số thứ tự luồng;
  ý nghĩa ký hiệu và các luồng đánh số được giải thích trong đoạn văn hoặc chú thích *Hình N.M.* dưới hình.
- Ngoại lệ duy nhất có nền: lệnh/đoạn code (chủ yếu ở phần thực nghiệm) đặt trong khối ```…``` riêng, nền xám, chữ đơn cách cỡ 12 pt,
  giãn dòng hẹp để đỡ tốn diện tích. Chỉ đưa lệnh cần để tái hiện thực nghiệm, không đưa đường dẫn mã nguồn hay bí mật.
- Thực nghiệm kèm ảnh chụp màn hình (giao diện ngân hàng, trang vận hành, Headlamp…) làm bằng chứng.
- Trích dẫn theo IEEE bằng [1], [2], … theo thứ tự xuất hiện lần đầu trong toàn báo cáo. Khi trích lại, giữ nguyên số của nguồn.
  Gộp các nguồn theo thứ tự số vào [Tài liệu tham khảo](final_reports/contents/tai_lieu_tham_khao.md) ở cuối báo cáo, sau các phụ lục.

## Cách viết phần giới thiệu

- Mục 1.1 trả lời ngắn gọn câu hỏi “Đề tài là gì?”. Tập trung vào quá trình chuyển tiền giữa hai khách hàng ở hai ngân hàng khác nhau.
- Mục 1.2 nêu nhu cầu thực tế và lý do bài toán phù hợp với học phần *Các hệ thống phân tán*.
  Dùng tình huống cụ thể như mất phản hồi sau khi ghi có để giải thích yêu cầu bảo mật, xác thực, toàn vẹn dữ liệu,
  nhất quán giữa các sổ, chống ghi trùng và phục hồi sau sự cố.
- Mục 1.3 xác định phạm vi đề tài, các tình huống khảo sát và giới hạn của mô hình. Giữ phần phân tích nghiệp vụ chi tiết ở Chương 2.
- Mục 1.4 dùng gạch đầu dòng, mỗi ý in đậm tên mục tiêu học tập và mô tả ngắn kỹ năng cần đạt.
  Dành yêu cầu hệ thống cho Chương 3 và các tiêu chí kiểm thử cho Chương 10.

## Nguyên tắc viết

- Dùng Đạt (ngân hàng A) và Hiếu (ngân hàng B) xuyên suốt các ví dụ. Trong bảng phân tích tác nhân, ghi vai trò chung, không gắn với tên người hoặc ngân hàng cụ thể.

- Trình bày theo mạch bài toán → yêu cầu → thiết kế → hiện thực → kiểm chứng → hạn chế; mỗi khẳng định dựa trên kết quả kiểm thử hoặc nguồn bên ngoài.
- Phân biệt **đã triển khai**, **dự kiến** và **ngoài phạm vi**. Hệ thống là mô phỏng: không kết nối NAPAS/NHNN thật,
  không có tính cuối cùng của quyết toán về pháp lý, dữ liệu là dữ liệu giả.
- Số liệu (số test, tải, failover) lấy từ [checklist bằng chứng](2026-12-13-business-flow-checklist.md) và handbook;
  ghi rõ môi trường đo (một máy dev, k3s một node), không suy rộng thành năng lực production.
- Viết khái niệm bằng lời thay cho tên biến, tên bảng, tên file, mã revision; trạng thái nghiệp vụ (ACTIVE, ACCEPTED…) viết thường, không đặt trong khối code.
- Sơ đồ dùng lại nội dung PlantUML đã có trong `docs/` nhưng vẽ lại/copy vào `final_reports/assets/diagrams/`;
  ảnh từ nguồn ngoài lưu `final_reports/assets/figures/`, ghi nguồn và giấy phép trong `final_reports/assets/README.md`.
- Chỉ dùng số liệu đã kiểm tra trên trang gốc.

## Dự kiến độ dài

| Chương | Trang |
| --- | --- |
| 1 Giới thiệu | 3 (đã viết) |
| 2 Phân tích nghiệp vụ | 10 (đã viết) |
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
| 6 | [Bàn giao tự động](../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md), [ngân hàng demo](../../demo/src_bank/README.md); sơ đồ [thanh toán](../services/switching/handbook/modules/payments/sequence-thanh-toan.puml), [outbox worker](../services/gateway/handbook/modules/ingress/sequence-outbox-worker.puml), [phục hồi worker](../services/gateway/handbook/modules/ingress/sequence-phuc-hoi-worker.puml) |
| 7 | [API chốt phiên](../services/settlement/handbook/modules/clearing/api-chot-phien-bu-tru.md); sơ đồ [chốt phiên](../services/settlement/handbook/modules/clearing/sequence-chot-phien.puml), [báo cáo bù trừ](../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.puml) |
| 8 | [API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md); sơ đồ [quyết toán](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml) |
| 9 | [Docker local](../handbook/docker-local.md), [Kubernetes/nginx](../handbook/kubernetes-nginx.md), [PostgreSQL HA](../handbook/postgresql-ha.md) |
| 10 | [Kịch bản E2E](../handbook/kiem-thu-e2e.md), [checklist bằng chứng](2026-12-13-business-flow-checklist.md), [coverage sơ đồ](2026-12-13-sequence-diagrams.md), [số liệu Kubernetes](../handbook/kubernetes-nginx.md#kiểm-chứng), [failover](../handbook/postgresql-ha.md) |
| Phụ lục A | [Setup](../handbook/setup.md), [kịch bản E2E](../handbook/kiem-thu-e2e.md) |

Số liệu kiểm thử tại thời điểm lập dàn ý (HEAD 9e36a5e): unit test gateway 43, participants 53, switching 21, settlement 15,
ngân hàng demo 25, database 14; E2E luồng 1 49/49, luồng 2 23, luồng 3 26, luồng 4 45, chịu lỗi 23 kiểm tra đạt.
Chạy lại trên phiên bản chốt trước khi đưa vào chương 10.

## Tư liệu kiểm thử cho Chương 10

Các tiêu chí dưới đây là gợi ý để xây dựng ma trận kiểm thử. L1–L4 lần lượt là xác thực thành viên, chuyển mạch, bù trừ và quyết toán.

| Mã | Luồng | Điều kiện cần đạt | Cách kiểm chứng |
| --- | --- | --- | --- |
| TC-01 | L1 | Chỉ thành viên đang hoạt động và đã chứng minh quyền sở hữu khóa mới được gửi lệnh | Gửi lệnh trước và sau kích hoạt, khi bị đình chỉ và sau chấm dứt tư cách thành viên |
| TC-02 | L1 | Cổng vào từ chối lệnh giả mạo, bị sửa đổi, quá hạn hoặc phát lại | Ký sai khóa, sửa số tiền, đổi mã ngân hàng gửi, dùng thời điểm ngoài khoảng cho phép hoặc dùng lại mã chống phát lại (nonce). Kiểm tra không phát sinh hồ sơ tiếp nhận mới |
| TC-03 | L1 | Phiên cổng thành viên, chữ ký của ngân hàng và phiên vận hành có phạm vi quyền riêng | Thử dùng từng loại thông tin xác thực để thực hiện thao tác thuộc quyền khác |
| TC-04 | L2 | Lệnh được chấp nhận tạo một lần ghi nợ và một lần ghi có cùng giá trị. Lệnh bị từ chối không làm thay đổi số dư cuối cùng | Đối chiếu kết quả có chữ ký, số dư và khoản giữ của hai bên với lệnh hợp lệ và lệnh sai tài khoản nhận |
| TC-05 | L2 | Mất phản hồi không dẫn đến giải phóng tiền sớm hoặc ghi có trùng | Trì hoãn phản hồi sau khi B ghi sổ, quan sát khoản giữ tại A, khôi phục liên lạc và đếm bút toán theo mã lệnh |
| TC-06 | L3 | Mỗi giao dịch đủ điều kiện thuộc đúng một kỳ. Tổng vị thế ròng trong kỳ bằng 0 | Chốt hai kỳ liên tiếp khi có lệnh chưa rõ kết quả. So sánh danh sách mã lệnh và tính lại số phải thu, phải trả của từng thành viên |
| TC-07 | L3 | Mỗi ngân hàng chỉ đọc được báo cáo của chính mình | Lần lượt ký yêu cầu bằng khóa của A và B, kiểm tra phạm vi giao dịch trả về và thử truy cập chéo |
| TC-08 | L4 | Kỳ thiếu nguồn phải nêu số tiền thiếu, giữ nguyên số dư và chặn kỳ sau | Tạo hai kỳ, cấp thiếu nguồn cho kỳ đầu, thử quyết toán cả hai rồi bổ sung phần thiếu và thử lại |
| TC-09 | L4 | Mỗi kỳ chỉ được quyết toán một lần, các lần thử có lịch sử và tổng ghi nợ bằng tổng ghi có | Gửi đồng thời các yêu cầu cho cùng kỳ, đối chiếu người thực hiện, kết quả từng lần thử, số dư và bút toán |

### Tiêu chí phi chức năng

| Mã | Thuộc tính | Điều kiện cần đạt và cách kiểm chứng |
| --- | --- | --- |
| TC-10 | Tính lũy đẳng | Gửi đồng thời cùng yêu cầu với cùng khóa chống trùng, kiểm tra chỉ có một tác động nghiệp vụ. Đổi nội dung nhưng giữ khóa phải gây xung đột. Đổi khóa nhưng giữ mã lệnh không được tạo khoản chuyển thứ hai |
| TC-11 | Bảo mật | Kiểm tra khóa riêng được mã hóa trong thời gian chờ giao và không thể tải lần hai. Rà soát mã nguồn và mã gửi tới trình duyệt để phát hiện bí mật cấu hình bị lộ |
| TC-12 | Khả năng phục hồi | Dừng bản chính PostgreSQL khi đang nhận lệnh, đo thời gian gián đoạn và kiểm tra mọi mã tiếp nhận đã xác nhận đều còn tồn tại sau chuyển đổi |
| TC-13 | Khả năng mở rộng | Tăng tải rồi giảm tải, ghi lại số bản sao dịch vụ và tiến trình nền, thông lượng, độ dài hàng đợi và thời gian xử lý hết lệnh tồn. Kiểm tra số bản sao thay đổi theo tải và hàng đợi giảm sau đỉnh tải |
| TC-14 | Khả năng truy vết | Từ mã tiếp nhận, xác định kết quả chuyển mạch và lần theo giao dịch đã quyết toán đến kỳ bù trừ cùng các bút toán tương ứng |
| TC-15 | Khả năng bảo trì | Đối chiếu API và sơ đồ tuần tự của từng luồng với mã nguồn, kiểm tra liên kết tài liệu, định dạng và biên dịch mã |
| TC-16 | Khả năng tái lập | Cài đặt từ mã nguồn theo Phụ lục A và chạy lại các kịch bản với cùng dữ liệu đầu vào để đối chiếu kết quả nghiệp vụ |
