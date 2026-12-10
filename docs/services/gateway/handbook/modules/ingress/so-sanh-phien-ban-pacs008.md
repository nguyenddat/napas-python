# So sánh và chọn phiên bản pacs.008

**Ngày đối chiếu:** 10/12/2026.
**Quyết định:** chọn **`pacs.008.001.08` — FIToFICustomerCreditTransferV08** làm phiên bản đầu tiên của ingress.
**Trạng thái triển khai:** đã có [XSD V08](schema-pacs008.md), parser và [API ingress validation](api-nhan-message.md); chưa xử lý thanh toán.

## Cách hiểu phiên bản

Các phiên bản dưới đây cùng mô tả chuyển tiền khách hàng giữa các tổ chức tài chính.
Phiên bản xác định cấu trúc dữ liệu và schema cần kiểm tra, không phải mức tốc độ xử lý hoặc độ an toàn của hệ thống.
Một mạng thanh toán lựa chọn phiên bản và bộ quy tắc sử dụng riêng; số phiên bản lớn hơn không tự bảo đảm kết nối được với mạng đó.

## Bảng so sánh

| Tiêu chí | `pacs.008.001.08` | `pacs.008.001.13` | `pacs.008.001.14` |
| --- | --- | --- | --- |
| Tên định nghĩa | FIToFICustomerCreditTransferV08 | FIToFICustomerCreditTransferV13 | FIToFICustomerCreditTransferV14 |
| Mốc và bằng chứng | Bản cơ sở năm 2019; được liệt kê trong tài liệu CBPR+ của SWIFT và hệ thống production Fedwire tại mốc khảo sát | Bản cơ sở năm 2025; nằm trong kế hoạch nâng cấp Fedwire tháng 11/2027 | Bản được liệt kê trong danh mục ISO hiện tại tại ngày khảo sát |
| Cơ sở tham chiếu cho dự án | Có đặc tả và bằng chứng triển khai thực tế từ SWIFT/Fedwire | Có tài liệu về hướng nâng cấp của Fedwire | Có danh mục và liên kết schema chính thức từ ISO |
| Giá trị với giai đoạn đầu | Phù hợp để xây luồng nhận và validation có tài liệu triển khai đối chiếu | Phù hợp khi cần theo kế hoạch hoặc profile yêu cầu phiên bản này | Phù hợp khi đối tác/profile yêu cầu hoặc cần dữ liệu của schema này |
| Việc phải làm nếu chọn | XSD V08, parser V08 và profile của dự án | XSD V13, parser V13 và profile tương ứng | XSD V14, parser V14 và profile tương ứng |
| Quyết định của dự án | **Chọn cho giai đoạn đầu** | Xem xét khi có nhu cầu tích hợp cụ thể | Xem xét khi có nhu cầu tích hợp cụ thể |

Nguồn cho các mốc và bằng chứng trong bảng:

- [SWIFT — CBPR+ self-attestation](https://www.swift.com/fr/node/309830): liệt kê `pacs.008.001.08` trong các message/profile tham chiếu.
- [Federal Reserve — Fedwire November 2027 scope and impact assessment](https://www.frbservices.org/wp-content/uploads/11022026-fedwire-funds-service-scope-impact-assesment.pdf): tài liệu ngày 06/11/2026, trang 7, đối chiếu production V08 với kế hoạch V13.
- [ISO — danh mục định nghĩa thông điệp](https://www.iso20022.org/iso-20022-message-definitions): liệt kê `pacs.008.001.14` và tên V14 tại thời điểm khảo sát.

Các nhận xét về độ phù hợp là đánh giá kỹ thuật cho dự án này, không phải yêu cầu của ISO hoặc xác nhận từ các mạng thanh toán trên.
Đây là so sánh để lựa chọn phiên bản, chưa phải bản diff từng trường của ba XSD.

## Lý do chọn V08

Dự án đang cần hoàn thành một luồng chuyển tiền mô phỏng có kiểm tra dữ liệu rõ ràng.
V08 có tài liệu và bằng chứng triển khai từ những hệ thống thực tế để đối chiếu khi viết schema, ví dụ và kiểm thử.
Chưa có yêu cầu kết nối đối tác bắt buộc V13/V14 hoặc yêu cầu nghiệp vụ cần các phiên bản đó.
Giai đoạn đầu chỉ hỗ trợ một phiên bản, tránh phải duy trì nhiều parser và bộ kiểm thử khi chưa có nhu cầu.

Lựa chọn này không xác nhận tương thích CBPR+, Fedwire hoặc NAPAS.
Các hệ thống đó có profile và yêu cầu vận hành riêng; dùng cùng phiên bản cơ sở chưa đủ để kết nối.

## Hệ quả khi triển khai ingress

Namespace của nội dung XML V08:

```text
urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08
```

- Dùng XSD chính thức tương ứng V08 và ghi rõ nguồn/phiên bản khi đưa vào project.
- Kiểm tra cấu trúc theo XSD, sau đó kiểm tra quy tắc profile nghiệp vụ được chốt cho dự án.
- Message khác phiên bản phải có lỗi rõ ràng; không tự đổi namespace hoặc âm thầm diễn giải bằng parser V08.
- Khi cần nâng cấp, đối chiếu XSD/profile, cập nhật mapping và kiểm thử trước khi bổ sung phiên bản được hỗ trợ.

## Các phần chưa chốt

API hiện dùng XML trực tiếp và header theo clone. Profile nghiệp vụ, chữ ký,
quy tắc định danh, tiền tệ và giới hạn dữ liệu được xác định tiếp trong [thiết kế ingress](README.md).
Việc chọn phiên bản không tự quyết định các phần này.
