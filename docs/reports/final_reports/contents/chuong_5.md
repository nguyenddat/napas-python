# 5. Thiết kế theo bốn kịch bản

Các kịch bản dùng chung trình tự nghiệp vụ từ xác thực thành viên, chuyển mạch, bù trừ đến quyết toán. Mỗi kịch bản chọn một điểm cần quan sát và quy định dữ liệu phải giữ đúng khi giao dịch thành công, gặp lỗi, chịu tải hoặc bị chặn.

## 5.1. Chuyển tiền liên ngân hàng thành công

Kịch bản KB-01 xét Đạt tại ngân hàng A chuyển 500.000 đồng cho Hiếu tại ngân hàng B. A xác thực khách hàng, giữ tiền và ghi nợ; B kiểm tra tài khoản và ghi có; trung tâm xác thực ngân hàng gửi, định tuyến và lưu kết quả.

Hai ngân hàng đang hoạt động, tuyến đến B đã được cấu hình và phép thử không tính phí. Bộ dữ liệu thử đặt số dư ban đầu của Đạt là 1.200.000 đồng và của Hiếu là 400.000 đồng.

Đạt đăng nhập, tra cứu người nhận và xác nhận bằng OTP gắn với nội dung lệnh. A kiểm tra quyền sử dụng tài khoản, số dư khả dụng rồi giữ 500.000 đồng. Trung tâm có thể áp dụng ngưỡng theo lệnh và tần suất theo tài khoản tại bước chuyển mạch, như mô tả ở mục 5.4. B kiểm tra tài khoản nhận và trần số dư trước khi ghi có.

A ký lệnh và gửi trung tâm. Trung tâm kiểm tra chữ ký, tư cách thành viên, thông điệp và chống trùng trước khi lưu biên nhận. Sau đó, trung tâm định tuyến theo mã B. B ghi có cùng kết quả xử lý trong một giao dịch dữ liệu. Khi tra cứu được kết quả chấp nhận, A ghi nợ và kết thúc khoản giữ.

*Bảng 5.1. Số dư dự kiến của KB-01, đơn vị đồng.*

| Thời điểm | Sổ Đạt | Tiền giữ | Khả dụng Đạt | Sổ Hiếu |
| --- | ---: | ---: | ---: | ---: |
| Ban đầu | 1.200.000 | 0 | 1.200.000 | 400.000 |
| A giữ tiền | 1.200.000 | 500.000 | 700.000 | 400.000 |
| Hai bên hoàn tất | 700.000 | 0 | 700.000 | 900.000 |

Nhật ký nối lệnh gốc, biên nhận, kết quả và ghi sổ hai bên. Điều kiện thành công là một lần ghi nợ và một lần ghi có cùng 500.000 đồng, không còn tiền giữ; biên nhận tiếp nhận chưa đủ để kết luận này.

## 5.2. Xử lý giao dịch khi ngân hàng nhận hết thời gian chờ

Trong kịch bản KB-02, Đạt tại ngân hàng A chuyển tiền cho Hiếu tại ngân hàng B nhưng B không trả lời trong thời gian cho phép. Lỗi này có hai khả năng: B chưa ghi có, hoặc B đã ghi có nhưng phản hồi đến muộn. Vì vậy, hết thời gian chờ chỉ cho biết bên gọi chưa nhận được kết quả, không chứng minh giao dịch thất bại.

A giữ khoản tiền trước khi gửi và tiếp tục giữ khi chưa rõ kết quả. Trung tâm lưu ý định xử lý trước khi gọi B; khi hết thời gian chờ, trung tâm ghi nhận giao dịch đang xác minh. B chịu trách nhiệm ghi có và lưu bằng chứng trong cùng giao dịch cơ sở dữ liệu. Những lệnh chưa rõ kết quả chưa được đưa vào danh sách bù trừ.

Tiến trình nền gửi lại cùng lệnh, giữ nguyên mã giao dịch và khóa chống trùng. Nếu B chưa ghi, B xử lý lần đầu; nếu đã ghi, B trả lại bằng chứng cũ. Cùng khóa nhưng khác nội dung phải bị từ chối; đổi khóa cũng không được tạo khoản chuyển thứ hai cho cùng định danh nghiệp vụ. Đây là bảo đảm tác động tiền không lặp, không phải bảo đảm thông điệp chỉ được truyền một lần.

A tra cứu kết quả có chữ ký và chỉ chốt sau khi xác minh: chấp nhận thì trừ sổ một lần và kết thúc khoản giữ; từ chối cuối cùng thì giải phóng khoản giữ mà không trừ sổ. Hết lượt thử tự động chỉ chuyển sang xử lý vận hành, không phải căn cứ hoàn tiền. Nhật ký lưu số lần bàn giao, lỗi gần nhất, mã giao dịch và kết quả cuối để đối chiếu với sổ hai ngân hàng.

## 5.3. Kiểm thử tải và khả năng chịu lỗi

KB-03 đánh giá xử lý khi tăng tải hoặc một thành phần ngừng hoạt động. Các ngân hàng gửi lệnh độc lập, còn ghi có phụ thuộc mạng và ngân hàng nhận. Hệ thống phân tán xử lý trên nhiều bản sao, lưu lệnh chờ bền vững và phục hồi công việc gián đoạn.

Tầng tiếp nhận dùng nginx chọn bản sao ít kết nối; dịch vụ HTTP tăng bản sao theo CPU, tiến trình nền tăng theo số lệnh chờ. Công việc được nhận có thời hạn thuê; hết hạn, bản sao khác được nhận lại. Cơ chế chống trùng bảo vệ tác động nghiệp vụ khi gửi lại. PostgreSQL chỉ có một bản chính nhận ghi, đồng bộ bền vững với ít nhất một bản dự phòng trước khi xác nhận. Đánh đổi là gián đoạn ghi khi chuyển bản chính và chặn ghi nếu cả hai bản dự phòng mất liên lạc.

Phương pháp kiểm thử tách ba phép đo: tải bình thường; dừng thành phần khi còn lệnh; đối chiếu dữ liệu sau phục hồi. Thông lượng tiếp nhận tính bằng yêu cầu mỗi giây; TPS chuyển tiền phải tính theo giao dịch hoàn tất đầu-cuối. P95 là độ trễ mà 95% yêu cầu không vượt quá. Tiêu chí gồm tỷ lệ tiếp nhận thành công, hàng đợi được xử lý hết, không mất lệnh đã xác nhận và không ghi tiền trùng.

Mục tiêu hàng nghìn giao dịch đồng thời từ nhiều ngân hàng và cưỡng bức dừng riêng một bản sao chuyển mạch cần phép thử riêng. Tổng hàng chục nghìn yêu cầu trong một đợt không chứng minh mức đồng thời ấy; dừng tiến trình nền cũng khác dừng dịch vụ API chuyển mạch.

## 5.4. Kiểm soát giao dịch vượt ngưỡng và tần suất bất thường

KB-04 xét tình huống Đạt tại ngân hàng A chuyển tiền cho Hiếu tại ngân hàng B với số tiền quá lớn hoặc gửi nhiều lệnh liên tiếp. Mục tiêu là ngăn lệnh vượt quy tắc trước khi B ghi có, đồng thời tránh coi việc gửi lại một yêu cầu là hành vi chuyển tiền mới. Hệ thống đã bổ sung hai quy tắc mô phỏng: hạn mức mỗi lệnh và số lệnh tối đa trong một cửa sổ thời gian theo ngân hàng gửi kết hợp tài khoản gửi.

Trung tâm kiểm tra lệnh trùng trước, sau đó kiểm tra số tiền và tần suất trong cùng giao dịch cơ sở dữ liệu tạo hồ sơ thanh toán. Khi kiểm tra tần suất, trung tâm khóa theo tài khoản đến khi hoàn tất ghi dữ liệu; các tiến trình xử lý cùng tài khoản phải lần lượt đếm và ghi. Lệnh được phép xử lý nhưng chưa rõ kết quả vẫn chiếm lượt, kể cả lệnh đã tới B rồi bị B từ chối. Lệnh bị từ chối ngay tại trung tâm không chiếm lượt. Các tài khoản hoặc ngân hàng gửi khác có bộ đếm độc lập.

Lệnh vượt ngưỡng bị từ chối cuối cùng, lưu lý do và không gửi sang B. A chỉ giải phóng khoản giữ sau khi xác minh kết quả cuối có chữ ký; không trừ sổ khách hàng. Quy tắc áp dụng chung cho xử lý tự động và thao tác vận hành, không có quyền bỏ qua hoặc hàng chờ phê duyệt. Mỗi quy tắc mặc định tắt và có thể bật riêng; các tiến trình phải dùng cùng chính sách. Đây là phát hiện theo quy tắc trong mô hình, không phải kết luận rửa tiền hoặc hệ thống sàng lọc pháp lý.
