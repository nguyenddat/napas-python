# 1. BÀI TOÁN VÀ NHU CẦU PHÂN TÁN

Báo cáo trình bày ba nội dung theo yêu cầu của học phần. **Đặt vấn đề** về bài toán cần giải quyết nằm ở Phần 1, phần phân tích nghiệp vụ chi tiết của bốn luồng nằm ở Phần 2. **Bản thiết kế sản phẩm và giải thích** nằm ở Phần 3 (so sánh và lựa chọn giải pháp) và Phần 4 (thiết kế chi tiết đã cài đặt). **Kết quả đạt được theo các tiêu chí của một hệ phân tán** nằm ở mục 6.1, dựa trên các kịch bản thực nghiệm ở Phần 5.

## 1.1. Bối cảnh

Đề tài xây dựng **hệ thống mô phỏng chuyển tiền liên ngân hàng**. Hệ thống xử lý quá trình chuyển tiền từ tài khoản người gửi ở một ngân hàng đến tài khoản người nhận ở ngân hàng khác, sau đó xác định và thanh toán nghĩa vụ phát sinh giữa các ngân hàng. Một ví dụ quen thuộc tại Việt Nam là dịch vụ Chuyển nhanh NAPAS 247 bằng mã VietQR của Công ty Cổ phần Thanh toán Quốc gia Việt Nam (NAPAS). Người chuyển quét mã VietQR bằng ứng dụng ngân hàng để lấy thông tin tài khoản thụ hưởng tại một ngân hàng khác trong mạng lưới [1].

Ví dụ xuyên suốt báo cáo như sau. Đạt có tài khoản tại ngân hàng A và chuyển 500.000 đồng cho Hiếu tại ngân hàng B. Ngân hàng A kiểm tra số dư, giữ lại số tiền và gửi lệnh đã ký đến trung tâm. Trung tâm xác thực ngân hàng gửi, chuyển yêu cầu ghi có đến B và lưu kết quả để A tra cứu. Đến cuối kỳ, trung tâm tính số tiền mỗi ngân hàng phải trả hoặc được nhận. Nghĩa vụ ròng này được quyết toán trên tài khoản thanh toán của các ngân hàng.

### 1.1.1. Mô hình tổ chức

Mô hình là tình huống giả định của bài tập lớn. Hệ thống gồm bảy bên, mỗi bên là một site độc lập (Hình 1.1).

- **Trung tâm NAPAS mô phỏng** gồm cổng vào nhận lệnh, dịch vụ quản lý thành viên, dịch vụ chuyển mạch, dịch vụ bù trừ và quyết toán, cổng thông tin cho thành viên và người vận hành. Các dịch vụ chạy nhiều bản sao trên một cụm Kubernetes gọn (k3s một node) và dùng chung một cơ sở dữ liệu PostgreSQL gồm một bản chính và hai bản dự phòng.
- **Năm ngân hàng thành viên A, B, C, D, E**. Mỗi ngân hàng có máy chủ ứng dụng, PostgreSQL riêng, khách hàng và nhân viên vận hành riêng. Mỗi ngân hàng được triển khai thành một deployment Docker riêng, có mạng riêng. Dữ liệu tài khoản đều là dữ liệu giả.
- **Ngân hàng Nhà nước Việt Nam (NHNN)** quản lý tài khoản thanh toán của các ngân hàng. Hệ thống Thanh toán điện tử liên ngân hàng Quốc gia (TTLNH) do NHNN quản lý tiếp nhận kết quả bù trừ ròng [2]. Đề tài không kết nối với NHNN. Vai trò này được mô phỏng bằng một sổ quyết toán do dịch vụ quyết toán của trung tâm ghi.

![Ngân hàng A bên trái, trung tâm NAPAS mô phỏng ở giữa, ngân hàng B bên phải, NHNN mô phỏng dưới trung tâm, ba ngân hàng C, D, E ở hàng dưới, các site nối với nhau qua mạng](../assets/diagrams/mo-hinh-to-chuc-site.png)

*Hình 1.1. Mô hình tổ chức các site và đường truyền giữa các site*

Hình 1.1 đặt ngân hàng A (gửi) bên trái, trung tâm ở giữa và ngân hàng B (nhận) bên phải. Ba ngân hàng C, D, E có cấu trúc như A và B nên chỉ được vẽ thu gọn ở hàng dưới. Mũi tên nét liền là chiều ngân hàng gửi gọi vào trung tâm qua bộ cân bằng tải. Mũi tên nét đứt từ dịch vụ chuyển mạch là chiều trung tâm gọi tới ngân hàng nhận. NHNN nằm cùng cột với trung tâm và được vẽ bằng khung nét chấm vì đây không phải hệ thống được kết nối thật. Tài khoản thanh toán của các ngân hàng chỉ là một sổ quyết toán trong cơ sở dữ liệu trung tâm. Mũi tên nét đứt từ cơ sở dữ liệu trung tâm xuống NHNN thể hiện kết quả bù trừ ròng được ghi vào sổ này.

Các site chỉ gọi nhau qua HTTP trên các cổng đã công bố, giống các tổ chức kết nối qua mạng ngoài. Ngân hàng chỉ thấy cổng vào và cổng thông tin thành viên của trung tâm, cả hai đều đi qua bộ cân bằng tải. Các dịch vụ thành viên, chuyển mạch, bù trừ và quyết toán không mở ra ngoài. Theo chiều ngược lại, trung tâm chỉ gọi một địa chỉ đã khai báo của mỗi ngân hàng để tra cứu tài khoản thụ hưởng và yêu cầu ghi có.

Người dùng tại trung tâm gồm quản trị viên và nhân viên vận hành. Quản trị viên xét duyệt, kích hoạt và đình chỉ thành viên. Nhân viên vận hành theo dõi lệnh, chốt kỳ bù trừ và thực hiện quyết toán mô phỏng. Người dùng tại ngân hàng gồm khách hàng chuyển, nhận tiền và nhân viên vận hành đối chiếu báo cáo bù trừ. Đại diện của ngân hàng đăng nhập cổng thông tin thành viên của trung tâm để nhận khóa ký.

*Bảng 1.1. Nơi phát sinh và nơi sử dụng các nhóm dữ liệu chính*

| Nhóm dữ liệu | Nơi phát sinh, sửa | Nơi cần đọc | Tần suất thay đổi |
| --- | --- | --- | --- |
| Hồ sơ, trạng thái thành viên, khóa công khai | Trung tâm (quản trị viên) | Cổng vào, chuyển mạch, quyết toán; ngân hàng (danh bạ) | Thấp |
| Khóa riêng dùng để ký lệnh | Trung tâm sinh và giao một lần, sau đó chỉ ngân hàng giữ | Ngân hàng sở hữu khóa | Rất thấp |
| Tài khoản, số dư, khoản giữ của khách hàng | Ngân hàng quản lý tài khoản | Chính ngân hàng đó | Cao, liên tục |
| Lệnh chuyển tiền đi | Ngân hàng gửi | Trung tâm (qua thông điệp đã ký) | Cao |
| Biên nhận tiếp nhận lệnh | Trung tâm (cổng vào) | Chuyển mạch; ngân hàng gửi khi tra cứu | Cao |
| Kết quả chuyển mạch từng lệnh | Trung tâm, theo bằng chứng của ngân hàng nhận | Ngân hàng gửi; bù trừ | Cao |
| Bản ghi tiền đến | Ngân hàng nhận | Chính ngân hàng đó; trung tâm giữ bằng chứng | Cao |
| Kỳ bù trừ, vị thế ròng | Trung tâm (bù trừ) | Ngân hàng (chỉ phần của mình); quyết toán | Theo kỳ |
| Tài khoản quyết toán, bút toán | NHNN, được mô phỏng tại trung tâm | Người vận hành trung tâm | Theo kỳ |

Mỗi nhóm dữ liệu có đúng một nơi ghi. Không có bản ghi nào được hai site cùng sửa. Số dư khách hàng chỉ do ngân hàng ghi, còn biên nhận, kết quả và nghĩa vụ chỉ do trung tâm ghi.

## 1.2. Vì sao cần phân tán

Trong bài toán này, phân tán không phải là một lựa chọn kỹ thuật mà là đặc điểm của nghiệp vụ. Mỗi ngân hàng là một tổ chức độc lập, tự quản lý sổ tài khoản của khách hàng. Trung tâm không được trực tiếp thay đổi số dư tại ngân hàng nào. Các bên chỉ biết kết quả xử lý của nhau qua thông điệp trao đổi trên mạng. Câu hỏi cần trả lời vì vậy không phải là “có phân tán hay không” mà là “xử lý hệ quả của phân tán như thế nào”.

Chuyển tiền liên ngân hàng là nhu cầu thường ngày. Tại quầy bán hàng, người mua có thể thấy ứng dụng báo đang xử lý trong khi người bán chưa nhận được thông báo tiền vào. Người mua cần biết có nên chuyển lại hay không. Người bán cần biết đã có thể giao hàng hay chưa. Để trả lời, các ngân hàng phải xác định điều gì đã xảy ra với lệnh ban đầu.

Trong ví dụ của Đạt và Hiếu, nếu trung tâm không nhận được phản hồi từ B đúng hạn, có thể lệnh chưa đến B. Cũng có thể B đã ghi có 500.000 đồng nhưng phản hồi bị mất. Hai trường hợp có cùng biểu hiện tại trung tâm dù số dư của Hiếu khác nhau. Nếu A giải phóng khoản giữ ngay khi hết thời gian chờ, Đạt có thể chi tiếp số tiền mà Hiếu đã nhận. Nếu trung tâm gửi lại lệnh và B coi đó là giao dịch mới, Hiếu nhận tiền hai lần.

*Bảng 1.2. Sự cố phân tán và hệ quả nếu xử lý như hệ thống tập trung*

| Sự cố | Biểu hiện tại nơi phát hiện | Hệ quả nếu xử lý đơn giản | Yêu cầu rút ra |
| --- | --- | --- | --- |
| Mất phản hồi sau khi B đã ghi có | Trung tâm hết thời gian chờ | Coi là thất bại, A giải phóng khoản giữ; tổng tiền tăng sai | Phân biệt “chưa rõ” với “thất bại” |
| Gửi lại cùng một lệnh | Trung tâm hoặc B nhận lệnh lần hai | Ghi có hai lần cho Hiếu | Nhận diện lệnh qua mọi lần gửi |
| Thông điệp bị sửa, giả mạo hoặc phát lại | Cổng vào nhận lệnh “hợp lệ” về cú pháp | Chuyển tiền theo lệnh không do A lập | Xác thực nguồn gửi, toàn vẹn, chống phát lại |
| Ngân hàng nhận ngừng hoạt động | Không gọi được B | Lệnh treo hoặc bị bỏ, A không biết kết quả | Lệnh đã nhận không mất, có thử lại |
| Chốt kỳ khi còn lệnh chưa rõ | Một số lệnh chưa có kết quả cuối | Nghĩa vụ sai, lệnh bị tính hai kỳ hoặc bị bỏ sót | Mỗi giao dịch thuộc đúng một kỳ |
| Bản chính cơ sở dữ liệu trung tâm hỏng | Mọi dịch vụ trung tâm mất nơi ghi | Mất biên nhận đã trả cho ngân hàng | Nhân bản đồng bộ, tự chuyển sang bản dự phòng |
| Nhiều bản sao dịch vụ xử lý cùng lúc | Hai tiến trình cùng thấy lệnh “chưa xử lý” | Hai lần gọi ghi có, hai kỳ chứa cùng giao dịch | Khóa ghi hẹp, chống trùng bền vững |

Một khó khăn khác là bảo mật khi các bên trao đổi dữ liệu qua mạng. Trung tâm cần biết ngân hàng nào đã gửi lệnh và nội dung có bị sửa trên đường truyền hay không. Ngay cả khi chữ ký hợp lệ, một lệnh cũ vẫn có thể bị gửi lại. Bài toán giúp phân biệt việc xác thực nguồn gửi với việc ngăn phát lại thông điệp.

Bản thân trung tâm cũng cần phân tán ở mức hạ tầng. Mọi ngân hàng đi qua trung tâm, nên trung tâm phải chịu tải lớn và không được dừng khi một máy chủ ứng dụng hoặc bản chính cơ sở dữ liệu hỏng. Vì vậy các dịch vụ trung tâm chạy nhiều bản sao, còn cơ sở dữ liệu được nhân bản. Bên trong trung tâm, nhóm chọn một cơ sở dữ liệu dùng chung cho các dịch vụ thay vì mỗi dịch vụ một cơ sở dữ liệu. Lựa chọn này giữ được các ràng buộc chống trùng trong một nơi ghi duy nhất (so sánh ở Phần 3).

Bài toán phù hợp với học phần *Các hệ thống phân tán*. Qua đề tài, nhóm hướng đến các mục tiêu học tập sau.

- **Nắm vững nghiệp vụ chuyển tiền liên ngân hàng.** Mô tả đường đi của một lệnh và phân biệt chuyển mạch, bù trừ với quyết toán.
- **Phân tích kiến trúc phân tán.** Xác định dữ liệu do mỗi bên quản lý và thông tin các bên cần trao đổi.
- **Nhận diện khó khăn và đề xuất giải pháp.** Phân tích mất phản hồi, xử lý đồng thời và gửi lại lệnh để tránh ghi sổ trùng.
- **Vận dụng các phương pháp bảo mật.** Giải thích cách xác thực thành viên, bảo vệ khóa, kiểm tra toàn vẹn và chống phát lại.
- **Đánh giá giải pháp bằng thực nghiệm.** Thiết kế kịch bản gây lỗi, đối chiếu kết quả với dự đoán và chỉ ra giới hạn theo các tiêu chí của một hệ phân tán: tính trong suốt, khả năng mở rộng, tính sẵn sàng và chịu lỗi, tính nhất quán, xử lý đồng thời, bảo mật, tính mở và tính không đồng nhất.

Mục 6.1 đối chiếu kết quả đạt được với từng mục tiêu và từng tiêu chí trên.

## 1.3. Phân tán những điểm nào

### 1.3.1. Không phân tán mọi thứ

Thiết kế chỉ xử lý như bài toán phân tán ở những điểm có dữ liệu hoặc thao tác đi qua ranh giới giữa hai tiến trình. Một điểm cần xử lý khi một bên phải dựa vào kết quả của bên khác mà không thể dùng chung một giao dịch cơ sở dữ liệu với bên đó.

*Bảng 1.3. Các điểm cần phân tán và hướng giải quyết*

| Điểm cần phân tán | Vì sao | Hướng giải quyết |
| --- | --- | --- |
| Xác thực ngân hàng gửi tại cổng vào | Lệnh đến qua mạng từ tổ chức khác; trạng thái thành viên nằm ở dịch vụ khác | Ngân hàng ký số từng thông điệp; cổng vào tra cứu trạng thái và khóa hiện hành ở mỗi yêu cầu |
| Giao khóa ký cho ngân hàng | Khóa riêng phải đến đúng ngân hàng, không bị lộ | Giao một lần qua phiên đăng nhập riêng; ngân hàng ký thử thách để chứng minh sở hữu trước khi kích hoạt |
| Bàn giao lệnh từ cổng vào sang chuyển mạch | Hai dịch vụ, không có giao dịch chung | Ghi việc cần bàn giao cùng giao dịch với biên nhận (hộp thư đi); tiến trình nền nhận việc có thời hạn và thử lại |
| Ghi có tại ngân hàng nhận | Sổ thuộc tổ chức khác; có thể mất phản hồi | Một mã lệnh cố định cho mọi lần gửi; ngân hàng nhận chống trùng bền vững; lệnh chưa rõ được đối soát lại |
| Ghi nợ tại ngân hàng gửi | Phụ thuộc kết quả cuối của trung tâm và ngân hàng nhận | Giữ tiền trước khi gửi; tự tra cứu trạng thái; chỉ ghi nợ khi được chấp nhận |
| Gom giao dịch vào kỳ bù trừ | Kết quả nằm ở chuyển mạch, kỳ nằm ở dịch vụ bù trừ | Kéo giao dịch theo số thứ tự tăng liên tục; lệnh chưa rõ chuyển sang kỳ sau |
| Quyết toán kỳ | Nhiều kỳ, có thể thiếu nguồn, có thể nhiều bên cùng thao tác | Hàng đợi theo thứ tự chốt, một khóa ghi, lưu lịch sử lần thử |
| Cơ sở dữ liệu trung tâm | Mọi dịch vụ trung tâm phụ thuộc | Một bản chính, hai bản dự phòng nhân bản đồng bộ, tự chuyển đổi |
| Nhiều bản sao dịch vụ và tiến trình nền | Tải lớn, có thể tranh chấp cùng một lệnh | Dịch vụ không giữ trạng thái; khóa ghi hẹp; tự co giãn theo tải |
| Kiểm soát hạn mức và tần suất theo tài khoản gửi | Nhiều bản sao chuyển mạch cùng đếm lệnh của một tài khoản | Đếm và ghi lệnh trong cùng một giao dịch trên cơ sở dữ liệu dùng chung, khóa theo tài khoản gửi; mặc định tắt |

Các nghiệp vụ trong Bảng 1.4 không cần cơ chế phân tán riêng. Chúng chỉ diễn ra tại một site và không có bên thứ hai cùng ghi.

*Bảng 1.4. Các nghiệp vụ giữ tại một nơi*

| Nghiệp vụ | Đặt tại | Lý do |
| --- | --- | --- |
| Xét duyệt, kích hoạt, đình chỉ thành viên (quản trị viên) | Trung tâm | Một nơi cấp quyền để không có hai quyết định mâu thuẫn |
| Xác thực khách hàng, xác nhận lệnh bằng mã OTP | Ngân hàng của khách hàng | Trung tâm không tham gia quan hệ giữa ngân hàng và khách hàng |
| Kiểm tra số dư, giữ tiền | Ngân hàng gửi | Chỉ ngân hàng gửi biết số dư thật của người chuyển |
| Tính vị thế ròng của kỳ | Trung tâm (bù trừ) | Một nơi tính để tổng vị thế bằng 0 |
| Ghi sổ quyết toán mô phỏng | Trung tâm (thay cho NHNN) | Một sổ, ghi tuần tự |
| Phiên đăng nhập của người vận hành và của cổng thành viên | Trung tâm | Quyền thao tác chỉ có ý nghĩa tại trung tâm |

### 1.3.2. Bốn luồng phân tán trọng tâm

Các điểm trong Bảng 1.3 được gom thành bốn luồng nghiệp vụ. Mỗi luồng có thể đi qua nhiều dịch vụ và nhiều site. Nhóm hoàn thiện và rà soát từng luồng theo thứ tự dưới đây trước khi chuyển sang luồng tiếp theo.

1. **Xác thực thành viên tại cổng vào.** Chỉ ngân hàng đang hoạt động, đã chứng minh sở hữu khóa, mới gửi được lệnh. Lệnh bị sửa, quá hạn hoặc phát lại phải bị chặn trước khi ghi biên nhận. Trạng thái thành viên nằm ở một dịch vụ khác với cổng vào.
2. **Chuyển mạch.** Lệnh đã có biên nhận được chuyển đến ngân hàng nhận để ghi có. Ba sổ ở ba nơi (A, trung tâm, B) phải khớp nhau dù phản hồi bị mất hoặc ngân hàng nhận tạm ngừng. Khi được bật, trung tâm chặn lệnh vượt hạn mức hoặc vượt số lệnh cho phép của một tài khoản trước khi gọi ngân hàng nhận.
3. **Bù trừ.** Giao dịch đã được chấp nhận được gom thành kỳ để tính nghĩa vụ ròng. Mỗi giao dịch thuộc đúng một kỳ dù kết quả của một số lệnh đến sau thời điểm chốt.
4. **Quyết toán.** Nghĩa vụ ròng của kỳ được ghi trên sổ quyết toán mô phỏng theo thứ tự chốt. Kỳ thiếu nguồn không được ghi một phần. Nhiều người vận hành hoặc nhiều tiến trình cùng thao tác vẫn chỉ ghi sổ một lần.

![Bốn luồng phân tán: xác thực thành viên, chuyển mạch, bù trừ và quyết toán, cùng hướng đi của dữ liệu giữa trung tâm và các ngân hàng](../assets/diagrams/bon-luong-phan-tan.png)

*Hình 1.2. Bốn luồng phân tán và hướng đi của dữ liệu*

Trong Hình 1.2, mỗi luồng dùng một kiểu nét và số trong ngoặc ở đầu nhãn là số của luồng. Luồng 1 (xác thực thành viên) dùng nét liền mảnh, luồng 2 (chuyển mạch) dùng nét đứt, luồng 3 (bù trừ) dùng nét chấm và luồng 4 (quyết toán trên sổ mô phỏng NHNN) dùng nét liền đậm. Ngân hàng tra cứu trạng thái lệnh và lấy báo cáo bù trừ đều qua cổng vào, bằng yêu cầu có chữ ký. Ba ngân hàng C, D, E có thể là bên gửi hoặc bên nhận như A, B. Dữ liệu trong trung tâm đi theo một chiều, từ dịch vụ thành viên đến sổ quyết toán. Dữ liệu giữa trung tâm và ngân hàng đi theo hai chiều: ngân hàng gửi lệnh và tra cứu kết quả, còn trung tâm gửi yêu cầu ghi có và cung cấp báo cáo bù trừ. Các nghiệp vụ còn lại dùng lại cơ chế của bốn luồng. Ví dụ, tra cứu người thụ hưởng trước khi chuyển và danh bạ ngân hàng đều đi qua cổng vào bằng yêu cầu có chữ ký như luồng 1.

Phần 5 kiểm chứng thiết kế qua bốn kịch bản, đều dùng ví dụ Đạt và Hiếu. KB-01 theo dõi khoản chuyển 500.000 đồng thành công qua cả ba sổ. KB-02 làm ngân hàng B hết thời gian chờ sau khi đã ghi có, kèm phần minh họa trên giao diện ngân hàng và trang vận hành. KB-03 tăng tải đồng thời và dừng một bản sao chuyển mạch. Phần mở rộng của KB-03 cho 500 khách hàng gửi lệnh gần như cùng lúc và tắt bản chính cơ sở dữ liệu khi đang tải. KB-04 thử quy tắc chặn lệnh vượt hạn mức hoặc gửi liên tiếp. Bảng 2.11 nối các kịch bản với yêu cầu. Bù trừ và quyết toán thuộc mô hình nghiệp vụ chung nhưng chưa có kịch bản riêng trong Phần 5.

## 1.4. Yêu cầu đối với phần phân tán

### 1.4.1. Yêu cầu

Bảng 1.5 cụ thể hóa các yêu cầu đối với phần phân tán, kèm cách kiểm chứng. Mục 5.6 đối chiếu kết quả thực nghiệm với từng yêu cầu.

*Bảng 1.5. Yêu cầu đối với phần phân tán*

| Mã | Yêu cầu | Cách kiểm chứng |
| --- | --- | --- |
| YC1 | Chỉ thành viên hợp lệ được gửi lệnh | Gửi lệnh trước khi kích hoạt, khi bị đình chỉ, khi ký bằng khóa khác: bị từ chối, không phát sinh biên nhận |
| YC2 | Toàn vẹn và chống phát lại thông điệp | Sửa nội dung sau khi ký, lệch thời điểm quá 5 phút, gửi lại nguyên thông điệp đã ký: bị từ chối |
| YC3 | Gửi lại không tạo tác động thứ hai | Gửi lại hoặc gửi đồng thời cùng khóa chống trùng; đổi khóa nhưng giữ mã lệnh: một biên nhận, một lần ghi có, một lần ghi nợ |
| YC4 | Mất phản hồi không dẫn tới kết luận sai | Làm mất phản hồi sau khi B ghi có: trung tâm ghi nhận chưa rõ, khoản giữ còn nguyên, sau đối soát chỉ một lần ghi có |
| YC5 | Chỉ xác nhận sau khi ghi bền, lệnh đã nhận không bị mất | Dừng tiến trình chuyển mạch hoặc ngân hàng nhận rồi khởi động lại: lệnh đã có biên nhận vẫn được xử lý |
| YC6 | Mỗi giao dịch được chấp nhận thuộc đúng một kỳ | Chốt kỳ khi còn lệnh chưa rõ: lệnh vào kỳ sau, tổng vị thế ròng mỗi kỳ bằng 0 |
| YC7 | Quyết toán đúng thứ tự, đủ nguồn, đúng một lần | Kỳ thiếu nguồn bị từ chối và chặn kỳ sau; nhiều yêu cầu đồng thời chỉ ghi sổ một lần |
| YC8 | Phân tách quyền và phạm vi dữ liệu | Dùng phiên cổng thành viên, chữ ký ngân hàng, phiên vận hành cho thao tác thuộc quyền khác: bị từ chối; ngân hàng không đọc được báo cáo của ngân hàng khác |
| YC9 | Chịu lỗi cơ sở dữ liệu trung tâm | Dừng bản chính khi đang nhận lệnh: bản dự phòng thay thế, không mất biên nhận đã trả |
| YC10 | Mở rộng ngang mà không xử lý trùng | Tăng tải: số bản sao dịch vụ và tiến trình nền tăng, mỗi biên nhận vẫn chỉ có một kết quả chuyển mạch |
| YC11 | Truy vết và đối soát | Từ mã biên nhận lần ra kết quả chuyển mạch, kỳ bù trừ và bút toán quyết toán; đối soát sổ quyết toán cân bằng |
| YC12 | Kiểm soát hạn mức và tần suất nhất quán giữa các bản sao | Bật hạn mức mỗi lệnh và số lệnh tối đa trong một cửa sổ thời gian: lệnh vượt bị từ chối trước khi gọi ngân hàng nhận; nhiều lệnh đồng thời của cùng tài khoản không vượt ngưỡng; gửi lại cùng lệnh không chiếm thêm lượt |

### 1.4.2. Các ràng buộc dữ liệu cần giữ

Hệ thống “luôn trả lời” vẫn có thể sai số liệu. Sáu ràng buộc sau được dùng làm tiêu chí đánh giá tính đúng ở Phần 5.

1. Số dư khả dụng của khách hàng không âm. Chỉ ngân hàng quản lý tài khoản được thay đổi số dư của khách hàng mình.
2. Một lệnh, nhận diện theo ngân hàng gửi và mã thông điệp hoặc theo mã giao dịch toàn hệ thống, có tối đa một biên nhận, một kết quả chuyển mạch, một lần ghi có tại ngân hàng nhận và một lần ghi nợ tại ngân hàng gửi.
3. Biên nhận, bằng chứng xác thực, mã chống phát lại và việc cần bàn giao của một lệnh cùng được ghi hoặc cùng bị hủy.
4. Ngân hàng gửi chỉ ghi nợ khi lệnh được chấp nhận và chỉ giải phóng khoản giữ khi lệnh bị từ chối. Khi kết quả chưa rõ, khoản giữ giữ nguyên.
5. Mỗi giao dịch được chấp nhận thuộc đúng một kỳ. Trong một kỳ, tổng vị thế ròng bằng 0 và tổng phải trả bằng tổng phải nhận.
6. Mỗi kỳ được quyết toán đúng một lần, theo thứ tự chốt. Sau quyết toán, không tài khoản quyết toán nào âm và tổng ghi nợ bằng tổng ghi có.

### 1.4.3. Mức nhất quán theo từng nhóm thao tác

Theo định lý CAP [3], khi mạng bị chia cắt, hệ thống không thể vừa cho mọi bên tiếp tục thao tác vừa bảo đảm mọi bên đọc cùng một trạng thái mới nhất. Với chuyển tiền, sai số tiền nghiêm trọng hơn việc phải chờ. Vì vậy nhóm ưu tiên tính đúng cho các thao tác làm thay đổi tiền, và chấp nhận dữ liệu có thể cũ ở các thao tác chỉ đọc.

*Bảng 1.6. Mức nhất quán chọn theo nhóm thao tác*

| Nhóm thao tác | Khi có sự cố, ưu tiên | Bảo đảm |
| --- | --- | --- |
| Kiểm tra quyền ngân hàng gửi tại cổng vào | Từ chối tạm thời khi không tra cứu được dịch vụ thành viên | Đúng tại thời điểm tra cứu; không dùng bản sao cũ |
| Ghi biên nhận và chống trùng | Không xác nhận khi chưa ghi bền | Nhất quán mạnh: chỉ trả biên nhận khi bản chính và ít nhất một bản dự phòng đã ghi |
| Ghi có tại ngân hàng nhận | Lệnh ở trạng thái chưa rõ, không tự kết luận | Nhất quán cuối cùng giữa trung tâm và ngân hàng nhận, qua thử lại cùng mã lệnh |
| Ghi nợ tại ngân hàng gửi | Giữ tiền đến khi có kết quả cuối | Nhất quán cuối cùng; khoản giữ ngăn khách hàng chi vượt |
| Chốt kỳ bù trừ | Chỉ gom phần đã nhận được, phần còn lại sang kỳ sau | Ảnh chụp tại điểm chốt; kỳ không đổi sau khi chốt |
| Quyết toán | Tuần tự, mỗi thời điểm chỉ một bên ghi | Nhất quán mạnh trên sổ quyết toán mô phỏng |
| Danh bạ ngân hàng tại ngân hàng thành viên | Dùng bản đã đồng bộ gần nhất | Có thể cũ vài phút; cổng vào vẫn kiểm tra ngân hàng nhận khi nhận lệnh |

## 1.5. Các quyết định nghiệp vụ đã chốt

Trước khi chọn kiến trúc, nhóm trả lời các câu hỏi nghiệp vụ trong Bảng 1.7. Các lựa chọn được dùng trong thiết kế và trong các kịch bản kiểm chứng. Chi tiết từng lựa chọn được phân tích ở Phần 2.

*Bảng 1.7. Trả lời các câu hỏi nghiệp vụ trước khi chốt kiến trúc*

| Mã | Câu hỏi | Lựa chọn trong thiết kế |
| --- | --- | --- |
| Q01 | Dùng chuẩn thông điệp nào? | ISO 20022 pacs.008.001.08 [4]; mỗi thông điệp một giao dịch, số tiền nguyên bằng đồng Việt Nam (mục 2.2.4) |
| Q02 | Ngân hàng gửi giữ tiền hay ghi nợ trước khi gửi lệnh? | Giữ tiền. Chỉ ghi nợ khi đọc được kết quả chấp nhận từ trung tâm |
| Q03 | Cổng vào trả gì cho ngân hàng gửi? | Chỉ trả “đã tiếp nhận, chờ xử lý” sau khi ghi bền; không trả “thành công” trong cùng yêu cầu |
| Q04 | Khi nào lệnh được coi là chấp nhận? | Khi ngân hàng nhận xác nhận đã ghi có cho người thụ hưởng |
| Q05 | Hết thời gian chờ ngân hàng nhận thì sao? | Ghi nhận “chưa rõ kết quả”, thử lại cùng mã lệnh; không giải phóng tiền, không đưa vào bù trừ |
| Q06 | Quyết toán từng món hay ròng theo kỳ? | Bù trừ ròng đa phương theo kỳ (mục 2.4.4) |
| Q07 | Lệnh chưa có kết quả cuối lúc chốt kỳ? | Không vào kỳ đó; ghi nhận số lượng, số tiền và chuyển sang kỳ sau |
| Q08 | Ai xác định ngày làm việc và số phiên? | Hệ thống gán ngày theo giờ Việt Nam (UTC+7) và số phiên tăng dần trong ngày; chưa áp lịch nghỉ |
| Q09 | Kỳ thiếu nguồn quyết toán thì sao? | Từ chối cả kỳ, ghi lần thử và số thiếu; kỳ sau phải chờ (FIFO); không quyết toán một phần |
| Q10 | Khi nào thành viên được kích hoạt? | Phê duyệt chỉ tạo thành viên chưa hoạt động. Quản trị viên kích hoạt sau khi ngân hàng ký thử thách bằng khóa riêng |
| Q11 | Phạm vi lỗi phải chịu? | Hỏng một tiến trình hoặc bản chính cơ sở dữ liệu: tự chuyển đổi, không mất giao dịch đã xác nhận. Mất cả máy chủ vật lý: ngoài phạm vi vì cụm chỉ có một node |
| Q12 | Tra soát, hoàn trả, phí, ngoại tệ, hạn mức tín dụng? | Ngoài phạm vi đề tài |

Đề tài bắt đầu từ thời điểm ngân hàng gửi đã xác thực khách hàng và khách hàng đã xác nhận lệnh. Thao tác nhập thông tin hoặc quét mã VietQR nằm ngoài phạm vi. Ngoài giao dịch thành công, nhóm khảo sát mất phản hồi sau khi ghi có, gửi lại lệnh, tải đồng thời kèm sự cố một thành phần và lệnh bị chặn do vượt hạn mức hoặc tần suất, rồi đối chiếu kết quả tại trung tâm với sổ của từng ngân hàng. Thiếu nguồn quyết toán được phân tích ở Phần 2 và xử lý trong thiết kế, nhưng chưa có kịch bản riêng ở Phần 5. Kiểm soát hạn mức và tần suất chỉ gồm hai quy tắc ngưỡng mô phỏng, mặc định tắt. Đề tài không xây dựng hệ thống phòng, chống rửa tiền.

Hệ thống là mô phỏng. Hệ thống không chuyển tiền thật và không kết nối với NAPAS hay NHNN. Dữ liệu là dữ liệu giả. Quyết toán trên sổ mô phỏng không có tính cuối cùng về mặt pháp lý. Cách ký thông điệp là quy ước riêng của đề tài, chưa phải đặc tả kết nối đã được NAPAS hoặc ngân hàng phê duyệt.
