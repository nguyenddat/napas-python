# Báo cáo thiết kế hệ thống phân tán — Chuyển tiền liên ngân hàng mô phỏng NAPAS

[Bản PDF](bao-cao.pdf) lấy nội dung từ các tệp Markdown trong thư mục [contents](contents/). Bố cục dựa trên mẫu Báo cáo thiết kế hệ thống phân tán, với phần thiết kế và phần đối chiếu bằng chứng thực nghiệm.

| Mục | Nội dung |
| --- | --- |
| Học phần | Các hệ thống phân tán |
| Giảng viên | [cần điền] |
| Nhóm / sinh viên | [cần điền] |
| Ngày nộp | [cần điền] |

## Cấu trúc nội dung

| Phần | Nội dung |
| --- | --- |
| [Phần đầu](contents/phan_dau.md) | Mục lục, danh mục hình, bảng và từ viết tắt |
| [1. Giới thiệu đề tài](contents/chuong_1.md) | Bối cảnh, lý do phân tán, phạm vi và mục tiêu học tập |
| [2. Phân tích nghiệp vụ](contents/chuong_2.md) | Trách nhiệm, dữ liệu, thứ tự bốn luồng và các bất biến về tiền |
| [3. Yêu cầu và tiêu chí đánh giá](contents/chuong_3.md) | Dữ liệu cần đối chiếu và tiêu chí đạt cho từng kịch bản |
| [4. Kiến trúc và giải pháp phân tán](contents/chuong_4.md) | Điểm cần phân tán, lựa chọn cơ chế ghi, phục hồi, triển khai |
| [5. Thiết kế theo bốn kịch bản](contents/chuong_5.md) | Chuyển 500.000 đồng, mất phản hồi, tải và chịu lỗi, giao dịch bất thường |
| [6. Thực nghiệm và đánh giá](contents/chuong_6.md) | Môi trường, cách gây lỗi, số liệu và bằng chứng theo bốn kịch bản |
| [7. Kết luận](contents/chuong_7.md) | Kết quả, giới hạn và hướng phát triển |
| [Tài liệu tham khảo](contents/tai_lieu_tham_khao.md) | Danh mục nguồn theo IEEE |

Ghi rõ tài khoản và số liệu minh họa, kết quả chạy thật, môi trường đo và các tiêu chí còn thiếu bằng chứng. Bốn kịch bản thực nghiệm bao quát các điểm cần khảo sát trong hệ thống. Thứ tự xử lý nghiệp vụ vẫn là xác thực thành viên, chuyển mạch, bù trừ và quyết toán.

Xuất lại toàn bộ PDF sau khi sửa nội dung. Xem [ghi chú soạn báo cáo](../2026-12-15-ghi-chu-bao-cao-cuoi.md) và [nguồn hình](assets/README.md).
