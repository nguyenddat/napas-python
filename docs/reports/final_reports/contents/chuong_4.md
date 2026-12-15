# 4. THIẾT KẾ HỆ THỐNG PHÂN TÁN

Chương này trình bày thiết kế đã được cài đặt cho mô hình chuyển tiền liên ngân hàng. Nội dung đi từ kiến trúc logic, cách đặt dữ liệu tại từng site, các cơ chế chống trùng và giao nhận tin cậy, đến bốn luồng nghiệp vụ, bảo mật liên site và cách triển khai trên máy thực nghiệm. Thiết kế đáp ứng các yêu cầu ở mục 1.4 theo các lựa chọn đã so sánh ở Phần 3. Mọi tham số trong chương lấy từ cấu hình đang chạy. Những phần chưa cài đặt được ghi rõ là **dự kiến** hoặc **ngoài phạm vi**.

## 4.1. Kiến trúc logic

Hệ thống gồm bảy site. Trung tâm NAPAS mô phỏng là một site chạy trên cụm Kubernetes k3s. Năm ngân hàng A, B, C, D, E là năm site độc lập, mỗi ngân hàng là một bản triển khai Docker riêng với cơ sở dữ liệu (CSDL) riêng. Ngân hàng Nhà nước (NHNN) không phải là một hệ thống được kết nối. Vai trò quyết toán của NHNN được mô phỏng bằng sổ quyết toán do trung tâm ghi.

![Kiến trúc tổng thể: ngân hàng A bên trái, trung tâm NAPAS mô phỏng ở giữa với khu tiếp nhận, khu vận hành, cụm ứng dụng, tiến trình nền và tầng dữ liệu, ngân hàng B bên phải, sổ quyết toán mô phỏng NHNN bên dưới](../assets/diagrams/kien-truc-tong-the.png)

*Hình 4.1. Kiến trúc tổng thể của hệ thống phân tán*

Hình 4.1 chỉ vẽ ngân hàng A (gửi) và ngân hàng B (nhận); C, D, E có cấu trúc như A, B. Bảng 4.2 và Bảng 4.3 liệt kê đầy đủ các liên kết. Mỗi ngân hàng gồm khu khách hàng và phòng máy chủ. Phòng máy chủ có ứng dụng ngân hàng (web, API), PostgreSQL riêng chứa sổ tài khoản và khoản giữ, tiến trình đối soát và kho khóa ký. Các số trên hình chỉ các luồng sau.

1. Ngân hàng A gửi lệnh có chữ ký và tra trạng thái lệnh, đi từ ứng dụng ngân hàng qua mạng tới nginx (nét liền). Tiến trình đối soát của A đi cùng đường khi gửi lại hoặc tra trạng thái. Đồng bộ danh bạ, đọc báo cáo bù trừ và chứng minh sở hữu khóa cũng đi theo chiều này.
2. Trung tâm gửi yêu cầu ghi có tới B, đi từ tiến trình bàn giao qua mạng tới ứng dụng ngân hàng B (nét đứt). Tra cứu tài khoản người nhận cũng đi đường này.
3. Các dịch vụ và tiến trình nền đọc, ghi CSDL qua bản chính (nét đậm).
4. Bản chính nhân bản WAL sang hai bản dự phòng; lệnh commit chờ ít nhất một bản dự phòng ghi bền (nét chấm).
5. Quản trị viên và người vận hành dùng trình duyệt, vào trung tâm qua nginx.
6. Sổ quyết toán mô phỏng vai trò NHNN nằm trong CSDL trung tâm, do dịch vụ bù trừ và quyết toán ghi khi quyết toán (nét chấm, không mũi tên).

Trung tâm được chia thành ba tầng (tiếp nhận, ứng dụng, dữ liệu) và một khu vận hành. Tầng tiếp nhận là bộ cân bằng tải nginx. Tầng ứng dụng gồm năm dịch vụ HTTP và ba loại tiến trình nền. Ký hiệu ×m–n là số bản sao tối thiểu và tối đa. Riêng tiến trình quyết toán tự động ×0–2 mặc định có 0 bản và được bật thêm tối đa 2 bản. Các thành phần này không giữ trạng thái trong bộ nhớ nên có thể thêm hoặc bớt bản sao bất kỳ lúc nào. Tầng dữ liệu là một CSDL PostgreSQL logic do CloudNativePG quản lý, gồm một bản chính (primary) nhận ghi và hai bản dự phòng (standby) nhận nhật ký ghi trước (WAL). Các ngân hàng chỉ thấy hai cổng công bố của trung tâm. Các dịch vụ bên trong không mở cổng ra ngoài.

*Bảng 4.1. Thành phần và dữ liệu của từng site*

| Site | Thành phần | Dữ liệu chủ (nơi ghi duy nhất) | Dữ liệu nhận từ site khác |
| --- | --- | --- | --- |
| Trung tâm NAPAS | nginx; cổng vào (gateway); dịch vụ thành viên (participants); chuyển mạch (switching); bù trừ và quyết toán (settlement); giao diện web cho cổng thành viên và vận hành (frontend); tiến trình bàn giao, chốt kỳ tự động, quyết toán tự động | Hồ sơ và tư cách thành viên, khóa công khai; biên nhận, bằng chứng chữ ký, nonce, hàng đợi bàn giao; lệnh chuyển mạch và kết quả; kỳ bù trừ, nghĩa vụ; sổ quyết toán mô phỏng NHNN; khóa chống trùng yêu cầu | Kết quả ghi có do ngân hàng nhận trả về, lưu kèm mã tham chiếu |
| Mỗi ngân hàng | Ứng dụng ngân hàng (giao diện khách hàng, API, điểm nhận yêu cầu ghi có); tiến trình đối soát; CSDL PostgreSQL riêng; kho khóa ký | Sổ tài khoản, số dư, khoản giữ; lệnh đi; tiền đến kèm bằng chứng ghi có; khóa riêng ký | Danh bạ ngân hàng nhận; mã biên nhận và trạng thái cuối của lệnh đi do trung tâm trả |
| NHNN (mô phỏng) | Không có thành phần riêng; vai trò do dịch vụ bù trừ và quyết toán đảm nhận | Tài khoản quyết toán, bút toán, lần thử quyết toán (nằm trong CSDL trung tâm) | Kết quả bù trừ của từng kỳ |

Trung tâm không giữ số dư tài khoản của khách hàng. Đạt và Hiếu chỉ có số dư tại ngân hàng của mình. Trung tâm chỉ ghi nhận lệnh, kết quả xử lý lệnh và nghĩa vụ giữa các ngân hàng.

Bên trong site trung tâm, các dịch vụ gọi nhau qua HTTP với khóa riêng cho từng cặp (mục 4.5). Không dịch vụ nào nạp mã nguồn của dịch vụ khác. Dịch vụ bù trừ không nhận lệnh trực tiếp từ chuyển mạch mà tự kéo danh sách giao dịch đã được chấp nhận.

*Bảng 4.2. Liên kết giữa các dịch vụ trong site trung tâm*

| Bên gọi → bên nhận | Mục đích | Kiểu |
| --- | --- | --- |
| Gateway → participants | Tra trạng thái và khóa công khai của ngân hàng gửi, trạng thái ngân hàng nhận | Gọi đồng bộ, chỉ đọc, mỗi lệnh một lần, không lưu đệm |
| Tiến trình bàn giao → gateway | Nhận việc, báo kết quả, hẹn thử lại | Gọi đồng bộ, có khóa chống trùng yêu cầu |
| Switching → gateway | Đọc biên nhận và bằng chứng chữ ký | Gọi đồng bộ, chỉ đọc |
| Switching → participants | Tra tư cách hai ngân hàng trước khi tạo lệnh chuyển mạch | Gọi đồng bộ, chỉ đọc |
| Gateway → switching | Đọc kết quả lệnh để trả trạng thái cho ngân hàng gửi; tra danh bạ; chuyển tiếp tra cứu tài khoản | Gọi đồng bộ |
| Settlement → switching | Kéo danh sách giao dịch đã chấp nhận theo số thứ tự; xác minh phiên vận hành | Kéo theo con trỏ |
| Gateway → settlement | Đọc báo cáo bù trừ của một ngân hàng | Gọi đồng bộ, chỉ đọc |
| Frontend → participants, switching, settlement | Cổng thành viên và màn hình vận hành | Chuyển tiếp phiên của người dùng |

Bảng 4.3 liệt kê các liên kết đi qua mạng giữa site trung tâm và site ngân hàng.

*Bảng 4.3. Các kiểu liên kết giữa site*

| Liên kết | Kiểu | Dùng cho | Hướng |
| --- | --- | --- | --- |
| Gửi lệnh chuyển tiền | Gọi đồng bộ có chữ ký, hạn chờ 5 giây; mất phản hồi thì gửi lại cùng nội dung | Thông điệp pacs.008 | Ngân hàng gửi → trung tâm |
| Tra trạng thái lệnh | Hỏi định kỳ có chữ ký, mỗi 3 giây | Chốt ghi nợ hoặc giải phóng khoản giữ | Ngân hàng gửi → trung tâm |
| Yêu cầu ghi có, tra cứu tài khoản | Gọi đồng bộ có hạn 5 giây, khóa riêng của ngân hàng nhận | Ghi có cho người nhận, lấy tên chủ tài khoản | Trung tâm → ngân hàng nhận |
| Đồng bộ danh bạ | Kéo định kỳ có chữ ký, 5 phút một lần, 10 giây khi lỗi | Danh sách ngân hàng nhận đang hoạt động | Ngân hàng → trung tâm |
| Báo cáo bù trừ | Kéo theo yêu cầu, có chữ ký | Nghĩa vụ của chính ngân hàng trong từng kỳ | Ngân hàng → trung tâm |
| Nhận khóa và chứng minh sở hữu khóa | Phiên cổng thành viên, thực hiện một lần khi gia nhập | Giao khóa riêng, ký thử thách | Ngân hàng → trung tâm |

Các ngân hàng không gọi trực tiếp nhau. Liên kết có dạng hình sao với trung tâm ở giữa. Mỗi ngân hàng chỉ cần một đầu mối kết nối và trung tâm có bản ghi của mọi lệnh liên ngân hàng. Đổi lại, khi trung tâm dừng, không ngân hàng nào chuyển được tiền liên ngân hàng. Lệnh đã giữ tiền vẫn nằm tại ngân hàng gửi cho tới khi liên lạc được khôi phục.

## 4.2. Thiết kế dữ liệu phân tán

### 4.2.1. Nguyên tắc

1. Dữ liệu đặt tại bên chịu trách nhiệm nghiệp vụ về nó. Sổ tài khoản khách hàng nằm ở ngân hàng, kết quả chuyển mạch và nghĩa vụ ròng nằm ở trung tâm.

2. Mỗi loại dữ liệu có đúng một nơi ghi. Bên khác chỉ giữ mã tham chiếu hoặc bằng chứng đã nhận, không sửa bản gốc.

3. Trong site trung tâm, mọi bản sao dịch vụ dùng chung một CSDL logic. Chỉ primary nhận ghi. Dữ liệu được nhân bản một chiều sang hai standby. Không dùng cơ chế nhiều nơi cùng ghi (Bảng 4.4).

4. Không có giao dịch nguyên tử xuyên site. Sổ của hai ngân hàng đạt nhất quán qua chống trùng tại nơi ghi và đối soát lặp lại theo cùng mã lệnh.

Nguyên tắc 3 xuất phát từ các bất biến cần một nơi ghi duy nhất. Nếu mỗi bản sao ứng dụng có CSDL riêng, các bất biến dưới đây có thể bị vi phạm.

*Bảng 4.4. Bất biến cần một nơi ghi duy nhất tại trung tâm*

| Bất biến | Rủi ro nếu có nhiều nơi ghi |
| --- | --- |
| Nonce và MsgId duy nhất theo ngân hàng gửi, UETR duy nhất toàn hệ thống | Hai bản cùng thấy “chưa có” và cùng cấp biên nhận cho một lệnh |
| Mỗi biên nhận ứng với đúng một lệnh chuyển mạch | Hai bản cùng gọi ngân hàng nhận cho một biên nhận |
| Số thứ tự cấp cho bù trừ tăng liên tục, không lỗ hổng | Hai nơi cấp độc lập sẽ trùng số, bù trừ bỏ sót hoặc lặp giao dịch |
| Khóa tư vấn, khóa dòng, thời hạn giữ việc | Chỉ có hiệu lực trong một máy chủ CSDL |

Nhân bản WAL do PostgreSQL thực hiện ở chế độ đồng bộ theo số đông (quorum) [13], [15]. Ứng dụng không tự đồng bộ dữ liệu giữa các bản sao.

### 4.2.2. Phân bổ dữ liệu theo site và theo dịch vụ

Hình 4.2 tóm tắt nơi đặt bản chủ, bản sao và chiều trao đổi dữ liệu.

![Phân bổ bản chủ tại ngân hàng và tại trung tâm, cùng các chiều trao đổi dữ liệu](../assets/diagrams/phan-bo-du-lieu.png)

*Hình 4.2. Phân bổ bản chủ, bản sao và hướng trao đổi dữ liệu*

Dữ liệu khách hàng được phân mảnh ngang theo ngân hàng. Gọi k ∈ {A, B, C, D, E} là mã ngân hàng, σ là phép chọn:

- Sổ tài khoản<sub>k</sub> = σ<sub>ngân hàng = k</sub>(Sổ tài khoản toàn hệ thống). Không site nào có hợp của năm mảnh, kể cả trung tâm.
- Lệnh đi<sub>k</sub> = σ<sub>ngân hàng gửi = k</sub>(Lệnh liên ngân hàng). Tiền đến<sub>k</sub> = σ<sub>ngân hàng nhận = k ∧ đã ghi có</sub>(Lệnh liên ngân hàng).
- Trung tâm giữ toàn bộ tập lệnh liên ngân hàng nhưng chỉ ở mức lệnh và kết quả. Lệnh 500.000 đồng của Đạt xuất hiện tại ba nơi: lệnh đi tại A, lệnh chuyển mạch tại trung tâm và tiền đến tại B. Ba bản ghi liên kết với nhau bằng MsgId, UETR và mã lệnh do trung tâm cấp.

Dữ liệu tại trung tâm không phân mảnh theo ngân hàng. Mỗi nhóm bảng thuộc về một dịch vụ, chỉ dịch vụ đó được ghi. Các dịch vụ khác đọc qua HTTP.

*Bảng 4.5. Phân bổ dữ liệu theo nhóm*

| Nhóm dữ liệu | Nơi ghi | Bên đọc và cách đọc | Thời gian lưu |
| --- | --- | --- | --- |
| Hồ sơ, thành viên, trạng thái, khóa công khai, lịch sử trạng thái | Participants | Gateway, switching, settlement tra cứu mỗi lần dùng; ngân hàng nhận danh bạ (mã, tên) | Lâu dài; lịch sử chỉ thêm |
| Bản mã khóa riêng chờ giao | Participants | Chỉ thành viên qua cổng thành viên, một lần | Xóa ngay khi giao |
| Phiên cổng thành viên | Participants | Frontend chuyển tiếp | 1 giờ |
| Biên nhận, bằng chứng chữ ký, nonce, hàng đợi bàn giao | Gateway | Switching đọc biên nhận; tiến trình bàn giao nhận việc | Lâu dài; nonce không xóa |
| Lệnh chuyển mạch, kết quả, số thứ tự bù trừ | Switching | Gateway đọc kết quả; settlement kéo theo số thứ tự | Lâu dài |
| Phiên vận hành | Switching | Settlement xác minh qua HTTP | 1 giờ |
| Mục đã nhận từ chuyển mạch, kỳ bù trừ, nghĩa vụ | Settlement | Gateway đọc báo cáo cho ngân hàng | Lâu dài, kỳ không sửa sau khi chốt |
| Tài khoản quyết toán, nạp nguồn, bút toán, lần thử (mô phỏng NHNN) | Settlement | Người vận hành | Lâu dài |
| Khóa chống trùng yêu cầu | Dịch vụ nhận yêu cầu, mỗi dịch vụ một phạm vi | Chính dịch vụ đó | 7 ngày |
| Sổ tài khoản, khoản giữ, lệnh đi, tiền đến | Ngân hàng k | Chỉ ngân hàng k | Lâu dài |
| Khóa riêng ký | Kho khóa của ngân hàng k | Ứng dụng và tiến trình đối soát của k | Đến khi thay khóa |

Ngân hàng không nhận bản sao dữ liệu của ngân hàng khác. Thông tin về B mà A biết chỉ gồm mã, tên trong danh bạ và tên chủ tài khoản do B trả lời khi tra cứu.

### 4.2.3. Sinh mã không trùng

Phần lớn mã được sinh độc lập tại nơi tạo, không cần phối hợp. Hệ thống dùng UUID phiên bản 4 (ngẫu nhiên) và phiên bản 5 (suy ra từ tên) [12].

*Bảng 4.6. Các mã định danh và phạm vi duy nhất*

| Mã | Nơi sinh | Cách sinh | Phạm vi duy nhất | Dùng để |
| --- | --- | --- | --- | --- |
| MsgId | Ngân hàng gửi | Tiền tố “D” và 32 ký tự hex ngẫu nhiên, sinh khi lưu lệnh | Theo ngân hàng gửi | Chống trùng lệnh tại trung tâm, đối chiếu tại ngân hàng nhận |
| UETR | Ngân hàng gửi | UUID phiên bản 4, sinh khi lưu lệnh | Toàn hệ thống | Theo dõi giao dịch đầu cuối, chặn dùng lại mã của lệnh khác |
| Khóa chống trùng yêu cầu của lệnh | Ngân hàng gửi | UUID phiên bản 4, cố định theo lệnh | Theo dịch vụ và bên gọi, trong 7 ngày | Gửi lại an toàn khi mất phản hồi |
| Nonce | Ngân hàng gửi | 32 ký tự hex ngẫu nhiên, mỗi lần gửi một giá trị mới | Theo ngân hàng gửi, vĩnh viễn | Chống phát lại thông điệp |
| Mã biên nhận | Gateway | UUID phiên bản 4 | Toàn hệ thống | Tra trạng thái, bàn giao cho chuyển mạch |
| Mã lệnh chuyển mạch | Switching | UUID phiên bản 4 | Toàn hệ thống | Gọi ngân hàng nhận và đối soát |
| Khóa ghi có gửi ngân hàng nhận | Switching | UUID phiên bản 5 suy ra từ mã lệnh | Một khóa cho mọi lần gửi cùng lệnh | Ngân hàng nhận nhận ra lần gửi lại |
| Token giữ việc | Gateway | UUID phiên bản 4, mỗi lần nhận việc một token | Một lượt nhận việc | Chặn kết quả của lượt cũ |
| Số thứ tự bù trừ | Switching | Số nguyên tăng liên tục, cấp khi lệnh được chấp nhận | Toàn hệ thống | Con trỏ kéo dữ liệu của bù trừ |
| Mã kỳ bù trừ | Settlement | Ngày làm việc (UTC+7) và số phiên tăng trong ngày | Toàn hệ thống | Thứ tự quyết toán |
| Mã yêu cầu chốt kỳ | Người vận hành hoặc tiến trình chốt kỳ | Khóa chống trùng yêu cầu; tiến trình tự động dùng UUID phiên bản 5 theo khe thời gian | Mỗi yêu cầu một kỳ | Nhiều bản sao chỉ tạo một kỳ cho mỗi phiên |
| Mã tham chiếu ghi có | Ngân hàng nhận | Tiền tố “CR” và 32 ký tự hex ngẫu nhiên | Theo ngân hàng nhận | Bằng chứng ghi có |

Chỉ số thứ tự bù trừ cần một điểm cấp tập trung. Nhóm chấp nhận điểm tuần tự này vì giao dịch cấp số rất ngắn. Bù trừ cần biết chắc mình không bỏ sót giao dịch nào giữa hai lần kéo (mục 4.3.4). Ràng buộc duy nhất trong CSDL là lớp chặn cuối cho mọi mã trong bảng.

## 4.3. Cơ chế chống trùng và giao nhận tin cậy

Thông điệp giữa các site có thể bị mất, đến chậm hoặc được gửi lại. Thiết kế không dựa vào việc mạng giao đúng một lần. Mỗi bên nhận tự nhận ra yêu cầu đã xử lý và trả lại kết quả cũ. Tác động tài chính vì vậy chỉ xảy ra một lần.

### 4.3.1. Hai lớp chống trùng

*Bảng 4.7. Ba cơ chế chống trùng và phát lại*

| Cơ chế | Mục đích | Phạm vi | Khi lặp lại |
| --- | --- | --- | --- |
| Khóa chống trùng yêu cầu (khóa idempotency) | Bên gọi gửi lại đúng một thao tác sau khi mất phản hồi | Theo dịch vụ, bên gọi đã xác thực và khóa; lưu 7 ngày | Cùng nội dung: trả lại kết quả đã lưu, có đánh dấu phát lại. Khác nội dung: từ chối |
| Mã nghiệp vụ (MsgId, UETR, mã biên nhận, mã lệnh, mã yêu cầu chốt kỳ) | Chặn lệnh trùng kể cả khi bên gọi dùng khóa mới hoặc khóa đã hết hạn | Toàn hệ thống, không hết hạn | Báo trùng kèm mã biên nhận cũ, hoặc trả trạng thái hiện tại của đối tượng |
| Nonce trong chữ ký | Chống phát lại một yêu cầu đã ký | Theo ngân hàng gửi, vĩnh viễn | Luôn bị từ chối, kể cả yêu cầu giống hệt |

Khóa idempotency theo thông lệ của bản nháp IETF về trường tiêu đề cùng tên [7]. Mọi API ghi của bốn dịch vụ và điểm nhận ghi có của ngân hàng đều bắt buộc khóa này. Dấu vân tay của yêu cầu gồm phương thức, đường dẫn và giá trị băm của thân yêu cầu. Chỉ kết quả thành công mới được lưu. Khi gặp lỗi, bên gọi sửa nguyên nhân rồi thử lại với cùng khóa.

Thao tác cần nhiều giao dịch CSDL được ghi kết quả theo hai cách.

- **Nguyên tử:** tra khóa, tác động nghiệp vụ và kết quả cùng nằm trong một giao dịch. Cách này dùng cho tiếp nhận lệnh, hàng đợi bàn giao và các thao tác của dịch vụ thành viên.
- **Theo bước:** tra khóa, chạy thao tác, rồi lưu kết quả trong giao dịch riêng. Cách này dùng cho chuyển mạch (có gọi ngân hàng nhận), chốt kỳ, nạp nguồn và quyết toán. Nếu tiến trình dừng giữa chừng, lần gửi lại chạy lại thao tác. Lớp mã nghiệp vụ trả trạng thái hiện tại thay vì tạo tác động mới.

Hai yêu cầu đồng thời cùng khóa chờ nhau nhờ khóa tư vấn của PostgreSQL theo khóa đó [11]. Trong một giao dịch tiếp nhận, các khóa được lấy theo thứ tự cố định: khóa idempotency, nonce, MsgId rồi UETR. Không có bên nào lấy khóa theo thứ tự ngược lại nên không xảy ra bế tắc. Hai lệnh khác nhau của cùng một ngân hàng không chờ nhau.

### 4.3.2. Nonce và cửa sổ thời gian

Mỗi yêu cầu ký mang một nonce mới và thời điểm ký. Gateway từ chối yêu cầu có thời điểm lệch quá 300 giây so với lúc nhận, kể cả thời điểm ở tương lai. Nonce đã dùng được lưu vĩnh viễn theo ngân hàng gửi. Khi gửi lại sau mất phản hồi, ngân hàng giữ nguyên nội dung XML và khóa idempotency nhưng ký lại với nonce và thời điểm mới. Như vậy nonce chỉ có nhiệm vụ chống phát lại. Việc nhận ra lần gửi lại hợp lệ do khóa idempotency đảm nhận.

### 4.3.3. Hộp thư đi và tiến trình bàn giao

Gateway không gọi chuyển mạch trong lúc tiếp nhận lệnh. Biên nhận và một **việc bàn giao** được ghi trong cùng một giao dịch theo mẫu hộp thư đi (transactional outbox) [8]. Khi gateway trả biên nhận, việc chắc chắn đã có trong hàng đợi. Nếu giao dịch thất bại thì cả biên nhận lẫn việc đều không tồn tại. Tiến trình bàn giao lấy việc từ hàng đợi qua API nội bộ của gateway.

1. Gateway khóa một dòng việc đến hạn bằng cơ chế bỏ qua dòng đang bị khóa (SKIP LOCKED) [9]. Nhờ đó nhiều tiến trình nhận việc song song mà không trùng nhau. Việc được giữ 120 giây kèm token mới. Số lần thử tăng và được ghi bền trước khi trả việc.

2. Tiến trình bàn giao gọi dịch vụ chuyển mạch. Nếu biên nhận đã có lệnh chuyển mạch đang xử lý hoặc chưa rõ kết quả, tiến trình đối soát lại cùng lệnh đó, không tạo lệnh mới.

3. Kết quả chấp nhận hoặc từ chối có bằng chứng được báo là **đã giao**. Kết quả chưa rõ hoặc lỗi tạm thời được báo **thử lại**. Lần thử tiếp theo cách min(2<sup>n</sup>, 300) giây, với n là số lần đã thử.

4. Kết quả chỉ được ghi khi token còn hiệu lực. Token của lượt cũ bị từ chối, nên tiến trình chậm không ghi đè kết quả của tiến trình khác. Cách làm này là token rào chắn (fencing token) [10].

5. Sau 8 lần nhận việc mà chưa xong, việc chuyển sang **thất bại** và giữ nguyên dữ liệu. Người vận hành đối soát rồi đưa việc trở lại hàng đợi với cùng biên nhận, cùng mã lệnh.

*Bảng 4.8. Tình huống lỗi trong giao nhận giữa gateway và chuyển mạch*

| Tình huống | Xử lý |
| --- | --- |
| Tiến trình bàn giao dừng khi đang giữ việc | Hết 120 giây, việc được tiến trình khác nhận lại với token mới |
| Báo kết quả bị mất phản hồi | Gửi lại với khóa suy ra từ token, nhận lại kết quả đã lưu |
| Hai tiến trình cùng báo kết quả cho một việc | Chỉ token hiện hành được ghi, token cũ nhận lỗi mất quyền giữ việc |
| Ngân hàng nhận không trả lời trong 5 giây | Lệnh “chưa rõ kết quả”, việc được hẹn thử lại, ngân hàng gửi vẫn giữ tiền |
| Lỗi nội dung không thể tự khắc phục | Việc chuyển ngay sang thất bại để người vận hành kiểm tra |
| Hết 8 lần thử | Việc thất bại. Đây không phải lệnh bị từ chối, nên ngân hàng gửi không được giải phóng tiền |

Khi đang có việc, tiến trình bàn giao nhận việc liên tục. Tiến trình chỉ chờ khi hàng đợi rỗng hoặc gặp lỗi. Mỗi bản tiến trình chạy 8 luồng nhận việc. Số bản sao do KEDA điều chỉnh theo độ dài hàng đợi (mục 4.4.7).

### 4.3.4. Danh sách giao dịch có thứ tự cho bù trừ

Dịch vụ chuyển mạch không gửi giao dịch sang bù trừ. Khi một lệnh được chấp nhận, chuyển mạch cấp số thứ tự tiếp theo trong cùng giao dịch ghi kết quả. Khóa giữ việc cấp số được giữ tới lúc commit, nên thứ tự commit trùng thứ tự số. Bù trừ kéo danh sách theo con trỏ.

1. Đọc số thứ tự lớn nhất đã nhận N.
2. Gọi chuyển mạch lấy các mục có số lớn hơn N, mỗi trang 500 mục. Trang đầu xác định điểm chốt. Các trang sau không vượt điểm chốt. Mỗi lần chốt kéo tối đa 40 trang.
3. Số thứ tự phải tăng và nằm trong khoảng đã hỏi. Mục đã nhận trước đó phải khớp tuyệt đối với bản mới. Nếu không khớp, bù trừ dừng và báo xung đột để đối soát.

Vì số thứ tự liên tục và chỉ cấp cho lệnh đã chấp nhận, bù trừ biết chắc mình đã nhận đủ mọi giao dịch tới điểm chốt. Lệnh đang xử lý hoặc chưa rõ kết quả chưa có số nên chưa vào kỳ nào.

### 4.3.5. Trạng thái của một lệnh qua các site

Một lệnh có nhiều trạng thái độc lập, mỗi trạng thái do một nơi ghi. Bảng 4.9 cho biết căn cứ của từng trạng thái để người vận hành không suy diễn sai.

*Bảng 4.9. Các mốc trạng thái của lệnh 500.000 đồng từ Đạt đến Hiếu*

| Nơi ghi | Trạng thái | Căn cứ | Ý nghĩa vận hành |
| --- | --- | --- | --- |
| Ngân hàng A | đang gửi, chưa rõ kết quả | Lệnh đã giữ tiền, chưa có biên nhận | A gửi lại cùng nội dung, không giải phóng tiền |
| Gateway | đã tiếp nhận, chờ xử lý | Biên nhận và việc bàn giao đã commit | Trung tâm đã nhận lệnh, chưa có nghĩa là đã chuyển tiền |
| Hàng đợi bàn giao | chờ, đang giữ, đã giao, thất bại | Dòng việc và token | Đã giao nghĩa là kết quả chuyển mạch đã được lưu, chưa phải đã quyết toán |
| Switching | đang xử lý, chưa rõ kết quả, chấp nhận, từ chối | Phản hồi có bằng chứng của ngân hàng nhận | Chỉ “chấp nhận” mới có số thứ tự bù trừ |
| Ngân hàng B | đã ghi có hoặc từ chối | Bút toán và kết quả lưu theo khóa | B là nơi duy nhất biết chắc Hiếu đã nhận tiền |
| Ngân hàng A | đã ghi nợ hoặc đã giải phóng | Trạng thái trung tâm trả cho yêu cầu tra cứu có chữ ký của A | Chỉ ghi nợ khi trung tâm báo chấp nhận |
| Settlement | chờ chốt, đã vào kỳ, đã quyết toán | Mục nhận từ chuyển mạch và kỳ chứa mục | Đã vào kỳ là đã bù trừ, chưa phải đã quyết toán |

## 4.4. Các luồng xử lý phân tán chính

Bốn luồng đầu tương ứng bốn luồng nghiệp vụ theo thứ tự đã chốt ở mục 1.3.2. Ba mục sau trình bày các luồng phục vụ chịu lỗi và mở rộng. Các sơ đồ tuần tự rút gọn ở mức nghiệp vụ và giữ đúng thứ tự gọi, điểm commit và nhánh lỗi của mã nguồn.

### 4.4.1. Xác thực thành viên và tiếp nhận lệnh

Trước khi gửi lệnh, ngân hàng phải hoàn tất thủ tục gia nhập qua bốn bước.

1. Quản trị viên duyệt hồ sơ. Dịch vụ thành viên sinh cặp khóa Ed25519, lưu khóa công khai và lưu khóa riêng dưới dạng bản mã chờ giao. Thành viên được tạo ở trạng thái chưa hoạt động.
2. Đại diện ngân hàng đăng nhập cổng thành viên và nhận khóa riêng đúng một lần. Bản mã bị xóa ngay sau khi giao.
3. Ngân hàng xin một chuỗi thử thách, có hạn tối đa 5 phút, rồi ký bằng khóa vừa nhận để chứng minh sở hữu khóa.
4. Quản trị viên kích hoạt thành viên. Nếu chưa có bằng chứng sở hữu khóa, yêu cầu kích hoạt bị từ chối.

Sau đó, mỗi lệnh đi qua luồng ở Hình 4.3. Chữ ký Ed25519 [20] được tính trên một chuỗi gồm phiên bản, phương thức, đường dẫn, mã ngân hàng, thời điểm, nonce, khóa idempotency và giá trị băm SHA-256 của nguyên bản XML. Đổi bất kỳ byte nào trong số đó đều làm chữ ký hỏng.

![Sơ đồ tuần tự tiếp nhận lệnh có chữ ký tại gateway](../assets/diagrams/tiep-nhan-lenh-co-ky.svg)

*Hình 4.3. Xác thực ngân hàng gửi và tiếp nhận lệnh*

Gateway kiểm tra lược đồ XML trước rồi mới tra cứu thành viên, nên yêu cầu sai cấu trúc không tạo tải cho dịch vụ thành viên. Trạng thái và khóa công khai được tra cứu ở mỗi lệnh, không lưu đệm. Lệnh đình chỉ một thành viên vì vậy có hiệu lực ngay ở lệnh kế tiếp. Lần tra cứu này không nằm cùng giao dịch với việc ghi biên nhận. Một thay đổi trạng thái xảy ra đúng lúc gateway đang ghi biên nhận chưa được chặn nguyên tử. Đây là giới hạn đã biết của mô hình.

Gateway trả biên nhận ở trạng thái đã tiếp nhận, chờ xử lý. Sau khi nhận biên nhận, A vẫn giữ tiền của Đạt.

### 4.4.2. Chuyển mạch và bàn giao

Hình 4.4 trình bày đường đi của lệnh từ hàng đợi tới ngân hàng nhận, rồi trở về ngân hàng gửi.

![Sơ đồ tuần tự chuyển mạch: tiến trình bàn giao nhận việc, switching gọi ngân hàng B, ngân hàng A tra trạng thái](../assets/diagrams/chuyen-mach-ban-giao.svg)

*Hình 4.4. Chuyển mạch lệnh và chốt ghi nợ tại ngân hàng gửi*

Ba điểm thiết kế bảo đảm tiền không bị ghi hai lần.

- Switching ghi ý định “đang xử lý” và commit **trước** khi gọi B. Nếu tiến trình dừng ngay sau đó, lệnh vẫn còn trong CSDL để đối soát.
- Mọi lần gửi cùng một lệnh tới B dùng chung mã lệnh và chung khóa idempotency suy ra từ mã lệnh. Trong cùng một giao dịch trên CSDL của mình, B kiểm tra trùng theo khóa, theo mã lệnh và theo cặp ngân hàng gửi với MsgId, rồi ghi có.
- A chỉ ghi nợ khi đọc được trạng thái chấp nhận do trung tâm trả qua yêu cầu có chữ ký. Khi trạng thái là từ chối, A giải phóng khoản giữ. Khi trạng thái là chưa rõ, A tiếp tục giữ tiền.

Trường hợp switching không gọi B gồm: một trong hai bên không còn hoạt động, B chưa được khai báo địa chỉ nhận lệnh, hoặc lệnh vi phạm quy tắc hạn mức, tần suất đang bật. Khi đó lệnh bị từ chối ngay. Không tiền nào bị ghi tại B, và A giải phóng khoản giữ ở lần tra trạng thái kế tiếp.

Kiểm soát hạn mức và tần suất (mục 3.4.7) nằm trong giao dịch tạo lệnh chuyển mạch, sau bước loại lệnh trùng và trước khi ghi ý định “đang xử lý”. Hình 4.4 không vẽ nhánh này vì nhánh kết thúc trước khi gọi B.

1. Switching tìm lệnh theo biên nhận và theo cặp ngân hàng gửi với MsgId. Nếu lệnh đã có, switching trả trạng thái hiện tại và không đếm lại.
2. Nếu bật hạn mức, lệnh có số tiền lớn hơn hạn mức bị từ chối với lý do vượt hạn mức. Số tiền bằng hạn mức vẫn được phép.
3. Nếu bật tần suất, switching lấy khóa theo ngân hàng gửi và tài khoản gửi, rồi đếm các lệnh của tài khoản này được tạo trong cửa sổ thời gian. Lệnh bị chặn ngay tại trung tâm không được tính. Nếu số lệnh đã bằng giới hạn, lệnh mới bị từ chối với lý do vượt tần suất.
4. Lệnh được ghi ở trạng thái từ chối kèm lý do, hoặc ở trạng thái đang xử lý, rồi giao dịch được xác nhận và khóa được nhả.

Lệnh bị từ chối vì hạn mức hay tần suất là kết quả cuối, không có số thứ tự bù trừ và không tự mở lại khi cửa sổ thời gian trôi qua. Quy tắc áp dụng chung cho tiến trình bàn giao và thao tác của người vận hành, không có quyền bỏ qua hay hàng chờ phê duyệt. Màn hình vận hành hiển thị lý do bằng tiếng Việt, phân biệt vượt số tiền với vượt tần suất. Hệ thống chưa lưu bản chụp ngưỡng tại thời điểm quyết định. Đổi cấu hình chỉ áp dụng cho lệnh mới.

### 4.4.3. Chốt kỳ bù trừ

Người vận hành chốt kỳ bằng tay trên màn hình vận hành, hoặc tiến trình chốt kỳ chốt tự động. Trên cụm k3s, tiến trình chốt kỳ chạy 2 bản, mỗi phiên dài 120 giây.

![Sơ đồ tuần tự chốt kỳ bù trừ và báo cáo cho ngân hàng](../assets/diagrams/chot-ky-bu-tru.svg)

*Hình 4.5. Chốt kỳ bù trừ và cung cấp báo cáo cho ngân hàng*

Mỗi kỳ lấy tối đa 1.000 giao dịch đã chấp nhận trước điểm chốt, theo đúng số thứ tự. Phần còn lại sang kỳ sau. Lệnh đang xử lý hoặc chưa rõ kết quả tại điểm chốt chỉ được ghi nhận số lượng và số tiền, rồi chuyển sang kỳ sau. Trước khi commit, dịch vụ kiểm tra tổng vị thế ròng bằng 0 và tổng phải trả bằng tổng phải nhận. Kỳ đã chốt không được sửa, trừ trạng thái quyết toán.

Hai bản tiến trình chốt kỳ có thể cùng tỉnh dậy ở một ranh giới phiên. Cả hai dùng chung mã yêu cầu UUID phiên bản 5 tính từ độ dài phiên và số thứ tự phiên. Ràng buộc duy nhất trên mã yêu cầu chỉ cho một kỳ được tạo. Bên chạy sau nhận lại kỳ đã có.

Ngân hàng đọc báo cáo bù trừ qua gateway bằng yêu cầu có chữ ký. Gateway chỉ trả các kỳ và nghĩa vụ của chính ngân hàng đã ký. Dịch vụ bù trừ không mở cổng ra ngoài.

### 4.4.4. Quyết toán theo thứ tự chốt

Các kỳ đã bù trừ được quyết toán theo thứ tự vào trước, xử lý trước (FIFO) theo ngày làm việc và số phiên. Khi một kỳ thiếu nguồn, các kỳ sau phải chờ (mục 2.5).

![Sơ đồ tuần tự quyết toán kỳ theo thứ tự FIFO với các nhánh thành công, chưa tới lượt và thiếu nguồn](../assets/diagrams/quyet-toan-fifo.svg)

*Hình 4.6. Quyết toán kỳ bù trừ trên sổ mô phỏng NHNN*

Mọi thao tác ghi của dịch vụ bù trừ và quyết toán gồm chốt kỳ, nạp nguồn, quyết toán thủ công và quyết toán tự động. Các thao tác này dùng chung một khóa ghi. Việc kiểm tra trạng thái kỳ, thứ tự FIFO, nguồn và ghi sổ nằm trong cùng một giao dịch. Bản đến sau luôn thấy kết quả của bản đến trước. Khi thiếu nguồn, lần thử bị từ chối vẫn được commit cùng số tiền thiếu của từng ngân hàng, rồi mới trả lỗi. Nhờ đó lịch sử lần thử không bị mất. Mỗi kỳ chỉ có tối đa một lần thử thành công, và ràng buộc duy nhất trong CSDL bảo vệ điều này.

Tiến trình quyết toán tự động là tùy chọn bật thêm. Trên cụm k3s, tiến trình mặc định có 0 bản. Khi được bật, tiến trình chạy theo chu kỳ 30 giây, xử lý tối đa 100 kỳ mỗi chu kỳ và dừng lượt khi kỳ đầu hàng đợi bị từ chối. Tiến trình gọi trực tiếp nghiệp vụ trong cùng tiến trình nên không cần phiên vận hành.

### 4.4.5. Mất phản hồi và khôi phục

Tình huống ở mục 2.3 là B đã ghi có cho Hiếu nhưng phản hồi không về tới trung tâm. Hình 4.7 trình bày cách hệ thống xử lý tình huống này.

![Sơ đồ tuần tự mất phản hồi sau khi ngân hàng B đã ghi có và đối soát lại cùng lệnh](../assets/diagrams/mat-phan-hoi-khoi-phuc.svg)

*Hình 4.7. Mất phản hồi sau khi ngân hàng nhận đã ghi có*

Trong Hình 4.7, từ bước 4 đến trước bước 13, lệnh P ở trạng thái chưa rõ kết quả. Lệnh chưa có số thứ tự nên chưa vào danh sách bù trừ. Suốt khoảng này, khi tra cứu, ngân hàng A chỉ thấy “chưa rõ” và vẫn giữ 500.000 đồng của Đạt. Ở bước 12, B trả lại tham chiếu ghi có cũ mà không ghi có thêm. Nếu hết 8 lượt vẫn chưa rõ, việc bàn giao chuyển sang thất bại nhưng không bị coi là từ chối (Bảng 4.10).

*Bảng 4.10. Vì sao mất phản hồi không gây ghi có hai lần hay giải phóng tiền sớm*

| Tính chất | Cơ chế |
| --- | --- |
| B ghi có đúng một lần | Mọi lần gửi lại mang cùng mã lệnh và cùng khóa. B lưu kết quả theo khóa trong cùng giao dịch ghi có và trả lại kết quả đã lưu |
| Trung tâm không tạo lệnh thứ hai | Một biên nhận chỉ có một lệnh chuyển mạch. Đối soát luôn dùng mã lệnh đã có |
| A không giải phóng tiền sớm | “Chưa rõ kết quả” và việc bàn giao “thất bại” đều không phải từ chối. A chỉ giải phóng khi có trạng thái từ chối |
| A không ghi nợ hai lần | A khóa dòng của ngân hàng trong CSDL riêng và chỉ chốt lệnh còn ở trạng thái chờ |
| Bù trừ không tính lệnh chưa rõ | Lệnh chưa có số thứ tự nên không xuất hiện trong danh sách bù trừ |

Phía ngân hàng gửi có cơ chế tương tự. Khi A không nhận được biên nhận, lệnh ở trạng thái chưa rõ và tiền vẫn được giữ. Sau ít nhất 10 giây, tiến trình đối soát của A gửi lại tối đa 20 lệnh mỗi vòng, giữ nguyên nội dung XML và khóa idempotency, chỉ ký lại với nonce mới. Nếu lần trước đã được ghi, gateway trả lại biên nhận cũ. Nếu MsgId đã được nhận dưới một khóa khác, gateway báo trùng kèm biên nhận cũ của chính A.

### 4.4.6. Chuyển đổi dự phòng CSDL tại trung tâm

Cụm CSDL trung tâm có một primary và hai standby. Đồng bộ theo số đông đặt ở mức “ít nhất 1 trong 2 standby”: lệnh commit chỉ trả về khi một standby đã ghi bền WAL. Nếu không còn standby nào khỏe, lệnh ghi phải chờ. Hệ thống không âm thầm chuyển sang chế độ bất đồng bộ. Khi chọn standby để thăng cấp, CloudNativePG chỉ chọn bản chắc chắn có mọi giao dịch đã xác nhận [16].

![Sơ đồ tuần tự chuyển đổi dự phòng PostgreSQL khi primary gặp sự cố](../assets/diagrams/failover-postgresql.svg)

*Hình 4.8. Chuyển đổi dự phòng CSDL tự động tại trung tâm*

*Bảng 4.11. Tham số chuyển đổi dự phòng*

| Tham số | Giá trị | Tác dụng |
| --- | --- | --- |
| Đồng bộ WAL | Theo số đông, 1 trong 2 standby, bắt buộc bền vững | Không mất giao dịch đã trả biên nhận khi mất primary; mất một standby vẫn ghi được |
| Thời hạn vai trò primary | 15 giây | Standby chờ hết hạn mới nhận ghi, tránh hai primary cùng ghi |
| Phát hiện kết nối hỏng ở ứng dụng | Hạn kết nối 5 giây, giới hạn chờ TCP 10 giây, kiểm tra kết nối trước khi dùng | Kết nối cũ không treo hàng phút khi máy chủ CSDL chết |
| Số bản operator | 2, có bầu chọn bản dẫn | Còn bên ra quyết định khi một bản operator chết |
| Địa chỉ ghi của ứng dụng | Một địa chỉ dịch vụ luôn trỏ tới primary hiện tại | Ứng dụng không cần biết primary nằm ở đâu |
| Kiểm tra sẵn sàng của pod | Lúc khởi động mới kiểm tra CSDL; khi đang chạy chỉ kiểm tra tiến trình | Sự cố CSDL không làm mọi pod cùng rời bộ cân bằng tải |

Trong lúc chuyển đổi, lệnh đang ghi thất bại và trả lỗi 503. Không có biên nhận nào bị ghi dở. Nếu commit đã xong nhưng phản hồi bị mất, ngân hàng gửi lại cùng nội dung và cùng khóa, rồi nhận lại biên nhận cũ. Thời gian gián đoạn ghi và số lỗi đo được dưới tải được trình bày ở Phần 5. Trên k3s một node, ba bản CSDL nằm chung một máy. Cơ chế này bảo vệ khi tiến trình primary chết nhưng **không** bảo vệ khi cả máy dừng. Sao lưu và khôi phục về thời điểm bất kỳ là **dự kiến**, chưa triển khai.

### 4.4.7. Tải đồng thời và tự co giãn

Mỗi dịch vụ HTTP chạy nhiều bản sao và có thể được thêm bản khi tải tăng. Do đó các thao tác đồng thời phải được giữ đúng bằng cơ chế trong CSDL, không dựa vào bộ nhớ của từng tiến trình.

*Bảng 4.12. Cơ chế giữ đúng khi nhiều yêu cầu đồng thời*

| Tình huống | Cơ chế | Kết quả |
| --- | --- | --- |
| Hai bản gateway nhận cùng một lệnh (cùng khóa) | Khóa tư vấn theo khóa idempotency, lấy trước khóa nghiệp vụ | Một biên nhận; yêu cầu còn lại nhận kết quả phát lại |
| Hai lệnh khác MsgId của cùng ngân hàng | Khóa theo nonce và theo MsgId, không khóa theo ngân hàng | Hai lệnh ghi song song |
| Nhiều tiến trình bàn giao cùng nhận việc | Khóa dòng, bỏ qua dòng đang bị khóa; token giữ việc | Mỗi việc chỉ một tiến trình giữ |
| Hai lượt xử lý cùng ghi kết quả một lệnh | Khóa theo mã lệnh; chỉ cập nhật khi còn “đang xử lý” hoặc “chưa rõ” | Kết quả cuối không bị ghi đè |
| Nhiều lệnh được chấp nhận cùng lúc | Khóa riêng quanh bước cấp số thứ tự, giữ tới commit | Số thứ tự liên tục, đúng thứ tự commit |
| Hai bản chốt kỳ ở cùng ranh giới phiên | Mã yêu cầu suy ra từ phiên; ràng buộc duy nhất | Một kỳ cho mỗi phiên |
| Quyết toán thủ công và tự động cùng lúc | Khóa ghi chung của dịch vụ bù trừ, kiểm tra trạng thái kỳ trong giao dịch | Kỳ chỉ quyết toán một lần |
| Nhiều lệnh của cùng tài khoản gửi khi bật kiểm soát tần suất | Khóa tư vấn theo ngân hàng gửi và tài khoản gửi, lấy sau khóa theo MsgId; đếm và ghi lệnh trong cùng giao dịch, giữ tới commit, nhả trước khi gọi B | Không vượt ngưỡng dù nhiều bản sao cùng xử lý; tài khoản khác không phải chờ |
| Nhiều thao tác ghi tại một ngân hàng | Khóa dòng của ngân hàng trong CSDL riêng | Kiểm tra trùng và cập nhật số dư tuần tự |

*Bảng 4.13. Tự co giãn tại trung tâm trên cụm k3s*

| Thành phần | Số bản | Tín hiệu điều chỉnh |
| --- | --- | --- |
| nginx | 2–6 | CPU trung bình 70% |
| Gateway | 3–10 | CPU trung bình 70% |
| Participants | 2–6 | CPU trung bình 70% |
| Switching | 2–8 | CPU trung bình 70% |
| Settlement | 2–3 | CPU trung bình 70% |
| Frontend | 2–4 | CPU trung bình 70% |
| Tiến trình bàn giao | 1–10 | KEDA: 20 việc đến hạn cho mỗi bản, đo mỗi 5 giây |
| Tiến trình chốt kỳ | 2 cố định | Không co giãn |
| Tiến trình quyết toán tự động | 0 (bật thêm khi cần) | Không co giãn |

Dịch vụ HTTP co giãn theo CPU bằng bộ tự co giãn ngang của Kubernetes (HPA) [18]. Tiến trình bàn giao chủ yếu chờ mạng nên CPU không phản ánh lượng việc. KEDA đếm số việc đến hạn bằng một vai trò CSDL chỉ có quyền đọc bảng hàng đợi [19]. HPA tăng nhanh, tối đa gấp đôi hoặc thêm 4 pod mỗi 30 giây. HPA giảm chậm, chờ ổn định 300 giây và bớt tối đa 50% mỗi phút, để tránh dao động.

Mỗi pod mở tối đa 9 kết nối CSDL (5 cố định và 4 bổ sung). Khi mọi thành phần dùng CSDL đạt số bản tối đa (39 pod), tổng số kết nối tối đa là 351. Con số này là 369 khi bật 2 bản quyết toán tự động. Giới hạn của primary là 400 kết nối. Nếu tăng số bản tối đa, cần tính lại con số này hoặc thêm bộ gom kết nối. Bộ gom kết nối là **dự kiến**. Kết quả đo thông lượng và số bản sao dưới tải được trình bày ở Phần 5.

## 4.5. Bảo mật liên site

*Bảng 4.14. Các lớp bảo mật*

| Lớp | Cơ chế | Trạng thái |
| --- | --- | --- |
| Xác thực ngân hàng gửi | Chữ ký Ed25519 trên nội dung ký (mục 4.4.1); khóa công khai lấy từ dịch vụ thành viên, không nhận khóa trong yêu cầu | Đã triển khai |
| Toàn vẹn thông điệp | Giá trị băm SHA-256 của nguyên bản XML nằm trong nội dung ký; gateway không chuẩn hóa lại XML | Đã triển khai |
| Chống phát lại | Nonce lưu vĩnh viễn, cửa sổ thời gian ±300 giây | Đã triển khai |
| Tư cách thành viên | Chỉ thành viên đang hoạt động, đã chứng minh sở hữu khóa mới gửi được lệnh; tra cứu mỗi lệnh | Đã triển khai |
| Phạm vi dữ liệu | Trạng thái lệnh và báo cáo bù trừ chỉ trả cho chính ngân hàng đã ký; mã ngân hàng gửi trong XML phải khớp người ký | Đã triển khai |
| Xác thực giữa các thành phần | Mỗi cặp bên gọi và bên nhận một khóa riêng (Bảng 4.15) | Đã triển khai |
| Bảo vệ khóa riêng chờ giao | Bản mã AES-GCM với khóa cấu hình, xóa sau khi giao một lần. Mã hóa qua OpenBao Transit [21] đã cài đặt và thử trong một môi trường KMS cục bộ riêng | AES-GCM đang dùng trên Docker và k3s; OpenBao chưa gắn vào cụm k3s |
| Chống quá tải | nginx giới hạn 2.000 yêu cầu mỗi giây cho mỗi ngân hàng, 50 yêu cầu mỗi giây cho đăng nhập theo địa chỉ IP, thân yêu cầu tối đa 1 MiB | Đã triển khai, giá trị cho môi trường phát triển |
| Mã hóa đường truyền | TLS hoặc mTLS giữa ngân hàng và trung tâm, giữa các dịch vụ | Dự kiến; môi trường phát triển dùng HTTP |

*Bảng 4.15. Thông tin xác thực theo từng cặp thành phần*

| Bên gọi → bên nhận | Thông tin xác thực | Quyền được cấp |
| --- | --- | --- |
| Ngân hàng → gateway | Chữ ký bằng khóa riêng của ngân hàng | Gửi lệnh, tra trạng thái, tra tài khoản, danh bạ, báo cáo của chính mình |
| Gateway → participants | Khóa tra cứu của gateway | Chỉ đọc trạng thái, khóa công khai |
| Switching → participants | Khóa tra cứu của switching | Chỉ đọc trạng thái, danh sách thành viên |
| Settlement → participants | Khóa tra cứu của settlement | Chỉ đọc trạng thái khi nạp nguồn |
| Gateway ↔ switching, tiến trình bàn giao → gateway | Khóa nội bộ của cặp gateway và switching | Đọc biên nhận, nhận và báo kết quả việc, đọc kết quả lệnh |
| Settlement → switching | Khóa riêng cho danh sách bù trừ | Chỉ đọc danh sách giao dịch đã chấp nhận |
| Gateway → settlement | Khóa riêng của gateway tại settlement | Chỉ đọc báo cáo và trạng thái bù trừ |
| Switching → ngân hàng k | Khóa riêng thỏa thuận với từng ngân hàng | Gửi yêu cầu ghi có và tra tài khoản tới đúng ngân hàng đó |
| Công cụ quản trị → participants | Khóa quản trị, chạy bên trong pod dịch vụ thành viên | Duyệt hồ sơ, đổi trạng thái thành viên |
| KEDA → CSDL | Vai trò CSDL chỉ đọc bảng hàng đợi | Đếm việc đến hạn |

Gateway và các dịch vụ khác không giữ khóa quản trị của dịch vụ thành viên. Frontend không giữ khóa quản trị hay khóa nội bộ nào. Frontend chỉ chuyển tiếp phiên của người dùng. Khóa riêng của ngân hàng không bao giờ đi qua trình duyệt khi gửi lệnh. Khóa này chỉ nằm trong kho khóa của ngân hàng.

*Bảng 4.16. Nơi đăng nhập theo vai trò*

| Vai trò | Tại trung tâm | Tại ngân hàng | Thông tin xác thực |
| --- | --- | --- | --- |
| Quản trị viên trung tâm | Công cụ quản trị dòng lệnh | Không | Khóa quản trị |
| Người vận hành trung tâm | Màn hình vận hành | Không | Phiên vận hành 1 giờ, cookie HttpOnly, kiểm tra Origin; sai 5 lần khóa 15 phút |
| Đại diện ngân hàng thành viên | Cổng thành viên (nhận khóa, chứng minh sở hữu khóa) | Không | Phiên thành viên 1 giờ, cookie HttpOnly, kiểm tra Origin; sai 5 lần khóa 15 phút |
| Hệ thống ngân hàng (tự động) | Gateway | Có (ký lệnh) | Chữ ký Ed25519 |
| Khách hàng (Đạt, Hiếu) | Không | Ứng dụng ngân hàng | Phiên của ngân hàng; mã OTP khi xác nhận chuyển tiền |
| Nhân viên vận hành ngân hàng | Không | Ứng dụng ngân hàng, xem báo cáo bù trừ | Phiên của ngân hàng |

Ba loại quyền tại trung tâm tách biệt nhau. Phiên cổng thành viên không gửi được lệnh. Phiên vận hành không thay được chữ ký của ngân hàng. Khóa quản trị không có trong trình duyệt. Khóa ký trong môi trường phát triển là dữ liệu giả, nằm trong cấu hình triển khai và trong kho khóa của từng ngân hàng. Khi triển khai thật cần thay bằng khóa sinh ngẫu nhiên và quản lý bằng kho bí mật.

## 4.6. Triển khai vật lý

Toàn bộ hệ thống chạy trên một máy phát triển (Hình 4.9). Trung tâm chạy trên k3s một node. Năm ngân hàng chạy ngoài cụm dưới dạng năm bản triển khai Docker Compose độc lập. Cả năm dùng chung một image ứng dụng ngân hàng, mỗi bên có tệp cấu hình, CSDL và khóa ký riêng. Mỗi ngân hàng có mạng Compose riêng và ổ lưu trữ riêng cho CSDL và khóa. Ba ngân hàng C, D, E có cấu trúc như A và B nên được vẽ thu gọn. Các site chỉ gọi nhau qua cổng đã công bố trên địa chỉ cầu nối mạng của máy, giống hai tổ chức kết nối qua mạng ngoài. Image của trung tâm được dựng bằng Docker rồi đẩy vào kho image cục bộ để k3s kéo về.

![Sơ đồ triển khai vật lý trên một máy: năm ngân hàng Docker, mạng cầu nối, node k3s với nginx, pod dịch vụ, cụm CSDL và thành phần điều khiển](../assets/diagrams/trien-khai-vat-ly.png)

*Hình 4.9. Sơ đồ triển khai vật lý trên máy thực nghiệm*

Trong node k3s, khung nét đứt thứ nhất chứa các pod dịch vụ HTTP, co giãn theo CPU bằng HPA, và các tiến trình nền. Khung nét đứt thứ hai là cụm CSDL do CloudNativePG quản lý, mỗi instance có một ổ lưu trữ 5 GiB. Hàng dưới cùng là các thành phần điều khiển của cụm. Bảng 4.17 ánh xạ từng khối trên sơ đồ sang thành phần cài đặt.

*Bảng 4.17. Ánh xạ sơ đồ triển khai sang thành phần cài đặt*

| Thành phần trên sơ đồ | Thành phần cài đặt | Ghi chú |
| --- | --- | --- |
| ServiceLB | Dịch vụ cân bằng tải có sẵn của k3s, mở cổng 38000 (cổng vào) và 38030 (cổng thành viên, vận hành) | Trên máy thật cần bộ cân bằng tải L4 hoặc địa chỉ IP ảo |
| nginx ×2–6 | nginx 1.28, chia tải theo pod với thuật toán ít kết nối nhất, phân giải lại địa chỉ pod mỗi 5 giây | Chỉ thử pod khác khi yêu cầu chưa được gửi đi; chặn API nội bộ từ ngoài |
| Gateway, Participants, Switching, Settlement, Frontend | Năm deployment, cổng 8000, 8001, 8002, 8003 và 3000 (Next.js) | Cập nhật cuốn chiếu, mỗi lần thêm 1 pod mới và không gỡ pod cũ trước; mỗi dịch vụ cho phép tối đa 1 pod gián đoạn tự nguyện; chờ 6 giây trước khi dừng pod |
| Bàn giao ×1–10 | Deployment tiến trình bàn giao, 8 luồng mỗi pod, co giãn bằng KEDA | Thời gian dừng 150 giây, dài hơn thời hạn giữ việc |
| Chốt kỳ ×2, Quyết toán ×0–2 | Tiến trình chốt kỳ (chu kỳ 120 giây) và quyết toán tự động (chu kỳ 30 giây, mặc định 0 bản) | Quyết toán tự động là tùy chọn bật thêm |
| Dọn khóa | Tác vụ định kỳ lúc 03:17 giờ Việt Nam hằng ngày | Xóa theo lô các khóa idempotency quá 7 ngày |
| Migration | Tác vụ chạy một lần, đưa lược đồ tới phiên bản mới nhất | Một lịch sử thay đổi lược đồ chung cho cả bốn dịch vụ |
| Instance 1–3 | Cụm PostgreSQL 18 do CloudNativePG quản lý, mỗi instance một ổ 5 GiB | Trên k3s một node, ba instance nằm chung máy |
| Operator CloudNativePG ×2, KEDA, metrics-server | Operator CloudNativePG 1.30.3 (2 bản), KEDA 2.21.1, metrics-server có sẵn của k3s | KEDA và metrics-server chạy 1 bản |
| Kho image cục bộ | Registry tại cổng 15000 | Chỉ dùng trên máy phát triển |
| Ngân hàng A–E | Năm project Docker Compose, mỗi project gồm ứng dụng ngân hàng (cổng 38110–38150), tiến trình đối soát, PostgreSQL 18, một ổ lưu CSDL và một ổ lưu khóa | Cùng một image, khác tệp cấu hình |
| Mạng cầu nối của máy | Địa chỉ cầu nối Docker của máy; mỗi cổng công bố chỉ gắn vào địa chỉ này và địa chỉ loopback | Không mở ra card mạng ngoài |

Máy phát triển còn có một bản triển khai Docker Compose của trung tâm, dùng một PostgreSQL duy nhất và không có chuyển đổi dự phòng. Bản này dùng chung cổng 38000 và 38030 với cụm k3s nên hai bản không chạy cùng lúc. Các số liệu thực nghiệm ở Phần 5 được đo trên một máy, nên chỉ có giá trị so sánh tương đối, không phản ánh năng lực của hệ thống thật.
