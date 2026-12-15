# Báo cáo bài tập lớn — Hệ thống chuyển mạch, bù trừ và quyết toán liên ngân hàng mô phỏng NAPAS

> **Trạng thái:** dàn ý; đã viết chương 1. Chương đã viết có liên kết tới nội dung.

| Mục | Nội dung |
| --- | --- |
| Môn học | [cần điền] |
| Giảng viên | [cần điền] |
| Nhóm / sinh viên | [cần điền] |
| Mã nguồn nộp kèm | [cần điền] |
| Ngày nộp | [cần điền] |

## Phần đầu

- Trang bìa.
- Tóm tắt: bài toán, cách tiếp cận theo bốn luồng nghiệp vụ, kết quả chính, giới hạn.
- Mục lục, danh mục hình, danh mục bảng.
- Bảng thuật ngữ và viết tắt: NAPAS, NHNN, IBPS, ISO 20022, pacs.008, MsgId, UETR, bù trừ ròng hoãn lại (DNS), RTGS,
  idempotency, nonce, HPA, KEDA, RPO, gate.

## [Chương 1. Giới thiệu đề tài](contents/chuong_1.md)

1.1. Tổng quan đề tài: bối cảnh chuyển tiền liên ngân hàng tại Việt Nam, bài toán, phạm vi, sản phẩm của đề tài.
1.2. Lý do chọn đề tài: tăng trưởng thanh toán số, bài toán đúng đắn khi có sự cố, xu hướng ISO 20022, giá trị học tập.
1.3. Tiêu chí cần đạt được: tiêu chí nghiệp vụ theo bốn luồng, tiêu chí phi chức năng, tiêu chí quy trình và bằng chứng.

## Chương 2. Phân tích nghiệp vụ

2.1. Tác nhân và ranh giới hệ thống: người chuyển/nhận, ngân hàng gửi/nhận, trung tâm, phía quyết toán, vận hành.
2.2. Ba bước nghiệp vụ: chuyển mạch, bù trừ, quyết toán; phân biệt giao dịch khách hàng và nghĩa vụ liên ngân hàng.
2.3. Ví dụ xuyên suốt: hai giao dịch ngược chiều giữa hai khách hàng và nghĩa vụ ròng giữa hai ngân hàng.
2.4. Trạng thái theo các chiều độc lập: xử lý lệnh, tài khoản gửi, tài khoản nhận, bù trừ, quyết toán.
2.5. Tình huống ngoại lệ: gửi lại, mất phản hồi, cùng mã khác nội dung, phản hồi muộn, thiếu nguồn, sự cố khi chốt kỳ.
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
10.6. Đối chiếu với tiêu chí ở mục 1.3 và ma trận truy vết yêu cầu.
10.7. Những nội dung chưa kiểm chứng.

## Chương 11. Kết luận và hướng phát triển

11.1. Kết quả đạt được so với mục tiêu.
11.2. Hạn chế.
11.3. Hướng phát triển.

## Phần cuối

- Tài liệu tham khảo.
- Phụ lục A — Hướng dẫn cài đặt và chạy lại kiểm thử.
- Phụ lục B — Danh mục API.
- Phụ lục C — Danh mục sơ đồ tuần tự.
