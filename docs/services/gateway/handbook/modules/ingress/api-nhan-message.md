# Luồng nhận, validation và ghi hồ sơ message

## Thông tin chung

- **Module sở hữu:** `ingress` của gateway.
- **Trạng thái:** đã triển khai validation và xác thực ký local mặc định trước khi ghi receipt; chưa xác nhận rail ngân hàng thật.
- **Ngày cập nhật:** 13/12/2026.
- **Tác nhân:** ngân hàng/ứng dụng mô phỏng gửi message ISO 20022.
- **Endpoint:** `POST /v1/gateway/message`.
- **Mã nguồn:** [route](../../../../../../services/gateway/modules/ingress/routes/messages.py),
  [header/response schema](../../../../../../services/gateway/modules/ingress/schemas/messages.py),
  [service điều phối](../../../../../../services/gateway/modules/ingress/services/messages.py),
  [validation service](../../../../../../services/gateway/modules/ingress/services/validation.py),
  [xác thực ký local](../../../../../../services/gateway/modules/ingress/services/local_auth.py),
  [client tra cứu participants](../../../../../../services/gateway/modules/ingress/services/participants.py),
  [service ghi hồ sơ](../../../../../../services/gateway/modules/ingress/services/receipts.py),
  [ORM](../../../../../../services/gateway/modules/ingress/models/receipt.py) và [repository](../../../../../../services/gateway/modules/ingress/repositories/receipts.py).

## Biểu đồ tuần tự

Luồng ký local dùng chung [PlantUML xác thực và tiếp nhận](sequence-ingress-local.puml)
([SVG](sequence-ingress-local.svg)) tại [profile ký](profile-local-ed25519.md).
Các mô tả chưa kiểm tra chữ ký/freshness trong phiên bản gốc của trang này áp dụng legacy;
không xem validation XML hoặc RECEIVED/PENDING là bằng chứng xác thực ngân hàng.

## Đầu vào và điều kiện gọi

Body là XML trực tiếp, không phải JSON envelope. Chấp nhận `Content-Type: application/xml` hoặc `text/xml`,
có thể kèm charset. XML declaration quyết định encoding của dữ liệu XML; không chuyển message qua float hoặc JSON để kiểm tra.
Chỉ hỗ trợ root `Document` trong namespace `urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08`.
Chưa hỗ trợ BAH `head.001`, body nén hoặc các phiên bản message khác.

| Header | Bắt buộc | Validation hiện tại |
| --- | --- | --- |
| `X-Participant-ID` | Có, đúng một lần | Sau trim khớp `[A-Z0-9][A-Z0-9_-]{0,63}` và `DbtrAgt`; profile ký yêu cầu ACTIVE/current key |
| `X-Nonce` | Có | Profile ký: ASCII `[A-Za-z0-9_-]{16,128}`, binding sender+nonce bền vững |
| `X-Timestamp` | Có | Số nguyên dương ms không vượt bigint64; profile ký kiểm tra ±300 giây |
| `X-Signature` | Có trong default ký | Base64 chuẩn của Ed25519 64 byte; optional chỉ khi opt-out legacy UNSIGNED rõ ràng |
| `Idempotency-Key` | Có (cả legacy) | UUID chuẩn chữ thường, cho phép dạng có ngoặc kép; nằm trong envelope ký V2; xem [Idempotency-Key](../../../../../handbook/idempotency.md) |

Header không phân biệt hoa thường. Cho phép các header HTTP khác.
Header chưa verify vẫn chỉ là tự khai; sau verify phải khớp sender ACTIVE/public key ở lần lookup.
Các giới hạn độ dài trên là quy tắc đầu vào của dự án, không phải yêu cầu trường ISO 20022.

Body tối đa `NAPAS_INGRESS_MAX_BODY_BYTES`, mặc định 1.048.576 byte (1 MiB).
Route kiểm tra số byte thực khi đọc stream, kể cả request không có `Content-Length`.

Ví dụ dưới chỉ dành cho fixture **legacy UNSIGNED không an toàn** đã đặt rõ `NAPAS_LOCAL_SIGNED_INGRESS=false`
trên loopback, dữ liệu giả; không phải ví dụ xác thực ở default gateway:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/gateway/message `
  -H "Content-Type: application/xml" `
  -H "X-Participant-ID: DEMO-BANK-A" `
  -H "X-Nonce: demo-nonce-001" `
  -H "X-Timestamp: 1796860800000" `
  -H "Idempotency-Key: 3b9a7c2e-0f4d-4a51-9c6e-2d8b1f7a6e40" `
  --data-binary "@docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml"
```

Default gateway sẽ từ chối request mẫu unsigned/cũ này. Luồng thật local cần ký bytes/nonce/timestamp/Idempotency-Key theo
[profile ký](profile-local-ed25519.md); không đưa private key vào shell/browser chỉ để chạy ví dụ.

## Đầu ra

HTTP 201, JSON, chỉ trả sau khi transaction ghi hồ sơ đã commit. Gửi lại cùng `Idempotency-Key` và cùng bytes
(ký lại với nonce mới) nhận lại đúng body này, HTTP 201 kèm header `Idempotent-Replayed: true`:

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
Default ký kiểm tra sender/chữ ký và replay trước commit; receipt legacy opt-out không có proof.
PENDING vẫn là trạng thái hồ sơ, không phải kết quả xử lý/settlement; proof local nằm ở bảng authorization riêng.
Không trả `ACCEPTED`, không cấp mã lệnh chuyển tiền.

## Luồng xử lý

0. FastAPI/Pydantic kiểm tra header. Handler ghi nhận `received_at`, yêu cầu đúng một `X-Participant-ID`,
   kiểm tra media type, đọc body có giới hạn và chuẩn hóa mã ngân hàng gửi, rồi gọi `accept_message` trong thread pool.
1. Validation kiểm tra XML/XSD, profile agent hẹp (chỉ `Othr/Id`, không BIC/LEI/agent trung gian),
   `DbtrAgt` của mọi giao dịch khớp ngân hàng gửi; lấy `GrpHdr/MsgId` và danh sách mã ngân hàng.
   Parser không resolve entity, không tải DTD/mạng, không bật huge tree hoặc phục hồi XML hỏng; chưa tra cứu/mở DB.
2. Mặc định ký: kiểm tra header/freshness, tra cứu sender qua credential chỉ đọc
   ([tra cứu nội bộ](../../../../participants/handbook/modules/membership/api-tra-cuu-noi-bo.md)), yêu cầu ACTIVE,
   verify Ed25519 bằng public key hiện hành.
3. Kiểm tra profile local một giao dịch BANK_DEMO nguyên VND, `PmtId/UETR` UUIDv4 chữ thường.
4. Tra cứu mọi ngân hàng nhận; khác ACTIVE trả một lỗi chung. Legacy opt-out bỏ bước 2–3 và chỉ yêu cầu mọi mã ACTIVE.
5. `create_receipt` mở transaction, khóa advisory PostgreSQL theo thứ tự cố định Idempotency-Key → sender+nonce →
   sender+MsgId → UETR. Khóa đã có kết quả: ghi nonce mới vào receipt cũ và phát lại; nonce đã dùng luôn bị từ chối;
   MsgId/UETR đã có với khóa mới là trùng lệnh. Lệnh mới ghi receipt/XML nguyên bytes/hash, authorization (kèm UETR), nonce,
   handoff và bản ghi idempotency trong cùng commit. Repository add/flush, không tự commit; response sau commit.

Phần validation và ghi DB chạy trong thread pool để không chặn event loop.
Comment pipeline phân biệt validation, xác thực trước HTTP/transaction và ghi receipt.

XSD được biên dịch một lần khi import service; lỗi tệp schema ngăn ứng dụng khởi động.
Không trả exception XML, đường dẫn file hoặc dữ liệu tài khoản trong lỗi XML/XSD.

## Transaction và tính nhất quán

Service tiếp nhận sở hữu transaction; lỗi ghi/commit làm rollback toàn bộ hồ sơ.
Không publish broker hoặc tác động tiền trong request ingress. Default ký: gửi lại cùng Idempotency-Key/bytes với nonce mới
trả cùng receipt; gửi lại nguyên request cũ (nonce cũ) bị từ chối. Legacy UNSIGNED opt-out cũng dùng lớp Idempotency-Key
(principal là mã tự khai) nhưng không có auth/nonce/MsgId/UETR proof; khóa mới luôn tạo receipt mới.
Thiếu cấu hình, bảng chưa migrate hoặc DB không truy cập được không được báo nhận thành công.
Xem [dữ liệu hồ sơ và migration](du-lieu.md).

Readiness default kiểm tra bảng receipt/auth/nonce/handoff, key nội bộ và tra cứu participants bằng mã thăm dò; thiếu cấu hình/upstream/schema trả 503.
Không dùng readiness để suy ra worker đang chạy, thanh toán hoặc đủ nguồn quyết toán.

## Các trường hợp lỗi

| Tình huống | HTTP | Nội dung lỗi | Trạng thái dữ liệu |
| --- | --- | --- | --- |
| Header thiếu hoặc sai ràng buộc | 422 | `detail` dạng danh sách lỗi mặc định FastAPI/Pydantic | Không thay đổi |
| Thiếu/sai định dạng `Idempotency-Key` | 400 | `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` | Không thay đổi |
| Thiếu/sai content type | 415 | `detail.code = UNSUPPORTED_MEDIA_TYPE` | Không thay đổi |
| Body vượt giới hạn | 413 | `detail.code = MESSAGE_TOO_LARGE` | Không thay đổi |
| Body rỗng hoặc XML không parse được | 422 | `detail.code = INVALID_XML` | Không thay đổi |
| XML có DOCTYPE | 422 | `detail.code = XML_DTD_FORBIDDEN` khi XML parse được | Không thay đổi |
| Sai root/namespace/phiên bản | 422 | `detail.code = UNSUPPORTED_MESSAGE` | Không thay đổi |
| XML không hợp XSD | 422 | `detail.code = INVALID_MESSAGE_SCHEMA` | Không thay đổi |
| `X-Participant-ID` lặp/sai định dạng, agent ngoài profile, `DbtrAgt` khác sender | 422 | `detail.code = PARTICIPANT_UNACCEPTABLE` | Không tra cứu, không thay đổi |
| Thiếu/sai header ký, chữ ký, timestamp ngoài ±300 giây; sender khác ACTIVE/UNKNOWN | 401 | `INGRESS_AUTHENTICATION_FAILED` / `INGRESS_TIMESTAMP_EXPIRED` | Không thay đổi |
| Nội dung ngoài profile local (kể cả thiếu/sai UETR) | 422 | `detail.code = UNSUPPORTED_LOCAL_PROFILE` | Không thay đổi |
| Ngân hàng nhận khác ACTIVE (hoặc mọi mã ở legacy) | 422 | `detail.code = PARTICIPANT_UNACCEPTABLE`, không nêu bên nào | Không thay đổi |
| Thiếu URL/lookup key participants | 503 | `detail.code = PARTICIPANT_LOOKUP_NOT_CONFIGURED` | Không thay đổi |
| Participants lỗi/timeout/sai hợp đồng, public key thiếu/hỏng | 503 | `detail.code = PARTICIPANT_LOOKUP_UNAVAILABLE` | Không thay đổi |
| `Idempotency-Key` đã dùng với bytes XML khác | 422 | `IDEMPOTENCY_KEY_REUSED` | Rollback |
| Nonce đã dùng (kể cả request giống hệt) | 409 | `INGRESS_NONCE_REPLAYED` | Rollback |
| MsgId của ngân hàng gửi đã được tiếp nhận dưới khóa khác | 409 | `INGRESS_DUPLICATE_MESSAGE`, kèm `detail.receipt_id` của receipt cũ | Rollback |
| UETR đã dùng cho lệnh khác | 409 | `INGRESS_DUPLICATE_UETR`, không kèm receipt | Rollback |
| Không cấu hình DB hoặc lỗi lưu/commit | 503 | `detail.code = RECEIPT_STORAGE_UNAVAILABLE` | Không có hồ sơ được commit |

Các lỗi của route có `detail.message` ngắn gọn bằng tiếng Việt.
Nếu XML lỗi cú pháp trước khi kiểm tra DOCTYPE, trả `INVALID_XML`.
Chưa chuẩn hóa một error envelope chung cho toàn bộ gateway; lỗi header và lỗi route có cấu trúc như bảng trên.

## Quyết định thiết kế và giới hạn

Giữ đường dẫn và tên header của clone; chọn XML trực tiếp để validation bằng schema đã chốt,
không nhận bản sao dữ liệu thanh toán trong trường JSON `data`.
Header chữ ký chỉ tùy chọn khi opt-out legacy UNSIGNED rõ ràng; default thiếu chữ ký bị từ chối, không fallback.
Đã phân lớp `routes/`, `schemas/`, `services/`, `models/`, `repositories/`.
Bảng hồ sơ lưu dữ liệu mô phỏng nguyên dạng; chưa mã hóa payload ở tầng ứng dụng, không trả XML/chữ ký trong response.

XSD cơ sở vẫn cho phép nhiều giao dịch, số tiền bằng 0 và các trường tùy chọn theo ISO.
Default local profile yêu cầu một giao dịch, NbOfTxs=1, nguyên VND dương và mã/source agent khớp sender.
Chưa kiểm tra hạn mức nghĩa vụ, điều kiện tài khoản hoặc profile được ngân hàng/NAPAS phê duyệt.

## Chưa quyết định

Đã triển khai profile ký local (envelope V2), Idempotency-Key, nonce chống replay, chống trùng MsgId/UETR và outbox local. Chưa quyết định: profile kết nối/ký được NAPAS/ngân hàng phê duyệt,
chứng thư/mTLS, key ID/version và xoay/thu hồi khóa, broker, mã hóa payload và chính sách lưu/xóa.

## Kiểm chứng

Kiểm thử tại [test_ingress.py](../../../../../../services/gateway/tests/test_ingress.py) (validation, legacy, client tra cứu)
và [test_local_auth.py](../../../../../../services/gateway/tests/test_local_auth.py) (chữ ký, ACTIVE bên gửi/nhận, Idempotency-Key, nonce replay, trùng MsgId/UETR, rollback, readiness).

```powershell
uv run --locked --directory services/gateway python -m unittest discover -s tests -v
```

Đã kiểm tra các trường hợp HTTP/ORM trên database PostgreSQL tạm: header/media type/XML/XSD, DTD/external entity UTF-8/UTF-16,
body stream vượt giới hạn, XML nhiều giao dịch, OpenAPI, ID mỗi lần nhận khác nhau, raw payload/hash,
audit UTC và rollback khi flush/commit lỗi. Request sai không mở DB; thiếu DB trả 503.
Migration được dùng để tạo bảng test, không dùng `create_all()`.
Chưa áp dụng trên DB thật, kiểm tra tải lớn hoặc kết nối ngân hàng/broker thật.

Xem [mục lục ingress](README.md), [schema XSD](schema-pacs008.md) và [setup gateway](../../setup.md).
