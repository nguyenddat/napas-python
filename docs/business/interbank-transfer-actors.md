# Phân tích tác nhân trong bài toán chuyển tiền liên ngân hàng

Tài liệu phân tích tác nhân theo nghiệp vụ, làm cơ sở xác định phạm vi và trách nhiệm của hệ thống `napas-python`. Chưa phân tích mã nguồn, cách chia service hoặc công nghệ triển khai. `napas-clone` chỉ là nguồn tham khảo.

Đọc cùng [Ba bước trong bài toán chuyển tiền liên ngân hàng](interbank-transfer-three-stages.md).

## 1. Phạm vi và cách xác định tác nhân

Phạm vi lõi là chuyển tiền giữa khách hàng ở hai ngân hàng khác nhau, qua hệ thống trung tâm thực hiện chuyển mạch và bù trừ. Nghĩa vụ giữa các ngân hàng được đưa sang hệ thống bên ngoài để quyết toán.

Trong bối cảnh Việt Nam, mô hình sử dụng:

- **NAPAS:** bên chuyển mạch và bù trừ được tham chiếu khi phân tích hệ thống trung tâm. CMA công bố hệ thống ACH của NAPAS có các dịch vụ NRT và DNS [2].
- **Ngân hàng Nhà nước Việt Nam (NHNN), thông qua Hệ thống Thanh toán điện tử liên ngân hàng Quốc gia:** phía xử lý quyết toán. Điều 21 Thông tư 08/2024/TT-NHNN quy định hệ thống này tiếp nhận kết quả quyết toán ròng từ các hệ thống bù trừ [1].
- **Sở Giao dịch NHNN:** đơn vị liên quan đến tài khoản thanh toán của thành viên tại NHNN. Tài khoản này khác với tài khoản của khách hàng tại ngân hàng thương mại [1].

Cần phân biệt hai góc nhìn:

| Góc nhìn | Cách xác định |
| --- | --- |
| Toàn bộ quá trình chuyển tiền | Có 6 vai trò nghiệp vụ chính, bao gồm chính hệ thống trung tâm |
| Các bên tương tác với hệ thống đang xây dựng | Có 3 vai trò bên ngoài tương tác trực tiếp trong phạm vi lõi và 2 vai trò khách hàng tương tác gián tiếp qua ngân hàng |

Hệ thống trung tâm là đối tượng đang phân tích, không phải tác nhân bên ngoài của chính nó. Tác nhân được tính theo vai trò; số ngân hàng hoặc số khách hàng thực tế không làm thay đổi cách phân loại này.

## 2. Sáu vai trò nghiệp vụ chính

### 2.1. Người chuyển tiền

**Mục đích:** yêu cầu chuyển một khoản tiền từ tài khoản của mình tới người thụ hưởng.

**Hành động và thông tin trao đổi:**

- Cung cấp ngân hàng nhận, tài khoản hoặc định danh người thụ hưởng, số tiền và nội dung chuyển tiền.
- Kiểm tra thông tin người nhận và xác nhận lệnh qua ngân hàng gửi.
- Nhận thông tin về kết quả, biến động số dư và lịch sử giao dịch từ ngân hàng.
- Yêu cầu hỗ trợ hoặc tra soát nếu phát hiện vấn đề.

**Ranh giới:** người chuyển làm việc với ngân hàng của mình; trong phạm vi này không kết nối trực tiếp tới hệ thống chuyển mạch. Việc khách hàng đã xác nhận lệnh không đồng nghĩa giao dịch đã hoàn tất hoặc nghĩa vụ liên ngân hàng đã được quyết toán.

### 2.2. Ngân hàng gửi

**Mục đích:** tiếp nhận và thực hiện yêu cầu chuyển tiền hợp lệ của khách hàng, đồng thời chịu trách nhiệm đối với yêu cầu gửi vào hệ thống trung tâm.

**Trách nhiệm trong mô hình:**

- Xác thực khách hàng và quyền sử dụng tài khoản.
- Kiểm tra số dư, hạn mức và các điều kiện chuyển tiền thuộc trách nhiệm của ngân hàng.
- Ghi nợ hoặc giữ tiền theo quy trình áp dụng; quản lý tình huống cần giải phóng tiền hoặc điều chỉnh.
- Gửi lệnh chuyển tiền và theo dõi kết quả với hệ thống trung tâm.
- Truy vấn trạng thái khi mất phản hồi; phân biệt gửi lại cùng lệnh với tạo lệnh mới.
- Thông báo cho khách hàng, đối soát và tham gia tra soát.
- Thực hiện nghĩa vụ liên ngân hàng và bảo đảm nguồn thanh toán theo cơ chế tham gia.

**Tương tác trực tiếp với hệ thống trung tâm:** gửi yêu cầu chuyển tiền, yêu cầu truy vấn/tra soát; nhận kết quả xử lý và thông tin bù trừ, quyết toán thuộc phạm vi được cung cấp.

### 2.3. Hệ thống chuyển mạch và bù trừ — hệ thống đang xây dựng

**Mục đích:** tổ chức việc trao đổi giao dịch giữa các thành viên và xác định nghĩa vụ thanh toán liên quan.

**Trách nhiệm trong mô hình:**

- Xác thực thành viên gửi yêu cầu và kiểm tra quyền sử dụng dịch vụ.
- Kiểm tra tính hợp lệ của lệnh, xác định ngân hàng đích và chuyển thông điệp.
- Liên kết phản hồi với đúng giao dịch, theo dõi trạng thái và xử lý yêu cầu gửi lại.
- Ghi nhận giao dịch, nghĩa vụ và bằng chứng phục vụ truy vấn, đối soát.
- Tập hợp giao dịch đủ điều kiện, tính kết quả bù trừ và đưa nghĩa vụ sang quyết toán.
- Theo dõi kết quả quyết toán và phối hợp xử lý chênh lệch, phản hồi muộn hoặc tra soát.

**Ranh giới:** hệ thống trung tâm không mặc nhiên quản lý số dư tài khoản khách hàng của các ngân hàng. Kết quả bù trừ được tính xong cũng chưa phải bằng chứng nghĩa vụ đã được quyết toán.

### 2.4. Ngân hàng nhận

**Mục đích:** tiếp nhận yêu cầu hợp lệ từ hệ thống trung tâm và xử lý việc nhận tiền của người thụ hưởng.

**Trách nhiệm trong mô hình:**

- Kiểm tra tài khoản thụ hưởng và khả năng nhận tiền theo quy tắc áp dụng.
- Trả lời truy vấn người thụ hưởng nếu dịch vụ có bước này.
- Xử lý ghi có, ghi nhận giao dịch và phản hồi kết quả.
- Nhận biết yêu cầu lặp để tránh ghi có nhiều lần cho cùng một giao dịch.
- Thông báo cho người nhận theo dịch vụ của ngân hàng.
- Đối soát và phối hợp tra soát, hoàn trả khi có yêu cầu hợp lệ.

**Tương tác trực tiếp với hệ thống trung tâm:** nhận yêu cầu xử lý giao dịch/truy vấn; trả kết quả và phối hợp làm rõ các giao dịch chưa xác định được kết quả.

### 2.5. Người nhận tiền

**Mục đích:** nhận khoản tiền chuyển đến và biết được giao dịch đã được ghi nhận trên tài khoản của mình.

**Hành động và thông tin trao đổi:**

- Cung cấp thông tin nhận tiền cho người chuyển.
- Nhận tiền, kiểm tra số dư và lịch sử giao dịch tại ngân hàng nhận.
- Nhận thông báo theo dịch vụ đã đăng ký.
- Liên hệ ngân hàng khi tiền chưa đến, thông tin sai hoặc phát sinh yêu cầu hỗ trợ.

**Ranh giới:** thông thường người nhận không cần trực tiếp xác nhận từng lệnh chuyển tiền đến. Việc nhận thông báo từ ngân hàng không phải là một bước phê duyệt bù trừ hoặc quyết toán.

### 2.6. Phía quyết toán — NHNN và Hệ thống TTLNH Quốc gia

**Mục đích:** thực hiện việc thanh toán nghĩa vụ cuối cùng giữa các thành viên. Điều 21 của nguồn [1] quy định cơ chế xử lý kết quả quyết toán ròng từ các hệ thống khác, bao gồm điều kiện số dư và xử lý thiếu vốn.

**Tên tác nhân dùng trong mô hình:** **Hệ thống Thanh toán điện tử liên ngân hàng Quốc gia — NHNN**.

Ở mức phân tích, phía này tiếp nhận kết quả cần quyết toán; hệ thống trung tâm theo dõi trạng thái, nhận kết quả và đối chiếu nghĩa vụ liên quan. Các thông điệp, thời điểm và điều kiện kết nối cụ thể cần được xác định theo quy tắc tham gia, không suy ra từ sơ đồ tác nhân.

Không tách Sở Giao dịch NHNN thành một hệ thống quyết toán độc lập trong sơ đồ lõi. Khi phân tích sâu về tài khoản, nguồn tiền hoặc xử lý thiếu vốn, cần mô tả riêng trách nhiệm của đơn vị này theo nguồn [1].

## 3. Các tác nhân bên ngoài ranh giới hệ thống

| Tác nhân | Quan hệ với hệ thống trung tâm | Mục tiêu tương tác |
| --- | --- | --- |
| Ngân hàng gửi | Trực tiếp | Gửi lệnh và xác định kết quả xử lý |
| Ngân hàng nhận | Trực tiếp | Nhận yêu cầu, xử lý người thụ hưởng và trả kết quả |
| Hệ thống TTLNH Quốc gia — NHNN | Trực tiếp ở mức nghiệp vụ quyết toán | Xử lý nghĩa vụ đưa sang quyết toán và cung cấp kết quả liên quan |
| Người chuyển tiền | Gián tiếp qua ngân hàng gửi | Chuyển tiền, biết kết quả, yêu cầu hỗ trợ |
| Người nhận tiền | Gián tiếp qua ngân hàng nhận | Nhận tiền, kiểm tra giao dịch, yêu cầu hỗ trợ |

Ngân hàng gửi và ngân hàng nhận là hai vai trò của ngân hàng thành viên. Nếu tổng quát hóa tác nhân thành “Ngân hàng thành viên”, hai vai trò có thể được mô hình hóa dưới cùng một loại tác nhân. Việc đếm 3 vai trò trực tiếp ở trên nhằm thể hiện rõ trách nhiệm trong một giao dịch, không phải giới hạn chỉ có 3 tổ chức kết nối.

```mermaid
flowchart LR
    P[Người chuyển tiền] -->|Khởi tạo và xác nhận lệnh| S[Ngân hàng gửi]
    S -->|Kết quả và biến động số dư| P

    subgraph SYSTEM[Hệ thống trung tâm đang xây dựng]
        H[Chuyển mạch và theo dõi giao dịch]
        C[Bù trừ và theo dõi quyết toán]
        H -->|Giao dịch đủ điều kiện| C
    end

    S -->|Lệnh chuyển tiền / truy vấn| H
    H -->|Kết quả xử lý| S
    H -->|Yêu cầu xử lý / truy vấn| R[Ngân hàng nhận]
    R -->|Kết quả xử lý| H
    R -->|Thông tin nhận tiền| B[Người nhận tiền]
    B -->|Yêu cầu hỗ trợ| R
    C -->|Kết quả bù trừ cần quyết toán| Q[Hệ thống TTLNH Quốc gia - NHNN]
    Q -->|Kết quả / trạng thái quyết toán| C
```

Sơ đồ thể hiện quan hệ nghiệp vụ, không quy định API, giao thức hay thứ tự ghi nợ/ghi có cụ thể của hệ thống thực tế.

## 4. Vai trò theo ba bước của bài toán

| Vai trò | Xử lý và chuyển mạch | Bù trừ | Quyết toán |
| --- | --- | --- | --- |
| Người chuyển tiền | Khởi tạo, xác nhận và theo dõi kết quả qua ngân hàng | Không trực tiếp thực hiện | Không trực tiếp thực hiện |
| Ngân hàng gửi | Kiểm tra khách hàng, xử lý tài khoản, gửi lệnh và nhận kết quả | Đối chiếu giao dịch và nghĩa vụ | Đáp ứng nghĩa vụ thanh toán; theo dõi, đối chiếu kết quả |
| Hệ thống trung tâm | Xác thực thành viên, kiểm tra lệnh, định tuyến và theo dõi | Xác định tập giao dịch và nghĩa vụ bù trừ | Đưa nghĩa vụ đi quyết toán, theo dõi và đối chiếu |
| Ngân hàng nhận | Kiểm tra người nhận, xử lý ghi có và trả kết quả | Đối chiếu giao dịch và nghĩa vụ | Theo dõi, đối chiếu nghĩa vụ được nhận hoặc phải trả |
| Người nhận tiền | Nhận tiền và kiểm tra thông tin qua ngân hàng | Không trực tiếp thực hiện | Không trực tiếp thực hiện |
| Phía quyết toán | Không thay thế việc xử lý giao dịch khách hàng của ngân hàng | Tiếp nhận kết quả thuộc phạm vi quyết toán | Thực hiện xử lý quyết toán theo quy tắc hệ thống |

## 5. Ví dụ: cùng một ngân hàng có thể đổi vai trò

An thuộc ngân hàng A; Bình thuộc ngân hàng B. Giả định hai giao dịch thành công, cùng tiền tệ và cùng kỳ bù trừ, chưa xét phí.

| Giao dịch | Người chuyển | Ngân hàng gửi | Ngân hàng nhận | Người nhận | Nghĩa vụ phát sinh |
| --- | --- | --- | --- | --- | --- |
| TX1: 100 triệu | An | A | B | Bình | A phải trả B 100 triệu |
| TX2: 70 triệu | Bình | B | A | An | B phải trả A 70 triệu |

Ngân hàng A là bên gửi trong TX1 và bên nhận trong TX2; ngân hàng B cũng đổi vai trò theo chiều ngược lại. Vì thế không nên chia cố định thành một nhóm ngân hàng chỉ gửi và một nhóm chỉ nhận.

An và Bình đều có hai lần thay đổi số dư. Hệ thống vẫn lưu hai giao dịch riêng, trong khi kết quả bù trừ của ví dụ là A phải trả B ròng 30 triệu. Nghĩa vụ này được đưa sang quyết toán ở lớp liên ngân hàng, không tạo thêm một giao dịch 30 triệu giữa An và Bình.

## 6. Tác nhân vận hành khi mở rộng phạm vi

Ngoài các vai trò của luồng chuyển tiền lõi, hệ thống cần phân tích thêm các vai trò sau nếu phạm vi bao gồm vận hành:

| Vai trò bổ sung | Nhu cầu nghiệp vụ |
| --- | --- |
| Nhân viên vận hành hệ thống | Theo dõi tình trạng kết nối, giao dịch tồn đọng, kỳ xử lý và sự cố |
| Nhân viên đối soát, tra soát | Làm rõ giao dịch chênh lệch, thu thập bằng chứng và phối hợp với thành viên |
| Người kiểm soát/phê duyệt | Kiểm tra, phê duyệt các đề xuất thay đổi hoặc điều chỉnh theo thẩm quyền |

Đây là các vai trò phân quyền; một tổ chức có thể bố trí nhiều người đảm nhiệm. Các thao tác tác động tài chính cần có quy trình kiểm soát rõ ràng, không được mặc định nhân viên có quyền sửa trực tiếp số tiền hoặc trạng thái giao dịch.

## Nguồn tham khảo

1. [Thông tư 08/2024/TT-NHNN — bản công bố trên Công báo Chính phủ](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42292/50909-1-2024851-85208-2024-tt-nhnn.pdf): Điều 2 về tài khoản thanh toán và các khái niệm; Điều 3 về chức năng hệ thống; Điều 21 về xử lý kết quả quyết toán ròng từ các hệ thống khác. Nguồn được dùng để xác định vai trò nghiệp vụ, không thay thế bộ quy tắc kết nối cụ thể.
2. [CMA — NAPAS launched a new ACH system](https://www.cma.se/news/the-national-payment-corporation-of-vietnam-napas-launched-a-new-ach-system): công bố về hệ thống ACH của NAPAS và các dịch vụ NRT/DNS.
