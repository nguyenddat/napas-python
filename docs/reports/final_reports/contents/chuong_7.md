# 7. Kết luận

## 7.1. Kết quả đạt được

Đề tài đã xây dựng mô hình chuyển tiền liên ngân hàng trong đó hai ngân hàng giữ sổ tài khoản riêng và trung tâm điều phối qua thông điệp có chữ ký. Mỗi trạng thái xác nhận một mốc xử lý cụ thể, từ lúc tiếp nhận đến khi lệnh được chuyển mạch, tổng hợp vào kỳ bù trừ và quyết toán. Việc lưu ý định xử lý, ghi bằng chứng tại ngân hàng nhận và đối chiếu khoản giữ tại ngân hàng gửi cho phép giải thích cách hệ thống phục hồi khi phản hồi đến muộn hoặc bị mất.

Các kịch bản thực nghiệm đánh giá hệ thống ở hai mức. Các kiểm tra nghiệp vụ đối chiếu số dư, số bút toán và nguyên nhân từ chối. Các phép thử hạ tầng theo dõi tốc độ tiếp nhận và số bản sao nhằm xác định nơi chịu tải và khoảng gián đoạn khi thành phần gặp lỗi. Quy tắc kiểm tra số tiền và tần suất minh họa một quyết định phải được thực hiện nhất quán trước khi ghi có, dù yêu cầu được nhiều tiến trình xử lý đồng thời.

## 7.2. Giới hạn và hướng phát triển

Kết quả phải được đọc cùng cấu hình và phạm vi của từng phép thử. HTTP 201 đo việc tiếp nhận lệnh. Để đánh giá năng lực xử lý chuyển tiền hoàn chỉnh, cần đo đến khi hai ngân hàng đều cập nhật sổ, qua nhiều cặp ngân hàng và dưới các mức đồng thời khác nhau. Kiểm chứng chịu lỗi trên nhiều máy vật lý cần tách riêng ảnh hưởng của tiến trình chuyển mạch, cơ sở dữ liệu và đường truyền.

Kiểm soát giao dịch bất thường trong đề tài dựa trên hai ngưỡng cấu hình. Để mở rộng thành quy trình nghiệp vụ, cần thêm quản lý phiên bản chính sách, xem xét cảnh báo và đối chiếu quyết định với dữ liệu lịch sử. Sổ quyết toán vẫn thuộc mô hình mô phỏng và dữ liệu thử nghiệm là dữ liệu giả.
