# 3. Yêu cầu và tiêu chí đánh giá

## 3.1. Dữ liệu và trách nhiệm

Ngân hàng gửi kiểm tra số dư khả dụng và giữ tiền trước khi gửi lệnh. Ngân hàng nhận quản lý tài khoản thụ hưởng và ghi có trong giao dịch cơ sở dữ liệu của mình. Trung tâm quản lý tư cách thành viên, tiếp nhận lệnh đã ký, chuyển yêu cầu ghi có và công bố kết quả xử lý. Bộ phận bù trừ và quyết toán xác định nghĩa vụ giữa các ngân hàng dựa trên các giao dịch đã được chấp nhận. Sổ khách hàng và sổ quyết toán vì vậy phát sinh thay đổi ở các thời điểm khác nhau.

Mỗi lần gửi lại phải truy được về cùng lệnh gốc. Các phép đối chiếu dùng mã lệnh và mã tham chiếu, sau đó kiểm tra sổ ngân hàng gửi, sổ ngân hàng nhận và trạng thái chuyển mạch. Một phản hồi tiếp nhận chỉ xác nhận cổng vào đã lưu lệnh. Để ghi nợ, ngân hàng gửi cần kết quả chấp nhận có chữ ký.

## 3.2. Tiêu chí cho bốn kịch bản

*Bảng 3.1. Tiêu chí kiểm chứng theo kịch bản.*

| Mã | Tình huống | Điều phải kiểm tra |
| --- | --- | --- |
| KB-01 | Đạt chuyển 500.000 đồng từ A sang Hiếu tại B | Lệnh hợp lệ đến đúng ngân hàng. Số dư A giảm và B tăng 500.000 đồng, mỗi bên có đúng một bút toán tương ứng. |
| KB-02 | Ngân hàng B hết thời gian phản hồi | A giữ tiền khi kết quả chưa rõ. Gửi lại cùng lệnh chỉ tạo một lần ghi có. Sau khi đối chiếu, A ghi nợ nếu lệnh được chấp nhận hoặc giải phóng khoản giữ nếu bị từ chối. |
| KB-03 | Tăng tải đồng thời từ nhiều ngân hàng và dừng một bản sao chuyển mạch | Ghi nhận số yêu cầu đồng thời, số bản sao, thông lượng, độ trễ P95 và tỷ lệ thành công trước, trong và sau sự cố. Kiểm tra hồ sơ đã tiếp nhận cùng kết quả cuối. |
| KB-04 | Một tài khoản gửi liên tiếp hoặc vượt hạn mức một lệnh | Lệnh bình thường qua bước kiểm tra. Lệnh vi phạm bị chặn trước khi gọi ghi có. Gửi lại cùng lệnh không chiếm thêm lượt, kể cả khi chuyển mạch chạy nhiều bản sao. |

## 3.3. Ràng buộc khi đánh giá

Mô hình dùng đồng Việt Nam, dữ liệu giả và các ngân hàng mô phỏng có kho riêng. Các phép đo trên môi trường phát triển phụ thuộc số ngân hàng, cấu hình tài nguyên, số bản sao và cách tạo tải. Báo cáo ghi rõ phép đo dừng tại cổng tiếp nhận hay theo đến kết quả cuối ở hai ngân hàng. Tiêu chí đạt cho xử lý lỗi là tính đúng của dữ liệu và khả năng tiếp tục xử lý sau khi phục hồi. Các chỉ số thông lượng và độ trễ mô tả từng lần đo.
