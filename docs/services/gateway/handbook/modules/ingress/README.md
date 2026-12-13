# Module ingress

**Trạng thái:** đã có XML/XSD V08, profile mã hai ngân hàng, lookup mọi mã ACTIVE trước ghi hồ sơ DB; chưa xác thực khóa/chữ ký hoặc chuyển tiếp.
**Ngày cập nhật:** 13/12/2026.

Ingress dự kiến tiếp nhận thông điệp thanh toán từ ngân hàng, kiểm tra cấu trúc,
gắn correlation ID và bàn giao sang các bước xác thực/chuyển tiếp của gateway.

## Quyết định đã chốt

Dùng **ISO 20022** làm chuẩn thông điệp thanh toán nhận tại ingress, theo quyết định của người dùng.
Loại thông điệp đầu tiên là **`pacs.008` — FIToFICustomerCreditTransfer**, dùng cho lệnh chuyển tiền khách hàng
giữa các tổ chức tài chính. Phiên bản đầu tiên là **`pacs.008.001.08` — FIToFICustomerCreditTransferV08**;
Body nhận XML trực tiếp tại `POST /v1/gateway/message`, kèm header theo clone;
profile hẹp yêu cầu debtor/creditor Othr/Id trong mọi giao dịch, debtor bằng claim header và mọi mã ACTIVE.
Xem [so sánh phiên bản và lý do lựa chọn](so-sanh-phien-ban-pacs008.md).
Đây là lựa chọn cho dự án mô phỏng; chưa xác nhận tương thích với profile kết nối NAPAS thực tế.
Health là endpoint vận hành, tiếp tục trả JSON và không thuộc phạm vi thông điệp thanh toán này.

Đã bổ sung [schema XSD, nguồn và cách kiểm tra](schema-pacs008.md)
cùng [ví dụ XML mô phỏng](examples/pacs.008.001.08.xml).
Luồng đang chạy được mô tả tại [API nhận và ghi hồ sơ](api-nhan-message.md); xem [dữ liệu hồ sơ](du-lieu.md).

Tham khảo [danh mục thông điệp ISO 20022](https://www.iso20022.org/iso-20022-message-definitions)
và [phân tích tiêu chuẩn tích hợp](../../../../../business/core-banking-vietnam-and-integration-standards.md).

## Đề xuất đang đánh giá

- Bổ sung quy tắc profile nghiệp vụ trên kết quả validation XSD hiện tại.
- Kế thừa luồng gateway của clone, đồng thời kiểm tra nội dung thực tế trước khi chuyển tiếp.

Các mục trên là đề xuất, chưa phải phiên bản hoặc hợp đồng API đã chốt.

## Các phần triển khai tiếp theo

- Tập quy tắc/profile của dự án trên schema `pacs.008.001.08`.
- Đã dùng participant code cho claim header và XML Othr/Id; định danh lệnh, nonce/thời gian và chống trùng vẫn chưa triển khai.
- Phạm vi nội dung được ký, cách biểu diễn chữ ký và cách đối chiếu danh tính bên gửi.
- Đơn vị/độ chính xác số tiền, tiền tệ, mã ngân hàng và ràng buộc trường dữ liệu.
- Điều kiện chuyển tiếp sau xác thực; hiện trả HTTP 201/`RECEIVED` và `PENDING` sau khi lưu hồ sơ.

Clone dùng JSON envelope với XML placeholder và dữ liệu giao dịch lặp lại trong `data`;
không xem cấu trúc này là đặc tả ISO 20022 hợp lệ. Khi có dữ liệu lặp lại,
phải xác định nguồn có thẩm quyền và quy tắc đối chiếu với nội dung được xác thực.

## Tổ chức module

Tuân theo [kiến trúc gateway](../../kien-truc.md): phân lớp route, schema, service và repository/model khi có lưu trữ.
Chỉ tạo code và thư mục khi triển khai thực tế; ngoại lệ cấu trúc phẳng của health không áp dụng cho ingress.
Từng luồng API sẽ có tài liệu riêng theo [mẫu hiện tại](../../templates/api-flow.md).
