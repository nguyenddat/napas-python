# Luồng nhận, validation và ghi hồ sơ message

## Thông tin chung

- **Module sở hữu:** `ingress` của gateway.
- **Trạng thái:** đã triển khai route, validation và ghi hồ sơ tiếp nhận; chưa xác thực nguồn gửi hoặc xử lý thanh toán.
- **Ngày cập nhật:** 10/12/2026.
- **Tác nhân:** ngân hàng/ứng dụng mô phỏng gửi message ISO 20022.
- **Endpoint:** `POST /v1/gateway/message`.
- **Mã nguồn:** [route](../../../../../../services/gateway/modules/ingress/routes/messages.py),
  [header/response schema](../../../../../../services/gateway/modules/ingress/schemas/messages.py),
  [validation service](../../../../../../services/gateway/modules/ingress/services/validation.py),
  [service tiếp nhận](../../../../../../services/gateway/modules/ingress/services/receipts.py),
  [ORM](../../../../../../services/gateway/modules/ingress/models/receipt.py) và [repository](../../../../../../services/gateway/modules/ingress/repositories/receipts.py).

## Đầu vào và điều kiện gọi

Body là XML trực tiếp, không phải JSON envelope. Chấp nhận `Content-Type: application/xml` hoặc `text/xml`,
có thể kèm charset. XML declaration quyết định encoding của dữ liệu XML; không chuyển message qua float hoặc JSON để kiểm tra.
Chỉ hỗ trợ root `Document` trong namespace `urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08`.
Chưa hỗ trợ BAH `head.001`, body nén hoặc các phiên bản message khác.

| Header | Bắt buộc | Validation hiện tại |
| --- | --- | --- |
| `X-Participant-ID` | Có | Chuỗi sau loại bỏ khoảng trắng đầu/cuối, 1–64 ký tự |
| `X-Nonce` | Có | Chuỗi sau loại bỏ khoảng trắng đầu/cuối, 1–128 ký tự |
| `X-Timestamp` | Có | Chuyển thành số nguyên dương không vượt bigint 64-bit, quy ước Unix milliseconds; chưa kiểm tra độ mới |
| `X-Signature` | Không | Nếu có, chuỗi sau loại bỏ khoảng trắng đầu/cuối, 1–8192 ký tự; chưa kiểm tra base64/chữ ký/khóa |

Header không phân biệt hoa thường. Cho phép các header HTTP khác.
Đây mới là thông tin bên gọi tự khai; chưa xác nhận danh tính hoặc quyền của `X-Participant-ID`.
Các giới hạn độ dài trên là quy tắc đầu vào của dự án, không phải yêu cầu trường ISO 20022.

Body tối đa `NAPAS_INGRESS_MAX_BODY_BYTES`, mặc định 1.048.576 byte (1 MiB).
Route kiểm tra số byte thực khi đọc stream, kể cả request không có `Content-Length`.

Ví dụ gọi từ gốc repository sau khi đã chạy gateway:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/gateway/message `
  -H "Content-Type: application/xml" `
  -H "X-Participant-ID: DEMO-BANK-A" `
  -H "X-Nonce: demo-nonce-001" `
  -H "X-Timestamp: 1796860800000" `
  --data-binary "@docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml"
```

Message mẫu và header đều là dữ liệu mô phỏng. Timestamp cố định dùng được ở bước này vì chưa kiểm tra độ mới.

## Đầu ra

HTTP 201, JSON, chỉ trả sau khi transaction ghi hồ sơ đã commit:

```json
{
  "receipt_id": "7a4d81d3-6d96-456e-8ae3-c22824884a31",
  "message_id": "DEMO-MSG-001",
  "status": "RECEIVED",
  "message_type": "pacs.008.001.08",
  "verification_status": "PENDING"
}
```

`receipt_id` là UUID nội bộ của lần nhận; `message_id` là `GrpHdr/MsgId` của XML.
`RECEIVED` chỉ xác nhận message đã hợp định dạng và được lưu bền vững.
Nguồn gửi/chữ ký vẫn chưa xác thực; chưa xác nhận nonce mới, lệnh không trùng hoặc message đã được chuyển tiếp.
Không trả `ACCEPTED`, không cấp mã lệnh chuyển tiền.

## Luồng xử lý

0. FastAPI/Pydantic kiểm tra header. Handler ghi nhận `received_at` rồi kiểm tra media type và đọc body có giới hạn.
1. Route gọi validation service kiểm tra XML/XSD, lấy `GrpHdr/MsgId` từ cây XML đã hợp lệ.
   Parser không resolve entity, không tải DTD/mạng, không bật huge tree hoặc phục hồi XML hỏng.
   Từ chối DOCTYPE, root/namespace không hỗ trợ và message sai XSD; chưa mở DB ở bước này.
2. Route gọi `create_receipt()` trong `services/receipts.py`; service mở session/transaction,
   tạo hồ sơ với UUID, XML nguyên bytes/hash, header và trạng thái xác thực `PENDING`.
   Repository add/flush, không commit. Service commit rồi mới trả kết quả.

Phần validation và ghi DB chạy trong thread pool để không chặn event loop.
Comment pipeline trong code phân biệt bước 1 validation và bước 2 ghi hồ sơ.

XSD được biên dịch một lần khi import service; lỗi tệp schema ngăn ứng dụng khởi động.
Không trả exception XML, đường dẫn file hoặc dữ liệu tài khoản trong lỗi XML/XSD.

## Transaction và tính nhất quán

Service tiếp nhận sở hữu transaction; lỗi ghi/commit làm rollback toàn bộ hồ sơ.
Chưa có publish broker hoặc tác động thanh toán. Gửi lại cùng request tạo hồ sơ mới, UUID mới;
`MsgId`/nonce/hash chưa có ràng buộc chống trùng ở bước này.
Thiếu cấu hình, bảng chưa migrate hoặc DB không truy cập được không được báo nhận thành công.
Xem [dữ liệu hồ sơ và migration](du-lieu.md).

Readiness hiện vẫn chỉ kiểm tra tiến trình, chưa kiểm tra khả năng ghi DB; chưa dùng probe này làm bằng chứng sẵn sàng nghiệp vụ.

## Các trường hợp lỗi

| Tình huống | HTTP | Nội dung lỗi | Trạng thái dữ liệu |
| --- | --- | --- | --- |
| Header thiếu hoặc sai ràng buộc | 422 | `detail` dạng danh sách lỗi mặc định FastAPI/Pydantic | Không thay đổi |
| Thiếu/sai content type | 415 | `detail.code = UNSUPPORTED_MEDIA_TYPE` | Không thay đổi |
| Body vượt giới hạn | 413 | `detail.code = MESSAGE_TOO_LARGE` | Không thay đổi |
| Body rỗng hoặc XML không parse được | 422 | `detail.code = INVALID_XML` | Không thay đổi |
| XML có DOCTYPE | 422 | `detail.code = XML_DTD_FORBIDDEN` khi XML parse được | Không thay đổi |
| Sai root/namespace/phiên bản | 422 | `detail.code = UNSUPPORTED_MESSAGE` | Không thay đổi |
| XML không hợp XSD | 422 | `detail.code = INVALID_MESSAGE_SCHEMA` | Không thay đổi |
| Không cấu hình DB hoặc lỗi lưu/commit | 503 | `detail.code = RECEIPT_STORAGE_UNAVAILABLE` | Không có hồ sơ được commit |

Các lỗi của route có `detail.message` ngắn gọn bằng tiếng Việt.
Nếu XML lỗi cú pháp trước khi kiểm tra DOCTYPE, trả `INVALID_XML`.
Chưa chuẩn hóa một error envelope chung cho toàn bộ gateway; lỗi header và lỗi route có cấu trúc như bảng trên.

## Quyết định thiết kế và giới hạn

Giữ đường dẫn và tên header của clone; chọn XML trực tiếp để validation bằng schema đã chốt,
không nhận bản sao dữ liệu thanh toán trong trường JSON `data`.
Header chữ ký tùy chọn phù hợp giai đoạn xây từng phần; không diễn giải thiếu/chưa kiểm tra chữ ký thành đã xác thực.
Đã phân lớp `routes/`, `schemas/`, `services/`, `models/`, `repositories/`.
Bảng hồ sơ lưu dữ liệu mô phỏng nguyên dạng; chưa mã hóa payload ở tầng ứng dụng, không trả XML/chữ ký trong response.

XSD cơ sở vẫn cho phép nhiều giao dịch, số tiền bằng 0 và các trường tùy chọn theo ISO.
Chưa kiểm tra số giao dịch khớp `NbOfTxs`, danh mục mã, hạn mức, điều kiện tài khoản hoặc profile thanh toán riêng.

## Chưa quyết định

Đã có UUID hồ sơ và lưu `MsgId`. Quy tắc chống trùng/giữ mã, đối chiếu thành viên/chứng thư/khóa, chữ ký, thời hạn timestamp,
nonce/replay, cơ chế bàn giao broker, mã hóa và chính sách lưu/xóa được triển khai theo từng bước tiếp theo.

## Kiểm chứng

Kiểm thử tại [test_ingress.py](../../../../../../services/gateway/tests/test_ingress.py).

```powershell
uv run --locked --directory services/gateway python -m unittest discover -s tests -v
```

Đã kiểm tra các trường hợp HTTP/ORM trên SQLite tạm: header/media type/XML/XSD, DTD/external entity UTF-8/UTF-16,
body stream vượt giới hạn, XML nhiều giao dịch, OpenAPI, ID mỗi lần nhận khác nhau, raw payload/hash,
audit UTC và rollback khi flush/commit lỗi. Request sai không mở DB; thiếu DB trả 503.
Migration được dùng để tạo bảng test, không dùng `create_all()`.
Chưa áp dụng trên DB thật, kiểm tra tải lớn hoặc kết nối ngân hàng/broker thật.

Xem [mục lục ingress](README.md), [schema XSD](schema-pacs008.md) và [setup gateway](../../setup.md).
