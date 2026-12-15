# Chương 1. Giới thiệu đề tài

Chương này trình bày bối cảnh và bài toán của đề tài, lý do lựa chọn và các tiêu chí dùng để đánh giá kết quả.
Thiết kế chi tiết được trình bày từ chương 4; kết quả đối chiếu với các tiêu chí ở mục 1.3 nằm tại chương 10.

## 1.1. Tổng quan đề tài

### 1.1.1. Bối cảnh: chuyển tiền liên ngân hàng tại Việt Nam

Khi người chuyển và người nhận mở tài khoản ở hai ngân hàng khác nhau, khoản tiền không thể đi thẳng từ ngân hàng này sang ngân hàng kia.
Giữa các ngân hàng cần một hạ tầng trung gian được tất cả cùng tin cậy, đảm nhận ba bước nghiệp vụ nối tiếp nhau (Hình 1.1):

1. **Chuyển mạch**: tiếp nhận lệnh từ ngân hàng gửi, xác thực ngân hàng đó là thành viên hợp lệ, kiểm tra lệnh,
   chuyển tới ngân hàng nhận và trả kết quả về cho ngân hàng gửi.
2. **Bù trừ**: định kỳ chốt tập giao dịch thành công, tính tổng phải trả, phải thu và vị thế ròng của từng ngân hàng thành viên.
3. **Quyết toán**: dùng kết quả bù trừ ròng để ghi nợ và ghi có trên tài khoản thanh toán của các thành viên,
   hoàn tất nghĩa vụ giữa các ngân hàng.

![Hình 1.1. Mô hình nghiệp vụ tham chiếu của chuyển tiền liên ngân hàng](../assets/diagrams/boi-canh-chuyen-tien-lien-ngan-hang.svg)

*Hình 1.1. Mô hình nghiệp vụ tham chiếu của chuyển tiền liên ngân hàng (nhóm tự vẽ; mức khái niệm, không phải kiến trúc của một hệ thống cụ thể).*

Tại Việt Nam, vai trò chuyển mạch và bù trừ điện tử cho giao dịch bán lẻ do Công ty Cổ phần Thanh toán Quốc gia Việt Nam (NAPAS) đảm nhận.
Hệ thống bù trừ điện tử (ACH) của NAPAS cung cấp cả dịch vụ xử lý gần thời gian thực và bù trừ ròng hoãn lại [7].
Đối với dịch vụ chuyển nhanh, người nhận được ghi có ngay ở bước chuyển mạch,
trong khi nghĩa vụ giữa hai ngân hàng chỉ được hoàn tất sau, ở bước bù trừ và quyết toán.
Bước quyết toán diễn ra trên Hệ thống Thanh toán điện tử liên ngân hàng Quốc gia (IBPS) do Ngân hàng Nhà nước Việt Nam (NHNN) quản lý;
theo Điều 21 Thông tư 08/2024/TT-NHNN, hệ thống này tiếp nhận kết quả quyết toán ròng từ các hệ thống bù trừ [1].

![Hình 1.2. Trụ sở Ngân hàng Nhà nước Việt Nam tại Hà Nội](../assets/figures/ngan-hang-nha-nuoc.jpg)

*Hình 1.2. Trụ sở Ngân hàng Nhà nước Việt Nam tại Hà Nội, cơ quan quản lý hệ thống thanh toán điện tử liên ngân hàng — bên quyết toán trong Hình 1.1.
Ảnh: Daaé, Wikimedia Commons, phạm vi công cộng [9].*

Mô hình ba bước giải thích vì sao trạng thái "thành công" có nhiều nghĩa: khách hàng đã nhận tiền chưa,
ngân hàng gửi đã trừ tiền khách chưa, giao dịch đã vào kỳ bù trừ chưa và nghĩa vụ giữa các ngân hàng đã quyết toán chưa
là bốn câu hỏi khác nhau, do các bên khác nhau xác nhận.
Khung nguyên tắc cho hạ tầng thị trường tài chính (PFMI) của BIS/CPMI-IOSCO nhấn mạnh rủi ro thanh khoản,
tính cuối cùng của quyết toán và tính liên tục hoạt động của các hệ thống loại này [6].

### 1.1.2. Bài toán của đề tài

Đề tài xây dựng **một hệ thống mô phỏng trung tâm chuyển mạch, bù trừ và quyết toán liên ngân hàng**,
cùng hai ngân hàng thành viên mô phỏng để tạo giao dịch đầu-cuối.
Mục tiêu không dừng ở việc chuyển được một thông điệp từ ngân hàng gửi tới ngân hàng nhận; hệ thống phải bảo đảm:

- Chỉ thành viên hợp lệ, đúng quyền mới gửi được lệnh, và lệnh không bị sửa đổi hay giả mạo trên đường truyền.
- Mỗi lệnh hợp lệ tác động lên tiền **đúng một lần**, kể cả khi lệnh bị gửi lại, phản hồi bị mất hoặc nhiều yêu cầu đến đồng thời.
- Phân biệt rõ đã tiếp nhận, đang xử lý, chấp nhận, từ chối và **chưa rõ kết quả**; không coi hết thời gian chờ là thất bại.
- Nghĩa vụ giữa các ngân hàng khớp với tập giao dịch thành công; tổng vị thế ròng của các thành viên bằng 0.
- Quyết toán chỉ được ghi nhận khi có đủ nguồn và có bằng chứng, đối soát lại được.

Bài toán được chia thành **bốn luồng nghiệp vụ** theo đúng thứ tự một giao dịch đi qua hệ thống:
(1) xác thực thành viên tại cổng vào, (2) chuyển mạch, (3) bù trừ, (4) quyết toán.
Mỗi luồng có thể đi qua nhiều service; tiến độ được tính theo luồng nghiệp vụ hoàn chỉnh chứ không theo từng service hay công nghệ.

### 1.1.3. Phạm vi đề tài

Hình 1.3 thể hiện các thành phần đã triển khai và cách bốn luồng nghiệp vụ đi qua chúng; Bảng 1.1 tóm tắt phạm vi.

![Hình 1.3. Phạm vi đề tài và bốn luồng nghiệp vụ](../assets/diagrams/pham-vi-de-tai.svg)

*Hình 1.3. Phạm vi đề tài: các thành phần đã triển khai và bốn luồng nghiệp vụ L1–L4 (nhóm tự vẽ; chỉ thể hiện các lời gọi chính).*

*Bảng 1.1. Phạm vi và ngoài phạm vi của đề tài*

| Nội dung | Trong phạm vi (đã mô phỏng) | Ngoài phạm vi |
| --- | --- | --- |
| Dịch vụ | Chuyển tiền tài khoản bằng VND giữa các ngân hàng thành viên | Ngoại tệ, chuyển tiền quốc tế, thẻ, ví điện tử |
| Thông điệp | ISO 20022 pacs.008.001.08 (lệnh chuyển tiền khách hàng) | Các thông điệp phản hồi và tra soát khác của bộ ISO 20022 |
| Thành viên | Đăng ký, phê duyệt, cấp và chứng minh sở hữu khóa, kích hoạt, đình chỉ | PKI/chứng thư số, HSM phần cứng, xoay khóa có phiên bản |
| Chuyển mạch | Xác thực chữ ký, chống trùng, định tuyến, gọi ngân hàng nhận, thử lại an toàn | Xác minh người thụ hưởng theo nguồn có thẩm quyền, kiểm soát gian lận |
| Bù trừ | Chốt phiên thủ công và tự động, nghĩa vụ ròng đa phương, báo cáo theo thành viên | Lịch chốt kỳ thực tế của NAPAS |
| Quyết toán | Sổ quyết toán mô phỏng: nạp nguồn, quyết toán theo hàng đợi, đối soát | Kết nối IBPS/RTGS thật, tính cuối cùng về pháp lý, tài sản bảo đảm |
| Vận hành | Kubernetes một node, tự co giãn, PostgreSQL sẵn sàng cao, giao diện vận hành | Giám sát tập trung, sao lưu theo thời điểm, nhiều trung tâm dữ liệu |
| Nghiệp vụ khác | — | Tra soát, thu hồi, hoàn trả, phí, hạn mức và thanh khoản thành viên |

Toàn bộ dữ liệu là dữ liệu giả. Sổ quyết toán chỉ chạy ở chế độ mô phỏng:
đây là công cụ để kiểm chứng quy tắc nghiệp vụ, không phải hệ thống quyết toán tổng tức thời (RTGS) và không mang giá trị cuối cùng về pháp lý.

### 1.1.4. Sản phẩm của đề tài

Sản phẩm gồm mã nguồn, môi trường triển khai, bộ kiểm thử và tài liệu:

- **Bốn service** viết bằng Python/FastAPI, giao tiếp với nhau chỉ qua HTTP:
  gateway (cổng vào của ngân hàng), participants (quản lý thành viên), switching (chuyển mạch), settlement (bù trừ và quyết toán).
- **Một cơ sở dữ liệu PostgreSQL dùng chung** với một lịch sử migration duy nhất; trong cụm Kubernetes,
  PostgreSQL chạy một bản chính và hai bản dự phòng đồng bộ.
- **Giao diện**: cổng thành viên và màn hình vận hành trung tâm (Next.js); mỗi ngân hàng mô phỏng có giao diện khách hàng riêng.
- **Môi trường triển khai**: Docker cho từng ngân hàng, cụm Kubernetes k3s với nginx, tự co giãn theo tải và theo hàng đợi.
- **Kiểm thử**: unit test cho từng service trên PostgreSQL và các kịch bản đầu-cuối cho từng luồng, gồm cả kịch bản lỗi và đồng thời.
- **Tài liệu**: phân tích nghiệp vụ, handbook từng service, tài liệu từng API và sơ đồ tuần tự PlantUML cho các luồng quan trọng.

## 1.2. Lý do chọn đề tài

### 1.2.1. Thanh toán số tăng trưởng nhanh, hạ tầng liên ngân hàng chịu tải ngày càng lớn

Theo số liệu NHNN công bố đầu năm 2026, giá trị thanh toán không dùng tiền mặt năm 2025 gấp khoảng 28 lần GDP;
so với năm 2024, số lượng giao dịch tăng 42,21% và giá trị tăng 22,65% [4].
Giai đoạn 2021–2025, số lượng và giá trị giao dịch thanh toán không dùng tiền mặt tăng bình quân lần lượt 58,86% và 24,36% mỗi năm [4].
Đến cuối năm 2024, 86,97% người dân từ 15 tuổi trở lên có tài khoản ngân hàng; đến tháng 12/2025,
số tài khoản thanh toán cá nhân vượt 232 triệu [4].

![Hình 1.4. Tăng trưởng thanh toán không dùng tiền mặt năm 2025 so với năm 2024](../assets/diagrams/tang-truong-ttkdtm-2025.svg)

*Hình 1.4. Tăng trưởng thanh toán không dùng tiền mặt năm 2025 so với năm 2024 theo kênh (nhóm vẽ lại từ số liệu NHNN [4]; số liệu ở Bảng 1.2).*

*Bảng 1.2. Tăng trưởng giao dịch năm 2025 so với năm 2024 (%), nguồn NHNN [4]*

| Kênh / hệ thống | Số lượng | Giá trị |
| --- | ---: | ---: |
| Toàn bộ thanh toán không dùng tiền mặt | 42,21 | 22,65 |
| Kênh Internet | 53,95 | 35,75 |
| Kênh điện thoại di động | 36,62 | 20,07 |
| Mã QR | 50,94 | 124,06 |
| Hệ thống chuyển mạch tài chính và bù trừ điện tử | 24,33 | 7,71 |
| Hệ thống thanh toán điện tử liên ngân hàng (IBPS) | 6,07 | 56,55 |

Áp lực tải dồn lên hạ tầng chuyển mạch. Năm 2024, hệ thống NAPAS xử lý 9,56 tỷ giao dịch,
tăng khoảng 30% về số lượng so với năm 2023; thời điểm cao nhất xử lý hơn 35 triệu giao dịch mỗi ngày,
với năng lực tới 3.500 giao dịch mỗi giây, và mức độ sẵn sàng đạt 99,997% [2].
Năm 2025, giao dịch qua NAPAS tiếp tục tăng 24% về số lượng, riêng chuyển nhanh NAPAS247 tăng 27%,
trong khi rút tiền tại ATM giảm 29% — người dùng đang chuyển dần sang chuyển khoản và thanh toán bằng mã QR [3].
Năm 2024, chuyển nhanh bằng mã VietQR tăng 118% và chiếm khoảng một phần ba số giao dịch NAPAS247 [2];
NAPAS cũng đã kết nối thanh toán QR xuyên biên giới với Thái Lan, Lào, Campuchia và năm 2025 bổ sung Trung Quốc [3] (Hình 1.5).

![Hình 1.5. Các hệ thống thanh toán QR thống nhất cấp quốc gia tại châu Á](../assets/figures/he-thong-qr-chau-a.png)

*Hình 1.5. Các hệ thống thanh toán QR thống nhất cấp quốc gia tại châu Á, trong đó có VietQR của Việt Nam và các hệ thống của
Thái Lan, Lào, Campuchia mà NAPAS đã kết nối. Ảnh: Bamboofirdaus, Wikimedia Commons, CC0 [10];
các logo trên bản đồ thuộc quyền của chủ sở hữu tương ứng.*

Trong định hướng năm 2026, NAPAS nhận định sẽ có thêm đơn vị cung cấp dịch vụ chuyển mạch và bù trừ điện tử tham gia thị trường [3].
Hiểu cách một hệ thống như vậy vận hành vì thế không chỉ là kiến thức về một doanh nghiệp, mà là kiến thức về một loại hạ tầng đang mở rộng.

### 1.2.2. Bài toán đúng đắn khó hơn bài toán truyền dữ liệu

Chuyển một thông điệp từ A sang B là việc đơn giản; bảo đảm **tiền không mất và không bị nhân đôi** khi hệ thống gặp sự cố mới là phần khó.
Các tình huống sau xảy ra thường xuyên trong thực tế và là trọng tâm của đề tài:

- Ngân hàng nhận đã ghi có cho khách nhưng phản hồi về trung tâm bị mất: trung tâm không biết chắc kết quả,
  nếu coi là thất bại và hoàn tiền cho bên gửi thì tiền bị nhân đôi; nếu gửi lại mà ngân hàng nhận không nhận diện được lệnh cũ thì khách được ghi có hai lần.
- Ngân hàng gửi gửi lại cùng một lệnh vì không nhận được phản hồi, hoặc nhiều yêu cầu trùng nhau đến cùng lúc ở nhiều bản sao service.
- Cùng mã lệnh nhưng nội dung khác nhau, cần phát hiện là xung đột chứ không phải gửi lại hợp lệ.
- Thời điểm chốt kỳ bù trừ có giao dịch đang xử lý dở; thành viên không đủ nguồn khi quyết toán.

Giải quyết các tình huống này đòi hỏi kết hợp nhiều kỹ thuật của hệ thống phân tán:
khóa định danh chống trùng (idempotency), giao dịch cơ sở dữ liệu và khóa ghi, mẫu outbox với thử lại có kiểm soát,
trạng thái "chưa rõ kết quả" tường minh và đối soát sau sự cố.
Đây là những vấn đề khó minh họa bằng một ứng dụng CRUD thông thường, nhưng hiện diện tự nhiên trong bài toán thanh toán.

### 1.2.3. Xu hướng chuẩn hóa thông điệp theo ISO 20022

ISO 20022 là chuẩn thông điệp tài chính đang được áp dụng rộng rãi [8].
Mạng SWIFT dùng song song ISO 20022 với chuẩn tin điện cũ từ tháng 3/2023 và chuyển hoàn toàn sang ISO 20022 trong tháng 11/2025 [5].
Tại Việt Nam, hệ thống ACH do NAPAS vận hành đã sử dụng ISO 20022, còn NHNN định hướng áp dụng chuẩn này cho IBPS,
thay cho định dạng tin điện riêng có độ dài cố định hiện nay [5].
Đề tài chọn thông điệp ISO 20022 pacs.008.001.08 làm chuẩn thông điệp nhận tại cổng vào để tiếp cận đúng hướng chuẩn hóa này.

### 1.2.4. Giá trị học tập

Đề tài cho phép vận dụng tổng hợp kiến thức của nhiều học phần trong một bài toán có ý nghĩa thực tế:

- **Cơ sở dữ liệu**: thiết kế lược đồ, migration, giao dịch, khóa và mức cô lập, ràng buộc toàn vẹn cho sổ cái bút toán kép.
- **An toàn thông tin**: chữ ký số Ed25519 trên toàn bộ thông điệp, chống phát lại, phân quyền theo vai trò, bảo vệ khóa riêng bằng dịch vụ quản lý khóa.
- **Hệ thống phân tán**: chống trùng, thử lại, xử lý mất phản hồi, đồng thời giữa nhiều bản sao.
- **Điện toán đám mây và vận hành**: container, Kubernetes, cân bằng tải, tự co giãn, cơ sở dữ liệu sẵn sàng cao.
- **Công nghệ phần mềm**: kiến trúc theo service và module, kiểm thử nhiều tầng, tài liệu và sơ đồ tuần tự đi cùng mã nguồn.

Bên cạnh kỹ thuật, nhóm phải tìm hiểu nghiệp vụ thanh toán liên ngân hàng — tác nhân, quy trình, rủi ro và văn bản quy định —
trước khi thiết kế, đúng như cách một dự án phần mềm tài chính thực tế được triển khai.

## 1.3. Tiêu chí cần đạt được

Các tiêu chí dưới đây được viết sao cho **kiểm chứng được** bằng kiểm thử hoặc dữ liệu cụ thể.
Mỗi tiêu chí ghi rõ cách kiểm chứng và chương trình bày; kết quả đối chiếu được tổng hợp tại chương 10.

### 1.3.1. Tiêu chí nghiệp vụ theo bốn luồng

*Bảng 1.3. Tiêu chí nghiệp vụ*

| Mã | Luồng | Tiêu chí | Cách kiểm chứng | Chương |
| --- | --- | --- | --- | --- |
| TC-01 | L1 Xác thực | Chỉ thành viên đã được duyệt, đã chứng minh sở hữu khóa và đang hoạt động mới gửi được lệnh | Lệnh từ thành viên chưa kích hoạt, bị đình chỉ hoặc chấm dứt bị từ chối | 5 |
| TC-02 | L1 Xác thực | Lệnh sai chữ ký, lệch thời gian, phát lại hoặc giả danh ngân hàng khác bị từ chối trước khi ghi nhận | Kịch bản ký sai khóa, sửa nội dung sau khi ký, dùng lại nonce, đổi mã ngân hàng gửi | 5 |
| TC-03 | L1 Xác thực | Ba loại quyền tách biệt: đăng nhập cổng thành viên, xác thực ngân hàng gửi tại gateway, phiên vận hành | Dùng quyền loại này cho thao tác của loại khác đều bị từ chối | 5 |
| TC-04 | L2 Chuyển mạch | Mỗi lệnh có đúng một kết quả cuối (chấp nhận hoặc từ chối); ngân hàng gửi chỉ trừ tiền khi có kết quả chấp nhận đã ký | Số dư hai ngân hàng sau các kịch bản thành công, tài khoản nhận sai, bên nhận bị đình chỉ | 6 |
| TC-05 | L2 Chuyển mạch | Hết thời gian chờ được ghi nhận là chưa rõ kết quả; gửi lại không tạo tác động tài chính lần hai | Ngân hàng nhận ngừng hoạt động hoặc phản hồi chậm hơn thời gian chờ, sau đó phục hồi | 6, 10 |
| TC-06 | L3 Bù trừ | Mỗi giao dịch thành công thuộc đúng một kỳ; tổng vị thế ròng bằng 0; lệnh chưa có kết quả cuối chuyển sang kỳ sau | Chốt kỳ khi có lệnh đang xử lý dở; kiểm tra bất biến trên mọi kỳ | 7 |
| TC-07 | L3 Bù trừ | Mỗi ngân hàng chỉ xem được nghĩa vụ và giao dịch của chính mình | Báo cáo bù trừ qua API có ký của từng ngân hàng | 7 |
| TC-08 | L4 Quyết toán | Quyết toán theo thứ tự kỳ; thiếu nguồn thì từ chối kèm số tiền thiếu, không ghi sổ | Kỳ sau bị chặn khi kỳ trước chưa quyết toán; kỳ thiếu nguồn giữ nguyên trạng thái | 8 |
| TC-09 | L4 Quyết toán | Mỗi kỳ được ghi sổ đúng một lần; mọi lần thử được lưu kèm người thực hiện; đối soát sổ cân bằng | Quyết toán đồng thời và gửi lại; đối soát bút toán, số dư, lịch sử lần thử | 8 |

### 1.3.2. Tiêu chí phi chức năng

*Bảng 1.4. Tiêu chí phi chức năng*

| Mã | Nhóm | Tiêu chí | Cách kiểm chứng | Chương |
| --- | --- | --- | --- | --- |
| TC-10 | Toàn vẹn | Mọi API ghi bắt buộc khóa idempotency; cùng khóa trả lại đúng kết quả cũ, cùng khóa khác nội dung bị từ chối; tách khỏi chống trùng nghiệp vụ | Nhiều yêu cầu đồng thời cùng khóa tại gateway, switching, settlement | 4, 10 |
| TC-11 | Bảo mật | Không lưu bí mật trong mã nguồn hay giao diện; khóa riêng của thành viên chỉ giao một lần và được mã hóa khi chờ giao | Rà soát cấu hình; kịch bản nhận khóa lần hai bị từ chối | 4, 5 |
| TC-12 | Sẵn sàng | Mỗi service chạy nhiều bản sao; mất bản chính của cơ sở dữ liệu không làm mất lệnh đã xác nhận tiếp nhận | Xóa pod cơ sở dữ liệu chính dưới tải, đối chiếu số lệnh | 9, 10 |
| TC-13 | Mở rộng | Service HTTP và worker tự co giãn theo tải và theo hàng đợi; khóa ghi đủ hẹp để nhiều bản sao chạy song song | Đo tải, quan sát số bản sao và thời gian xả hàng đợi | 9, 10 |
| TC-14 | Truy vết | Mọi lệnh truy vết được từ lúc tiếp nhận đến quyết toán; sổ quyết toán đối soát được | API tra cứu và đối soát; dữ liệu sau kịch bản đầu-cuối | 8, 10 |
| TC-15 | Bảo trì | Mỗi luồng có tài liệu API và sơ đồ tuần tự khớp mã nguồn; kiểm tra tĩnh đạt | Ruff, biên dịch, kiểm tra liên kết tài liệu | 4, 10 |
| TC-16 | Tái lập | Người khác chạy lại được hệ thống và các kịch bản kiểm thử từ mã nguồn | Làm theo hướng dẫn cài đặt, chạy lại các kịch bản đầu-cuối | Phụ lục A |

### 1.3.3. Tiêu chí về quy trình và bằng chứng

Bốn luồng được hoàn thiện **tuần tự** theo quy trình ở Hình 1.6. Một luồng chỉ được coi là hoàn thành khi đủ năm điều kiện:
mã nguồn, kiểm thử cả hành vi thành công lẫn lỗi, giao diện nếu nghiệp vụ cần, tài liệu kèm sơ đồ tuần tự,
và báo cáo rõ phạm vi, bằng chứng, giới hạn. Người duyệt chấp nhận luồng đó (gọi là **qua gate**) thì mới chuyển sang luồng tiếp theo.

![Hình 1.6. Quy trình hoàn thiện theo luồng nghiệp vụ](../assets/diagrams/quy-trinh-gate-4-luong.svg)

*Hình 1.6. Quy trình hoàn thiện theo luồng nghiệp vụ, mỗi luồng phải qua gate trước khi sang luồng sau (nhóm tự vẽ).*

Ngoài ra, bằng chứng phải thỏa các điều kiện sau:

- Chạy trên PostgreSQL — cùng loại cơ sở dữ liệu với môi trường triển khai; kết quả trên SQLite không được dùng làm bằng chứng cho trung tâm.
- Chạy lại trên phiên bản mã nguồn đang được duyệt, không dùng lại kết quả của phiên bản cũ.
- Tổng số kiểm thử chung không thay cho bằng chứng riêng của từng luồng.
- Không khẳng định vượt phạm vi đã kiểm chứng: hệ thống không được mô tả là RTGS, không có tính cuối cùng về pháp lý
  và số liệu tải chỉ có giá trị trong môi trường thử nghiệm một máy.

## Tài liệu tham khảo của chương

1. Ngân hàng Nhà nước Việt Nam, *Thông tư 08/2024/TT-NHNN quy định về việc quản lý, vận hành và sử dụng Hệ thống Thanh toán điện tử
   liên ngân hàng Quốc gia*, ban hành 25/06/2024, Điều 21. [Bản công bố trên Công báo Chính phủ](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42292/50909-1-2024851-85208-2024-tt-nhnn.pdf#page=16).
2. NAPAS, *NAPAS tổ chức Hội nghị triển khai nhiệm vụ năm 2025*, 15/01/2025.
   [napas.com.vn](https://napas.com.vn/napas-to-chuc-hoi-nghi-trien-khai-nhiem-vu-2025-182250115151043395.htm).
3. NAPAS, *NAPAS tổ chức thành công Hội nghị triển khai nhiệm vụ 2026*, 20/01/2026.
   [napas.com.vn](https://www.napas.com.vn/napas-to-chuc-thanh-cong-hoi-nghi-trien-khai-nhiem-vu-2026-182260120181133289.htm).
4. Phan Linh, *Giá trị thanh toán không dùng tiền mặt năm 2025 gấp khoảng 28 lần GDP*, VnEconomy, 02/02/2026
   (dẫn số liệu báo cáo của NHNN về thực hiện Quyết định 1813/QĐ-TTg).
   [vneconomy.vn](https://vneconomy.vn/gia-tri-thanh-toan-khong-dung-tien-mat-nam-2025-gap-khoang-28-lan-gdp.htm).
5. Minh Ngọc, *Tăng cường năng lực triển khai áp dụng tiêu chuẩn ISO 20022 trong hệ thống thanh toán điện tử liên ngân hàng*,
   Tạp chí Thị trường Tài chính Tiền tệ, 17/11/2025.
   [thitruongtaichinhtiente.vn](https://thitruongtaichinhtiente.vn/tang-cuong-nang-luc-trien-khai-ap-dung-tieu-chuan-iso-20022-trong-he-thong-thanh-toan-dien-tu-lien-ngan-hang-73890.html).
6. BIS CPMI – IOSCO, *Principles for Financial Market Infrastructures*.
   [bis.org](https://www.bis.org/committees/cpmi/pfmi/overview).
7. CMA Small Systems, *The National Payment Corporation of Vietnam (NAPAS) launched a new ACH system*, truy cập 15/12/2026.
   [cma.se](https://www.cma.se/news/the-national-payment-corporation-of-vietnam-napas-launched-a-new-ach-system).
8. ISO 20022, *Message definitions*, truy cập 15/12/2026. [iso20022.org](https://www.iso20022.org/iso-20022-message-definitions).
9. Daaé, *State Bank of Vietnam.JPG*, Wikimedia Commons, 2010, phạm vi công cộng.
   [commons.wikimedia.org](https://commons.wikimedia.org/wiki/File:State_Bank_of_Vietnam.JPG).
10. Bamboofirdaus, *Integrated QR Code Payment Systems in Asia.svg*, Wikimedia Commons, 2025, CC0.
    [commons.wikimedia.org](https://commons.wikimedia.org/wiki/File:Integrated_QR_Code_Payment_Systems_in_Asia.svg).
