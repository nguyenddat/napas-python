# Core banking tại Việt Nam và cơ sở phân tích giao tiếp

**Trạng thái:** khảo sát nguồn công khai và đề xuất yêu cầu nghiệp vụ; chưa triển khai kết nối.
**Ngày tổng hợp:** 08/12/2026.

Đọc cùng [phân tích toàn cục](global-interbank-payment-analysis.md), [tác nhân](interbank-transfer-actors.md)
và [ba bước chuyển tiền](interbank-transfer-three-stages.md).

## 1. Kết luận phục vụ bài toán

Ngân hàng Việt Nam sử dụng nhiều dòng core banking. Vì vậy, tên sản phẩm core không thể được coi là chuẩn giao tiếp chung của mọi ngân hàng.
Cần phân biệt giao tiếp liên ngân hàng, giao tiếp nội bộ ngân hàng với core và giao tiếp quyết toán.

Trong phạm vi `napas-python`, hệ thống trung tâm nhận lệnh từ đầu mối thanh toán được ngân hàng thành viên cho phép.
Việc đầu mối đó gọi core bằng cách nào thuộc hợp đồng tích hợp của ngân hàng; không mặc định switch được gọi trực tiếp API ghi nợ/ghi có của core.
Đây là ranh giới đề xuất để phân tích, không phải mô tả topology nội bộ của mọi ngân hàng.

## 2. Một số hệ thống được công bố tại Việt Nam

| Ngân hàng | Core được nguồn công bố | Mốc và mức độ xác nhận | Giới hạn suy luận |
| --- | --- | --- | --- |
| Sacombank | Temenos T24 R25 | Ngân hàng công bố nâng cấp thành công ngày 04/05/2026 | Không công bố đầy đủ profile kết nối liên ngân hàng hoặc cấu hình API nội bộ |
| BIDV | Core Banking Profile | Ngân hàng công bố chuyển đổi thành công đầu tháng 09/2023; FIS giới thiệu BIDV là khách hàng triển khai FIS Profile | Không suy ra mọi giao dịch đều gọi core trực tiếp hoặc dùng một giao thức duy nhất |
| Vietcombank | Core Banking Signature | Báo cáo thường niên 2020 ghi nhận cung cấp dịch vụ trên hệ thống mới từ 27/01/2020 | Là bằng chứng tại mốc công bố, không xác nhận phiên bản/cấu hình hiện tại |
| TPBank | Oracle FLEXCUBE FCC 12.0.3 | Báo cáo thường niên 2014 ghi nhận nâng cấp core | Nguồn lịch sử, không được trình bày như phiên bản production năm 2026 |

Nguồn cho từng trường hợp:

- [Sacombank công bố T24 R25, 04/05/2026](https://www.sacombank.com.vn/trang-chu/tin-tuc/tin-sacombank/2026/sacombank-nang-cap-thanh-cong-core-banking-t24-r25-moi-nhat-toan-cau.html).
- [BIDV về chuyển đổi Core Banking Profile, 28/09/2023](https://bidv.com.vn/bidv/tin-tuc/tin-ve-bidv/hanh-trinh-chuyen-doi-bidv-core-banking-va-nhung-dieu-lan-dau-tien-thuc-hien)
  và [FIS Profile — trường hợp BIDV](https://www.fisglobal.com/products/profile).
- [Vietcombank — báo cáo thường niên 2020](https://portal.vietcombank.com.vn/VCBDigital/2020/vi/10-dau-an/).
- [TPBank — báo cáo thường niên 2014, mục nâng cấp core](https://tpb.vn/wps/wcm/connect/37b10895-f266-4c6d-8293-a9751dfc8e6e/bao_cao_thuong_nien_2014.pdf?CACHEID=ROOTWORKSPACE-37b10895-f266-4c6d-8293-a9751dfc8e6e-mi7yjZN&CONVERT_TO=url&MOD=AJPERES#page=14).

Danh sách là các ví dụ có nguồn, không phải thống kê toàn thị trường hay xếp hạng thị phần.
Việc một ngân hàng công bố triển khai một sản phẩm không chứng minh sản phẩm đó xử lý toàn bộ danh mục, kênh và hệ thống của ngân hàng.

## 3. Core banking, payment hub và switch có vai trò khác nhau

| Thành phần | Trách nhiệm cần phân biệt trong mô hình |
| --- | --- |
| Kênh khách hàng | Tiếp nhận yêu cầu và tương tác xác nhận/thông báo với khách hàng |
| Đầu mối thanh toán của ngân hàng | Điều phối thanh toán, chọn hệ thống thanh toán phù hợp, ánh xạ giao tiếp và phối hợp core |
| Core hoặc hệ thống tài khoản do ngân hàng chỉ định | Quản lý tài khoản, số dư khả dụng, giữ tiền và hạch toán thuộc phạm vi được giao |
| Hệ thống chuyển mạch và bù trừ | Kết nối thành viên, định tuyến giao dịch, theo dõi nghĩa vụ và bù trừ |
| Hệ thống quyết toán | Thực hiện thanh toán nghĩa vụ trên tài khoản thanh toán của thành viên theo cơ chế áp dụng |

BIDV công bố có Payment Hub và Core Banking Profile trong cùng quá trình chuyển đổi;
đây là ví dụ cho thấy cần phân biệt hai vai trò, không phải bằng chứng mọi ngân hàng có cùng kiến trúc.
[Báo cáo thường niên BIDV 2023](https://bidv.com.vn/wps/wcm/connect/bae38012-9cd7-475b-9c9f-e9cfcbe01e76/BIDV_Bao%2Bcao%2Bthuong%2Bnien%2B2023.pdf#page=49).

Sơ đồ dưới đây chỉ thể hiện ranh giới nghiệp vụ được đề xuất:

```mermaid
flowchart LR
    U[Người chuyển] --> A[Kênh ngân hàng A]
    subgraph BANK_A[Ngân hàng A]
        A --> PA[Đầu mối thanh toán A]
        PA <--> CA[Core / hệ thống tài khoản A]
    end
    PA <--> S[Hệ thống chuyển mạch và bù trừ]
    subgraph BANK_B[Ngân hàng B]
        PB[Đầu mối thanh toán B] <--> CB[Core / hệ thống tài khoản B]
        PB --> N[Kênh thông báo]
    end
    S <--> PB
    N --> V[Người nhận]
    S <--> Q[Hệ thống TTLNH Quốc gia - NHNN]
```

## 4. Ba ranh giới giao tiếp cần phân tích riêng

| Ranh giới | Đối tượng trao đổi | Tài liệu phải có trước khi kết nối thật |
| --- | --- | --- |
| Nội bộ ngân hàng | Kênh/đầu mối thanh toán với core và các hệ thống kiểm soát | Đặc tả dịch vụ được ngân hàng phê duyệt, phiên bản core, quyền gọi và quy tắc hạch toán |
| Liên ngân hàng | Đầu mối thành viên với hệ thống trung tâm | Quy tắc tham gia, profile thông điệp, mã định danh, bảo mật, timeout, chống trùng và tra soát |
| Quyết toán | Hệ thống chủ trì bù trừ với hệ thống quyết toán | Đặc tả quyết toán, tập thành viên, lịch xử lý, nguồn thanh toán và cơ chế xác nhận/đối chiếu |

Ngân hàng có thể sử dụng lớp trung gian hoặc dịch vụ riêng để bao bọc core. Hợp đồng giao tiếp được phê duyệt là căn cứ kết nối;
không dùng tên sản phẩm để tự suy ra endpoint, trường dữ liệu, timeout hoặc tài khoản hạch toán.

## 5. Các chuẩn và tài liệu tham chiếu giải quyết những lớp khác nhau

### 5.1. ISO 20022

ISO 20022 cung cấp phương pháp và kho định nghĩa thông điệp tài chính. Việc triển khai phụ thuộc cộng đồng sử dụng và profile cụ thể;
trang FAQ của ISO 20022 cũng nêu không có cơ quan chứng nhận ISO 20022 chính thức.
[ISO 20022 FAQ](https://www.iso20022.org/faq).

Vì vậy, yêu cầu phân tích của project là xác định đủ: định nghĩa thông điệp, phiên bản, quy tắc sử dụng và hành vi nghiệp vụ ở từng ranh giới.
Một tệp XML hợp schema chưa chứng minh toàn bộ luồng đã đúng quy tắc ngân hàng hoặc mạng thanh toán.

Các nhóm thông điệp dưới đây chỉ dùng để định hướng phân tích. Chưa chọn phiên bản hoặc khẳng định NAPAS áp dụng tất cả các thông điệp này:

| Thông điệp | Ý nghĩa tham chiếu |
| --- | --- |
| `pain.001` | Khởi tạo chuyển tiền khách hàng |
| `pacs.008` | Chuyển tiền khách hàng giữa các tổ chức tài chính |
| `pacs.002` | Báo cáo trạng thái thanh toán giữa các tổ chức |
| `pacs.028` | Yêu cầu trạng thái thanh toán |
| `pacs.004` | Hoàn trả thanh toán |
| `pacs.007` | Đảo thanh toán giữa các tổ chức, nếu cơ chế áp dụng hỗ trợ |
| `camt.056` | Yêu cầu hủy/thu hồi thanh toán |
| `camt.029` | Kết quả xử lý điều tra |
| `camt.053` | Sao kê tài khoản |
| `camt.054` | Thông báo ghi nợ/ghi có |

Tên và định nghĩa tham chiếu tại [danh mục thông điệp ISO 20022](https://www.iso20022.org/iso-20022-message-definitions).
Mỗi thông điệp có nhiều phiên bản; chọn phiên bản tương thích theo profile của hệ thống đích, không tự dùng bản mới nhất của danh mục.

### 5.2. ISO 8583 và lớp tích hợp

ISO 8583:2023 mô tả cấu trúc trao đổi thông điệp giao dịch có nguồn gốc thẻ; phạm vi tiêu chuẩn không bao gồm phương thức vận chuyển hoặc quyết toán.
[ISO — ISO 8583:2023](https://www.iso.org/standard/79451.html).

Trong triển khai ACH của NAPAS được CMA công bố năm 2020, có lớp tích hợp ISO 8583 với hệ thống ACH dựa trên ISO 20022.
Đây là bằng chứng về nhu cầu ánh xạ giữa các hệ thống, không xác nhận profile ISO 8583 hoặc phiên bản hiện tại cho từng dịch vụ.
[CMA về triển khai ACH NAPAS](https://www.cma.se/news/the-national-payment-corporation-of-vietnam-napas-launched-a-new-ach-system).

Khi kết nối ISO 8583, cần có bộ đặc tả của mạng: phiên bản, loại thông điệp, trường bắt buộc, kiểu mã hóa, mã xử lý, bảo mật và quy tắc gửi lại.
Không tự gán một tập MTI/data element phổ biến trên Internet thành đặc tả NAPAS đã được chứng nhận.

### 5.3. Giao tiếp riêng của sản phẩm core

Temenos công bố các Core Banking API và Transact Message Services/OFS. Oracle công bố Integration Gateway cho FLEXCUBE,
trong đó tài liệu phiên bản được dẫn mô tả cả tích hợp đồng bộ và bất đồng bộ, bao gồm SOAP và JMS.
[Temenos API](https://developer.temenos.com/transact-apis),
[Oracle FLEXCUBE Integration Gateway](https://docs.oracle.com/cd/E86273_01/html/GW/GW02_Overview.htm).

Năng lực sản phẩm không chứng minh ngân hàng đã bật tính năng tương ứng. Khi tích hợp, cần xác nhận phiên bản, quyền sử dụng,
cấu hình, các trường mở rộng và hợp đồng dịch vụ của đúng ngân hàng.

### 5.4. Kiến trúc ngân hàng và quy định Việt Nam

BIAN Service Landscape dùng để tham khảo cách phân tách năng lực ngân hàng; không thay thế đặc tả thông điệp của mạng thanh toán.
[BIAN Portal](https://bian.org/bian-portal/).

Thông tư 08/2024/TT-NHNN là nguồn nền tảng về Hệ thống TTLNH Quốc gia và xử lý quyết toán ròng.
Thông tư 64/2024/TT-NHNN quy định triển khai Open API trong ngành ngân hàng.
Phạm vi Open API không được tự diễn giải thành quyền truy cập core nội bộ hoặc một đặc tả NAPAS hoàn chỉnh.
[Thông tư 08/2024](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/6/42292/50909-1-2024851-85208-2024-tt-nhnn.pdf),
[Thông tư 64/2024](https://vanban.chinhphu.vn/?classid=1&docid=212621&pageid=27160&typegroupid=6).

Đây là các tài liệu nền được khảo sát, không phải danh mục pháp lý đầy đủ hoặc kết luận hệ thống đã tuân thủ.
Trước kết nối thực tế phải đối chiếu văn bản áp dụng, sửa đổi và bộ quy tắc thành viên tại thời điểm triển khai.

## 6. Năng lực cần xác nhận ở phía ngân hàng/core

**Trạng thái: yêu cầu phân tích đề xuất.** Danh sách không phải tên API của một nhà cung cấp cụ thể.

| Năng lực | Nội dung cần làm rõ |
| --- | --- |
| Truy vấn tài khoản | Định danh tài khoản, trạng thái, quyền nhận/gửi và phạm vi dữ liệu được phép trả |
| Xác minh người nhận | Nguồn có thẩm quyền xác nhận tên/tài khoản; giới hạn thời gian hiệu lực và bảo vệ dữ liệu |
| Kiểm soát số tiền khả dụng | Phân biệt số dư ghi sổ, số dư khả dụng, tiền giữ và thấu chi theo sản phẩm |
| Giữ tiền | Nếu quy trình có giữ tiền: chủ sở hữu, mã giữ, thời hạn và điều kiện giải phóng |
| Ghi nợ/ghi có | Mốc hạch toán, điều kiện chấp nhận, tham chiếu bút toán và ý nghĩa của phản hồi |
| Truy vấn kết quả | Tìm lại thao tác theo tham chiếu nghiệp vụ khi mất phản hồi |
| Chống trùng | Phạm vi khóa, thời gian lưu, kết quả khi gửi lại và cách phát hiện cùng khóa nhưng khác nội dung |
| Giải phóng/đảo/hoàn trả | Điều kiện cho từng thao tác, liên kết với giao dịch gốc và thẩm quyền phê duyệt |
| Ngày nghiệp vụ | Mốc chuyển ngày, cut-off, value date, xử lý cuối ngày và giới hạn trong thời gian bảo trì |
| Đối soát | Dữ liệu giao dịch/bút toán, tổng kiểm soát, tệp hoặc báo cáo được hai bên chấp thuận |

Không dùng quy trình “đọc số dư, rồi ghi nợ” như hai bước độc lập để chứng minh còn đủ tiền.
Ngân hàng phải bảo đảm thao tác kiểm tra và giữ/chi tiền phù hợp trước cạnh tranh đồng thời.
Nếu core không có chức năng giữ tiền riêng, quy trình cần được thiết kế theo năng lực thực tế, không giả lập giữ tiền ở switch thay cho ngân hàng.

## 7. Hồ sơ giao tiếp cần thống nhất trước khi viết adapter

| Nhóm | Nội dung phải chốt |
| --- | --- |
| Danh tính và quyền | Thành viên nào được gọi dịch vụ nào; danh tính ứng dụng và người vận hành |
| Thông điệp | Tên, phiên bản, schema/profile, trường bắt buộc, code list và quy tắc ánh xạ |
| Tiền và ngày | Tiền tệ, đơn vị/độ chính xác, phí, ngày giao dịch, ngày nghiệp vụ và ngày quyết toán |
| Tham chiếu | Mã lệnh gốc, mã giao dịch, mã thông điệp, mã bút toán và tương quan phản hồi |
| Hành vi | Mốc chấp nhận, trạng thái trung gian/cuối, điều kiện hủy hoặc hoàn trả |
| Lỗi và retry | Lỗi chắc chắn, chưa rõ kết quả, timeout, giới hạn retry và quyền truy vấn |
| Chống trùng | Cách nhận biết cùng lệnh, thông điệp lặp và nội dung mâu thuẫn |
| Kết nối và bảo mật | Transport, phiên kết nối, chứng thư/khóa, chữ ký/MAC nếu có và chống phát lại |
| Đối soát và vận hành | Báo cáo, tổng kiểm soát, xử lý chênh lệch, bảo trì, dự phòng và đầu mối hỗ trợ |
| Chứng nhận | Bộ kiểm thử của đối tác, điều kiện nghiệm thu và bằng chứng kết nối |

Mỗi hồ sơ giao tiếp có phiên bản và người phê duyệt. Các mã lỗi và trường chưa biết được ghi là chưa quyết định,
không điền theo suy đoán rồi coi là chuẩn chính thức.

## 8. Mức độ có thể khẳng định ở thời điểm hiện tại

- Đã có cơ sở công khai cho việc phân biệt core, payment hub và hệ thống chuyển mạch/bù trừ.
- Đã xác định các nhóm thông điệp và tài liệu chuẩn cần đối chiếu.
- Chưa có bộ đặc tả kết nối được ngân hàng/NAPAS cấp, cấu hình core của đối tác hoặc xác nhận quyền kết nối.
- Chưa chọn một sản phẩm core để tích hợp; chưa có adapter hoặc chứng nhận tương thích.

Mục tiêu của giai đoạn hiện tại là hoàn thiện mô hình nghiệp vụ và hồ sơ yêu cầu giao tiếp.
Việc chứng minh tuân thủ đến từ profile cụ thể và kiểm thử với đối tác, không đến từ việc đặt tên API theo ISO.
