# 4. Kiến trúc và giải pháp phân tán

## 4.1. Điểm cần phân tán

Hai ngân hàng có quyền ghi trên sổ của chính mình. Một lần chuyển tiền đi qua nhiều giao dịch cơ sở dữ liệu và nhiều lần trao đổi qua mạng. Hệ thống cần lưu tiến độ đủ để từng nơi tiếp tục công việc khi kết nối phục hồi. Trong trung tâm, việc tiếp nhận, xử lý hàng đợi và bù trừ có nhịp tải khác nhau, nên có thể chạy ở các tiến trình riêng và tăng số bản sao theo tải tương ứng.

![Các thành phần của kiến trúc và bốn luồng nghiệp vụ](../assets/diagrams/pham-vi-de-tai.svg)

*Hình 4.1. Kiến trúc tổng thể và bốn luồng nghiệp vụ.*

*Bảng 4.1. Nơi ghi dữ liệu và cơ chế phối hợp.*

| Thành phần | Dữ liệu chịu trách nhiệm | Cơ chế phối hợp |
| --- | --- | --- |
| Ngân hàng gửi | Tài khoản người gửi, khoản giữ, bút toán ghi nợ | Ký lệnh, tra cứu và xác minh chữ ký của kết quả. |
| Quản lý thành viên và cổng vào | Tư cách thành viên và khóa công khai, hồ sơ tiếp nhận | Cổng vào kiểm tra ngân hàng đang hoạt động và chữ ký, rồi lưu hồ sơ cùng mục bàn giao. |
| Chuyển mạch | Tiến độ định tuyến và kết quả của từng lệnh | Tiến trình nền nhận công việc theo thời hạn, gọi ngân hàng nhận và lưu kết quả. |
| Ngân hàng nhận | Tài khoản thụ hưởng, bút toán ghi có | Lưu ghi có và bằng chứng chống trùng trong cùng giao dịch cơ sở dữ liệu. |
| Bù trừ và quyết toán | Kỳ bù trừ, vị thế ròng, lần thử và sổ quyết toán | Đọc các lệnh đã chấp nhận theo thứ tự, chốt kỳ và xử lý kỳ theo hàng đợi. |

## 4.2. Lựa chọn cơ chế ghi và phục hồi

Với một sổ tập trung, hệ thống có thể kiểm tra và ghi hai tài khoản trong một giao dịch cơ sở dữ liệu, nhưng trung tâm sẽ phải sở hữu cả hai tài khoản. Trong mô hình mỗi ngân hàng giữ sổ riêng, hệ thống dùng xác nhận qua thông điệp. Cam kết hai pha đòi hỏi các kho tham gia phối hợp khi đi tới cam kết và có thể giữ tài nguyên trong lúc chờ bên đang gián đoạn. Thiết kế của đề tài dùng giao dịch cục bộ, khoản giữ ở bên gửi và thử lại với cùng định danh. Khoản giữ có thể kéo dài khi phản hồi không tới. Trung tâm chỉ kết luận khi nhận được đủ bằng chứng.

Hồ sơ tiếp nhận và mục bàn giao được ghi trong cùng một giao dịch PostgreSQL. Sau khi cam kết, nhiều tiến trình nền có thể lấy các mục khác nhau. Nếu một tiến trình dừng giữa chừng, mục đang giữ có thể được lấy lại khi hết hạn. Chuyển mạch lưu ý định trước khi gọi ghi có. Nếu đã ghi có mà phản hồi bị mất, ngân hàng nhận có thể trả lại kết quả đã lưu khi gặp cùng định danh. Cùng một khóa thao tác HTTP có thể phát lại kết quả của yêu cầu trước, còn mã lệnh và mã tham chiếu bảo vệ ở cấp nghiệp vụ.

## 4.3. Bù trừ và quyết toán

Khi lệnh được chấp nhận, chuyển mạch cấp số thứ tự trong cùng giao dịch lưu kết quả. Bù trừ đọc đến mốc đã chọn cho kỳ, cộng số phải trả và phải thu theo từng ngân hàng rồi tính vị thế ròng. Tổng vị thế ròng của một kỳ bằng 0. Các lệnh chưa rõ kết quả sẽ được xét ở kỳ sau khi đã có xác nhận chấp nhận.

Quyết toán xử lý kỳ đã bù trừ theo thứ tự vào hàng đợi. Hệ thống ghi lịch sử lần thử và kiểm tra nguồn của các bên phải trả trước khi ghi sổ. Nếu thiếu nguồn, số dư giữ nguyên và kỳ vẫn đứng đầu hàng đợi. Khi đủ nguồn, hệ thống ghi một tập bút toán có tổng ghi nợ bằng tổng ghi có và chuyển kỳ sang trạng thái đã quyết toán trong sổ mô phỏng.

## 4.4. Triển khai và phạm vi lỗi

Trung tâm và từng ngân hàng chạy trong các môi trường triển khai riêng. Các dịch vụ trung tâm dùng chung một cơ sở dữ liệu PostgreSQL, với trách nhiệm ghi được xác định theo từng nhóm dữ liệu. Trên Kubernetes, nginx điều phối yêu cầu HTTP, HPA điều chỉnh số bản sao theo tài nguyên và KEDA có thể điều chỉnh tiến trình nền theo hàng đợi. PostgreSQL trung tâm có một bản chính cùng hai bản dự phòng, với cam kết đồng bộ theo một xác nhận dự phòng. Khi đánh giá chịu lỗi, cần phân biệt sự cố một bản sao ứng dụng, sự cố bản chính của cơ sở dữ liệu và sự cố cả máy chủ.
