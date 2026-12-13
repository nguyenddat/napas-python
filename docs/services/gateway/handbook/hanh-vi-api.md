# Hành vi và tài liệu API

**Trạng thái:** đã có `GET /health`, `GET /ready` và `POST /v1/gateway/message` cho validation đầu vào.
Đã xác thực signature/ACTIVE/current key local mặc định trước khi ghi receipt; không khẳng định profile ngân hàng thật. Health dùng JSON theo clone;
lỗi đường dẫn/method dùng response mặc định của FastAPI.

**Cập nhật 13/12/2026:** đã có [tra cứu receipt nội bộ](modules/ingress/api-tra-cuu-receipt.md)
và [ký local mặc định](modules/ingress/profile-local-ed25519.md) với freshness/nonce/idempotency.
Chưa có đặc tả xác thực ngân hàng/NAPAS thật. Legacy UNSIGNED chỉ khi opt-out false rõ ràng; RECEIVED/PENDING giữ nguyên.

Xem [luồng health và readiness](modules/health/api-health.md).

## Chuẩn thông điệp nhận lệnh

**Đã chốt ngày 10/12/2026:** ingress nhận thông điệp thanh toán theo ISO 20022.
Loại thông điệp đầu tiên là `pacs.008.001.08` (FIToFICustomerCreditTransferV08).
Quyết định này áp dụng cho thông điệp thanh toán; các endpoint health tiếp tục trả JSON như hiện tại.
API nhận XML trực tiếp (`application/xml` hoặc `text/xml`) cùng header theo clone. Đã có profile hẹp yêu cầu mã Othr/Id
của debtor/creditor trong mọi giao dịch, debtor khớp claim header và cả hai bên ACTIVE; chữ ký chưa triển khai.
Xem [so sánh phiên bản và quyết định V08](modules/ingress/so-sanh-phien-ban-pacs008.md).
Đã có [schema XSD cơ sở](modules/ingress/schema-pacs008.md) trong `modules/ingress/schemas/`;
đã tích hợp parser và validation XSD vào [API nhận message](modules/ingress/api-nhan-message.md).
Thành công trả HTTP 201/`RECEIVED`, có `receipt_id` và verification `PENDING`, chưa phải `ACCEPTED`. Xem [quyết định ingress](modules/ingress/README.md).

## Nguyên tắc tổ chức khi triển khai

- Route tiếp nhận request và tạo response; service xử lý nghiệp vụ; repository truy cập dữ liệu.
- Repository không tự commit. Mỗi luồng phải chỉ rõ bên sở hữu transaction, điểm commit và hành vi khi có exception.
- Gọi hệ thống ngoài cần có quy tắc về timeout, phản hồi muộn, retry và truy vấn trạng thái; không coi timeout là bằng chứng chưa xử lý.
- Tách kết quả tiếp nhận yêu cầu, kết quả xử lý nghiệp vụ và kết quả quyết toán khi chúng là những mốc khác nhau.
- Chỉ mô tả cơ chế xác thực, phân quyền, chống trùng hoặc mã lỗi là đã có sau khi đã triển khai và kiểm tra.

Các nguyên tắc nghiệp vụ trên áp dụng khi triển khai API nhận lệnh; health không truy cập database hoặc xử lý lệnh.

## Tài liệu của từng luồng

Mỗi luồng API có file trong `docs/services/gateway/handbook/modules/<ten_module>/api-<ten-luong>.md`, tham khảo [mẫu API](templates/api-flow.md).
Một luồng có thể gồm nhiều endpoint liên quan; không bắt buộc tạo một file cho từng HTTP method nếu chúng cùng một luồng nghiệp vụ.

Tài liệu cần có:

1. Mục đích, tác nhân và trạng thái triển khai.
2. Endpoint, dữ liệu đầu vào/đầu ra và các điều kiện hợp lệ.
3. Quyền gọi và phạm vi dữ liệu được phép truy cập.
4. Luồng xử lý thành công, các thay đổi dữ liệu và tương tác ngoài hệ thống.
5. Ranh giới transaction; xử lý lỗi, gửi lại, cạnh tranh đồng thời nếu có.
6. Kết quả lỗi, nguyên nhân và thông tin an toàn trả cho bên gọi.
7. Các quyết định thiết kế, giới hạn và nội dung chưa quyết định.
8. Cách kiểm chứng và kết quả kiểm tra thực tế.

Khi có thay đổi API, cập nhật file luồng, tài liệu dữ liệu liên quan và mục lục module trong cùng thay đổi.
Tài liệu API mô tả hành vi thực tế, không thay thế phần phân tích nghiệp vụ ở `docs/business/`.

## Các phần tiếp theo của API nhận lệnh

- Danh tính tác nhân, quyền gọi và cơ chế kiểm tra quyền.
- Quy ước endpoint, mã lỗi, trạng thái HTTP và định dạng dữ liệu.
- Ranh giới transaction, mã giao dịch và xử lý yêu cầu trùng.
- Phân biệt trường hợp thất bại rõ ràng với trường hợp chưa rõ kết quả.

Chưa áp đặt các lựa chọn cụ thể này từ repository tham khảo.

## Phân cấp app exception

`common/app_exceptions.py` định nghĩa `AppException` với `code`, `message`, `status_code`.
Các nhóm dùng chung: `AuthException` (401), `NotFoundException` (404), `ValidationException` (422), `StorageException` (503).
Module đặt exception riêng tại `exceptions.py`, kế thừa nhóm phù hợp và đổi mã/thông báo theo nghiệp vụ.
Ví dụ `ReceiptNotFoundException(NotFoundException)` có mã `RECEIPT_NOT_FOUND`.

Ingress hiện dùng `MessageValidationError(ValidationException)` và `ReceiptStorageError(StorageException)`.
Route chuyển `AppException` thành HTTP với `detail.code` và `detail.message`; không trả exception DB/XML gốc.
API tra cứu receipt nội bộ dùng `ReceiptNotFoundException` khi UUID chưa tồn tại.
`AuthException` chưa được dùng để xác thực ngân hàng ở bước hiện tại.
Lỗi header tự động của FastAPI/Pydantic vẫn giữ định dạng validation mặc định.

## Chuẩn hóa dữ liệu

`common/type_formatters.py` cung cấp `utc_now`, `to_utc`, `format_datetime`, `UTCDateTime` và `TrimmedString`.
Health trả thời gian UTC ISO 8601; ORM đọc/ghi UTC và không nhận datetime naive khi bind.
`TrimmedString` loại khoảng trắng đầu/cuối và không nhận chuỗi rỗng, hiện dùng cho header ingress.
XML gốc và `GrpHdr/MsgId` không bị trim hoặc tái serialize bởi formatter này.
