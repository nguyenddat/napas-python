# 2. PHÂN TÍCH BỐN LUỒNG PHÂN TÁN

## 2.1. Nguyên tắc chung

Bốn luồng dựa trên một nguyên tắc: mỗi dữ liệu có đúng một nơi ghi, các nơi khác chỉ đọc qua thông điệp (Bảng 1.1). Ngân hàng ghi sổ tài khoản của khách hàng mình. Trung tâm ghi biên nhận, kết quả chuyển mạch, kỳ bù trừ và sổ quyết toán mô phỏng. Hai site không sửa cùng một bản ghi, nên không có xung đột ghi cần hợp nhất. Thay cho giao dịch phân tán, các site phối hợp bằng thông điệp mang mã định danh cố định. Bên nhận dùng mã này để nhận ra lần gửi lại.

Nguyên tắc áp dụng cho từng bước chứ không cho cả tiến trình. Lệnh 500.000 đồng của Đạt đi qua sổ của A, của trung tâm và của B. Mỗi bước là một giao dịch cục bộ trọn vẹn tại một site, sau đó mới báo cho site tiếp theo. Mục này phân tích tác nhân và chức năng chung, các mục 2.2 đến 2.5 phân tích từng luồng.

### 2.1.1. Tác nhân và ranh giới hệ thống

Hình 2.1 mô tả một giao dịch từ Đạt đến Hiếu qua bốn hệ thống độc lập. Đạt xác nhận lệnh với ngân hàng A, còn Hiếu tra cứu tiền đến tại ngân hàng B. Hai ngân hàng trao đổi lệnh và kết quả qua trung tâm mô phỏng NAPAS. Ngân hàng Nhà nước Việt Nam (NHNN) quyết toán nghĩa vụ ròng giữa các ngân hàng sau khi trung tâm chốt kỳ.

![Đạt gửi lệnh tại ngân hàng A, trung tâm chuyển lệnh đến ngân hàng B và Hiếu kiểm tra tiền đến](../assets/diagrams/tac-nhan-chuyen-tien.png)

*Hình 2.1. Các tác nhân trong giao dịch chuyển tiền liên ngân hàng*

Các mũi tên ngang biểu diễn thông tin trao đổi trong lúc xử lý lệnh. Mỗi ngân hàng tự ghi sổ cho khách hàng của mình. Trung tâm ghi nhận nghĩa vụ ròng của từng ngân hàng theo kỳ trên sổ bù trừ nhưng không trực tiếp chuyển tiền giữa các ngân hàng. Các mũi tên phía dưới biểu diễn bước quyết toán. Hệ thống Thanh toán điện tử liên ngân hàng Quốc gia (TTLNH) do NHNN quản lý tiếp nhận kết quả bù trừ ròng [2]. NHNN ghi nợ ngân hàng phải trả và ghi có ngân hàng được nhận trên tài khoản thanh toán của các ngân hàng. Trong ví dụ, A phải trả và B được nhận. Hệ thống trong đề tài không kết nối với NHNN. Vai trò này được mô phỏng bằng một sổ quyết toán riêng, tách khỏi phần chuyển mạch và bù trừ.

Đạt và Hiếu sử dụng dịch vụ của hai ngân hàng khác nhau. Đạt có quyền yêu cầu A chuyển tiền từ tài khoản của mình. Hiếu có thể kiểm tra tiền đến tại B mà không cần tham gia xác nhận lệnh của Đạt. Khi có thắc mắc, mỗi người liên hệ với ngân hàng đang quản lý tài khoản của mình.

*Bảng 2.1. Trách nhiệm và căn cứ xác nhận giao dịch của từng tác nhân*

| Tác nhân | Trách nhiệm trong giao dịch | Căn cứ để trả lời khi tra soát |
| --- | --- | --- |
| Người chuyển tiền | Chọn ngân hàng nhận, kiểm tra thông tin người thụ hưởng và xác nhận số tiền | Nội dung đã xác nhận, mã giao dịch và trạng thái do ngân hàng gửi cung cấp |
| Người nhận tiền | Đối chiếu khoản tiền đến với số tiền dự kiến nhận | Lịch sử ghi có và số dư khả dụng tại ngân hàng nhận |
| Ngân hàng gửi | Xác thực người chuyển, kiểm tra quyền chi tiền, giữ tiền, ký lệnh và theo dõi kết quả | Lệnh gốc, khoản giữ, biên nhận và bút toán ghi nợ nếu thành công |
| Ngân hàng nhận | Xác minh tài khoản thụ hưởng, xử lý yêu cầu ghi có và trả kết quả | Mã lệnh, kết quả đã lưu và bút toán ghi có nếu chấp nhận |
| Trung tâm chuyển mạch và bù trừ | Kiểm tra thành viên, định tuyến lệnh, ghi nhận phản hồi và tính nghĩa vụ theo kỳ | Biên nhận, lịch sử chuyển mạch, danh sách giao dịch và vị thế từng thành viên |
| Đơn vị quyết toán ròng (NHNN) | Kiểm tra nguồn, ghi nợ và ghi có số ròng trên tài khoản thanh toán của các ngân hàng. Trong mô hình, vai trò này được thực hiện trên sổ quyết toán mô phỏng | Số dư tài khoản quyết toán, kết quả từng lần thử và bút toán của kỳ |

Vai trò gửi và nhận thay đổi theo từng giao dịch. Khi Hiếu chuyển lại cho Đạt 200.000 đồng, B trở thành ngân hàng gửi và A trở thành ngân hàng nhận. Mỗi ngân hàng vì thế cần quản lý riêng lệnh đi và lệnh đến, đồng thời đối chiếu được cả hai chiều khi nhận báo cáo bù trừ.

Trong mô hình, trung tâm quản lý tư cách thành viên và cung cấp danh bạ các ngân hàng có thể nhận lệnh. A chỉ cần biết mã của B để gửi yêu cầu qua trung tâm. B chịu trách nhiệm xác nhận tài khoản của Hiếu vì B nắm giữ dữ liệu tài khoản. A không được trực tiếp thay đổi số dư tại B. Việc quản lý thành viên, gửi lệnh và xử lý sự cố thuộc các vai trò khác nhau.

- **Quản trị viên trung tâm** xét duyệt hồ sơ, kích hoạt hoặc đình chỉ thành viên. Trước khi kích hoạt, ngân hàng phải chứng minh quyền sở hữu khóa ký.
- **Đại diện ngân hàng thành viên** đăng nhập cổng thành viên để nhận khóa và chứng minh quyền sở hữu. Khi chuyển tiền, hệ thống của ngân hàng dùng khóa này để ký lệnh.
- **Nhân viên vận hành trung tâm** theo dõi lệnh chưa rõ kết quả, kiểm tra lần xử lý gần nhất, chốt kỳ và theo dõi quyết toán. Khi xử lý sự cố, người vận hành phải dựa vào bằng chứng ghi sổ của các bên.
- **Nhân viên vận hành ngân hàng** đối chiếu các giao dịch đi và đến trên sổ của ngân hàng mình với báo cáo bù trừ do trung tâm cung cấp.

Ví dụ, nếu Đạt cung cấp ảnh biên nhận còn Hiếu cho biết chưa nhận tiền, A dùng mã biên nhận để tra cứu tại trung tâm. Nếu trung tâm chưa nhận được kết quả, cần đối chiếu tiếp với B theo mã lệnh. Ảnh biên nhận giúp tìm giao dịch. Bút toán tại B mới cho biết tài khoản của Hiếu đã được ghi có hay chưa.

### 2.1.2. Ma trận phân công trách nhiệm

Bảng 2.1 nêu trách nhiệm của từng tác nhân trong một giao dịch. Khi một hoạt động có nhiều bên tham gia, cần biết thêm bên nào trực tiếp thực hiện, bên nào chịu trách nhiệm về kết quả và bên nào chỉ cần nhận thông tin. Nhóm sắp xếp các vai trò ở mục 2.1.1 thành ma trận phân công trách nhiệm theo mô hình RACI (Bảng 2.2). Mỗi ô dùng một hoặc hai ký hiệu sau:

- **R (Responsible – thực hiện):** trực tiếp thực hiện hoạt động.
- **A (Accountable – chịu trách nhiệm cuối cùng):** quyết định và chịu trách nhiệm về kết quả. Mỗi hoạt động chỉ có một bên A.
- **C (Consulted – tham vấn):** cung cấp thông tin hoặc xác nhận để hoạt động hoàn tất.
- **I (Informed – được thông báo):** nhận kết quả để cập nhật sổ hoặc theo dõi.

Trong Bảng 2.2, cột hệ thống trung tâm chỉ có R, C hoặc I. Các bước tự động như kiểm tra chữ ký, chuyển lệnh hay chốt kỳ vẫn cần một vai trò con người chịu trách nhiệm: quản trị viên chịu trách nhiệm về tư cách thành viên, còn người vận hành chịu trách nhiệm về việc xử lý lệnh và chốt kỳ. Danh bạ chỉ gồm thành viên đang hoạt động đã được người vận hành khai báo tuyến nhận lệnh, nên quản trị viên là bên A và người vận hành được tham vấn.

Một số hoạt động không gắn với một lệnh cụ thể, gồm nhận khóa, đối chiếu báo cáo và bổ sung nguồn. Ở các dòng này, hai cột ngân hàng cùng chỉ một ngân hàng thành viên bất kỳ. Mỗi ngân hàng chịu trách nhiệm với phần của mình. Ở bước bổ sung nguồn, vai trò phụ thuộc vào vị thế của thành viên trong kỳ chứ không phụ thuộc vào việc ngân hàng gửi hay nhận một lệnh. Chẳng hạn, B vẫn có thể phải bổ sung nguồn ở một kỳ mà B trả ròng, dù B là ngân hàng nhận của lệnh 500.000 đồng từ Đạt. Trong mô hình, người vận hành nhập khoản bổ sung thay cho giao dịch chuyển vốn thật và bên quyết toán ghi nhận khoản này trên sổ mô phỏng.

Các cột của Bảng 2.2 dùng ký hiệu viết tắt: NC – người chuyển, NN – người nhận, NHG – ngân hàng gửi, NHN – ngân hàng nhận, HTTT – hệ thống trung tâm, QTV – quản trị viên trung tâm, VHTT – vận hành trung tâm, BQT – đơn vị quyết toán ròng (NHNN, được mô phỏng bằng sổ quyết toán). Nhân viên của ngân hàng thành viên, gồm đại diện nhận khóa và nhân viên vận hành, được tính vào cột ngân hàng tương ứng.

*Bảng 2.2. Ma trận phân công trách nhiệm RACI giữa các tác nhân*

| Hoạt động | NC | NN | NHG | NHN | HTTT | QTV | VHTT | BQT |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Quản lý thành viên** | | | | | | | | |
| Xét duyệt hồ sơ, kích hoạt, đình chỉ thành viên | | | C | C | | R/A | I | |
| Nhận khóa ký và chứng minh quyền sở hữu khóa | | | R/A | R/A | R | I | | |
| Công bố danh bạ ngân hàng có thể nhận lệnh | | | I | I | R | A | C | |
| **Lập và chuyển lệnh** | | | | | | | | |
| Tra cứu và đối chiếu tên người thụ hưởng | R | | A | C | R | | | |
| Xác nhận nội dung lệnh bằng mã OTP | R | | A | | | | | |
| Giữ tiền, ký và gửi lệnh | I | | R/A | | I | | | |
| Xác thực ngân hàng gửi, kiểm tra lệnh, chống trùng, cấp biên nhận | | | I | | R | | A | |
| Chuyển lệnh, ghi nhận kết quả, thử lại khi chưa rõ kết quả | | | I | C | R | | A | |
| Kiểm tra tài khoản thụ hưởng và ghi có | | I | | R/A | I | | | |
| Ghi nợ hoặc giải phóng khoản giữ theo kết quả cuối | I | | R/A | | C | | | |
| Tra cứu khi khách hàng phản ánh chưa nhận tiền | C | C | R/A | C | | | R | |
| **Bù trừ** | | | | | | | | |
| Chốt kỳ, tính nghĩa vụ và vị thế ròng | | | I | I | R | | A | I |
| Đối chiếu báo cáo bù trừ với sổ của ngân hàng | | | R/A | R/A | C | | | |
| **Quyết toán** | | | | | | | | |
| Bổ sung nguồn khi tài khoản quyết toán thiếu | | | R/A | R/A | | | I | R |
| Quyết toán kỳ theo thứ tự chốt | | | I | I | | | R | R/A |
| Đối soát sổ quyết toán | | | | | | | R | A |

Đọc Bảng 2.2 theo cột, có thể tách phần việc của NAPAS khỏi phần việc của ngân hàng thành viên và NHNN.

- **NAPAS** gồm hệ thống trung tâm, quản trị viên và người vận hành. Trách nhiệm của NAPAS giới hạn ở bốn việc: quản lý tư cách thành viên và công bố danh bạ; xác thực ngân hàng gửi, kiểm tra và chuyển lệnh, ghi nhận kết quả; chốt kỳ, tính nghĩa vụ ròng và cung cấp báo cáo bù trừ; tra soát khi có sự cố. NAPAS không quản lý tài khoản, không giữ tiền và không trực tiếp thay đổi số dư của bất kỳ bên nào.
- **Ngân hàng thành viên** quản lý tài khoản và số dư của khách hàng. Ngân hàng xác thực khách hàng, xác nhận lệnh, kiểm tra số dư, giữ tiền, ghi nợ, ghi có và giải phóng khoản giữ. Ngân hàng cũng trả lời tra soát của khách hàng mình, đối chiếu báo cáo bù trừ với sổ của mình và bảo đảm đủ nguồn trên tài khoản thanh toán trước khi quyết toán.
- **NHNN** quản lý tài khoản thanh toán của các ngân hàng và thực hiện thanh toán ròng. Theo kết quả bù trừ do NAPAS gửi, NHNN kiểm tra nguồn, ghi nợ ngân hàng phải trả, ghi có ngân hàng được nhận và đối soát sổ quyết toán. Trong mô hình, người vận hành trung tâm thao tác quyết toán thay cho NHNN nên cột VHTT có R ở hai dòng cuối. Trách nhiệm cuối cùng (A) vẫn thuộc NHNN.

Ma trận cho thấy ba ranh giới mà các phần sau phải bảo đảm. Thứ nhất, khách hàng chỉ làm việc với ngân hàng của mình và không trực tiếp tương tác với trung tâm. Thứ hai, ghi nợ thuộc trách nhiệm của ngân hàng gửi, ghi có thuộc trách nhiệm của ngân hàng nhận. Thứ ba, quản trị viên không xử lý lệnh và người vận hành không xét duyệt thành viên. Hai vai trò này dùng thông tin đăng nhập riêng, tách khỏi chữ ký mà ngân hàng dùng để gửi lệnh (mục 2.2).

### 2.1.3. Biểu đồ phân rã chức năng

Biểu đồ phân rã chức năng (BFD) chia công việc của hệ thống thành các nhóm chức năng, sau đó chia mỗi nhóm thành các chức năng con. Mỗi chức năng được đặt tên theo công việc nghiệp vụ mà trung tâm phải thực hiện, không theo cách tổ chức chương trình. Hình 2.2 chỉ gồm chức năng của trung tâm mô phỏng. Các công việc như xác nhận lệnh bằng mã OTP, giữ tiền, ghi có hay ghi nợ tài khoản khách hàng không thuộc cây này vì ngân hàng thành viên thực hiện chúng trên sổ của mình (Bảng 2.2).

![Cây chức năng của trung tâm gồm năm nhóm: quản lý thành viên, chuyển mạch lệnh, bù trừ, quyết toán, giám sát và xử lý sự cố](../assets/diagrams/bfd-chuc-nang-trung-tam.png)

*Hình 2.2. Biểu đồ phân rã chức năng của hệ thống trung tâm*

Cây gồm năm nhóm với 19 chức năng con.

- **Quản lý thành viên** xác định ngân hàng nào được tham gia. Trung tâm tiếp nhận và xét duyệt hồ sơ, giao khóa ký và yêu cầu ngân hàng chứng minh quyền sở hữu khóa trước khi kích hoạt. Quản trị viên có thể đình chỉ một thành viên khi cần. Danh bạ chỉ gồm các ngân hàng đang hoạt động và đã có tuyến nhận lệnh.
- **Chuyển mạch lệnh** xử lý từng lệnh riêng lẻ. Trước khi Đạt xác nhận, trung tâm chuyển yêu cầu tra cứu người thụ hưởng từ A đến B. Khi nhận lệnh, trung tâm xác thực chữ ký và tư cách thành viên của A, kiểm tra nội dung, loại lệnh trùng rồi cấp biên nhận. Khi quy tắc được bật, trung tâm kiểm soát hạn mức mỗi lệnh và số lệnh của từng tài khoản gửi. Sau đó trung tâm chuyển lệnh đến B, ghi nhận kết quả và trả trạng thái khi A tra cứu.
- **Bù trừ** tập hợp các lệnh đã được chấp nhận thành từng kỳ. Khi chốt kỳ, trung tâm tính tổng gửi đi, tổng nhận về và vị thế ròng của từng ngân hàng, sau đó cung cấp báo cáo để ngân hàng đối chiếu với sổ của mình.
- **Quyết toán** thực hiện nghĩa vụ ròng của từng kỳ theo thứ tự chốt. Trong thực tế, NHNN thực hiện bước này (mục 2.1.1). Mô hình mô phỏng tài khoản thanh toán của các ngân hàng, ghi nhận khoản bổ sung nguồn và đối soát sổ quyết toán.
- **Giám sát và xử lý sự cố** giúp người vận hành tra cứu một giao dịch qua các bước xử lý và quyết định cách xử lý tiếp đối với lệnh chưa rõ kết quả.

Chuyển mạch xử lý từng lệnh, bù trừ tập hợp nhiều lệnh thành một kỳ, còn quyết toán thực hiện nghĩa vụ của cả kỳ. Bốn nhóm đầu tương ứng với bốn luồng phân tích ở các mục 2.2 đến 2.5. Riêng chức năng xác thực ngân hàng gửi được trình bày cùng luồng xác thực thành viên ở mục 2.2 vì chức năng này phụ thuộc vào tư cách thành viên và khóa ký. Các chức năng giám sát và xử lý sự cố được trình bày trong luồng có sự cố tương ứng.

## 2.2. Luồng 1 – Xác thực thành viên tại cổng vào

### 2.2.1. Bài toán

Lệnh đến cổng vào từ hệ thống của một tổ chức khác qua mạng. Trước khi ghi biên nhận, trung tâm phải trả lời bốn câu hỏi. Ngân hàng nào đã gửi lệnh? Nội dung có bị sửa trên đường truyền không? Đây có phải bản phát lại của một lệnh cũ không? Ngân hàng gửi còn quyền gửi lệnh không? Trạng thái thành viên và khóa công khai lại nằm ở dịch vụ thành viên, một tiến trình khác với cổng vào. Ngoài ra, khóa riêng dùng để ký phải đến đúng ngân hàng mà không bị lộ trên đường giao.

### 2.2.2. Phân công trách nhiệm

Dịch vụ thành viên là nơi ghi duy nhất của hồ sơ, trạng thái thành viên, khóa công khai hiện hành và bằng chứng sở hữu khóa. Cổng vào là nơi ghi duy nhất của biên nhận, bằng chứng xác thực và mã chống phát lại đã dùng. Cổng vào không giữ khóa quản trị của dịch vụ thành viên. Cổng vào chỉ tra cứu bằng một khóa riêng chỉ có quyền đọc. Sau khi nhận khóa, chỉ ngân hàng giữ khóa riêng và không yêu cầu nào gửi kèm khóa này.

*Bảng 2.3. Ba loại thông tin xác thực và phạm vi sử dụng*

| Thông tin xác thực | Người dùng | Được phép | Không thay thế cho |
| --- | --- | --- | --- |
| Phiên cổng thành viên | Đại diện ngân hàng | Nhận khóa một lần, chứng minh sở hữu khóa | Chữ ký ngân hàng khi gửi lệnh |
| Chữ ký số của ngân hàng | Hệ thống ngân hàng | Gửi lệnh, tra cứu trạng thái, tra cứu người thụ hưởng, đọc danh bạ và báo cáo bù trừ của mình | Phiên vận hành hoặc quyền quản trị |
| Phiên vận hành, khóa quản trị | Người vận hành, quản trị viên trung tâm | Xét duyệt thành viên; theo dõi lệnh, chốt kỳ, quyết toán | Chữ ký ngân hàng gửi |

### 2.2.3. Luồng xử lý

**Giai đoạn chuẩn bị** diễn ra một lần cho mỗi ngân hàng.

1. Quản trị viên phê duyệt hồ sơ. Dịch vụ thành viên tạo thành viên ở trạng thái chưa hoạt động, sinh cặp khóa Ed25519 và lưu khóa công khai. Khóa riêng được mã hóa trong thời gian chờ giao.
2. Đại diện ngân hàng đăng nhập cổng thành viên và nhận khóa riêng. Khóa chỉ được giao một lần.
3. Ngân hàng ký một thử thách do dịch vụ thành viên cấp. Dịch vụ thành viên kiểm tra chữ ký bằng khóa công khai và ghi bằng chứng sở hữu khóa.
4. Quản trị viên kích hoạt thành viên. Yêu cầu kích hoạt trước khi có bằng chứng sở hữu khóa bị từ chối.

**Với mỗi lệnh**, ví dụ lệnh 500.000 đồng của Đạt, các bước như sau.

1. Ngân hàng A ký nội dung gồm phương thức, đường dẫn, mã ngân hàng gửi, thời điểm, mã chống phát lại (nonce), khóa chống trùng của yêu cầu và giá trị băm của nguyên văn thông điệp XML.
2. Cổng vào kiểm tra tiêu đề, kích thước và lược đồ XML. Ngân hàng phục vụ người chuyển ghi trong lệnh phải khớp với ngân hàng khai báo.
3. Cổng vào kiểm tra thời điểm ký nằm trong khoảng 5 phút. Sau đó cổng vào tra cứu trạng thái và khóa hiện hành của A tại dịch vụ thành viên ở mỗi yêu cầu, không dùng bộ nhớ đệm. Nếu không tra cứu được, yêu cầu bị từ chối tạm thời để ngân hàng gửi lại.
4. Cổng vào xác minh chữ ký, kiểm tra các quy ước của mô hình và kiểm tra ngân hàng nhận B đang hoạt động.
5. Trong một giao dịch cơ sở dữ liệu, cổng vào khóa theo thứ tự: khóa chống trùng, mã chống phát lại, mã thông điệp, mã giao dịch toàn hệ thống. Cổng vào ghi biên nhận, bằng chứng xác thực, mã chống phát lại, việc cần bàn giao và bản ghi chống trùng, rồi xác nhận giao dịch.
6. Chỉ sau khi xác nhận giao dịch, cổng vào trả “đã tiếp nhận, chờ xử lý”. Yêu cầu này không gọi chuyển mạch.

### 2.2.4. Thông điệp ISO 20022 và các lớp kiểm tra

Để A và trung tâm cùng hiểu lệnh của Đạt, hai bên cần thống nhất cách biểu diễn người chuyển, người nhận, ngân hàng phục vụ, số tiền và các mã tham chiếu. Nhóm chọn thông điệp chuyển tiền khách hàng giữa các định chế tài chính **pacs.008.001.08** trong danh mục ISO 20022 [4]. Việc cố định phiên bản cho phép các bên dùng chung một lược đồ XML để kiểm tra cấu trúc trước khi xử lý nghiệp vụ.

*Bảng 2.4. Các lớp kiểm tra lệnh chuyển tiền trong mô hình*

| Lớp kiểm tra | Nội dung cần xác định | Ví dụ bị từ chối |
| --- | --- | --- |
| Cấu trúc XML | Đúng phiên bản, thứ tự phần tử, trường bắt buộc và kiểu dữ liệu theo lược đồ | Thiếu mã tham chiếu đầu cuối hoặc dùng sai phiên bản |
| Quy ước của mô hình | Một giao dịch trong mỗi thông điệp, số tiền nguyên dương bằng đồng Việt Nam, có mã theo dõi giao dịch duy nhất | Khai báo hai giao dịch hoặc sử dụng ngoại tệ |
| Quyền gửi và tính toàn vẹn | Thành viên đủ điều kiện, ngân hàng gửi khớp với lệnh, chữ ký hợp lệ với khóa hiện hành | Nội dung bị sửa sau khi ký |
| Đối chiếu giao dịch | Mã thông điệp trong phạm vi ngân hàng gửi và mã giao dịch trên toàn hệ thống | Dùng lại mã giao dịch của lệnh khác |

Mã thông điệp (MsgId) giúp A tìm lại thông điệp mình đã lập. Mã tham chiếu giao dịch duy nhất xuyên suốt (UETR) giúp phân biệt các giao dịch trên toàn hệ thống. Khóa chống trùng của yêu cầu lại phục vụ việc gửi lại một lần gọi khi mất phản hồi. Nếu A tạo khóa yêu cầu mới nhưng vẫn dùng mã giao dịch cũ, trung tâm vẫn phải phát hiện lệnh trùng.

Lược đồ cơ sở cho phép một thông điệp chứa nhiều giao dịch. Nhóm giới hạn mỗi thông điệp ở một giao dịch để một biên nhận tương ứng với một kết quả xử lý. Nhờ đó, khi mất phản hồi, A có thể đối chiếu trực tiếp khoản giữ với lệnh cần tra cứu. Việc kiểm tra tài khoản thụ hưởng có tồn tại hay không vẫn cần dữ liệu của B.

### 2.2.5. Các điểm cần chốt

*Bảng 2.5. Các điểm cần chốt đối với xác thực thành viên*

| Câu hỏi | Các lựa chọn | Lựa chọn của thiết kế | Lý do |
| --- | --- | --- | --- |
| Xác thực ngân hàng gửi bằng gì? | (a) Khóa truy cập dùng chung; (b) TLS hai chiều; (c) Chữ ký số trên từng thông điệp | (c) | Chữ ký gắn với nội dung, lưu được làm bằng chứng. Khóa dùng chung không chứng minh nội dung còn nguyên. TLS hai chiều chưa triển khai |
| Ai sinh cặp khóa? | (a) Ngân hàng tự sinh, nộp khóa công khai; (b) Trung tâm sinh, giao khóa riêng một lần | (b), kèm chứng minh sở hữu | Đơn giản cho mô phỏng. Khóa được mã hóa khi chờ giao và chỉ giao một lần. Đổi lại, trung tâm từng nắm khóa riêng |
| Đọc trạng thái thành viên ở đâu? | (a) Cổng vào giữ bản sao; (b) Tra cứu dịch vụ thành viên ở mỗi yêu cầu | (b) | Đình chỉ có hiệu lực ngay ở yêu cầu kế tiếp. Đổi lại, dịch vụ thành viên ngừng thì cổng vào từ chối lệnh |
| Chống phát lại thế nào? | (a) Chỉ kiểm tra thời điểm; (b) Mã dùng một lần kèm khoảng thời gian | (b), khoảng 5 phút | Thời điểm giới hạn tuổi của thông điệp, mã dùng một lần chặn phát lại trong khoảng đó |
| Gửi lại khi mất phản hồi? | (a) Lập lệnh mới; (b) Giữ nguyên thông điệp và khóa chống trùng, ký lại với mã chống phát lại mới | (b) | Cổng vào trả lại biên nhận cũ, không tạo lệnh thứ hai |
| Kích hoạt thành viên khi nào? | (a) Ngay khi phê duyệt; (b) Sau khi chứng minh sở hữu khóa | (b) | Tránh kích hoạt ngân hàng chưa thực sự giữ khóa |

### 2.2.6. Hệ quả

Cổng vào phụ thuộc trực tiếp vào dịch vụ thành viên. Khi dịch vụ thành viên ngừng, cổng vào từ chối lệnh nhưng bản thân cổng vào vẫn hoạt động. Đây là đánh đổi có chủ ý giữa tính sẵn sàng và tính đúng của quyền gửi lệnh. Quyền được đánh giá tại thời điểm tra cứu. Nếu quản trị viên đình chỉ thành viên sau khi tra cứu nhưng trước khi cổng vào ghi biên nhận, lệnh đó vẫn được nhận. Chuyển mạch kiểm tra lại trạng thái của hai ngân hàng khi xử lý, nên lệnh như vậy bị từ chối ở luồng 2 (mục 2.3.3). Hệ thống chưa có quy trình xoay vòng hay thu hồi khóa theo phiên bản. Thay khóa công khai chỉ làm chữ ký cũ bị từ chối ở các yêu cầu sau.

## 2.3. Luồng 2 – Chuyển mạch

### 2.3.1. Bài toán

Sau khi có biên nhận, lệnh phải đến B để ghi có. Tiền của Đạt nằm ở sổ của A, tài khoản của Hiếu nằm ở sổ của B, kết quả nằm ở sổ của trung tâm. Ba cơ sở dữ liệu thuộc ba tổ chức, không có giao dịch chung. Muốn ghi nợ và ghi có nguyên tử thì phải khóa sổ hai ngân hàng qua mạng và chờ cả hai cùng sẵn sàng. Điều này không chấp nhận được khi các ngân hàng là tổ chức độc lập. Khó nhất là trường hợp mất phản hồi: lệnh chưa đến B và B đã ghi có nhưng phản hồi bị mất có cùng biểu hiện tại trung tâm (mục 1.2).

### 2.3.2. Phân công trách nhiệm

Ngân hàng A ghi khoản giữ, lệnh đi và bút toán ghi nợ. Cổng vào ghi biên nhận và việc cần bàn giao. Chuyển mạch ghi kết quả của từng lệnh và giữ danh bạ tuyến, tức địa chỉ và khóa kết nối riêng của từng ngân hàng nhận. Ngân hàng B ghi bút toán ghi có và bản ghi tiền đến. Chuyển mạch không giữ khóa quản trị của dịch vụ thành viên. Chuyển mạch chỉ tra cứu trạng thái bằng khóa chỉ đọc.

### 2.3.3. Luồng xử lý

1. Đạt xác nhận lệnh bằng mã OTP. A kiểm tra số dư khả dụng, giữ 500.000 đồng, lưu lệnh cùng khóa chống trùng, rồi ký và gửi lệnh qua luồng 1 (mục 2.2.3).
2. Cổng vào ghi biên nhận và việc cần bàn giao trong cùng một giao dịch (hộp thư đi).
3. Tiến trình nền của chuyển mạch nhận một việc với thời hạn giữ việc 120 giây. Nhiều tiến trình có thể nhận việc song song, nhưng mỗi việc chỉ do một tiến trình giữ tại một thời điểm.
4. Chuyển mạch đọc lệnh, kiểm tra A và B đang hoạt động và B đã có tuyến nhận lệnh. Nếu không, lệnh bị từ chối cuối cùng. Khi kiểm soát hạn mức và tần suất được bật, lệnh có số tiền vượt hạn mức hoặc vượt số lệnh cho phép của tài khoản gửi trong cửa sổ thời gian cũng bị từ chối cuối cùng. Phép đếm và việc ghi lệnh nằm trong cùng một giao dịch, khóa theo tài khoản gửi. Nếu đạt, chuyển mạch ghi lệnh ở trạng thái “đang xử lý” với một mã lệnh cố định và xác nhận giao dịch trước khi gọi B.
5. Chuyển mạch gọi B, gửi kèm mã lệnh và khóa chống trùng suy ra từ mã lệnh. Lời gọi nằm ngoài giao dịch cơ sở dữ liệu của trung tâm và có thời gian chờ 5 giây.
6. B kiểm tra tài khoản của Hiếu. B ghi có và ghi bản ghi tiền đến trong một giao dịch, chống trùng theo mã lệnh, rồi trả kết quả chấp nhận hoặc từ chối.
7. Chuyển mạch ghi kết quả kèm bằng chứng. Hết thời gian chờ, lỗi mạng hoặc phản hồi sai hợp đồng được ghi là “chưa rõ”. Khi lệnh được chấp nhận, chuyển mạch gán cho giao dịch một số thứ tự tăng liên tục trong cùng lần xác nhận, dùng cho luồng 3.
8. Với lệnh chưa rõ, việc bàn giao được hẹn thử lại với độ trễ tăng dần, tối đa 300 giây, tối đa 8 lần. Mỗi lần thử dùng cùng mã lệnh, nên B trả lại kết quả cũ thay vì ghi có lần hai. Hết lượt, việc chuyển sang “lỗi bàn giao” để người vận hành đối soát rồi đưa lại vào hàng đợi.
9. A tra cứu trạng thái theo mã biên nhận bằng yêu cầu có chữ ký. Khi lệnh được chấp nhận, A ghi nợ và xóa khoản giữ. Khi lệnh bị từ chối, A giải phóng khoản giữ. Khi kết quả chưa rõ, A giữ nguyên.

### 2.3.4. Các trạng thái quan sát độc lập

Giả sử đầu ngày Đạt có 1.200.000 đồng tại A và Hiếu có 400.000 đồng tại B. Đạt chuyển cho Hiếu 500.000 đồng. B ghi có thành công nhưng phản hồi bị mất. Số dư sổ của Đạt phản ánh các bút toán đã ghi, còn số dư khả dụng là phần Đạt có thể tiếp tục sử dụng sau khi trừ khoản đang giữ.

*Bảng 2.6. Diễn biến của lệnh 500.000 đồng khi mất phản hồi, các số tiền tính bằng đồng*

| Mốc quan sát | Kết quả tại trung tâm | Sổ Đạt / khả dụng | Sổ Hiếu | Bù trừ và quyết toán |
| --- | --- | ---: | ---: | --- |
| A vừa giữ tiền | Chưa tiếp nhận | 1.200.000 / 700.000 | 400.000 | Chưa đủ điều kiện |
| A nhận biên nhận | Đã tiếp nhận | 1.200.000 / 700.000 | 400.000 | Chưa đủ điều kiện |
| B đã ghi có, trung tâm hết thời gian chờ | Chưa rõ kết quả | 1.200.000 / 700.000 | 900.000 | Nếu chốt lúc này, lệnh phải chờ kỳ sau |
| B trả lại kết quả cũ, A chưa tra cứu | Đã chấp nhận | 1.200.000 / 700.000 | 900.000 | Đã đủ điều kiện bù trừ |
| A đã đối chiếu và ghi nợ | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Chờ chốt kỳ trong kịch bản này |
| Kỳ đã chốt | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Đã bù trừ, chờ quyết toán |
| Kỳ đã quyết toán | Đã chấp nhận | 700.000 / 700.000 | 900.000 | Đã hoàn tất trên sổ mô phỏng |

Tại thời điểm mất phản hồi, tổng số dư sổ của hai khách hàng tạm thời là 2.100.000 đồng. Trong đó, A đang giữ 500.000 đồng nên tổng số tiền hai người có thể sử dụng vẫn là 1.600.000 đồng. Khi A ghi nợ, ngân hàng đồng thời xóa khoản giữ tương ứng. Số dư khả dụng của Đạt vẫn là 700.000 đồng. Nếu A trừ tiếp 500.000 đồng vào số dư khả dụng, Đạt sẽ chịu tác động của cùng lệnh hai lần.

Thứ tự trong bảng mô tả một lần xử lý có thể xảy ra. Sau khi trung tâm ghi nhận chấp nhận, tác vụ đối chiếu tại A và tác vụ chốt kỳ có thể chạy độc lập. Người vận hành cần tra cứu riêng kết quả chuyển mạch, trạng thái khoản giữ tại A, kết quả ghi có tại B, kỳ chứa giao dịch và tình trạng quyết toán của kỳ đó.

### 2.3.5. Các điểm cần chốt

*Bảng 2.7. Các điểm cần chốt đối với chuyển mạch*

| Câu hỏi | Các lựa chọn | Lựa chọn của thiết kế | Lý do |
| --- | --- | --- | --- |
| Cổng vào chuyển lệnh sang chuyển mạch thế nào? | (a) Gọi trực tiếp trong yêu cầu nhận lệnh; (b) Ghi việc vào hộp thư đi cùng giao dịch, tiến trình nền nhận việc | (b) | Lệnh đã có biên nhận không mất khi chuyển mạch ngừng. Không cần thêm hệ thống hàng đợi thông điệp |
| Có dùng giao dịch phân tán khóa sổ hai ngân hàng? | (a) Có, cam kết hai pha; (b) Không, mỗi bên giao dịch cục bộ kèm mã lệnh cố định và đối soát | (b) | B ngừng thì A không bị khóa. Các ngân hàng không để trung tâm điều phối giao dịch trên sổ của mình |
| Hết thời gian chờ B thì kết luận gì? | (a) Thất bại; (b) Chưa rõ, thử lại cùng mã lệnh | (b) | B có thể đã ghi có. Kết luận thất bại sẽ làm A giải phóng tiền sai |
| A biết kết quả bằng cách nào? | (a) Trung tâm gọi lại A; (b) A tự tra cứu bằng yêu cầu có chữ ký | (b) | Đơn giản, A chủ động đối soát khi khôi phục. Chưa có thông điệp trả kết quả theo chuẩn |
| A giữ tiền hay ghi nợ trước khi gửi? | (a) Ghi nợ trước, hoàn lại khi thất bại; (b) Giữ tiền, ghi nợ khi chấp nhận | (b) | Không phát sinh bút toán hoàn khi lệnh bị từ chối; khách hàng không chi được phần đang giữ |
| Bàn giao thất bại hết lượt thì sao? | (a) Coi là từ chối, giải phóng tiền; (b) Đánh dấu lỗi bàn giao, người vận hành đối soát rồi đưa lại hàng đợi | (b) | Lỗi bàn giao không chứng minh B chưa ghi có |
| Kiểm soát hạn mức, tần suất ở đâu và đếm thế nào khi nhiều bản sao? | (a) Mỗi bản sao chuyển mạch tự đếm; (b) Đếm trên cơ sở dữ liệu dùng chung, khóa theo tài khoản gửi trong giao dịch tạo lệnh | (b), tại chuyển mạch trước khi gọi B; mặc định tắt | Tự đếm cho phép mỗi bản sao cho qua đủ ngưỡng nên tổng vượt ngưỡng. Lệnh vượt bị từ chối cuối cùng, A giải phóng khoản giữ; gửi lại không chiếm thêm lượt |

### 2.3.6. Hệ quả

Khi B ngừng lâu, khoản giữ tại A kéo dài và Đạt thấy lệnh “đang xử lý”. Đây là đánh đổi để không ghi sai tiền. B ghi có trước khi A ghi nợ. Trong khoảng đó, tổng số dư sổ của khách hàng tạm thời tăng, nhưng khoản giữ bảo đảm tổng số tiền có thể sử dụng không đổi (Bảng 2.6). Chênh lệch giữa hai ngân hàng được xử lý ở luồng 3 và luồng 4. Hệ thống không khẳng định mỗi thông điệp chỉ được truyền đúng một lần. Hệ thống chỉ bảo đảm tác động lên tiền xảy ra một lần nhờ chống trùng bền vững ở nơi ghi. Tra soát và hoàn trả sau khi lệnh đã được chấp nhận nằm ngoài phạm vi. Kiểm soát hạn mức và tần suất chỉ dựa trên hai ngưỡng cấu hình, chưa có quy trình xem xét hay điều tra giao dịch đáng ngờ.

## 2.4. Luồng 3 – Bù trừ

### 2.4.1. Bài toán

Giao dịch đã được chấp nhận nằm ở chuyển mạch, còn kỳ bù trừ và nghĩa vụ nằm ở dịch vụ bù trừ. Hai dịch vụ là hai tiến trình tách biệt, không có giao dịch chung. Kỳ phải chốt được khi còn lệnh đang xử lý hoặc chưa rõ. Kết quả của các lệnh này có thể đến sau thời điểm chốt. Việc chốt có thể do người vận hành thực hiện hoặc do nhiều bản sao tiến trình chốt tự động. Dù vậy, mỗi giao dịch phải thuộc đúng một kỳ.

### 2.4.2. Phân công trách nhiệm

Chuyển mạch gán số thứ tự liên tục cho mỗi giao dịch được chấp nhận và cung cấp một nguồn chỉ đọc theo số thứ tự này. Dịch vụ bù trừ kéo dữ liệu theo con trỏ, lưu bản sao giao dịch, chốt kỳ và tính nghĩa vụ. Dịch vụ bù trừ không đọc trực tiếp dữ liệu của chuyển mạch. Người vận hành chốt kỳ thủ công. Tiến trình chốt tự động là tùy chọn bật riêng. Ngân hàng đọc báo cáo bù trừ của mình qua cổng vào bằng yêu cầu có chữ ký.

### 2.4.3. Luồng chốt kỳ

1. Người vận hành gửi yêu cầu chốt kèm một mã yêu cầu duy nhất. Tiến trình tự động suy ra mã yêu cầu từ khung thời gian của phiên, nên nhiều bản sao chỉ tạo tối đa một kỳ cho mỗi phiên.
2. Nếu mã yêu cầu đã có kỳ, dịch vụ trả lại kỳ cũ và không kéo dữ liệu.
3. Dịch vụ kéo dữ liệu từ số thứ tự lớn nhất đã nhận. Điểm chốt là số thứ tự lớn nhất tại lần đọc đầu tiên. Số thứ tự phải tăng liên tục. Bản đã nhận trước đó phải khớp tuyệt đối với bản đọc lại.
4. Các giao dịch mới được lưu trong một giao dịch cơ sở dữ liệu riêng.
5. Trong giao dịch chốt, dịch vụ chọn các giao dịch chưa thuộc kỳ nào và có số thứ tự không vượt điểm chốt. Dịch vụ tính phải trả, phải nhận, vị thế ròng của từng ngân hàng và kiểm tra bất biến. Kỳ được gán ngày làm việc theo giờ Việt Nam và số phiên trong ngày. Số lượng và số tiền của lệnh đang xử lý hoặc chưa rõ được ghi nhận là phần chuyển sang kỳ sau.
6. Mỗi ngân hàng tra cứu báo cáo bù trừ bằng yêu cầu có chữ ký và chỉ thấy nghĩa vụ của mình.

### 2.4.4. Vị thế ròng đa phương

Với hai ngân hàng, có thể tính nghĩa vụ bằng cách lấy chênh lệch giữa hai chiều chuyển tiền. Khi có thêm thành viên, nhóm tính một vị thế ròng cho mỗi ngân hàng trong kỳ, bằng **tổng nhận vào trừ tổng gửi đi**. Vị thế âm là số phải trả, vị thế dương là số được nhận. Chẳng hạn, trong cùng một kỳ, Đạt chuyển cho Hiếu 500.000 đồng, Hiếu chuyển lại cho Đạt 200.000 đồng và B gửi thêm một lệnh 150.000 đồng sang ngân hàng C (Bảng 2.8).

*Bảng 2.8. Vị thế ròng của ba ngân hàng trong một kỳ, các số tiền tính bằng đồng*

| Ngân hàng | Tổng gửi đi | Tổng nhận vào | Vị thế ròng |
| --- | ---: | ---: | ---: |
| A | 500.000 | 200.000 | −300.000 (phải trả) |
| B | 350.000 | 500.000 | +150.000 (được nhận) |
| C | 0 | 150.000 | +150.000 (được nhận) |
| Tổng | 850.000 | 850.000 | 0 |

Mỗi lệnh được cộng vào tổng gửi của bên này và tổng nhận của bên kia, nên tổng vị thế của các thành viên luôn bằng 0. B vừa nhận tiền từ A vừa có nghĩa vụ với C, nhưng trên sổ quyết toán B chỉ cần một bút toán ghi có ròng.

### 2.4.5. Các điểm cần chốt

*Bảng 2.9. Các điểm cần chốt đối với bù trừ*

| Câu hỏi | Các lựa chọn | Lựa chọn của thiết kế | Lý do |
| --- | --- | --- | --- |
| Quyết toán từng món hay ròng theo kỳ? | (a) Từng món theo thời gian thực; (b) Bù trừ ròng theo kỳ | (b) | Gộp các nghĩa vụ đối ứng trước khi ghi sổ, giảm số bút toán và nhu cầu nguồn |
| Ròng song phương hay đa phương? | (a) Từng cặp ngân hàng; (b) Một vị thế cho mỗi ngân hàng | (b) | Mỗi ngân hàng chỉ có một bút toán quyết toán mỗi kỳ (Bảng 2.8) |
| Bù trừ lấy giao dịch thế nào? | (a) Chuyển mạch đẩy sự kiện qua hệ thống hàng đợi; (b) Bù trừ kéo theo số thứ tự; (c) Đọc chung bảng | (b) | Số thứ tự liên tục cho phép phát hiện thiếu giao dịch. Không thêm hạ tầng, không đọc chéo dữ liệu dịch vụ khác |
| Lệnh chưa rõ lúc chốt? | (a) Chờ có kết quả mới chốt; (b) Bỏ qua; (c) Không đưa vào kỳ, ghi nhận và chuyển kỳ sau | (c) | Không chặn việc chốt và không bỏ sót giao dịch |
| Ai gán ngày làm việc và số phiên? | (a) Người vận hành nhập; (b) Hệ thống gán | (b) | Tránh nhập sai ngày hoặc trùng phiên |
| Có tạo kỳ không có giao dịch? | (a) Có; (b) Không | (b) | Kỳ rỗng không có nghĩa vụ cần quyết toán |

### 2.4.6. Hệ quả

Từ lúc B ghi có cho Hiếu đến lúc kỳ được quyết toán, B phải chờ các thành viên hoàn thành nghĩa vụ. Khoảng chờ này kéo dài nếu một thành viên thiếu nguồn. Kỳ đã chốt không bị sửa, trừ trạng thái quyết toán. Vì lệnh chưa rõ chuyển sang kỳ sau, tổng lệnh ngân hàng thấy trong ngày có thể khác nghĩa vụ của một kỳ. Ngân hàng phải đối chiếu theo kỳ chứ không theo ngày. Mô hình chưa có lịch phiên cố định theo giờ, ngày nghỉ, phí hay nhiều loại tiền.

## 2.5. Luồng 4 – Quyết toán

### 2.5.1. Bài toán

Trong thực tế, NHNN quyết toán nghĩa vụ ròng trên tài khoản thanh toán của các ngân hàng (mục 2.1.1). Mô hình thay NHNN bằng một sổ quyết toán mô phỏng. Ngân hàng phải trả ròng có thể thiếu nguồn. Các kỳ có thể tồn đọng thành hàng đợi. Nhiều người vận hành hoặc nhiều bản sao tiến trình quyết toán tự động có thể cùng thao tác trên một kỳ. Phản hồi của thao tác quyết toán cũng có thể bị mất.

### 2.5.2. Phân công trách nhiệm

Dịch vụ quyết toán ghi tài khoản quyết toán, khoản bổ sung nguồn, bút toán và lịch sử lần thử. Dịch vụ này nằm cùng dịch vụ bù trừ. Người vận hành nhập khoản bổ sung nguồn thay cho giao dịch chuyển vốn thật và ra lệnh quyết toán. Tiến trình quyết toán tự động là tùy chọn bật riêng. Ngân hàng chịu trách nhiệm bảo đảm đủ nguồn và xem trạng thái quyết toán qua báo cáo bù trừ.

### 2.5.3. Luồng quyết toán

1. Người vận hành yêu cầu quyết toán một kỳ kèm khóa chống trùng. Tiến trình tự động lấy kỳ đứng đầu hàng đợi.
2. Giao dịch ghi lấy khóa ghi chung của dịch vụ. Chốt kỳ, bổ sung nguồn và quyết toán dùng cùng khóa này.
3. Nếu kỳ đã được quyết toán, dịch vụ trả lại kết quả cũ.
4. Nếu kỳ không đứng đầu hàng đợi theo ngày làm việc và số phiên, yêu cầu bị từ chối và không ghi lần thử.
5. Dịch vụ kiểm tra tổng vị thế bằng 0 và số dư cộng vị thế của mọi ngân hàng không âm.
6. Nếu đủ điều kiện, dịch vụ cập nhật số dư, ghi bút toán, ghi lần thử thành công, chuyển kỳ sang đã quyết toán rồi xác nhận giao dịch.
7. Nếu thiếu nguồn, dịch vụ ghi lần thử bị từ chối kèm số thiếu của từng ngân hàng, xác nhận giao dịch rồi mới trả lỗi. Số dư và sổ không đổi.
8. Người vận hành bổ sung nguồn rồi thử lại. Chức năng đối soát tính lại bút toán mong đợi từ các kỳ và khoản bổ sung nguồn, rồi so với sổ và số dư.

Các kỳ đã chốt được quyết toán theo thứ tự ngày làm việc và số phiên trong ngày. Quy tắc vào trước, xử lý trước (FIFO) giúp người vận hành tái hiện diễn biến số dư theo thứ tự kỳ. Hệ quả là một kỳ thiếu nguồn có thể giữ lại cả những kỳ sau đã đủ nguồn.

### 2.5.4. Các điểm cần chốt

*Bảng 2.10. Các điểm cần chốt đối với quyết toán*

| Câu hỏi | Các lựa chọn | Lựa chọn của thiết kế | Lý do |
| --- | --- | --- | --- |
| Thứ tự quyết toán các kỳ? | (a) Tùy ý; (b) Theo thứ tự chốt (FIFO) | (b) | Vị thế của kỳ sau được tính trên giả định kỳ trước đã hoàn tất |
| Kỳ thiếu nguồn xử lý thế nào? | (a) Quyết toán một phần; (b) Loại thành viên thiếu nguồn và tính lại kỳ; (c) Từ chối cả kỳ, chờ bổ sung nguồn | (c) | Không ghi sổ một phần. Loại thành viên và tính lại cần quy tắc pháp lý, ngoài phạm vi |
| Nhiều bên cùng quyết toán một kỳ? | (a) Khóa phân tán riêng; (b) Một khóa ghi trong cơ sở dữ liệu kèm trạng thái kỳ | (b) | Bên đầu ghi sổ, các bên sau thấy kỳ đã quyết toán và nhận kết quả cũ |
| Có lưu lần thử bị từ chối? | (a) Không; (b) Có, xác nhận trước khi trả lỗi | (b) | Người vận hành biết kỳ đã thử bao nhiêu lần, thiếu bao nhiêu |
| Có quyết toán tự động? | (a) Luôn bật; (b) Tùy chọn bật | (b) | Tiến trình tự động dừng ở kỳ thiếu nguồn và không ghi lần thử lặp khi số thiếu không đổi |

### 2.5.5. Hệ quả

Một kỳ thiếu nguồn chặn toàn bộ các kỳ sau. Mô hình chưa có hạn mức tín dụng nội ngày, tài sản bảo đảm hay lịch quyết toán. Khóa ghi chung tuần tự hóa mọi thao tác ghi của dịch vụ bù trừ và quyết toán. Nhóm chấp nhận điều này vì quyết toán diễn ra theo kỳ, tần suất thấp. Quyết toán trên sổ mô phỏng không có tính cuối cùng về mặt pháp lý. Mỗi kỳ vẫn giải thích được biến động trên sổ quyết toán hoặc lý do còn chờ nhờ lịch sử lần thử (YC11).

## 2.6. Các kịch bản kiểm chứng đặc thù

Bốn kịch bản dưới đây tạo các tình huống phân tán tiêu biểu trên môi trường thực nghiệm, đều dùng ví dụ Đạt chuyển tiền cho Hiếu. Các kịch bản không thay cho kiểm thử từng dịch vụ. Cơ chế xử lý được trình bày ở Phần 4, cách thực hiện và kết quả ở Phần 5.

*Bảng 2.11. Các kịch bản kiểm chứng đặc thù*

| Mã | Luồng | Tình huống, cách tạo sự cố | Kết quả mong đợi | YC kiểm chứng |
| --- | --- | --- | --- | --- |
| KB-01 | 1, 2 | Đạt chuyển 500.000 đồng cho Hiếu; số dư ban đầu của Đạt 1.200.000 đồng, của Hiếu 400.000 đồng | Lệnh có chữ ký được tiếp nhận và đến đúng B. A ghi nợ một lần, B ghi có một lần cùng 500.000 đồng, không còn khoản giữ | YC1, YC3, YC11 |
| KB-02 | 2 | Ngân hàng B hết thời gian chờ: đóng phản hồi sau khi B đã ghi có, rồi khởi động lại tiến trình chuyển mạch. Phần mở rộng: B trả lời trễ trong khi Đạt dùng giao diện ngân hàng và người vận hành theo dõi trang vận hành | Trung tâm ghi nhận chưa rõ kết quả, A giữ nguyên khoản giữ. Gửi lại cùng mã lệnh, B trả kết quả cũ. Hiếu được ghi có một lần, A ghi nợ một lần | YC3, YC4, YC5 |
| KB-03 | Hạ tầng, xuyên luồng | Tải đồng thời từ nhiều cặp ngân hàng, dừng cưỡng bức một bản sao chuyển mạch. Phần mở rộng: 500 khách hàng gửi gần như cùng lúc (S1); tắt bản chính cơ sở dữ liệu khi đang tải (S2) | Ghi nhận thông lượng, độ trễ, tỷ lệ thành công và số bản sao. Mỗi lệnh đã nhận biên nhận tồn tại đúng một lần sau sự cố; hệ thống tiếp tục phục vụ | YC5, YC9, YC10 |
| KB-04 | 2 | Bật hạn mức mỗi lệnh và số lệnh tối đa trong cửa sổ thời gian; gửi lệnh vượt hạn mức, nhiều lệnh liên tiếp hoặc đồng thời từ một tài khoản, gửi lại lệnh đã bị chặn | Lệnh vi phạm bị từ chối trước khi gọi B, có lý do; A giải phóng khoản giữ. Lệnh đồng thời không vượt ngưỡng. Gửi lại không chiếm thêm lượt | YC12, YC3 |

Các yêu cầu còn lại chưa có kịch bản riêng trong Phần 5. YC1, YC2 và YC8 cần thêm các nhánh từ chối: ký sai khóa, sửa nội dung, phát lại thông điệp và dùng sai loại thông tin xác thực (Bảng 2.3). YC6, YC7 và phần truy vết đến kỳ bù trừ, quyết toán của YC11 thuộc luồng 3 và luồng 4. Mục 5.6 ghi rõ yêu cầu nào đã đạt, đạt một phần hoặc chưa đo.

## 2.7. Tóm tắt quyền sở hữu dữ liệu

*Bảng 2.12. Quyền sở hữu dữ liệu của bốn luồng phân tán*

| Dữ liệu | Nơi ghi chính và vai trò ghi | Bản sao, nơi đọc khác | Hướng đồng bộ | Mức nhất quán |
| --- | --- | --- | --- | --- |
| Hồ sơ, trạng thái thành viên, khóa công khai | Dịch vụ thành viên – quản trị viên; bằng chứng sở hữu khóa do ngân hàng ký | Danh bạ tại các ngân hàng | Thành viên → cổng vào, chuyển mạch, quyết toán (tra cứu mỗi yêu cầu); → ngân hàng (danh bạ định kỳ) | Đúng tại thời điểm tra cứu; danh bạ có thể cũ |
| Tài khoản, khoản giữ, lệnh đi | Ngân hàng gửi – khách hàng xác nhận, hệ thống ngân hàng ghi | Trung tâm nhận lệnh đã ký | Ngân hàng gửi → cổng vào | Nhất quán mạnh trong ngân hàng |
| Biên nhận, bằng chứng xác thực, mã chống phát lại, việc cần bàn giao | Cổng vào | Chuyển mạch đọc lệnh | Cổng vào → chuyển mạch | Nhất quán mạnh, ghi trong một giao dịch |
| Kết quả chuyển mạch từng lệnh | Chuyển mạch, theo bằng chứng của ngân hàng nhận | Cổng vào; ngân hàng gửi tra cứu | Ngân hàng nhận → chuyển mạch → ngân hàng gửi | Nhất quán cuối cùng qua thử lại cùng mã lệnh |
| Bút toán ghi có, bản ghi tiền đến | Ngân hàng nhận | Trung tâm giữ bằng chứng kết quả | Ngân hàng nhận → chuyển mạch | Chống trùng theo mã lệnh |
| Bản sao giao dịch chấp nhận, kỳ, vị thế ròng | Dịch vụ bù trừ – người vận hành hoặc tiến trình chốt | Ngân hàng (chỉ phần của mình) | Chuyển mạch → bù trừ (kéo theo số thứ tự) → ngân hàng | Ảnh chụp tại điểm chốt; kỳ không đổi sau khi chốt |
| Tài khoản quyết toán, bổ sung nguồn, bút toán, lần thử | Dịch vụ quyết toán – người vận hành hoặc tiến trình tự động, thay cho NHNN | Ngân hàng thấy trạng thái quyết toán của kỳ | Bù trừ → quyết toán | Nhất quán mạnh, ghi tuần tự |
| Bản ghi chống trùng của yêu cầu | Dịch vụ nhận yêu cầu | Không có | Không đồng bộ | Lưu 7 ngày; lớp chống trùng nghiệp vụ không hết hạn |

Với cách phân công này, mỗi ngân hàng tự chủ trên sổ của mình. Trung tâm theo dõi được từng lệnh, từng kỳ và từng lần quyết toán mà không cần giao dịch phân tán giữa các site.
