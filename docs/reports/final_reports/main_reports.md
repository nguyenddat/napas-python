# Báo cáo kết thúc học phần — Hệ thống chuyển mạch, bù trừ và quyết toán liên ngân hàng mô phỏng NAPAS

> **Trạng thái** — Đã viết chương 1 và 2. [Đọc bản PDF](bao-cao.pdf).
> Các tệp Markdown trong `contents/` là nguồn nội dung chính thức. Sau mỗi lần viết xong một chương, sửa hoặc xóa nội dung,
> xuất lại toàn bộ PDF theo thứ tự chương từ các tệp còn lại. Dàn ý này không đưa vào PDF.

| Mục | Nội dung |
| --- | --- |
| Học phần | Các hệ thống phân tán |
| Giảng viên | [cần điền] |
| Nhóm / sinh viên | [cần điền] |
| Mã nguồn nộp kèm | [cần điền] |
| Ngày nộp | [cần điền] |

## Phần đầu

- Trang bìa.
- Tóm tắt: bài toán, cách tiếp cận theo bốn luồng nghiệp vụ, kết quả chính, giới hạn.
- [Mục lục, Danh mục hình ảnh, Danh mục bảng biểu và Danh mục viết tắt](contents/phan_dau.md).

## [Chương 1. Giới thiệu đề tài](contents/chuong_1.md)

1.1. Tổng quan đề tài mô phỏng chuyển tiền liên ngân hàng.
1.2. Lý do chọn đề tài từ nhu cầu thực tế và các vấn đề bảo mật, toàn vẹn, nhất quán và phục hồi khi có sự cố.
1.3. Phạm vi đề tài gồm các bên tham gia, nghiệp vụ chuyển tiền bằng đồng Việt Nam, tình huống thử nghiệm và giới hạn mô phỏng.
1.4. Tiêu chí học tập về nghiệp vụ chuyển tiền, xử lý sự cố phân tán, bảo mật và đánh giá giải pháp bằng thực nghiệm.

## [Chương 2. Phân tích nghiệp vụ](contents/chuong_2.md)

2.1. Tác nhân tham gia, trách nhiệm và bằng chứng khi tra soát giao dịch.
2.2. Luồng chuyển tiền cơ bản từ xác nhận lệnh đến quyết toán, kèm sơ đồ tuần tự.
2.3. Ví dụ xuyên suốt: hai giao dịch ngược chiều giữa hai khách hàng và nghĩa vụ ròng giữa hai ngân hàng.
2.4. Trạng thái theo các chiều độc lập: xử lý lệnh, tài khoản gửi, tài khoản nhận, bù trừ, quyết toán.
2.5. Các vấn đề đặc thù, cách xử lý mong đợi và kết quả cần kiểm tra ở từng giai đoạn.
2.6. Chuẩn thông điệp ISO 20022 pacs.008: lý do chọn và phạm vi kiểm tra.
2.7. Quyết định mô hình: bù trừ ròng đa phương theo kỳ, quyết toán theo hàng đợi.

## Chương 3. Yêu cầu hệ thống

3.1. Yêu cầu chức năng theo nhóm năng lực nghiệp vụ, mỗi yêu cầu ghi trạng thái: đã đáp ứng, một phần, ngoài phạm vi (kèm lý do).
3.2. Yêu cầu phi chức năng: bảo mật, toàn vẹn, sẵn sàng, hiệu năng và mở rộng, vận hành, bảo trì.
3.3. Ràng buộc và giả định: cơ sở dữ liệu dùng chung, môi trường một máy, dữ liệu giả, ngày làm việc theo giờ Việt Nam.

## Chương 4. Kiến trúc và thiết kế tổng thể

4.1. Các thành phần: cổng vào, quản lý thành viên, chuyển mạch, bù trừ và quyết toán, giao diện, ngân hàng mô phỏng;
     nguyên tắc tách biệt và giao tiếp qua HTTP.
4.2. Phân lớp bên trong mỗi thành phần: giao tiếp, nghiệp vụ, truy cập dữ liệu; giao dịch và khóa ghi.
4.3. Dữ liệu: cơ sở dữ liệu dùng chung, quản lý thay đổi lược đồ, mô hình dữ liệu rút gọn.
4.4. Bảo mật: chữ ký số trên thông điệp, khóa riêng cho từng cặp thành phần, phiên đăng nhập, bảo vệ khóa riêng của thành viên.
4.5. Chống trùng hai lớp: khóa idempotency của yêu cầu HTTP và chống trùng nghiệp vụ theo mã lệnh.
4.6. Lựa chọn công nghệ và lý do.

## Chương 5. Luồng 1 — Xác thực thành viên tại cổng vào

5.1. Vòng đời thành viên: nộp hồ sơ, duyệt, nhận khóa một lần, chứng minh sở hữu khóa, kích hoạt.
5.2. Tiếp nhận lệnh có chữ ký: kiểm tra định dạng, chữ ký, chống phát lại, trạng thái thành viên, ghi nhận tiếp nhận.
5.3. Ba loại quyền tách biệt: cổng thành viên, ngân hàng gửi, vận hành trung tâm.
5.4. Giao diện cổng thành viên.
5.5. Giới hạn.

## Chương 6. Luồng 2 — Chuyển mạch

6.1. Bàn giao lệnh từ cổng vào sang chuyển mạch và thử lại có kiểm soát.
6.2. Xử lý lệnh: định tuyến, ghi có tại ngân hàng nhận, kết quả chấp nhận, từ chối, chưa rõ.
6.3. Phía ngân hàng gửi: giữ tiền trước khi gửi, gửi lại đúng lệnh cũ, chỉ trừ tiền khi có kết quả chấp nhận.
6.4. Xử lý mất phản hồi: gửi lại không tạo tác động tài chính lần hai.
6.5. Giao diện ngân hàng và giao diện vận hành.
6.6. Giới hạn.

## Chương 7. Luồng 3 — Bù trừ

7.1. Nguồn giao dịch thành công cho bù trừ.
7.2. Chốt phiên: ngày làm việc và số phiên, lệnh chưa có kết quả cuối chuyển kỳ sau; chốt thủ công và tự động.
7.3. Tính nghĩa vụ gộp và ròng; bất biến tổng vị thế bằng 0.
7.4. Báo cáo bù trừ cho từng ngân hàng.
7.5. Giới hạn.

## Chương 8. Luồng 4 — Quyết toán

8.1. Tài khoản quyết toán mô phỏng, nạp nguồn, sổ cái bút toán kép.
8.2. Quyết toán theo hàng đợi, kiểm tra nguồn, lịch sử lần thử.
8.3. Quyết toán tự động an toàn khi chạy nhiều bản sao.
8.4. Đối soát sổ.
8.5. Ví dụ xuyên suốt đi hết bốn luồng.
8.6. Giới hạn.

## Chương 9. Triển khai, mở rộng và tính sẵn sàng

9.1. Môi trường container: trung tâm và mỗi ngân hàng triển khai riêng.
9.2. Kubernetes: cân bằng tải, tự co giãn theo tải và theo hàng đợi, cập nhật không gián đoạn.
9.3. Cơ sở dữ liệu sẵn sàng cao: một bản chính, hai bản dự phòng đồng bộ, tự chuyển đổi khi sự cố.
9.4. Các thay đổi thiết kế để chạy được nhiều bản sao.
9.5. Vận hành: tác vụ định kỳ, khôi phục dữ liệu.

## Chương 10. Kiểm thử và đánh giá

10.1. Chiến lược kiểm thử nhiều tầng.
10.2. Kết quả kiểm thử đơn vị.
10.3. Kịch bản đầu-cuối theo từng luồng.
10.4. Tải và tự co giãn.
10.5. Chịu lỗi: mất cơ sở dữ liệu chính dưới tải, mất phản hồi, yêu cầu đồng thời.
10.6. Đối chiếu kết quả kiểm thử với yêu cầu hệ thống ở Chương 3 qua ma trận truy vết.
10.7. Những nội dung chưa kiểm chứng.

## Chương 11. Kết luận và hướng phát triển

11.1. Kiến thức và kỹ năng đạt được so với mục tiêu học phần ở mục 1.4.
11.2. Hạn chế.
11.3. Hướng phát triển.

## Phần cuối

- Phụ lục A — Hướng dẫn cài đặt và chạy lại kiểm thử.
- Phụ lục B — Danh mục API.
- Phụ lục C — Danh mục sơ đồ tuần tự.
- [Tài liệu tham khảo](contents/tai_lieu_tham_khao.md) theo IEEE.
