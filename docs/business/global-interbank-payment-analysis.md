# Phân tích toàn cục bài toán chuyển tiền liên ngân hàng

**Trạng thái:** bản phân tích nghiệp vụ ban đầu; chưa phải đặc tả kết nối được ngân hàng/NAPAS phê duyệt.
**Ngày cập nhật:** 08/12/2026.

“Toàn cục” trong tài liệu là toàn bộ bài toán chuyển tiền liên ngân hàng tại Việt Nam.
Phạm vi khởi đầu là chuyển tiền tài khoản bằng VND; chưa mở rộng sang ngoại hối hoặc chuyển tiền quốc tế.
Đây là phạm vi phân tích đề xuất để trao đổi, chưa xác nhận mọi lựa chọn của một hệ thống production.

Tài liệu liên quan:

- [Các tác nhân](interbank-transfer-actors.md).
- [Ba bước chuyển tiền: chuyển mạch, bù trừ, quyết toán](interbank-transfer-three-stages.md).
- [Core banking Việt Nam và cơ sở phân tích giao tiếp](core-banking-vietnam-and-integration-standards.md).

## 1. Bài toán cần giải quyết

Hệ thống trung tâm cho phép các ngân hàng thành viên trao đổi lệnh chuyển tiền, xác định kết quả xử lý,
tính nghĩa vụ bù trừ và phối hợp quyết toán. Cần truy vết được từng lệnh từ lúc tiếp nhận đến khi nghĩa vụ liên quan được xử lý xong.

Kết quả cần đạt không chỉ là chuyển được một thông điệp tới ngân hàng đích, mà còn là:

- Giao dịch được chấp nhận từ đúng thành viên, đúng dịch vụ và đúng quyền.
- Tiền được xử lý đúng một lần theo lệnh hợp lệ, kể cả khi thông điệp bị gửi lại.
- Phân biệt rõ chưa xử lý, đang xử lý, thành công, thất bại và chưa rõ kết quả.
- Nghĩa vụ giữa các ngân hàng khớp với giao dịch đủ điều kiện và các điều chỉnh hợp lệ.
- Kết quả quyết toán có bằng chứng và đối chiếu được, không được suy ra từ việc đã gửi lệnh.
- Sai lệch hoặc sự cố có quy trình truy vấn, tra soát và xử lý có kiểm soát.

Khung PFMI của BIS/CPMI-IOSCO là nguồn tham khảo cho quản lý rủi ro, thanh khoản, tính cuối cùng của quyết toán và liên tục hoạt động.
Đây là cơ sở xác định câu hỏi nghiệp vụ, không phải chứng nhận hệ thống đã tuân thủ.
[BIS — PFMI](https://www.bis.org/committees/cpmi/pfmi/overview).

## 2. Ranh giới và tác nhân

| Phạm vi | Trách nhiệm trong mô hình |
| --- | --- |
| Người chuyển/người nhận | Khởi tạo, xác nhận, nhận tiền và yêu cầu hỗ trợ thông qua ngân hàng |
| Ngân hàng gửi | Xác thực khách hàng, kiểm soát tài khoản, điều phối ghi nợ/giữ tiền và gửi lệnh |
| Ngân hàng nhận | Kiểm tra người nhận, điều phối ghi có và xác nhận kết quả |
| Hệ thống trung tâm | Xác thực thành viên, định tuyến, theo dõi giao dịch, nghĩa vụ, bù trừ và đối chiếu |
| Phía quyết toán | Tiếp nhận và xử lý nghĩa vụ trên tài khoản thanh toán của thành viên |

Core banking, payment hub và hệ thống kiểm soát rủi ro nằm trong phạm vi ngân hàng theo cấu trúc thực tế của từng bên.
Việc phân rã các thành phần nội bộ ngân hàng không làm tăng số tác nhân bên ngoài của hệ thống trung tâm một cách máy móc.

Ở Việt Nam, Hệ thống TTLNH Quốc gia tiếp nhận kết quả quyết toán ròng từ các hệ thống bù trừ theo Điều 21 Thông tư 08/2024/TT-NHNN.
Phân tích dùng NHNN/Hệ thống TTLNH Quốc gia làm tác nhân phía quyết toán; không giả định switch có quyền tự sửa tài khoản tại NHNN.
[Thông tư 08/2024/TT-NHNN](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42292/50909-1-2024851-85208-2024-tt-nhnn.pdf#page=16).

## 3. Các lớp quy tắc cần đối chiếu

| Lớp | Nội dung cần bảo đảm | Trạng thái trong project |
| --- | --- | --- |
| Pháp lý và quy tắc hệ thống | Quyền tham gia, nghĩa vụ, tính cuối cùng, thanh khoản, bảo mật và tra soát | Đã có nguồn nền tảng; chưa hoàn thiện danh mục áp dụng |
| Quy tắc nghiệp vụ dịch vụ | Mốc chấp nhận, trách nhiệm mỗi bên, hạn mức, ngày nghiệp vụ, phí và hoàn trả | Đang phân tích |
| Chuẩn thông điệp | Ý nghĩa và cấu trúc thông điệp theo ISO hoặc chuẩn được đối tác yêu cầu | Đã xác định nhóm tham chiếu; chưa chọn profile |
| Profile của mạng/đối tác | Phiên bản, trường bắt buộc, mã lỗi, bảo mật, SLA và quy tắc gửi lại | Chưa có đặc tả được cấp |
| Tích hợp core của ngân hàng | Quyền gọi, hành vi hạch toán và ánh xạ theo sản phẩm/cấu hình thực tế | Chưa chọn ngân hàng/core mục tiêu |
| Vận hành và nghiệm thu | Chứng nhận kết nối, xử lý sự cố, dự phòng và bằng chứng kiểm tra | Chưa triển khai |

Nguyên tắc làm việc là đối chiếu đủ các lớp, không dùng tên ISO hoặc tên core để thay cho quy tắc xử lý.
Khảo sát nguồn và giới hạn của từng chuẩn nằm trong [tài liệu core banking và giao tiếp](core-banking-vietnam-and-integration-standards.md).

## 4. Các năng lực nghiệp vụ toàn cục

Đây là nhóm trách nhiệm nghiệp vụ, không phải danh sách package hoặc service cần tạo trước.

| Mã | Năng lực | Kết quả cần quản lý |
| --- | --- | --- |
| NV-01 | Quản lý thành viên và quyền dịch vụ | Hồ sơ, trạng thái tham gia, định danh, đầu mối và quyền gửi/nhận |
| NV-02 | Tiếp nhận và kiểm tra lệnh | Lệnh hợp lệ, thông tin kiểm tra và bằng chứng tiếp nhận |
| NV-03 | Xác minh người thụ hưởng | Kết quả từ nguồn có thẩm quyền, phạm vi và thời gian hiệu lực |
| NV-04 | Định tuyến liên ngân hàng | Thành viên đích, dịch vụ và quyết định tuyến có thể truy vết |
| NV-05 | Quản lý vòng đời giao dịch | Mã lệnh, trạng thái, tương quan thông điệp, truy vấn và chống trùng |
| NV-06 | Hạn mức và thanh khoản thành viên | Khả năng tiếp nhận nghĩa vụ, khoản giữ/giải phóng theo quy tắc |
| NV-07 | Kiểm soát rủi ro và tuân thủ | Quyết định, lý do, bằng chứng và hồ sơ cần xử lý |
| NV-08 | Ghi nhận và đối chiếu nghĩa vụ | Nhật ký giao dịch, nghĩa vụ phát sinh và điều chỉnh hợp lệ |
| NV-09 | Bù trừ | Tập giao dịch được chốt, tổng phải thu/phải trả và vị thế ròng |
| NV-10 | Theo dõi quyết toán | Nghĩa vụ gửi đi, kết quả và phần còn tồn đọng |
| NV-11 | Tra soát, thu hồi và hoàn trả | Hồ sơ, giao dịch gốc, phản hồi, phê duyệt và giao dịch hoàn trả |
| NV-12 | Phí, báo cáo và vận hành | Biểu phí hiệu lực, tổng kiểm soát, cảnh báo và hành động vận hành |

Mức độ phân chia trách nhiệm kiểm soát rủi ro giữa ngân hàng và hệ thống trung tâm cần được chốt trong quy tắc dịch vụ.
Không coi việc kiểm tra tại một bên là sự thay thế tự động cho trách nhiệm của bên khác.

## 5. Luồng chuyển tiền thành công ở mức nghiệp vụ

**Trạng thái: luồng tham chiếu đề xuất.** Thứ tự ghi nợ/giữ tiền, ghi có và mốc trả kết quả phải được chốt theo quy tắc dịch vụ.

| Bước | Chủ thể chính | Nội dung | Bằng chứng/kết quả |
| --- | --- | --- | --- |
| 1 | Ngân hàng gửi | Tiếp nhận, xác thực khách hàng, kiểm tra quyền và điều kiện chuyển | Lệnh của khách hàng đã được xác nhận |
| 2 | Ngân hàng gửi và nhận | Truy vấn người thụ hưởng nếu dịch vụ yêu cầu | Kết quả xác minh; chưa phải cam kết chắc chắn lệnh sau sẽ được ghi có |
| 3 | Ngân hàng gửi | Kiểm soát nguồn tiền và giữ/ghi nợ theo quy trình được duyệt | Tham chiếu thao tác tài khoản và trạng thái tương ứng |
| 4 | Hệ thống trung tâm | Xác thực thành viên, kiểm tra lệnh, chống trùng, kiểm soát điều kiện và xác định tuyến | Lệnh được ghi nhận bền vững trước khi chuyển ra ngoài |
| 5 | Ngân hàng nhận | Tiếp nhận lệnh, kiểm tra lại điều kiện và xử lý tài khoản người nhận | Kết quả có thẩm quyền theo mốc dịch vụ quy định |
| 6 | Hệ thống trung tâm và ngân hàng gửi | Ghi nhận kết quả, hoàn tất các bước tài khoản phía gửi theo quy trình và thông báo | Kết quả giao dịch có ý nghĩa rõ ràng; không đồng nhất với quyết toán |
| 7 | Hệ thống trung tâm và thành viên | Chốt tập giao dịch đủ điều kiện, đối chiếu và bù trừ | Nghĩa vụ ròng theo kỳ/phạm vi |
| 8 | Phía quyết toán và các bên liên quan | Xử lý nghĩa vụ, nhận xác nhận và đối chiếu | Nghĩa vụ đã hoàn thành hoặc phần phải tiếp tục xử lý |

Nếu chọn mô hình quyết toán từng món, bước xác định nghĩa vụ và quyết toán được tổ chức theo mô hình đó;
không ép mọi dịch vụ phải đợi hết một kỳ bù trừ ròng. Xem [hai mô hình](interbank-transfer-three-stages.md#5-hai-mô-hình-cần-phân-biệt).

## 6. Theo dõi trạng thái theo các chiều độc lập

Không dùng một cờ “thành công” cho toàn bộ giao dịch, hạch toán và quyết toán.
Các tên bên dưới là diễn giải nghiệp vụ, chưa phải enum, mã ISO hoặc trường API đã chốt.

| Chiều theo dõi | Ví dụ trạng thái | Nguồn xác nhận chính |
| --- | --- | --- |
| Xử lý lệnh | Đã tiếp nhận, đang xử lý, chấp nhận, từ chối, chưa rõ kết quả | Hệ thống có thẩm quyền ở mốc xử lý tương ứng |
| Tài khoản ngân hàng gửi | Chưa thao tác, đã giữ tiền, đã ghi nợ, đã giải phóng/điều chỉnh, chưa rõ | Ngân hàng gửi/core hoặc hệ thống tài khoản của ngân hàng |
| Tài khoản ngân hàng nhận | Chưa xử lý, đã ghi có hoặc đạt mốc cam kết của dịch vụ, từ chối, chưa rõ | Ngân hàng nhận |
| Bù trừ | Chưa đủ điều kiện, chờ chốt, đã thuộc tập chốt, có điều chỉnh | Hệ thống chủ trì bù trừ |
| Quyết toán | Chưa gửi, đã gửi, đang chờ, hoàn tất, bị từ chối, chưa rõ | Hệ thống quyết toán và dữ liệu đối chiếu |

Một phản hồi kỹ thuật thành công chỉ chứng minh mốc kỹ thuật mà hợp đồng giao tiếp định nghĩa.
Khi nhận mã chấp nhận từ ngân hàng nhận, phải biết đó là đã nhận lệnh, đang xử lý, cam kết thực hiện hay đã hạch toán.
Hệ thống trung tâm chỉ lưu thông tin tài khoản mà ngân hàng xác nhận và cho phép cung cấp; không tự suy ra số dư nội bộ.

## 7. Các tình huống ngoại lệ phải có trong bài toán

| Tình huống | Kết luận được phép đưa ra | Cách xử lý cần phân tích |
| --- | --- | --- |
| Lệnh sai trước khi gửi tới ngân hàng đích | Có thể từ chối phần chưa chuyển ra ngoài | Trả lý do an toàn; ngân hàng gửi xử lý khoản giữ/ghi nợ theo trạng thái thực |
| Ngân hàng nhận từ chối rõ ràng | Đã có bằng chứng từ chối tại mốc quy định | Kết thúc luồng hoặc chuyển xử lý tài khoản phía gửi theo quy trình |
| Mất phản hồi sau khi đã gửi | Chưa biết chắc ngân hàng nhận đã xử lý hay chưa | Truy vấn, chờ phản hồi muộn, đối soát; không tự tạo lệnh mới hoặc hoàn tiền chỉ vì timeout |
| Gửi lại cùng lệnh | Không được tạo thêm tác động tài chính | Nhận diện lệnh cũ và trả trạng thái/kết quả theo quy tắc đã thống nhất |
| Cùng mã lệnh nhưng nội dung khác | Có mâu thuẫn định danh | Không coi là retry hợp lệ; ghi nhận và xử lý xung đột |
| Phản hồi muộn hoặc trái với trạng thái đang lưu | Cần xác định mốc, nguồn thẩm quyền và bằng chứng | Áp dụng quy tắc chuyển trạng thái/tra soát; không chọn phản hồi đến sau làm đúng mặc định |
| Một bên đã hạch toán, bên kia chưa rõ | Có nguy cơ lệch ghi nhận | Giữ hồ sơ chờ xử lý và truy vấn; không coi rollback cục bộ đã hoàn tác ngân hàng khác |
| Thiếu nguồn tiền quyết toán | Nghĩa vụ chưa được hoàn tất | Theo dõi hàng đợi và cơ chế bổ sung nguồn theo quy tắc áp dụng |
| Gửi quyết toán nhưng mất xác nhận | Chưa rõ kết quả quyết toán | Truy vấn và đối chiếu trước khi gửi lại theo cơ chế chống trùng |
| Sự cố khi chốt kỳ | Chưa thể khẳng định tập chốt hoàn chỉnh | Phục hồi hoặc đối chiếu tập chốt, tránh đưa một nghĩa vụ vào nhiều kỳ |

## 8. Hủy, thu hồi, đảo và hoàn trả

| Khái niệm | Câu hỏi nghiệp vụ |
| --- | --- |
| Hủy lệnh chưa thực hiện | Lệnh còn trong trạng thái cho phép dừng hay đã được gửi/đã cam kết? |
| Yêu cầu thu hồi | Bên nhận có chấp thuận và còn điều kiện hoàn trả không? Yêu cầu được nhận chưa phải tiền đã về |
| Giải phóng giữ tiền | Khoản giữ nào còn hiệu lực, ai được giải phóng và có bằng chứng chưa phát sinh chi tiền hay không? |
| Đảo thao tác/bút toán | Thao tác nào được phép đảo theo quy tắc, tham chiếu gốc và quyền thực hiện là gì? |
| Hoàn trả tiền | Lệnh hoàn trả có định danh riêng, liên kết lệnh gốc và nghĩa vụ thanh toán nào? |

Không xóa giao dịch gốc hoặc biến một khoản đã quyết toán thành chưa từng tồn tại.
Đối với hoàn trả sau quyết toán, cần theo dõi giao dịch/điều chỉnh liên kết, kết quả tài khoản và nghĩa vụ phát sinh theo quy tắc dịch vụ.
Không coi `CANCEL`, reversal và return là ba tên gọi thay thế cho cùng một thao tác tự động.

## 9. Dữ liệu và các điều kiện đúng cần giữ

Đây là mô hình thông tin nghiệp vụ, chưa phải schema database hoặc schema API.

| Nhóm | Thông tin cần phân biệt |
| --- | --- |
| Định danh | Lệnh nghiệp vụ, giao dịch trung tâm, thông điệp/lần trao đổi, bút toán ngân hàng, lệnh gốc khi hoàn trả |
| Chủ thể | Thành viên gửi/nhận, người chuyển/thụ hưởng theo phạm vi được phép xử lý |
| Giá trị | Tiền tệ, số tiền, đơn vị/độ chính xác và phí theo biểu có hiệu lực |
| Thời gian | Thời điểm sự kiện có múi giờ, ngày nghiệp vụ, value date, kỳ/ngày quyết toán |
| Kết quả | Trạng thái theo từng chiều, nguồn xác nhận, lý do và tham chiếu bằng chứng |
| Nghĩa vụ | Thành viên phải trả/được nhận, phạm vi bù trừ, điều chỉnh và liên kết quyết toán |

Các điều kiện cần được chứng minh trong thiết kế:

1. Một lệnh hợp lệ không tạo tác động ghi nợ/ghi có lặp do retry hoặc message lặp.
2. Cùng định danh nhưng khác nội dung phải bị phát hiện theo quy tắc đã thống nhất.
3. Tính toán tiền không sử dụng số thực nhị phân; quy tắc làm tròn và đơn vị phải rõ khi chuyển đổi định dạng.
4. Mỗi nghĩa vụ được đưa vào đúng phạm vi bù trừ; mọi điều chỉnh có nguồn và liên kết truy vết.
5. Tổng vị thế ròng bằng 0 khi xét đầy đủ các bên trong cùng phạm vi, tiền tệ và các nghĩa vụ phí liên quan.
6. Ghi sổ cân bằng chưa đủ chứng minh đúng: vẫn phải kiểm tra đúng tài khoản, đúng số tiền, đúng tiền tệ và không ghi trùng.
7. Không ghi nhận quyết toán hoàn tất chỉ từ thao tác gửi hoặc hết thời gian chờ.
8. Trạng thái và bằng chứng phải còn truy vết được sau lỗi tiến trình hoặc chuyển sang hệ thống dự phòng.
9. Một yêu cầu giữ/ghi nợ phải được kiểm soát nguyên tử tại phía có quyền quản lý nguồn tiền; không dựa vào số dư đọc cũ ở switch.
10. Ngày nghiệp vụ và kỳ quyết toán không được suy ra máy móc từ ngày UTC hoặc đồng hồ của một node.

## 10. Bảo mật theo ranh giới nghiệp vụ

| Ranh giới | Yêu cầu phân tích |
| --- | --- |
| Khách hàng với ngân hàng | Ngân hàng xác thực khách hàng, quyền giao dịch và dữ liệu xác nhận theo quy định áp dụng |
| Thành viên với trung tâm | Xác thực ứng dụng/thành viên, phân quyền dịch vụ, toàn vẹn thông điệp, bảo mật đường truyền và chống phát lại |
| Trong mạng nội bộ | Phân vùng, quyền truy cập tối thiểu, bảo vệ trước giả mạo địa chỉ và thiết bị trái phép |
| Vận hành | Danh tính người thực hiện, quyền kiểm soát/phê duyệt, bằng chứng và trách nhiệm đối với thao tác tài chính |
| Dữ liệu | Giảm dữ liệu được trao đổi, che thông tin nhạy cảm và kiểm soát truy cập vào hồ sơ giao dịch/tra soát |

Giả địa chỉ MAC của Ethernet và MAC mật mã là hai khái niệm khác nhau. Biện pháp LAN không thay thế xác thực thành viên hay toàn vẹn lệnh thanh toán.
Thiết kế an ninh chi tiết sẽ chọn cơ chế theo topology và profile đã được thống nhất, không chọn tên công nghệ trước khi có bài toán.

## 11. Điều kiện vận hành phải chốt

- Giờ cung cấp dịch vụ, ngày nghiệp vụ, mốc chuyển ngày, lịch chốt kỳ và cửa sổ quyết toán.
- Mốc timeout kỹ thuật, thời hạn hiệu lực lệnh, thời hạn chờ kết quả và thời hạn tra soát; không gộp chúng thành một con số.
- Lưu lượng bình thường/đỉnh, thời gian phản hồi mong muốn và ngưỡng từ chối hoặc xếp hàng theo thành viên.
- Quy tắc khi ngân hàng/core bảo trì: từ chối, chờ hoặc chế độ hạn chế được phê duyệt; không tự chấp nhận thay cho core.
- Cách phục hồi giao dịch đang chạy, đối chiếu khi chuyển dự phòng và ngăn hai nơi cùng điều phối một lệnh.
- Thời hạn lưu nhật ký, giao dịch, hồ sơ và dữ liệu chống trùng.
- Quyền thao tác, phê duyệt, báo cáo và đầu mối xử lý sự cố giữa các bên.

## 12. Những quyết định còn mở

| Câu hỏi | Hiện trạng |
| --- | --- |
| Dịch vụ/rail và profile kết nối nào được mô phỏng trước? | Chưa chốt đặc tả kết nối |
| Ngân hàng giữ tiền hay ghi nợ trước khi gửi? | Phải theo năng lực core và quy tắc dịch vụ, chưa chọn một phương án chung |
| Khi nào được trả thành công cho ngân hàng gửi/khách hàng? | Cần xác định mốc và bên chịu trách nhiệm theo dịch vụ |
| Quyết toán từng món hay ròng theo kỳ? | Cả hai đã được phân tích; chưa xác nhận lựa chọn của bản mô phỏng đầu tiên |
| Kỳ, hạn mức, cơ chế bảo đảm nguồn và xử lý thiếu vốn? | Cần đặc tả nghiệp vụ và quy tắc áp dụng |
| Core/phiên bản và API nào của thành viên? | Đã khảo sát sản phẩm công khai; chưa có hợp đồng tích hợp |
| Mã thông điệp, mã lỗi, chữ ký và transport cụ thể? | Chưa có profile được phê duyệt; không tự suy ra |
| Chart of accounts và quy tắc hạch toán nào? | Thuộc thiết kế kế toán được phê duyệt, chưa có trong project |

Các phần còn mở không ngăn phân tích ranh giới và tình huống, nhưng phải được chốt trước khi khẳng định tương thích hoặc kết nối thật.

## 13. Kết quả cần có trước khi đi vào triển khai từng phần

1. Phạm vi dịch vụ và tác nhân được thống nhất.
2. Danh sách use case, tiền điều kiện, kết quả và ngoại lệ.
3. Vòng đời theo từng chiều và quy tắc chuyển trạng thái có nguồn xác nhận.
4. Quy tắc tiền, hạch toán, nghĩa vụ, kỳ và quyết toán.
5. Hồ sơ giao tiếp theo từng ranh giới, ghi phiên bản/profile và các lựa chọn còn mở.
6. Danh mục tình huống kiểm chứng: thành công, từ chối, lặp, cạnh tranh, mất phản hồi, phản hồi muộn, thiếu vốn và phục hồi.

Chỉ bổ sung module, adapter hoặc hạ tầng khi bắt đầu triển khai phần đã xác định; hiện tại chỉ cập nhật phân tích và tài liệu.
