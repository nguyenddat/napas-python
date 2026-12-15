# Xử lý hồ sơ thanh toán liên ngân hàng

**Đã triển khai, cập nhật 13/12/2026.** Endpoint, request/response, auth và lỗi chi tiết ở
[hợp đồng frontend](../../../../../handbook/backend-frontend-integration.md).
Nhân viên vận hành có key hoặc cookie operator gọi `POST /v1/payments`
với UUID `receipt_id` và `local_demo_authorized:true`; worker opt-in gọi cùng service. GET danh sách/chi tiết không trả tài khoản khách hàng.

**Idempotency-Key (15/12/2026):** `POST /v1/payments` (scope `switching:payment-process`) và
`POST /v1/payments/{id}/reconcile` (scope `switching:payment-reconcile`) bắt buộc header `Idempotency-Key`, principal
`switching.operator`, ghi kiểu staged: gửi lại cùng khóa phát lại kết quả lần đầu kèm `Idempotent-Replayed: true` và không
gọi ngân hàng lần hai; cùng khóa khác `receipt_id` trả 422 `IDEMPOTENCY_KEY_REUSED`; khóa mới cho receipt đã có đi qua lớp
chống trùng nghiệp vụ bên dưới. Worker gọi service trực tiếp, không qua lớp này. Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

## Mô hình hai ngân hàng độc lập

Mỗi ngân hàng thành viên có hệ thống, kho dữ liệu và adapter riêng. Switching giữ **danh bạ kết nối**
`NAPAS_SWITCHING_BANK_ENDPOINTS` (mã ngân hàng → base URL adapter) và `NAPAS_SWITCHING_BANK_KEYS` (mã → khóa riêng từng ngân hàng).
Ngân hàng gửi đã giữ chỗ tiền khi gửi lệnh tới gateway; switching chỉ gọi **ngân hàng nhận** để ghi có.
Ngân hàng gửi tự chốt ghi nợ hoặc giải phóng giữ chỗ khi đọc kết quả cuối qua
[status có chữ ký](../../../../gateway/handbook/modules/ingress/profile-local-ed25519.md) tại gateway.
Switching không giữ admin key participants; kiểm tra thành viên dùng lookup chỉ đọc với `X-Switching-Key`.

## Luồng xử lý

1. Retry receipt đã có trả trạng thái hiện tại, không gửi ngân hàng lần nữa.
2. HTTP đọc receipt qua key nội bộ, đối chiếu hash/ID, đọc một lệnh XML V08 profile `CLRG/BANK_DEMO`,
   nguyên VND, hai mã ngân hàng khác nhau, tên người gửi (`Dbtr/Nm`, không bắt buộc).
   1. Tra cứu `GET /internal/v1/participants/{code}` cho ngân hàng gửi rồi ngân hàng nhận.
      Một bên không `ACTIVE` hoặc ngân hàng nhận chưa có trong danh bạ kết nối là **từ chối nghiệp vụ cuối cùng**.
3. Khóa theo ngân hàng gửi/MsgId (`switching:payment:<sender>:<MsgId>`, advisory PostgreSQL), chống trùng `(source_bank,message_id)` với fingerprint nội dung nghiệp vụ.
   1. Với lệnh mới chưa bị từ chối do thành viên/danh bạ, áp dụng [AML mô phỏng](#aml-mô-phỏng-opt-in): hạn mức mỗi lệnh rồi tần suất tài khoản.
   Ghi payment `REJECTED` với lý do thành viên/danh bạ hoặc AML và trả ngay,
   hoặc ghi ý định `PROCESSING`; commit trước HTTP.
4. Gửi `POST /internal/switch/credits` cùng payment UUID tới adapter của ngân hàng nhận, khóa `X-Switch-Key` riêng của ngân hàng đó
   và `Idempotency-Key = uuid5("bank-credit:<payment_id>")` cố định theo payment (mọi lần dispatch/reconcile dùng cùng khóa);
   HTTP ở ngoài transaction DB trung tâm. Adapter phát lại theo khóa và chống trùng bền vững theo payment ID và ngân hàng gửi/MsgId.
5. Lưu `ACCEPTED` (đã ghi có) / `REJECTED` (ví dụ `ACCOUNT_NOT_FOUND`) có bằng chứng, hoặc `UNKNOWN` nếu timeout, lỗi HTTP,
   409 hoặc phản hồi sai hợp đồng. Chỉ trả sau commit.

Biểu đồ: [sequence-thanh-toan.puml](sequence-thanh-toan.puml) ([SVG](sequence-thanh-toan.svg)).

## Lỗi và phục hồi

| Tình huống | Kết quả |
| --- | --- |
| Lỗi storage | 503 an toàn, không đổi dữ liệu |
| Receipt thiếu / profile không hỗ trợ | 404 / 422, chưa tạo payment; worker đánh dấu delivery `FAILED` |
| Thiếu/sai `Idempotency-Key` | 400 `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` |
| Cùng `Idempotency-Key`, body khác | 422 `IDEMPOTENCY_KEY_REUSED`, không xử lý |
| Cùng ngân hàng gửi/MsgId khác nội dung | 409 `PAYMENT_IDEMPOTENCY_CONFLICT` |
| Participants lỗi hoặc credential sai | 503 `PARTICIPANTS_UNAVAILABLE`, chưa tạo payment; worker `RETRY` |
| Thành viên không ACTIVE / ngân hàng nhận chưa kết nối | Payment `REJECTED` cuối, không gọi ngân hàng; worker `DELIVERED`; ngân hàng gửi giải phóng giữ chỗ |
| AML mô phỏng vượt hạn mức hoặc tần suất | Payment `REJECTED`, reason `AML_AMOUNT_LIMIT` / `AML_VELOCITY_LIMIT`; không gọi ngân hàng, không vào feed; worker `DELIVERED` |
| Ngân hàng nhận sập / timeout | Payment `UNKNOWN`; worker `RETRY` cùng payment ID; không bù trừ, không giải phóng |

`POST /v1/payments/{id}/reconcile` dùng lại cùng ID; adapter trả lại bằng chứng cũ nếu đã ghi có nên không ghi có hai lần.
Không suy timeout thành thất bại, không tự giải phóng tiền. UNKNOWN/PROCESSING không vào bù trừ.
Readiness switching chỉ kiểm tra bảng, gateway và lookup participants; không phụ thuộc từng ngân hàng thành viên,
để một ngân hàng sập không làm NAPAS mất sẵn sàng.

## AML mô phỏng (opt-in)

**Đã triển khai ngày 15/12/2026.** Hai quy tắc dùng chung cho HTTP operator và worker tự động, chạy trước khi commit ý định rồi gọi ghi có:

| Cấu hình | Mặc định | Quy tắc |
| --- | --- | --- |
| `NAPAS_SWITCHING_AML_MAX_AMOUNT` | `0` | Số VND tối đa mỗi lệnh; bằng ngưỡng được phép, lớn hơn bị từ chối. `0` tắt |
| `NAPAS_SWITCHING_AML_MAX_TRANSACTIONS` | `0` | Số lệnh tối đa được cho qua theo cặp ngân hàng gửi + tài khoản gửi trong cửa sổ trượt. `0` tắt |
| `NAPAS_SWITCHING_AML_WINDOW_SECONDS` | `60` | Độ dài cửa sổ, từ 1 đến 86400 giây |

Ví dụ giới hạn 3 lệnh/60 giây: ba lệnh mới đầu tiên được phép; lệnh thứ tư bị từ chối. Tính theo thời điểm tạo payment,
không theo thời điểm gửi XML hoặc số lần HTTP. Lệnh PROCESSING/UNKNOWN/ACCEPTED và lệnh đã tới B bị B từ chối có reference đều chiếm lượt;
lệnh bị từ chối ngay tại trung tâm (AML/thành viên/danh bạ) không chiếm lượt. Gửi lại receipt hoặc ngân hàng gửi/MsgId
trả payment đã có trước khi đếm, không tăng lượt. Lệnh từ chối cuối không được tự mở lại khi cửa sổ hết hạn.

Khi bật quy tắc tần suất, transaction tạo payment lấy thêm advisory lock theo ngân hàng gửi + tài khoản gửi, sau khóa MsgId,
giữ đến commit/rollback. Đếm sau khi có khóa, nên các worker/pod dùng chung PostgreSQL không đồng thời vượt ngưỡng.
Khóa không được giữ khi gọi HTTP tới B. Các pod phải cấu hình cùng chính sách; đổi cấu hình chỉ áp dụng lệnh mới,
không xét lại payment đã tồn tại hoặc đang được reconcile.

Từ chối AML là kết quả nghiệp vụ cuối: API trả HTTP 200 cùng payment REJECTED và reason; không cần schema/migration mới.
Giao diện trạng thái dành cho operator hiển thị lý do tiếng Việt cho hai mã AML, phân biệt vượt số tiền và tần suất.
Ngân hàng A đọc kết quả có chữ ký qua gateway để giải phóng khoản giữ, không trừ sổ. Payment, lý do, thời điểm và số lượt bàn giao
là bằng chứng đối chiếu; chưa lưu bản chụp ngưỡng cấu hình hay từng kết quả trung gian thành lịch sử AML riêng.

Đây là kiểm soát quy tắc mô phỏng, không kết luận rửa tiền, không thay thế sàng lọc pháp lý hoặc quy trình điều tra.
Truy vấn dùng JSON instruction và thời điểm tạo hiện có, chưa có chỉ mục riêng; cần đo tải và bổ sung chỉ mục khi bật trên dữ liệu lớn.
Hai quy tắc mặc định tắt để giữ tương thích bài tải hiện có; không có hàng đợi giữ để duyệt hoặc cơ chế operator bỏ qua AML.

Worker local opt-in đọc [outbox gateway](../../../../gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md),
dùng lại cùng service payment/reconcile. Chưa có callback/pacs.002 đẩy về ngân hàng gửi; ngân hàng gửi tự kéo trạng thái.
Quyền local của operator không thay xác thực ingress. Kiểm thử nằm trong `test_payments.py`, `test_clients.py`;
kiểm tra HTTP năm tiến trình (hai ngân hàng) ở [setup](../../setup.md), Docker tách deployment ở
[môi trường Docker dev](../../../../../handbook/docker-local.md). [Dữ liệu](du-lieu.md).

## Giới hạn

- Legacy unsigned không có status ký: ngân hàng gửi giữ chỗ tới khi đối soát ngoài hệ thống.
- Ngân hàng nhận ghi có trước khi ngân hàng gửi trừ sổ; quyết toán liên ngân hàng (luồng 3, 4) bù chênh lệch giữa hai ngân hàng.
- Chưa có tra soát/hoàn trả sau ACCEPTED, chưa có ISO pacs.002/camt, chỉ PostgreSQL local.
