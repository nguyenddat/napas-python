# 6. Thực nghiệm và đánh giá

## 6.1. Môi trường và cách đối chiếu

Các thử nghiệm sử dụng tài khoản giả. Với chuyển tiền và phục hồi giao dịch, số dư, khoản giữ và lịch sử được đọc trước và sau khi thực hiện. Kết quả ở cổng vào chỉ cho biết lệnh đã được tiếp nhận. Kiểm tra kết quả cuối cần chờ chuyển mạch và đối chiếu sổ của hai ngân hàng. Các kết quả đo trước đây được ghi kèm môi trường để có thể phân biệt với lần thực nghiệm hiện tại.

Với phép thử trên Kubernetes, ghi thời điểm bắt đầu và kết thúc tạo tải, số bản sao mong muốn và sẵn sàng, cùng trạng thái của các pod. Dùng lệnh quan sát HPA liên tục trong khi phát tải và chụp trạng thái triển khai tại các mốc so sánh.

```text
kubectl -n napas get hpa -w
kubectl -n napas get deployments,pods
```

## 6.2. Chuyển tiền liên ngân hàng thành công

Ngày 15/12/2026, nhóm thực hiện khoản chuyển 500.000 đồng từ Đạt tại ngân hàng A đến Hiếu tại ngân hàng B. Các tiến trình Linux chạy trong Docker và trao đổi qua HTTP. Trung tâm và hai ngân hàng đều dùng PostgreSQL với kho thử tạm riêng. Phép thử gọi API phục vụ giao diện, dùng OTP, lệnh ký Ed25519 và bàn giao tự động.

*Bảng 6.1. Số dư và khoản giữ quan sát được ở KB-01, đơn vị đồng.*

| Thời điểm | Số dư sổ tại A | Tiền giữ tại A | Số dư sổ tại B |
| --- | ---: | ---: | ---: |
| Trước khi gửi | 1.200.000 | 0 | 400.000 |
| Sau khi A giữ tiền | 1.200.000 | 500.000 | |
| Sau khi hai bên hoàn tất | 700.000 | 0 | 900.000 |

Ở mốc giữ tiền, phép thử đọc tài khoản A và thấy số dư khả dụng 700.000 đồng. Sau khi A nhận kết quả có chữ ký, lịch sử tại A ghi đúng giao dịch đi 500.000 đồng và chỉ có một kết quả cuối. Tại B, kho tiền đến có đúng một khoản ghi có 500.000 đồng. Mã giao dịch của bản ghi tại B trùng với mã mà trung tâm trả về. Phép đo kết thúc sau chuyển mạch và đối chiếu hai sổ khách hàng.

![Trích nhật ký chuyển 500.000 đồng, số dư và mã thanh toán ở hai ngân hàng](../assets/figures/kb-01-nhat-ky.png)

*Hình 6.1. Nhật ký thực nghiệm chuyển 500.000 đồng và đối chiếu hai sổ.*

## 6.3. Xử lý giao dịch khi ngân hàng nhận hết thời gian chờ

Lần chạy ngày 15/12/2026 dùng cùng bộ số dư ban đầu và khoản chuyển 500.000 đồng như KB-01. Proxy lỗi đóng kết nối sau khi ngân hàng B đã cam kết ghi có. Trung tâm ghi trạng thái chưa rõ kết quả. Lúc này, B đã tăng lên 900.000 đồng và có một bản ghi tiền đến. A còn 1.200.000 đồng trong sổ và giữ 500.000 đồng, với số dư khả dụng 700.000 đồng.

Tiến trình chuyển mạch được khởi động lại trên cùng kho dữ liệu. Mục bàn giao hoàn tất ở lượt thứ hai và giữ nguyên mã thanh toán. B trả lại kết quả đã lưu. Sau đối chiếu, A có số dư 700.000 đồng, một kết quả cuối và hết khoản giữ. B vẫn có số dư 900.000 đồng và đúng một bản ghi tiền đến.

![Trích nhật ký mất phản hồi sau ghi có, kết quả chưa rõ và kết quả sau thử lại](../assets/figures/kb-02-nhat-ky.png)

*Hình 6.2. Nhật ký giữ tiền tại A, mất phản hồi sau ghi có tại B và thử lại cùng mã thanh toán.*

Các phép thử đã lưu trên k3s một nút còn bao gồm dừng B trước khi B xử lý, trì hoãn phản hồi 8 giây sau khi B ghi có và chuyển vào tài khoản không tồn tại. Khi B ngừng phục vụ, A giữ tiền cho tới khi B hoạt động lại và việc chuyển tiền hoàn tất. Với tài khoản nhận không tồn tại, A nhận kết quả từ chối có chữ ký, giải phóng khoản giữ và giữ nguyên số dư sổ. Phân vùng mạng dài và kết quả mâu thuẫn từ ngân hàng nhận vẫn chưa được kiểm chứng.

## 6.4. Kiểm thử tải và khả năng chịu lỗi

Ngày 15/12/2026, nhóm dựng cụm k3s một nút bằng k3d trên Docker Desktop và dùng bốn cặp ngân hàng thử tải. Bộ phát tải ký từng lệnh, duy trì tối đa 96 yêu cầu chờ phản hồi và dừng phát yêu cầu mới sau 180 giây. Nhóm cưỡng bức dừng một pod API chuyển mạch trong khi còn tải. Ngân hàng nhận của các cặp thử tải không có bộ kết nối ghi có, nên phép thử đo đến mốc tiếp nhận và bàn giao.

*Bảng 6.2. Kết quả phép thử tải và dừng pod chuyển mạch trên k3d.*

| Chỉ số | Giá trị quan sát |
| --- | --- |
| Tổng yêu cầu và thời gian kể cả chờ phản hồi cuối | 2.206 yêu cầu trong 191,6 giây |
| Số yêu cầu chờ phản hồi cao nhất phía phát tải | 96 |
| Thông lượng tiếp nhận quan sát ở phía phát tải | 11,5 yêu cầu/giây, gồm cả yêu cầu lỗi |
| Độ trễ P95 của các yêu cầu | 19.090 ms |
| Kết quả HTTP | 1.183 phản hồi 201 (53,63%), 1.021 phản hồi 503 và 2 phản hồi 504 |

Các lỗi 503 đã xuất hiện trước khi dừng pod chuyển mạch. Trong lần đo, số bản sao mong muốn của cổng vào tăng từ 7 lên 10 và số tiến trình bàn giao mong muốn tăng từ 1 lên 10. Các trạng thái sẵn sàng được quan sát riêng. Tỷ lệ 201 cho thấy hệ thống vẫn tiếp nhận được một phần lưu lượng, nhưng chưa duy trì được tiếp nhận ổn định ở mức tải này. Sau đợt tải, bộ điều hành cơ sở dữ liệu báo đang chuyển bản chính và chờ các kết nối nhận nhật ký của bản dự phòng dừng trước khi bầu bản chính mới. Phép thử có nhiều biến cố chồng nhau, vì vậy số lỗi chỉ phản ánh cả đợt.

Sau sự cố, cụm bầu được bản chính mới và cả ba bản PostgreSQL trở lại sẵn sàng. Đối chiếu 1.183 mã lệnh đã nhận HTTP 201 cho thấy mỗi mã tồn tại đúng một lần. Pod chuyển mạch cũ đã biến mất. Pod thay thế được tạo nhưng bị thu hồi khi HPA giảm số bản sao, trước khi quan sát được nó sẵn sàng. Hai bản sao chuyển mạch còn lại tiếp tục phục vụ.

![Trích lệnh quản lý bản sao, phép dừng pod và kết quả phát tải trên k3s](../assets/figures/kb-03-k3d-tai-96.png)

*Hình 6.3. Nhật ký số bản sao, thao tác dừng pod chuyển mạch và phép tải với 96 yêu cầu đồng thời.*

Để đối chiếu, nhóm dùng các lần đo đã lưu trên cụm kind bốn nút dùng chung một máy 24 CPU và phép thử chuyển bản chính PostgreSQL trên k3s. Phép tải kind dùng 48 luồng trong 240 giây, một cặp thành viên thử nghiệm và tuyến qua nginx.

*Bảng 6.3. Các phép đo tải và chịu lỗi đã ghi nhận trước đợt k3d.*

| Phép thử | Kết quả |
| --- | --- |
| Tải sau tối ưu tiến trình nền | 41.224 yêu cầu; 171,8 yêu cầu/giây; P95 716 ms; 100% HTTP 201 |
| Xử lý hàng đợi trong cùng đợt | Tồn tối đa 1.610 lệnh rồi về 0 khi vẫn đang phát tải |
| Dừng một node ứng dụng trên kind | 214 lỗi/34.784 yêu cầu, khoảng 0,62%; bản thay thế sẵn sàng sau khoảng 53 giây |
| Khởi động lại cuốn chiếu dưới tải | 37.291 yêu cầu, không ghi nhận lỗi |
| Xóa cưỡng bức pod PostgreSQL chính trên k3s | Gián đoạn ghi khoảng 23 giây; 307 lỗi 503/33.217 yêu cầu; không mất lệnh nào trong 32.910 lệnh đã nhận HTTP 201 |

HTTP 201 chỉ xác nhận tiếp nhận. Tỷ lệ này đạt 100% ở đợt tải bình thường và khoảng 99,08% ở đợt failover PostgreSQL. Chưa có TPS hoặc P95 chuyển tiền hoàn tất đầu-cuối trong các đợt này. Cân bằng tải được kiểm tra riêng với ba đích giả, mỗi đích nhận 10 yêu cầu; kết quả này xác nhận cơ chế phân phối trong phép thử nhỏ.

Node ứng dụng bị dừng trên kind chứa bốn tiến trình nền chuyển mạch, cùng các bản sao cổng vào và tra cứu thành viên. Với PostgreSQL, mỗi mã lệnh đã nhận HTTP 201 được đối chiếu trên bản chính mới để kiểm tra mất dữ liệu.

Các phép thử trên chạy trên một máy phát triển. Tải từ bốn cặp thành viên và dừng pod đã được thực hiện. Mức hàng nghìn yêu cầu đồng thời, sự cố mất máy vật lý và TPS chuyển tiền hoàn tất đầu-cuối vẫn cần kiểm chứng riêng.

## 6.5. Kiểm soát giao dịch vượt ngưỡng và tần suất bất thường

KB-04 được kiểm tra ngày 15/12/2026 theo hai cách. Kiểm thử đồng thời dùng PostgreSQL thật và thay phản hồi từ ngân hàng nhận để đếm chính xác số lần gọi ghi có. Phép thử đầu-cuối dùng hai ngân hàng mô phỏng qua HTTP để đối chiếu khoản giữ và số dư khi nhận kết quả từ chối có chữ ký.

Thực nghiệm đặt hạn mức 100 đồng: lệnh 100 đồng được chấp nhận, lệnh 101 đồng bị từ chối do vượt hạn mức. Với giới hạn một lệnh trong 60 giây, tám lệnh khác mã cùng tài khoản được gửi đồng thời. Kết quả ghi nhận một lệnh được chấp nhận, bảy lệnh bị từ chối do tần suất và chỉ một lần gọi bộ tiếp nhận ngân hàng. Gửi lại một hồ sơ trả đúng giao dịch cũ, không tạo lượt chuyển mới. Nhật ký thực nghiệm lưu mã, trạng thái và lý do của từng giao dịch để đối chiếu.

Năm kiểm thử bổ sung xác nhận việc tắt quy tắc, hết cửa sổ thời gian, tách phạm vi theo tài khoản và ngân hàng gửi, không đếm lại lệnh trùng và giữ lượt cho giao dịch chưa rõ kết quả. Cả đường gọi vận hành và tiến trình tự động đều áp dụng cùng kiểm soát. Bộ kiểm thử chuyển mạch đạt 27/27, trong đó nhóm thanh toán đạt 19/19.

Nhật ký thực nghiệm đồng thời ghi nhận các giá trị sau. Hai bộ đếm phản ánh kết quả xử lý, còn số lần gọi ghi có được đo riêng tại bộ thay thế ngân hàng nhận.

```json
{
  "concurrent_distinct_receipts": 8,
  "velocity_limit": 1,
  "window_seconds": 60,
  "counts": {"ACCEPTED": 1, "REJECTED": 7},
  "adapter_calls": 1,
  "retry_same_payment": true
}
```

Trong phép thử đầu-cuối, trung tâm đặt hạn mức 500.000 đồng và cho phép một lệnh trong 60 giây với cùng tài khoản gửi. Đạt chuyển thành công 500.000 đồng. Sau đó, lệnh 100.000 đồng bị từ chối vì vượt tần suất và lệnh 500.001 đồng bị từ chối vì vượt hạn mức. A lần lượt giữ tiền rồi giải phóng từng khoản sau khi xác minh kết quả. Sau cả hai từ chối, A vẫn có 700.000 đồng, B có 900.000 đồng và B chỉ có một bản ghi ghi có. Khi gửi lại hồ sơ bị chặn, trung tâm trả cùng mã thanh toán và cùng kết quả.

Phép thử đồng thời xác nhận tác dụng của khóa trên cơ sở dữ liệu dùng chung. Chi phí truy vấn trên dữ liệu lớn và thử nghiệm nhiều bản sao dưới tải vẫn cần được đo riêng. Phiên bản hiện tại ghi lý do từ chối từng lệnh và chưa có quy trình điều tra giao dịch đáng ngờ.
