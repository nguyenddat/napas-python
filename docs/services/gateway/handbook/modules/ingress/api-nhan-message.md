# Luồng nhận, validation và ghi hồ sơ message

## Thông tin chung

- **Module sở hữu:** `ingress` của gateway.
- **Trạng thái:** đã triển khai route, validation, tra cứu hai bên ACTIVE và ghi hồ sơ tiếp nhận; chưa xác thực nguồn gửi hoặc xử lý thanh toán.
- **Ngày cập nhật:** 13/12/2026.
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
| `X-Participant-ID` | Có | Mã participant sau trim, `[A-Z0-9][A-Z0-9_-]{0,63}`, phân biệt hoa thường |
| `X-Nonce` | Có | Chuỗi sau loại bỏ khoảng trắng đầu/cuối, 1–128 ký tự |
| `X-Timestamp` | Có | Chuyển thành số nguyên dương không vượt bigint 64-bit, quy ước Unix milliseconds; chưa kiểm tra độ mới |
| `X-Signature` | Không | Nếu có, chuỗi sau loại bỏ khoảng trắng đầu/cuối, 1–8192 ký tự; chưa kiểm tra base64/chữ ký/khóa |

Header không phân biệt hoa thường. Cho phép các header HTTP khác.
Đây mới là thông tin bên gọi tự khai; chưa xác nhận danh tính hoặc quyền của `X-Participant-ID`.
Header là `participants.code`, không phải UUID. Tra cứu ACTIVE và đối chiếu XML không xác thực quyền sở hữu mã.
Chỉ nhận đúng một occurrence của `X-Participant-ID`; header lặp bị từ chối bằng cùng lỗi participant,
kể cả các giá trị bằng nhau hoặc tên header khác hoa/thường, trước khi đọc body/lookup/ghi receipt.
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
2. Kiểm tra profile hẹp dưới đây rồi tra cứu tất cả mã sender/receiver khác nhau qua HTTP nội bộ participants.
   Chỉ ACTIVE được tiếp tục; dừng ngay khi gặp mã không được chấp nhận hoặc lỗi phụ thuộc. Chưa mở DB receipt.
3. Route gọi `create_receipt()` trong `services/receipts.py`; service mở session/transaction,
   tạo hồ sơ với UUID, XML nguyên bytes/hash, header và trạng thái xác thực `PENDING`.
   Repository add/flush, không commit. Service commit rồi mới trả kết quả.

Phần validation và ghi DB chạy trong thread pool để không chặn event loop.
Comment pipeline phân biệt bước 1 validation/profile, bước 2 tra cứu và bước 3 ghi hồ sơ.

### Profile hai ngân hàng của dự án

XSD V08 giữ nguyên; sau validation XSD, **mọi** `CdtTrfTxInf` phải có đúng một
`DbtrAgt/FinInstnId/Othr/Id` và `CdtrAgt/FinInstnId/Othr/Id`, theo cùng quy tắc mã participant.
Mọi debtor code sau trim phải bằng `X-Participant-ID` đã trim. `Othr` chỉ chứa `Id`, không nhận scheme/issuer chưa có mapping.
Phần tử `Id` của mã ngân hàng chỉ chứa text thuần, không có child/comment/processing instruction;
nếu có node con thì từ chối generic 422 trước lookup, không đọc riêng một phần text để so sánh.
Không nhận `BrnchId/Id` chưa có mapping.
Không suy diễn mã từ `BICFI`, `ClrSysMmbId`, `LEI` hoặc ưu tiên một mã khi nhiều loại cùng hiện diện.
Các alternative này, `InstgAgt`/`InstdAgt` ở group/transaction, previous/intermediary/reimbursement agents
đều bị từ chối vì chưa có mapping trong profile. Không diễn giải debtor/creditor customer account thành mã participant.
`ChrgsInf/Agt` cũng bị từ chối trong profile hẹp, kể cả mã trùng debtor/creditor đang ACTIVE;
không tra cứu hoặc bỏ qua ngân hàng thu phí chưa có hợp đồng mapping.
Tên/địa chỉ tổ chức không dùng làm định danh.
Header thiếu/sai, mã XML thiếu/sai/xung đột trong XML hợp XSD và profile không hỗ trợ đều trả cùng
422/`PARTICIPANT_UNACCEPTABLE`; XML không hợp XSD vẫn giữ lỗi `INVALID_MESSAGE_SCHEMA` hiện có.

Kiểm tra profile **toàn bộ giao dịch trước khi gọi dependency**, rồi tra cứu từng mã khác nhau một lần,
sender trước, receiver theo thứ tự xuất hiện. Tất cả phải ACTIVE, kể cả receiver của giao dịch cuối.
Không tạo receipt hoặc lưu raw XML khi một bên INACTIVE/SUSPENDED/TERMINATED/UNKNOWN.
Profile này hẹp hơn XSD cơ sở; không thêm kiểm tra số giao dịch/số tiền/hạn mức.

Lookup dùng [API nội bộ status-only](../../../../participants/handbook/modules/membership/api-tra-cuu-noi-bo.md),
`X-Gateway-Key` riêng; không dùng admin API/credential hoặc import code participants.
`NAPAS_PARTICIPANTS_TIMEOUT_SECONDS` mặc định 3 giây, tối đa 10 giây, là deadline tổng cho mọi lookup của request;
response từng lookup tối đa 1024 byte, chỉ nhận JSON object có đúng `status` thuộc tập đã định nghĩa.
Không cache, retry, redirect hoặc proxy môi trường. Ngoài loopback, URL phải là HTTPS; xác thực CA mặc định của HTTPX.
Không có cấu hình mặc định cho URL/secret: thiếu cấu hình thì fail closed 503.

XSD được biên dịch một lần khi import service; lỗi tệp schema ngăn ứng dụng khởi động.
Không trả exception XML, đường dẫn file hoặc dữ liệu tài khoản trong lỗi XML/XSD.

## Transaction và tính nhất quán

Service tiếp nhận sở hữu transaction; lỗi ghi/commit làm rollback toàn bộ hồ sơ.
Chưa có publish broker hoặc tác động thanh toán. Gửi lại cùng request tạo hồ sơ mới, UUID mới;
`MsgId`/nonce/hash chưa có ràng buộc chống trùng ở bước này.
Thiếu cấu hình, bảng chưa migrate hoặc DB không truy cập được không được báo nhận thành công.
Tra cứu trạng thái là ảnh chụp, không transaction phân tán: thành viên có thể đổi trạng thái sau lookup/trước commit.
ACTIVE không có nghĩa đã đăng ký KMS, đã nhận khóa hoặc đã xác thực chữ ký; không thay vòng đời khóa trong milestone này.
Xem [dữ liệu hồ sơ và migration](du-lieu.md).

Readiness hiện vẫn chỉ kiểm tra tiến trình, chưa kiểm tra khả năng ghi DB; chưa dùng probe này làm bằng chứng sẵn sàng nghiệp vụ.

## Các trường hợp lỗi

| Tình huống | HTTP | Nội dung lỗi | Trạng thái dữ liệu |
| --- | --- | --- | --- |
| Header participant thiếu/sai, profile sai hoặc bất kỳ mã nào không ACTIVE | 422 | `detail.code = PARTICIPANT_UNACCEPTABLE` | Không receipt/raw XML được lưu |
| Header khác thiếu hoặc sai ràng buộc | 422 | `detail` dạng danh sách lỗi mặc định FastAPI/Pydantic | Không thay đổi |
| Thiếu/sai content type | 415 | `detail.code = UNSUPPORTED_MEDIA_TYPE` | Không thay đổi |
| Body vượt giới hạn | 413 | `detail.code = MESSAGE_TOO_LARGE` | Không thay đổi |
| Body rỗng hoặc XML không parse được | 422 | `detail.code = INVALID_XML` | Không thay đổi |
| XML có DOCTYPE | 422 | `detail.code = XML_DTD_FORBIDDEN` khi XML parse được | Không thay đổi |
| Sai root/namespace/phiên bản | 422 | `detail.code = UNSUPPORTED_MESSAGE` | Không thay đổi |
| XML không hợp XSD | 422 | `detail.code = INVALID_MESSAGE_SCHEMA` | Không thay đổi |
| Không cấu hình DB hoặc lỗi lưu/commit | 503 | `detail.code = RECEIPT_STORAGE_UNAVAILABLE` | Không có hồ sơ được commit |
| Thiếu cấu hình lookup, timeout, lỗi mạng/quyền/HTTP khác 200, JSON/status sai hoặc body quá lớn | 503 | `detail.code = PARTICIPANT_LOOKUP_UNAVAILABLE` | Không receipt/raw XML được lưu |

Các lỗi của route có `detail.message` ngắn gọn bằng tiếng Việt.
Nếu XML lỗi cú pháp trước khi kiểm tra DOCTYPE, trả `INVALID_XML`.
Chưa chuẩn hóa một error envelope chung cho toàn bộ gateway; lỗi header và lỗi route có cấu trúc như bảng trên.
Không tiết lộ mã nào không tồn tại hoặc trạng thái cụ thể qua response; không cam kết thời gian trả lỗi bằng nhau.
Demo ánh xạ 422 thành REJECTED và giải phóng giữ chỗ, 503 thành UNKNOWN và tiếp tục giữ tiền để đối soát;
không tự retry gửi lệnh, không báo thanh toán thành công.

## Quyết định thiết kế và giới hạn

Giữ đường dẫn và tên header của clone; chọn XML trực tiếp để validation bằng schema đã chốt,
không nhận bản sao dữ liệu thanh toán trong trường JSON `data`.
Header chữ ký tùy chọn phù hợp giai đoạn xây từng phần; không diễn giải thiếu/chưa kiểm tra chữ ký thành đã xác thực.
Đã phân lớp `routes/`, `schemas/`, `services/`, `models/`, `repositories/`.
Bảng hồ sơ lưu dữ liệu mô phỏng nguyên dạng; chưa mã hóa payload ở tầng ứng dụng, không trả XML/chữ ký trong response.

XSD cơ sở vẫn cho phép nhiều giao dịch, số tiền bằng 0 và các trường tùy chọn theo ISO; profile trên giới hạn định danh ngân hàng.
Chưa kiểm tra số giao dịch khớp `NbOfTxs`, danh mục mã, hạn mức, điều kiện tài khoản hoặc profile thanh toán riêng.

## Chưa quyết định

Đã có UUID hồ sơ và lưu `MsgId`. Quy tắc chống trùng/giữ mã, đối chiếu thành viên/chứng thư/khóa, chữ ký, thời hạn timestamp,
nonce/replay, cơ chế bàn giao broker, mã hóa và chính sách lưu/xóa được triển khai theo từng bước tiếp theo.
Đã chốt đối chiếu claim header với debtor code theo profile hẹp; chữ ký và binding danh tính được xác thực vẫn là công việc tương lai.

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
Đã thêm test cả hai bên ACTIVE, từng bên INACTIVE/SUSPENDED/TERMINATED/UNKNOWN, header/profile sai,
toàn bộ giao dịch và mã khác nhau, timeout/deadline/lỗi/response sai/thiếu cấu hình, không ghi receipt khi lỗi.
Regression ASGI kiểm tra header lặp khác/giống giá trị, charge agent hợp XSD bị từ chối trước lookup,
comment/PI trước phần tử message không gây 500 và vẫn giữ đúng raw bytes/hash của receipt.
`src_demo/tests/integration_local.py` chạy ba tiến trình thật trên DB tạm: ACTIVE/ACTIVE nhận receipt,
receiver SUSPENDED từ chối/giải phóng giữ chỗ, participants ngừng phục vụ thì UNKNOWN/giữ tiền và không thêm receipt.

Xem [mục lục ingress](README.md), [schema XSD](schema-pacs008.md) và [setup gateway](../../setup.md).
