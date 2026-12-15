# Module ingress

- [Đồng bộ danh bạ ngân hàng nhận qua Gateway](api-danh-ba-ngan-hang.md).

**Trạng thái:** nhận XML V08, xác thực signature/ACTIVE/current key local mặc định, chống replay/idempotency và transaction lưu DB;
chưa xác nhận profile ngân hàng/NAPAS thật.
**Ngày cập nhật:** 10/12/2026.

[Luồng nghiệp vụ 1: xác thực ngân hàng tại gateway](../../../../../handbook/luong-1-xac-thuc-thanh-vien.md)
có [nguồn sequence](sequence-ingress-local.puml) và [SVG](sequence-ingress-local.svg), đối chiếu code và kiểm tra riêng.

**Cập nhật 13/12/2026:** đã có [profile ký Ed25519 local mặc định](profile-local-ed25519.md),
freshness/nonce/idempotency và API receipt nội bộ; legacy UNSIGNED chỉ khi opt-out false rõ ràng, không an toàn.
Profile ngân hàng/NAPAS thật vẫn chưa quyết định; kết quả RECEIVED/PENDING giữ nguyên.

**Cập nhật 15/12/2026:** `POST /v1/gateway/message` bắt buộc `Idempotency-Key` (được ký trong envelope V2) và UETR;
tách lớp HTTP (khóa phát lại receipt) khỏi lớp nghiệp vụ (MsgId/UETR) và chống replay (nonce).
Xem [Idempotency-Key](../../../../../handbook/idempotency.md) và [profile ký](profile-local-ed25519.md).

Ingress dự kiến tiếp nhận thông điệp thanh toán từ ngân hàng, kiểm tra cấu trúc,
gắn correlation ID và bàn giao sang các bước xác thực/chuyển tiếp của gateway.

## Quyết định đã chốt

Dùng **ISO 20022** làm chuẩn thông điệp thanh toán nhận tại ingress, theo quyết định của người dùng.
Loại thông điệp đầu tiên là **`pacs.008` — FIToFICustomerCreditTransfer**, dùng cho lệnh chuyển tiền khách hàng
giữa các tổ chức tài chính. Phiên bản đầu tiên là **`pacs.008.001.08` — FIToFICustomerCreditTransferV08**;
Body nhận XML trực tiếp tại `POST /v1/gateway/message`, kèm header theo clone; profile nghiệp vụ chưa chốt. Xem [so sánh phiên bản và lý do lựa chọn](so-sanh-phien-ban-pacs008.md).
Đây là lựa chọn cho dự án mô phỏng; chưa xác nhận tương thích với profile kết nối NAPAS thực tế.
Health là endpoint vận hành, tiếp tục trả JSON và không thuộc phạm vi thông điệp thanh toán này.

Đã bổ sung [schema XSD, nguồn và cách kiểm tra](schema-pacs008.md)
cùng [ví dụ XML mô phỏng](examples/pacs.008.001.08.xml).
Luồng đang chạy được mô tả tại [API nhận và ghi hồ sơ](api-nhan-message.md); xem [dữ liệu hồ sơ](du-lieu.md).
Đã có [API tra cứu receipt nội bộ](api-tra-cuu-receipt.md) cho switching qua HTTP.
Đã có [outbox và worker bàn giao tự động](api-ban-giao-tu-dong.md),
[tra cứu trạng thái có chữ ký/ownership](api-tra-cuu-trang-thai.md) trong profile local; chưa có callback ISO/rail thật.
Đã có [tra cứu tên người nhận qua NAPAS có ký](api-tra-cuu-nguoi-nhan.md): gateway → switching → adapter ngân hàng nhận, NAPAS không giữ danh bạ chủ tài khoản.
Luồng 3 bổ sung [báo cáo bù trừ thành viên có ký](api-bao-cao-bu-tru.md) ([sequence](sequence-bao-cao-bu-tru.puml), [SVG](sequence-bao-cao-bu-tru.svg)).

Tham khảo [danh mục thông điệp ISO 20022](https://www.iso20022.org/iso-20022-message-definitions)
và [phân tích tiêu chuẩn tích hợp](../../../../../business/core-banking-vietnam-and-integration-standards.md).

## Đề xuất đang đánh giá

- Bổ sung quy tắc profile nghiệp vụ trên kết quả validation XSD hiện tại.
- Kế thừa luồng gateway của clone, đồng thời kiểm tra nội dung thực tế trước khi chuyển tiếp.

Các mục trên là đề xuất, chưa phải phiên bản hoặc hợp đồng API đã chốt.

## Các phần triển khai tiếp theo

- Tập quy tắc/profile của dự án trên schema `pacs.008.001.08`.
- Các định danh thông điệp, lệnh, thành viên, nonce và thời gian; phân biệt correlation ID với khóa chống trùng nghiệp vụ.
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
