# 1. Giới thiệu đề tài

## 1.1. Tổng quan đề tài

Đề tài tập trung vào việc xây dựng **hệ thống mô phỏng chuyển tiền liên ngân hàng**. Nhóm tìm hiểu cách hai ngân hàng và một trung tâm chuyển mạch phối hợp để chuyển tiền từ tài khoản của người gửi đến tài khoản của người nhận, sau đó xác định và thanh toán các nghĩa vụ phát sinh giữa hai ngân hàng.

Một ví dụ quen thuộc tại Việt Nam là dịch vụ Chuyển nhanh NAPAS 247 bằng mã VietQR của Công ty Cổ phần Thanh toán Quốc gia Việt Nam (NAPAS). Người chuyển có thể quét mã VietQR bằng ứng dụng ngân hàng để lấy thông tin tài khoản thụ hưởng tại một ngân hàng khác trong mạng lưới [1].

![Khách tham quan gian hàng NAPAS tại Lễ hội Không tiền mặt năm 2025](../assets/figures/napas-ting-ting-day-2025.jpeg)

*Hình 1.1. Gian hàng NAPAS tại Lễ hội Không tiền mặt – Ting Ting Day 2025 [2].*

Trong phạm vi đề tài, nhóm tập trung vào quá trình xử lý diễn ra sau khi khách hàng xác nhận chuyển tiền. Giả sử Đạt có tài khoản tại ngân hàng A và muốn chuyển 500.000 đồng cho Hiếu tại ngân hàng B. Ngân hàng A kiểm tra số dư khả dụng, giữ lại số tiền tương ứng và gửi lệnh đã ký đến trung tâm. Trung tâm xác thực ngân hàng gửi, xác định ngân hàng nhận và chuyển yêu cầu ghi có đến B.

Khi B xác nhận đã ghi có cho Hiếu, trung tâm lưu kết quả để A tra cứu và ghi nợ tài khoản của Đạt. Đến cuối kỳ, hệ thống tổng hợp các giao dịch đã được chấp nhận theo cả hai chiều, tính số tiền mỗi ngân hàng phải trả hoặc được nhận và ghi sổ quyết toán.

## 1.2. Lý do chọn đề tài

Chuyển tiền liên ngân hàng là một nhu cầu thường gặp khi mua hàng, thanh toán dịch vụ hoặc gửi tiền cho người thân. Tại quầy bán hàng, người mua có thể thấy ứng dụng báo đang xử lý trong khi người bán chưa nhận được thông báo tiền vào tài khoản. Người mua cần biết có nên chuyển lại hay tiếp tục chờ. Người bán cần biết đã có thể giao hàng hay chưa. Để trả lời hai câu hỏi này, các ngân hàng phải xác định được điều gì đã xảy ra với lệnh ban đầu.

Tình huống trên phù hợp với học phần *Các hệ thống phân tán* vì mỗi ngân hàng quản lý sổ tài khoản riêng và chỉ biết kết quả xử lý của bên kia qua các thông điệp trao đổi trên mạng. Trong ví dụ của Đạt và Hiếu, nếu trung tâm không nhận được phản hồi đúng hạn, có thể lệnh chưa đến B, cũng có thể B đã ghi có 500.000 đồng nhưng phản hồi bị mất. Hai trường hợp có cùng biểu hiện tại trung tâm dù số dư của Hiếu khác nhau.

Nếu A giải phóng khoản tiền đang giữ ngay khi hết thời gian chờ, Đạt có thể chi tiếp số tiền mà Hiếu đã nhận. Nếu trung tâm gửi lại lệnh và B coi đó là giao dịch mới, Hiếu có thể nhận tiền hai lần. Qua tình huống này, nhóm có thể nghiên cứu cách nhận diện một lệnh qua nhiều lần gửi, lưu kết quả xử lý và đối chiếu dữ liệu giữa các bên khi kết nối được khôi phục.

Một khó khăn khác là bảo mật khi các thành phần trao đổi dữ liệu qua mạng. Trung tâm cần xác định ngân hàng nào đã gửi lệnh, số tiền và tài khoản thụ hưởng có bị sửa đổi trên đường truyền hay không. Ngay cả khi chữ ký hợp lệ, một lệnh cũ vẫn có thể bị gửi lại. Bài toán này giúp nhóm tìm hiểu vai trò của chữ ký số, cách quản lý khóa và sự khác nhau giữa việc xác thực nguồn gửi với việc ngăn phát lại thông điệp.

Cuối cùng, mô hình chuyển tiền cho phép nhóm kiểm chứng các quyết định thiết kế bằng dữ liệu cụ thể. Khi chủ động làm mất phản hồi hoặc gửi đồng thời nhiều yêu cầu, nhóm có thể kiểm tra số dư, khoản tiền đang giữ và số lần ghi sổ tại từng ngân hàng. Qua đó, nhóm có cơ sở để đánh giá cách hệ thống xử lý sự cố và giải thích những sai lệch quan sát được.

## 1.3. Phạm vi đề tài

Đề tài khảo sát giao dịch chuyển tiền bằng đồng Việt Nam giữa hai ngân hàng trong nước. Nhóm bắt đầu từ thời điểm ngân hàng gửi đã xác thực khách hàng và khách hàng đã xác nhận lệnh. Các thao tác nhập thông tin hoặc quét mã VietQR nằm ngoài phạm vi nghiên cứu.

Mỗi ngân hàng quản lý sổ tài khoản khách hàng riêng. Trung tâm xử lý bốn luồng nghiệp vụ gồm xác thực ngân hàng gửi, chuyển mạch từng lệnh, bù trừ theo kỳ và quyết toán nghĩa vụ ròng giữa các ngân hàng.

Báo cáo tổ chức thiết kế và thực nghiệm theo bốn kịch bản. Kịch bản thứ nhất theo dõi khoản chuyển 500.000 đồng từ Đạt đến Hiếu. Kịch bản thứ hai làm gián đoạn phản hồi của ngân hàng nhận. Kịch bản thứ ba đánh giá thông lượng, độ trễ và khả năng phục hồi khi tăng tải hoặc mất một bản sao xử lý. Kịch bản thứ tư thử các quy tắc phát hiện giao dịch vượt hạn mức hoặc gửi liên tiếp. Các bước bù trừ và quyết toán thuộc mô hình nghiệp vụ chung của hệ thống.

Thử nghiệm sử dụng dữ liệu giả và sổ quyết toán mô phỏng, không xét phí hay ngoại tệ. Hệ thống không chuyển tiền thật và không kết nối với NAPAS hay Ngân hàng Nhà nước.

## 1.4. Tiêu chí cần đạt được

Sau khi thực hiện đề tài, nhóm hướng đến các mục tiêu học tập sau đây.

- **Nắm vững nghiệp vụ chuyển tiền liên ngân hàng.** Mô tả đường đi của một lệnh và phân biệt chuyển mạch, bù trừ với quyết toán.
- **Phân tích kiến trúc phân tán.** Xác định trách nhiệm, dữ liệu do mỗi bên quản lý và thông tin các bên cần trao đổi.
- **Nhận diện khó khăn và đề xuất giải pháp.** Phân tích tình huống mất phản hồi, xử lý đồng thời và gửi lại lệnh để lựa chọn cách phòng tránh ghi sổ trùng.
- **Vận dụng các phương pháp bảo mật.** Giải thích cách xác thực thành viên, bảo vệ khóa, kiểm tra tính toàn vẹn và ngăn phát lại thông điệp.
- **Đánh giá giải pháp bằng thực nghiệm.** Thiết kế kịch bản gây lỗi, đối chiếu kết quả với dự đoán và chỉ ra giới hạn của phương án đã chọn.
