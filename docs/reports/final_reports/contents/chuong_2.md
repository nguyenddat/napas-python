# 2. Phân tích nghiệp vụ

Đạt có tài khoản tại ngân hàng A và muốn chuyển 500.000 đồng cho Hiếu tại ngân hàng B. Khi Đạt hỏi “Tiền đã đến chưa?”, nhân viên ngân hàng A nhìn thấy một khoản tiền đang được giữ và một biên nhận từ trung tâm. Hai thông tin này cho biết A đã dành tiền cho giao dịch và trung tâm đã tiếp nhận lệnh. Để trả lời Đạt, ngân hàng còn cần biết B đã xử lý yêu cầu ghi có như thế nào.

Chương này phân tích cùng một giao dịch từ ba góc nhìn. Khách hàng quan tâm đến số tiền có thể sử dụng. Mỗi ngân hàng chịu trách nhiệm về các bút toán trên sổ của mình. Trung tâm cần theo dõi kết quả từng lệnh để xác định nghĩa vụ giữa các ngân hàng khi kết thúc kỳ.

## 2.1. Tác nhân và ranh giới hệ thống

Hình 2.1 mô tả một giao dịch từ Đạt đến Hiếu qua ba hệ thống độc lập. Đạt xác nhận lệnh với ngân hàng A, còn Hiếu tra cứu tiền đến tại ngân hàng B. Hai ngân hàng trao đổi lệnh và kết quả qua trung tâm mô phỏng NAPAS.

![Đạt gửi lệnh tại ngân hàng A, trung tâm chuyển lệnh đến ngân hàng B và Hiếu kiểm tra tiền đến](../assets/diagrams/tac-nhan-chuyen-tien.png)

*Hình 2.1. Các tác nhân trong giao dịch chuyển tiền liên ngân hàng*

Các mũi tên ngang biểu diễn thông tin trao đổi giữa các bên. Mỗi ngân hàng tự ghi sổ cho khách hàng của mình. Sổ quyết toán tại trung tâm ghi nhận việc thanh toán nghĩa vụ ròng giữa các ngân hàng sau khi chốt kỳ.

### 2.1.1. Khách hàng và ngân hàng thành viên

Đạt và Hiếu sử dụng dịch vụ của hai ngân hàng khác nhau. Đạt có quyền yêu cầu A chuyển tiền từ tài khoản của mình. Hiếu có thể kiểm tra tiền đến tại B mà không cần tham gia xác nhận lệnh của Đạt. Khi có thắc mắc, mỗi người liên hệ với ngân hàng đang quản lý tài khoản của mình.

*Bảng 2.1. Trách nhiệm và căn cứ xác nhận giao dịch của từng tác nhân*

| Tác nhân | Trách nhiệm trong giao dịch | Căn cứ để trả lời khi tra soát |
| --- | --- | --- |
| Người chuyển tiền | Chọn ngân hàng nhận, kiểm tra thông tin người thụ hưởng và xác nhận số tiền | Nội dung đã xác nhận, mã giao dịch và trạng thái do ngân hàng gửi cung cấp |
| Người nhận tiền | Đối chiếu khoản tiền đến với số tiền dự kiến nhận | Lịch sử ghi có và số dư khả dụng tại ngân hàng nhận |
| Ngân hàng gửi | Xác thực người chuyển, kiểm tra quyền chi tiền, giữ tiền, ký lệnh và theo dõi kết quả | Lệnh gốc, khoản giữ, biên nhận và bút toán ghi nợ nếu thành công |
| Ngân hàng nhận | Xác minh tài khoản thụ hưởng, xử lý yêu cầu ghi có và trả kết quả | Mã lệnh, kết quả đã lưu và bút toán ghi có nếu chấp nhận |
| Trung tâm chuyển mạch và bù trừ | Kiểm tra thành viên, định tuyến lệnh, ghi nhận phản hồi và tính nghĩa vụ theo kỳ | Biên nhận, lịch sử chuyển mạch, danh sách giao dịch và vị thế từng thành viên |
| Bên thực hiện quyết toán | Kiểm tra nguồn và thực hiện nghĩa vụ của các ngân hàng trên sổ mô phỏng | Số dư tài khoản quyết toán, kết quả từng lần thử và bút toán của kỳ |

Vai trò gửi và nhận thay đổi theo từng giao dịch. Khi Hiếu chuyển lại cho Đạt 200.000 đồng, B trở thành ngân hàng gửi và A trở thành ngân hàng nhận. Mỗi ngân hàng vì thế cần quản lý riêng lệnh đi và lệnh đến, đồng thời đối chiếu được cả hai chiều khi nhận báo cáo bù trừ.

### 2.1.2. Trung tâm và các vai trò vận hành

Trong mô hình, trung tâm quản lý tư cách thành viên và cung cấp danh bạ các ngân hàng có thể nhận lệnh. A chỉ cần biết mã của B để gửi yêu cầu qua trung tâm. B chịu trách nhiệm xác nhận tài khoản của Hiếu vì B nắm giữ dữ liệu tài khoản. A không được trực tiếp thay đổi số dư tại B.

Việc quản lý thành viên, gửi lệnh và xử lý sự cố thuộc các vai trò khác nhau.

- **Quản trị viên trung tâm** xét duyệt hồ sơ, kích hoạt hoặc đình chỉ thành viên. Trước khi kích hoạt, ngân hàng phải chứng minh quyền sở hữu khóa ký.
- **Đại diện ngân hàng thành viên** đăng nhập cổng thành viên để nhận khóa và chứng minh quyền sở hữu. Khi chuyển tiền, hệ thống của ngân hàng dùng khóa này để ký lệnh.
- **Nhân viên vận hành trung tâm** theo dõi lệnh chưa rõ kết quả, kiểm tra lần xử lý gần nhất, chốt kỳ và theo dõi quyết toán. Khi xử lý sự cố, người vận hành phải dựa vào bằng chứng ghi sổ của các bên.
- **Nhân viên vận hành ngân hàng** đối chiếu các giao dịch đi và đến trên sổ của ngân hàng mình với báo cáo bù trừ do trung tâm cung cấp.

Ví dụ, nếu Đạt cung cấp ảnh biên nhận còn Hiếu cho biết chưa nhận tiền, A dùng mã biên nhận để tra cứu tại trung tâm. Nếu trung tâm chưa nhận được kết quả, cần đối chiếu tiếp với B theo mã lệnh. Ảnh biên nhận giúp tìm giao dịch. Bút toán tại B mới cho biết tài khoản của Hiếu đã được ghi có hay chưa.

## 2.2. Luồng chuyển tiền cơ bản

### 2.2.1. Điều kiện bắt đầu và xác nhận lệnh

Giả sử A và B đều đang hoạt động, B đã có tuyến nhận tiền tại trung tâm, Đạt có 1.200.000 đồng khả dụng và Hiếu có 400.000 đồng. Giao dịch bằng đồng Việt Nam, không tính phí. Đạt đã đăng nhập và xác nhận đúng người thụ hưởng trên ứng dụng của A.

Trước khi xác nhận, Đạt chọn B từ danh bạ do A đồng bộ với trung tâm. A chuyển yêu cầu tra cứu số tài khoản qua trung tâm đến B. B trả tên chủ tài khoản để Đạt đối chiếu. Kết quả tra cứu phản ánh thông tin tại thời điểm hỏi. B vẫn phải kiểm tra lại tài khoản khi nhận lệnh ghi có.

Đạt xác nhận số tiền 500.000 đồng bằng mã dùng một lần (OTP) gắn với nội dung giao dịch. Trong mô hình, A kiểm tra lại số dư khả dụng khi tạo lệnh vì Đạt có thể đã thực hiện giao dịch khác trong thời gian nhập mã. Phần phân tích dưới đây bắt đầu khi A nhận được xác nhận hợp lệ của Đạt.

### 2.2.2. Chuyển mạch và ghi sổ khách hàng

**Bước 1. Ngân hàng A giữ tiền.** A tạo mã lệnh và giữ 500.000 đồng trên tài khoản của Đạt. Số dư sổ vẫn là 1.200.000 đồng nhưng Đạt chỉ có thể sử dụng 700.000 đồng. A lưu nội dung lệnh trước khi gửi để có thể tìm lại giao dịch nếu kết nối bị gián đoạn.

**Bước 2. Trung tâm tiếp nhận lệnh.** A ký và gửi lệnh. Trung tâm kiểm tra chữ ký, tư cách thành viên, nội dung và các mã dùng để nhận diện lệnh trùng. Sau khi lưu lệnh thành công, trung tâm trả biên nhận. Ứng dụng của A lúc này có thể cho Đạt biết giao dịch đang được xử lý.

**Bước 3. Ngân hàng B ghi có.** Trung tâm chuyển yêu cầu đến B. B kiểm tra tài khoản của Hiếu và xác định lệnh đã được xử lý trước đó hay chưa. Với lệnh mới hợp lệ, B ghi có 500.000 đồng và lưu kết quả trong cùng một giao dịch dữ liệu. Số dư của Hiếu tăng lên 900.000 đồng. B trả kết quả chấp nhận cho trung tâm.

**Bước 4. Ngân hàng A hoàn tất ghi nợ.** Trung tâm lưu kết quả của B. A ký yêu cầu tra cứu theo biên nhận. Sau khi biết lệnh được chấp nhận, A ghi nợ 500.000 đồng và xóa khoản giữ tương ứng trong cùng lần cập nhật. Số dư sổ và số dư khả dụng của Đạt cùng bằng 700.000 đồng.

![Trình tự giữ tiền, ghi có và ghi nợ khi phản hồi đến đúng hạn hoặc bị mất](../assets/diagrams/chuyen-tien-co-ban.svg)

*Hình 2.2. Chuyển tiền từ A đến B và xử lý mất phản hồi sau khi ghi có*

Hai nhánh trong Hình 2.2 có cùng kết quả trên sổ khách hàng. Điểm khác biệt là trong nhánh mất phản hồi, B phải nhận ra lệnh đã xử lý và trả lại kết quả cũ. Mục 2.4 phân tích những gì mỗi bên có thể quan sát trong khoảng thời gian chờ xác minh.

### 2.2.3. Bù trừ và quyết toán giữa các ngân hàng

**Bước 5. Chốt kỳ bù trừ.** Trung tâm chỉ xét những lệnh đã có kết quả chấp nhận. Tại điểm chốt, hệ thống xác định
mốc cuối của danh sách này để các giao dịch mới phát sinh trong lúc đọc dữ liệu không làm thay đổi phạm vi kỳ.
Hệ thống loại các giao dịch đã thuộc kỳ trước, sau đó cộng riêng số tiền gửi đi và nhận về của từng ngân hàng.

Quy ước vị thế ròng bằng **tổng nhận vào trừ tổng gửi đi**. Vị thế âm cho biết số phải trả, vị thế dương
cho biết số được nhận. Mỗi lệnh đóng góp cùng một số tiền vào tổng gửi của bên này và tổng nhận của bên kia.
Vì thế tổng vị thế của tất cả thành viên trong một kỳ phải bằng 0.

**Bước 6. Quyết toán nghĩa vụ đã xác định.** Hệ thống đối chiếu số phải trả với số dư trên tài khoản quyết toán của từng ngân hàng. Khi mọi bên phải trả
đều đủ nguồn, hệ thống ghi nợ và ghi có trên sổ quyết toán mô phỏng, đồng thời đánh dấu kỳ đã hoàn tất.
Tài khoản của Đạt và Hiếu không phát sinh thêm bút toán ở bước này.

Như vậy, ba bước sử dụng ba đơn vị xử lý khác nhau. Chuyển mạch theo dõi một lệnh, bù trừ tập hợp nhiều lệnh
thành một kỳ, còn quyết toán thực hiện các nghĩa vụ của cả kỳ. Để phân tích quyền gửi lệnh trước khi xem xét
tác động lên tài khoản, nhóm tách khâu xác thực thành viên thành một luồng riêng. Bốn luồng được trình bày
trong Chương 4 và các kịch bản ở Chương 5.

## 2.3. Hai giao dịch ngược chiều trong cùng kỳ

Giả sử đầu ngày Đạt có 1.200.000 đồng tại A và Hiếu có 400.000 đồng tại B. Đạt chuyển cho Hiếu 500.000 đồng.
Sau đó Hiếu chuyển lại cho Đạt 200.000 đồng bằng một lệnh độc lập. Cả hai lệnh đều được chấp nhận trước điểm
chốt và hai ngân hàng đã cập nhật xong sổ khách hàng. Ví dụ bỏ qua phí và các giao dịch khác.

*Bảng 2.2. Số dư trên sổ khách hàng sau từng lệnh, đơn vị đồng*

| Thời điểm | Đạt tại A | Hiếu tại B | Tổng số dư |
| --- | ---: | ---: | ---: |
| Đầu ngày | 1.200.000 | 400.000 | 1.600.000 |
| Sau khi Đạt chuyển 500.000 đồng cho Hiếu | 700.000 | 900.000 | 1.600.000 |
| Sau khi Hiếu chuyển 200.000 đồng cho Đạt | 900.000 | 700.000 | 1.600.000 |

Sao kê của Đạt có một khoản chi 500.000 đồng và một khoản thu 200.000 đồng. Nếu chỉ ghi một khoản chi
300.000 đồng, số dư cuối ngày của Đạt vẫn đúng nhưng Đạt sẽ không tra cứu được lệnh đầu tiên khi có tranh chấp.
Vì vậy, cần giữ cả hai giao dịch và mã tham chiếu riêng của từng giao dịch.

*Bảng 2.3. Nghĩa vụ của các ngân hàng khi cả hai lệnh thuộc cùng kỳ, đơn vị đồng*

| Thành viên | Gửi đi | Nhận vào | Vị thế ròng | Nghĩa vụ |
| --- | ---: | ---: | ---: | --- |
| A | 500.000 | 200.000 | −300.000 | Trả 300.000 |
| B | 200.000 | 500.000 | +300.000 | Nhận 300.000 |
| Tổng | 700.000 | 700.000 | 0 | Cân bằng |

Giá trị giao dịch của kỳ là 700.000 đồng. Có thể tính con số này theo cột gửi đi hoặc cột nhận vào.
Cộng cả hai cột sẽ đếm mỗi giao dịch hai lần. Trên sổ quyết toán, chỉ cần ghi nợ A và ghi có B
cùng số tiền 300.000 đồng. Nếu trước quyết toán A có 800.000 đồng và B có 100.000 đồng trên sổ này,
số dư sau quyết toán lần lượt là 500.000 đồng và 400.000 đồng. Tổng số dư vẫn là 900.000 đồng.

Phép kiểm tra tổng vị thế bằng 0 có một giới hạn quan trọng. Nếu hệ thống vô tình đưa lệnh 500.000 đồng
vào kỳ hai lần, A sẽ phải trả 800.000 đồng và B sẽ được nhận 800.000 đồng. Tổng vị thế vẫn bằng 0.
Muốn phát hiện sai sót này, cần đối chiếu cả mã lệnh lẫn số lần xuất hiện với danh sách giao dịch được chấp nhận.

## 2.4. Các trạng thái có thể quan sát độc lập

Xét lại lệnh đầu tiên, lần này giả sử B ghi có thành công nhưng phản hồi bị mất. Để tách riêng ảnh hưởng
của sự cố, bảng dưới đây dừng trước khi Hiếu lập lệnh thứ hai. Số dư sổ của Đạt phản ánh các bút toán đã ghi,
còn số dư khả dụng là phần Đạt có thể tiếp tục sử dụng sau khi trừ khoản đang giữ.

*Bảng 2.4. Diễn biến của lệnh 500.000 đồng khi mất phản hồi, các số tiền tính bằng đồng*

| Mốc quan sát | Kết quả tại trung tâm | Sổ Đạt / khả dụng | Sổ Hiếu | Bù trừ và quyết toán |
| --- | --- | ---: | ---: | --- |
| A vừa giữ tiền | Chưa tiếp nhận | 1.200.000 / 700.000 | 400.000 | Chưa đủ điều kiện |
| A nhận biên nhận | Đã tiếp nhận | 1.200.000 / 700.000 | 400.000 | Chưa đủ điều kiện |
| B đã ghi có, trung tâm hết thời gian chờ | Chưa rõ kết quả | 1.200.000 / 700.000 | 900.000 | Nếu chốt lúc này, lệnh phải chờ kỳ sau |
| B trả lại kết quả cũ, A chưa tra cứu | Đã chấp nhận | 1.200.000 / 700.000 | 900.000 | Đã đủ điều kiện bù trừ |
| A đã đối chiếu và ghi nợ | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Chờ chốt kỳ trong kịch bản này |
| Kỳ đã chốt | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Đã bù trừ, chờ quyết toán |
| Kỳ đã quyết toán | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Đã hoàn tất trên sổ mô phỏng |

Tại thời điểm mất phản hồi, tổng số dư sổ của hai khách hàng tạm thời là 2.100.000 đồng.
Trong đó, A đang giữ 500.000 đồng nên tổng số tiền hai người có thể sử dụng vẫn là 1.600.000 đồng.
Khi A ghi nợ, ngân hàng đồng thời xóa khoản giữ tương ứng. Số dư khả dụng của Đạt vẫn là 700.000 đồng.
Nếu A trừ tiếp 500.000 đồng vào số dư khả dụng, Đạt sẽ chịu tác động của cùng lệnh hai lần.

Thứ tự trong bảng mô tả một lần xử lý có thể xảy ra. Sau khi trung tâm ghi nhận chấp nhận, tác vụ đối chiếu
tại A và tác vụ chốt kỳ có thể chạy độc lập. Người vận hành cần tra cứu riêng kết quả chuyển mạch, trạng thái
khoản giữ tại A, kết quả ghi có tại B, kỳ chứa giao dịch và tình trạng quyết toán của kỳ đó.

## 2.5. Các vấn đề đặc thù và cách xử lý mong đợi

Khi có sự cố, quyết định quan trọng nhất của A là tiếp tục giữ tiền, giải phóng khoản giữ hay ghi nợ. Quyết định này phụ thuộc vào bằng chứng mà A có được về lệnh gốc. Các bảng dưới đây nêu yêu cầu nghiệp vụ để đối chiếu khi kiểm thử. Kết quả thực nghiệm được trình bày riêng ở Chương 6.

### 2.5.1. Sai thông tin, thay đổi quyền và thiếu số dư

Từ khi Đạt tra cứu người nhận đến khi B nhận lệnh, thông tin ở hai ngân hàng có thể thay đổi. Mỗi bên cần kiểm tra lại điều kiện thuộc trách nhiệm của mình ngay trước khi thực hiện thao tác có ảnh hưởng đến số dư.

*Bảng 2.5. Xử lý các vấn đề phát sinh khi lập và tiếp nhận lệnh*

| Tình huống | Cách xử lý mong đợi | Kết quả cần kiểm tra |
| --- | --- | --- |
| Danh bạ tại A vẫn hiển thị B sau khi B bị đình chỉ | Trung tâm kiểm tra lại tư cách của B khi tra cứu và khi tiếp nhận lệnh. A cập nhật danh bạ trong lần đồng bộ tiếp theo | Khi phát hiện B bị đình chỉ, trung tâm từ chối lệnh mới. A bỏ B khỏi danh sách sau khi đồng bộ thành công |
| Không tìm thấy tài khoản của Hiếu hoặc B không phản hồi khi tra cứu | A phân biệt tài khoản không tồn tại với trường hợp chưa thể xác minh. Yêu cầu Đạt kiểm tra lại số tài khoản hoặc thử tra cứu sau | Chưa lập lệnh chuyển tiền, chưa giữ tiền. Không hiển thị tên người nhận suy đoán |
| Số tiền bị đổi sau khi Đạt nhận mã xác nhận | A so sánh nội dung lệnh với nội dung đã gắn mã. Nếu khác, yêu cầu xác nhận lại | Mã cấp cho lệnh 500.000 đồng không dùng được cho lệnh 550.000 đồng |
| Hai lệnh cùng sử dụng một số dư | A kiểm tra số dư khả dụng và tạo khoản giữ trong cùng giao dịch dữ liệu, lần lượt theo thứ tự xử lý | Nếu Đạt còn 700.000 đồng và gửi hai lệnh 500.000 đồng, tối đa một lệnh được giữ tiền |
| Chữ ký không hợp lệ hoặc thông điệp bị sửa | Trung tâm từ chối yêu cầu. Nếu A chưa biết kết quả của lần gửi trước, A tiếp tục đối soát lệnh gốc | Không tạo biên nhận mới cho thông điệp sai, không dựa vào lỗi xác thực để kết luận về lần gửi trước |

### 2.5.2. Gửi lại, mất phản hồi và kết quả chưa xác định

Giả sử A chưa nhận được biên nhận. Lệnh có thể chưa đến trung tâm hoặc trung tâm đã tiếp nhận nhưng phản hồi bị mất. Trong cả hai trường hợp, nếu A lập một giao dịch khác để thay thế thì cả hai lệnh có thể cùng được thực hiện. Vì vậy, A phải giữ được mối liên hệ giữa lần gửi lại và yêu cầu ban đầu của Đạt.

*Bảng 2.6. Quyết định xử lý theo bằng chứng của từng bên*

| Vấn đề | Hành động mong đợi | Tác động lên tiền và trạng thái |
| --- | --- | --- |
| Đạt nhấn xác nhận nhiều lần cho cùng yêu cầu | A tìm lệnh đã tạo theo mã yêu cầu và đối chiếu nội dung trước khi trả kết quả | Một lệnh và tối đa một khoản giữ cho cùng yêu cầu |
| A gửi lệnh nhưng chưa nhận biên nhận | A gửi lại đúng nội dung và khóa chống trùng ban đầu, ký lại với thời điểm và mã chống phát lại mới | A tiếp tục giữ tiền. Trung tâm trả biên nhận cũ nếu đã tiếp nhận lệnh |
| Cùng mã yêu cầu nhưng đổi số tiền hoặc người nhận | Từ chối yêu cầu xung đột, giữ nguyên nội dung gốc để tra soát | Không ghi đè lệnh cũ, không phát sinh khoản giữ hay bút toán mới |
| Có biên nhận nhưng việc chuyển lệnh đến B bị gián đoạn | Trung tâm thử bàn giao lại. Khi hết số lần thử, người vận hành kiểm tra lịch sử trước khi cho xử lý tiếp | A chưa giải phóng khoản giữ. Lệnh chưa được đưa vào bù trừ |
| B đã ghi có nhưng phản hồi bị mất | Trung tâm ghi nhận chưa rõ kết quả và gửi lại cùng lệnh. B tra cứu kết quả đã lưu | Hiếu chỉ nhận 500.000 đồng một lần. A ghi nợ một lần sau khi xác nhận chấp nhận |
| B xác nhận từ chối trước khi ghi có | Trung tâm lưu kết quả từ chối. A tra cứu kết quả cuối và giải phóng khoản giữ | Đạt sử dụng lại được 500.000 đồng. Hai sổ không phát sinh ghi nợ hay ghi có cho lệnh này |
| Trung tâm đã ghi nhận chấp nhận nhưng A tạm ngừng hoạt động | Sau khi phục hồi, A tra cứu các lệnh chưa hoàn tất và kiểm tra xem đã ghi nợ hay chưa | A hoàn tất khoản ghi nợ còn thiếu, không yêu cầu B ghi có lại |

Hai lệnh có cùng số tiền và cùng người nhận vẫn có thể là hai giao dịch hợp lệ. Chẳng hạn, Đạt thanh toán hai hóa đơn có cùng giá trị cho Hiếu. Muốn phân biệt trường hợp này với thao tác nhấn nút hai lần, hệ thống phải đối chiếu mã yêu cầu do A cấp cho từng lần xác nhận và nội dung đi kèm. Chỉ so sánh số tiền, tài khoản và thời điểm có thể khiến một giao dịch hợp lệ bị loại nhầm.

### 2.5.3. Phản hồi đến sau thời điểm chốt kỳ

Giả sử B đã ghi có cho Hiếu và tiếp tục gửi lệnh 200.000 đồng theo yêu cầu của Hiếu. Trung tâm nhận được
kết quả chấp nhận của lệnh này trước khi khôi phục được kết quả lệnh 500.000 đồng. Nếu chốt kỳ ở giữa
hai thời điểm đó, nghĩa vụ của mỗi kỳ sẽ khác Bảng 2.3.

*Bảng 2.7. Ảnh hưởng của thời điểm xác nhận đến nghĩa vụ từng kỳ, đơn vị đồng*

| Kỳ | Lệnh đã được xác nhận và chưa bù trừ | Vị thế A | Vị thế B |
| --- | --- | ---: | ---: |
| Kỳ thứ nhất | Hiếu chuyển cho Đạt | +200.000 | −200.000 |
| Kỳ tiếp theo | Đạt chuyển cho Hiếu | −500.000 | +500.000 |
| Cộng hai kỳ | Cả hai lệnh | −300.000 | +300.000 |

Sau hai kỳ, A vẫn trả ròng 300.000 đồng. Tuy nhiên, B phải có đủ 200.000 đồng để quyết toán kỳ thứ nhất.
Với số dư quyết toán ban đầu 100.000 đồng như ở mục 2.3, B thiếu 100.000 đồng dù cuối cùng B là bên
nhận ròng. Ví dụ này cho thấy chỉ nhìn vào vị thế cuối ngày sẽ bỏ sót nhu cầu vốn tại từng điểm chốt.

### 2.5.4. Gián đoạn khi chốt kỳ và thiếu nguồn quyết toán

Sai sót ở bước chốt kỳ có thể ảnh hưởng đồng thời đến nhiều ngân hàng. Khi khôi phục, người vận hành cần xác định kỳ nào đã được ghi nhận và có bút toán quyết toán nào đã phát sinh trước khi yêu cầu xử lý lại.

*Bảng 2.8. Cách xử lý khi chốt kỳ và quyết toán gặp sự cố*

| Vấn đề | Cách xử lý mong đợi | Kết quả cần kiểm tra |
| --- | --- | --- |
| Đến điểm chốt nhưng lệnh vẫn đang xử lý hoặc chưa rõ kết quả | Ghi nhận lệnh còn chờ, chỉ xét ở kỳ sau khi đã được chấp nhận | Không sửa kỳ cũ. Mỗi lệnh đủ điều kiện chỉ xuất hiện trong một kỳ |
| Tiến trình dừng khi đang thu thập giao dịch | Dùng lại dữ liệu đã lưu, đối chiếu giao dịch đã thuộc kỳ trước và tiếp tục chốt | Không bỏ sót hay tính trùng giao dịch. Không lập kỳ rỗng nếu chưa có lệnh đủ điều kiện |
| Kỳ đã được lưu nhưng người vận hành chưa nhận phản hồi | Gửi lại cùng mã yêu cầu chốt và tra cứu kỳ đã ghi nhận | Trả về đúng kỳ cũ, không tạo thêm nghĩa vụ |
| Một ngân hàng thiếu nguồn quyết toán | Ghi nhận số tiền thiếu và lần thử, giữ nguyên toàn bộ kỳ. Bổ sung nguồn trước khi thử lại | Không ghi sổ một phần. Kỳ sau phải chờ kỳ trước hoàn tất |
| Hai tiến trình cùng quyết toán một kỳ | Kiểm tra thứ tự và trạng thái kỳ trước khi ghi sổ. Nếu đã hoàn tất, trả lại kết quả cũ | Chỉ một bộ bút toán cho kỳ, tổng ghi nợ bằng tổng ghi có |

Áp dụng vào Bảng 2.7, B phải bổ sung 100.000 đồng để đủ trả 200.000 đồng ở kỳ thứ nhất. Sau khi quyết toán kỳ này, tài khoản quyết toán của A có 1.000.000 đồng và B còn 0 đồng. Ở kỳ tiếp theo, A trả B 500.000 đồng. Hai bên cùng còn 500.000 đồng trên sổ quyết toán. Phần tăng 100.000 đồng trong tổng số dư đến từ lần bổ sung nguồn của B. Đạt và Hiếu không phải lập lại giao dịch nào.

## 2.6. Thông điệp chuyển tiền ISO 20022

Để A và trung tâm cùng hiểu lệnh của Đạt, hai bên cần thống nhất cách biểu diễn người chuyển, người nhận,
ngân hàng phục vụ, số tiền và các mã tham chiếu. Nhóm chọn thông điệp chuyển tiền khách hàng giữa các
định chế tài chính **pacs.008.001.08** trong danh mục ISO 20022 [3]. Việc cố định phiên bản cho phép
các bên dùng chung một lược đồ XML để kiểm tra cấu trúc trước khi xử lý nghiệp vụ.

*Bảng 2.9. Các lớp kiểm tra lệnh chuyển tiền trong mô hình*

| Lớp kiểm tra | Nội dung cần xác định | Ví dụ bị từ chối |
| --- | --- | --- |
| Cấu trúc XML | Đúng phiên bản, thứ tự phần tử, trường bắt buộc và kiểu dữ liệu theo lược đồ | Thiếu mã tham chiếu đầu cuối hoặc dùng sai phiên bản |
| Quy ước của mô hình | Một giao dịch trong mỗi thông điệp, số tiền nguyên dương bằng đồng Việt Nam, có mã theo dõi giao dịch duy nhất | Khai báo hai giao dịch hoặc sử dụng ngoại tệ |
| Quyền gửi và tính toàn vẹn | Thành viên đủ điều kiện, ngân hàng gửi khớp với lệnh, chữ ký hợp lệ với khóa hiện hành | Nội dung bị sửa sau khi ký |
| Đối chiếu giao dịch | Mã thông điệp trong phạm vi ngân hàng gửi và mã giao dịch trên toàn hệ thống | Dùng lại mã giao dịch của lệnh khác |

Mã thông điệp (MsgId) giúp A tìm lại thông điệp mình đã lập. Mã tham chiếu giao dịch duy nhất xuyên suốt
(UETR) giúp phân biệt các giao dịch trên toàn hệ thống. Khóa chống trùng của yêu cầu lại phục vụ việc gửi lại
một lần gọi khi mất phản hồi. Nếu A tạo khóa yêu cầu mới nhưng vẫn dùng mã giao dịch cũ, trung tâm vẫn
phải phát hiện lệnh trùng.

Lược đồ cơ sở cho phép một thông điệp chứa nhiều giao dịch. Nhóm giới hạn mỗi thông điệp ở một giao dịch
để một biên nhận tương ứng với một kết quả xử lý. Nhờ đó, khi mất phản hồi, A có thể đối chiếu trực tiếp
khoản giữ với lệnh cần tra cứu. Việc kiểm tra tài khoản thụ hưởng có tồn tại hay không vẫn cần dữ liệu của B.

## 2.7. Lựa chọn mô hình bù trừ và quyết toán

Với hai ngân hàng, có thể tính nghĩa vụ bằng cách lấy chênh lệch giữa hai chiều chuyển tiền. Khi có thêm
thành viên, nhóm tính một vị thế chung cho mỗi ngân hàng trong kỳ. Chẳng hạn, giữ nguyên hai giao dịch
ở mục 2.3 và thêm một lệnh 150.000 đồng từ B sang ngân hàng C. Khi đó A phải trả 300.000 đồng,
B được nhận 150.000 đồng và C được nhận 150.000 đồng. B vừa nhận tiền từ A vừa có nghĩa vụ với C,
nhưng trên sổ quyết toán B chỉ cần một bút toán ghi có ròng.

Nhóm chọn **bù trừ ròng đa phương theo kỳ** để tập hợp các nghĩa vụ đối ứng trước khi ghi sổ.
Đổi lại, trong khoảng thời gian từ lúc B ghi có cho khách hàng đến lúc kỳ được quyết toán, B còn phải
chờ các thành viên hoàn thành nghĩa vụ. Khoảng chờ này có thể kéo dài nếu một thành viên thiếu nguồn.

Các kỳ đã chốt được quyết toán theo thứ tự ngày làm việc và số phiên trong ngày. Hệ thống xác định ngày
theo múi giờ Việt Nam (UTC+7). Quy tắc vào trước, xử lý trước giúp người vận hành tái hiện diễn biến số dư
theo thứ tự kỳ. Hệ quả là một kỳ thiếu nguồn có thể giữ lại cả những kỳ sau đã đủ nguồn. Mô hình hiện
chưa áp dụng lịch nghỉ, cơ chế cấp tín dụng hay quy tắc xử lý mất khả năng thanh toán của thành viên.

Từ hai cách phân kỳ ở Bảng 2.3 và Bảng 2.7, có thể rút ra ba yêu cầu để kiểm chứng ở các chương sau.
Mỗi lệnh phải truy vết được đến tác động trên sổ khách hàng. Mỗi giao dịch được chấp nhận phải có thể
đối chiếu với đúng một kỳ sau khi bù trừ. Cuối cùng, mỗi kỳ phải giải thích được biến động trên sổ quyết toán
hoặc lý do còn chờ, kể cả khi người vận hành đã thử nhiều lần.
