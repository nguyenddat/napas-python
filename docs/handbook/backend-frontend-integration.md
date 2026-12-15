# Hợp đồng backend cho frontend

**Ngày cập nhật:** 13/12/2026. **Phạm vi:** mô phỏng local, tiền và dữ liệu giả.
Service switching cổng `8002`; settlement (bù trừ/quyết toán) `8003`; participants `8001`; gateway `8000`;
mỗi ngân hàng demo một tiến trình riêng (mặc định `8010`).
Không có xác nhận kết nối NAPAS, ngân hàng thật hoặc NHNN/RTGS.

Giao diện ngân hàng đọc `GET /api/bank` từ backend của chính mình. `counterparties` giữ danh sách mã,
`bank_names` ánh xạ mã sang tên pháp lý. Tải lại sau 60 giây hoặc 10 giây khi chưa có lựa chọn hay lỗi mạng.
Xem [luồng đồng bộ danh bạ](../services/gateway/handbook/modules/ingress/api-danh-ba-ngan-hang.md).

## Quyền và cách gọi

Endpoint nghiệp vụ switching nhận `X-Admin-Key` đối chiếu `NAPAS_SWITCHING_ADMIN_KEY`, **hoặc phiên operator riêng** bên dưới.
Đồng thời phải bật `NAPAS_SWITCHING_LOCAL_DEMO_ENABLED=true`; mặc định từ chối 503.
Đây là API vận hành, **không dành cho phiên thành viên** và không cho browser giữ khóa.
Frontend hiện có phiên member không được tự nâng thành quyền quản trị. Proxy operator chuyển tiếp cookie operator,
không tự gắn admin key để biến người dùng chưa đăng nhập thành quản trị.
Backend không bật CORS. Proxy có quyền cần xác thực, phân quyền, kiểm tra Origin/CSRF trước mutation,
và trả `Cache-Control: no-store`. Các khóa upstream chỉ nằm phía server.

## Phiên operator đã triển khai

Tài khoản local duy nhất cấu hình bằng `NAPAS_SWITCHING_OPERATOR_USERNAME` và
`NAPAS_SWITCHING_OPERATOR_PASSWORD_HASH` (scrypt N=32768, r=8, p=3, salt hex 16 byte + `:` + digest hex 64 byte).
Không có tài khoản/mật khẩu mặc định, không dùng mật khẩu hoặc cookie thành viên.
`NAPAS_SWITCHING_OPERATOR_ORIGIN` mặc định `http://127.0.0.1:3000`, phải khớp chính xác Origin frontend.
`NAPAS_SWITCHING_SECURE_COOKIES=true` mặc định; chỉ đổi false với HTTP loopback trong kiểm tra local.

| Endpoint | Request | Kết quả HTTP 200 |
| --- | --- | --- |
| `POST /v1/operator/login` | `{"username":"operator","password":"mật khẩu riêng đã cấu hình"}` + Origin | `{"authenticated":true,"role":"LOCAL_OPERATOR","mode":"LOCAL_DEMO"}`; Set-Cookie |
| `GET /v1/operator/me` | Cookie operator | `{"authenticated":true,"username":"operator","role":"LOCAL_OPERATOR","expires_at":"2026-12-13T01:00:00Z","mode":"LOCAL_DEMO"}` |
| `POST /v1/operator/logout` | Cookie operator + Origin; không body | `{"authenticated":false}`; thu hồi DB và xóa cookie |

Cookie `napas_operator_session`: HttpOnly, SameSite=Strict, Path=/, Max-Age=3600, Secure theo cấu hình.
Token ngẫu nhiên chỉ nằm trong cookie; DB chỉ giữ SHA-256. Login thành công thu hồi phiên operator cũ.
Đổi username/hash cấu hình làm mọi phiên cũ vô hiệu ngay khi cấu hình mới có hiệu lực (khởi động lại tiến trình).
5 lần sai tạm khóa 15 phút bằng bộ đếm bền vững; tên đăng nhập sai dùng chung bộ đếm tài khoản cấu hình.
Đây là tài khoản vận hành local toàn quyền thanh toán giả; chưa có MFA/IAM nhiều vai trò hoặc chống DoS phân tán.

Mọi login/logout và mutation nghiệp vụ dùng cookie bắt buộc Origin đúng, kể cả khi thiếu Origin;
`Sec-Fetch-Site: cross-site` bị từ chối. Đây là cơ chế CSRF bằng kiểm tra Origin + SameSite, không có CSRF token riêng.
Key backend vẫn dùng cho CLI/service, không cần Origin; gửi key sai không fallback sang cookie hợp lệ.
Không chuyển tiếp admin key từ browser. Frontend proxy chỉ allowlist các route bên dưới và operator login/me/logout,
chuyển tiếp Cookie, Origin sau khi tự kiểm tra Origin, Sec-Fetch-Site và Set-Cookie nguyên thuộc tính.
Frontend env hiện dùng `SWITCHING_URL`, `SETTLEMENT_URL` và `OPERATOR_ORIGIN` (server-only), không cần admin key.
**Idempotency-Key (15/12/2026):** proxy operator và member chỉ chuyển tiếp header `Idempotency-Key` dạng UUID chữ thường
(chấp nhận dạng có ngoặc kép), giá trị khác bị proxy trả 400 trước khi gọi backend, và trả lại header `Idempotent-Replayed`.
`frontend/lib/idempotency.ts` giữ một khóa cho mỗi thao tác (`payments:process:<id>`, `payments:reconcile:<id>`,
`key-registration:<challenge>`…) tới khi máy chủ trả kết quả xác định (< 500); biểu mẫu settlement dùng khóa giữ trên form.
Xem [Idempotency-Key](idempotency.md).
Proxy chuyển `clearing/*` và `settlement/*` sang settlement (GET `settlement/accounts|entries|reconciliation|queue|attempts`,
POST `clearing/batches/{uuid}/settle-local`, `settlement/fundings`; query chỉ chuyển `limit`, `offset` và `batch_id` — riêng `batch_id`
chỉ nhận với `settlement/attempts` và phải là UUID, sai thì proxy trả 400); settlement xác minh cùng cookie operator bằng `GET /v1/operator/me` của switching
và tự kiểm tra Origin (`NAPAS_SETTLEMENT_OPERATOR_ORIGIN`). Switching lỗi khi xác minh trả 503 `OPERATOR_SESSION_UNAVAILABLE`.

Lỗi: 401 `OPERATOR_AUTHENTICATION_FAILED` hoặc `OPERATOR_SESSION_INVALID`; 403 `ORIGIN_REJECTED`;
503 `OPERATOR_ACCESS_NOT_CONFIGURED`/`LOCAL_DEMO_DISABLED`; 422 `VALIDATION_FAILED`.
Login lỗi không tiết lộ username có tồn tại; logout lặp hợp lệ Origin trả 200 dù phiên đã hết hạn.

## Luồng local có tác động tiền thật trong kho giả

1. Khách hàng ngân hàng gửi chọn ngân hàng nhận, nhập số tài khoản (tên người nhận lấy qua [tra cứu NAPAS](../services/gateway/handbook/modules/ingress/api-tra-cuu-nguoi-nhan.md)),
   số tiền, rồi xác thực OTP của ngân hàng gửi trước khi tạo lệnh ở `POST /api/transfers` ([OTP](../../demo/src_bank/README.md#xác-thực-otp-khi-chuyển-tiền)).
   Ngân hàng gửi giữ chỗ tiền; gateway lưu XML V08 và trả `RECEIVED/PENDING`.
2. Quản trị gọi `POST /v1/payments` ở switching, chỉ rõ quyền xử lý local; hoặc worker opt-in lấy receipt ký từ outbox.
   Switching đọc hồ sơ gateway qua HTTP, kiểm tra profile local và hai thành viên qua lookup chỉ đọc của participants.
   Một bên không ACTIVE hoặc ngân hàng nhận chưa kết nối: payment `REJECTED` cuối, không gọi ngân hàng.
3. Switching lưu `PROCESSING`, gọi adapter **của ngân hàng nhận**. Ngân hàng nhận kiểm tra tài khoản trong sổ riêng,
   ghi có và lưu bằng chứng chống trùng trong cùng transaction trên kho PostgreSQL riêng của ngân hàng đó.
4. Switching nhận bằng chứng `ACCEPTED` hoặc `REJECTED`. Mất phản hồi là `UNKNOWN`; không tự giải phóng tiền.
   Ngân hàng gửi tra status có chữ ký qua gateway: ACCEPTED trừ sổ đúng số đã giữ chỗ, REJECTED giải phóng giữ chỗ.
5. Operator (hoặc `cutoff_worker.py` opt-in) chốt phiên ở settlement: settlement kéo feed ACCEPTED của switching tới điểm chốt,
   hệ thống gán ngày làm việc (UTC+7) và số phiên, tính nghĩa vụ phải trả/phải nhận/ròng từng ngân hàng;
   PROCESSING/UNKNOWN và phần vượt 1000 lệnh được ghi nhận, chuyển phiên sau. Kỳ `CLEARED` chưa quyết toán.
   Ngân hàng đọc nghĩa vụ của mình qua [báo cáo bù trừ có ký](../services/gateway/handbook/modules/ingress/api-bao-cao-bu-tru.md).
6. Nạp tiền giả vào tài khoản quyết toán; gọi `settle-local` ở settlement (hoặc `settlement_worker.py` opt-in tự gọi).
   Chỉ kỳ CLEARED cũ nhất được quyết toán (FIFO). Đủ nguồn thì commit sổ cân bằng, lần thử SETTLED và kỳ `SETTLED_LOCAL`;
   thiếu nguồn thì commit lần thử REJECTED kèm thiếu hụt từng ngân hàng rồi trả 409, kỳ vẫn CLEARED (luồng 4, đã duyệt gate 15/12/2026;
   [luồng API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md)).
   Trạng thái `SETTLED_LOCAL` xác nhận sổ giả local, không phải settlement finality pháp lý.

Gateway giữ nguyên `verification_status=PENDING` kể cả khi switching đã xử lý local.
`local_demo_authorized` là chỉ thị của quản trị, không phải xác thực ngân hàng/chữ ký.
Không tự động xử lý backlog gateway legacy chưa ký. Worker opt-in chỉ xử lý outbox receipt ký, không liên kết escrow KMS vào luồng tiền.

## API switching ổn định

Tất cả số tiền là **integer VND**, không dùng float hay chuỗi số; số tiền mỗi lệnh/nạp trong `1..999999999999`.
Mã ngân hàng khớp `^[A-Z0-9][A-Z0-9_-]{0,63}$`. ID là UUID.
Mọi POST thành công trả HTTP **200**, bao gồm retry; phải đọc state. POST ghi bắt buộc header `Idempotency-Key`;
phát lại kèm `Idempotent-Replayed: true`, cùng khóa khác body 422 `IDEMPOTENCY_KEY_REUSED`.
Danh sách trả mảng, dùng `limit=1..100` (mặc định 50), `offset>=0`; không có tổng số.

| Endpoint | Request / response |
| --- | --- |
| `GET /health` | Không auth; `{ "status":"ok", "mode":"LOCAL_DEMO" }`, chỉ liveness |
| `GET /ready`, `GET /ready/dependencies` | Không auth; `/ready` chỉ bảng switching và quyền local (dùng cho LB); `/ready/dependencies` thêm upstream qua key; lỗi 503 |
| `POST /v1/payments` | `{ "receipt_id":"UUID", "local_demo_authorized":true }` → Payment |
| `GET /v1/payments?limit=50&offset=0` | `Payment[]`, mới nhất trước |
| `GET /v1/payments/{id}` | Payment |
| `POST /v1/payments/{id}/reconcile` | Không body; gửi lại **cùng payment_id** tới adapter demo chống trùng nếu PROCESSING/UNKNOWN; trả Payment |

API settlement (cổng 8003, cùng quy ước số tiền/ID/phân trang; proxy frontend `/api/operator/clearing/*`, `/api/operator/settlement/*`):

| Endpoint | Request / response |
| --- | --- |
| `GET /health`, `GET /ready`, `GET /ready/dependencies` | Liveness; `/ready` chỉ bảng settlement; `/ready/dependencies` thêm feed switching và lookup participants |
| `POST /v1/clearing/batches` | Không body; header `Idempotency-Key` là `request_id` của kỳ → Batch; `business_date` do hệ thống gán |
| `GET /v1/clearing/payments/{payment_id}` | `{"payment_id","settlement_state":"PENDING|BATCHED|SETTLED_LOCAL","batch_id"}`; 404 khi chưa nhận từ feed |
| `GET /v1/clearing/batches?limit=50&offset=0` | `Batch[]`, mới nhất trước |
| `GET /v1/clearing/batches/{id}` | Batch |
| `POST /v1/clearing/batches/{id}/settle-local` | Không body, `Idempotency-Key` bắt buộc; → Batch `SETTLED_LOCAL`. 409 `SETTLEMENT_ORDER_BLOCKED` + `blocking_batch` khi chưa tới lượt FIFO; 409 thiếu nguồn kèm `batch_id`, `attempt_id`, `shortfalls[{bank,required,available,shortfall}]` |
| `POST /v1/settlement/fundings` | `{ "bank":"BANK_A", "amount":1000000 }` + header `Idempotency-Key` (là `request_id`) → Funding; body có `request_id` bị 422 |
| `GET /v1/settlement/accounts` | `[{ "bank":"BANK_A", "balance":750000, "currency":"VND", "mode":"LOCAL_DEMO" }]` |
| `GET /v1/settlement/queue?limit=20` | `{"size":2,"batches":[{id,business_date,cycle_number,cutoff_at,transaction_count,gross_amount,positions}],"head_last_attempt":Attempt\|null,"mode":"LOCAL_DEMO"}`, FIFO |
| `GET /v1/settlement/attempts?batch_id=&limit=50&offset=0` | `[{"id","batch_id","trigger":"MANUAL\|AUTO\|LEGACY","outcome":"SETTLED\|REJECTED","reason","shortfalls","actor","attempted_at"}]`, mới nhất trước |
| `GET /v1/settlement/entries?limit=50&offset=0` | `[{ "id":"UUID", "reference":"batch:UUID", "bank":"BANK_A", "amount":-250000, "currency":"VND" }]` |
| `GET /v1/settlement/reconciliation` | `{"balanced":true,"issues":[],"checked_entries":4,"checked_accounts":2,"checked_attempts":1,"mode":"LOCAL_DEMO"}`; chỉ đọc snapshot, không tự sửa |

Payment mẫu (UUID thay bằng giá trị thực):

```json
{
  "id":"11111111-1111-4111-8111-111111111111",
  "receipt_id":"22222222-2222-4222-8222-222222222222",
  "message_id":"D0123456789abcdef0123456789abcdef",
  "source_bank":"BANK_A", "destination_bank":"BANK_B", "amount":250000, "currency":"VND",
  "processing_state":"ACCEPTED",
  "reason":"POSTED_LOCAL", "bank_reference":"0123456789abcdef0123456789abcdef",
  "clearing_sequence":1, "accepted_at":"2026-12-13T00:00:01Z",
  "created_at":"2026-12-13T00:00:00Z", "mode":"LOCAL_DEMO"
}
```

Không trả số tài khoản khách hàng trong Payment. `bank_reference` liên kết bằng chứng kho ngân hàng demo.
`processing_state`: `PROCESSING`, `UNKNOWN`, `ACCEPTED`, `REJECTED`.
Payment của switching không còn `settlement_state`/`batch_id` (13/12/2026). Frontend ghép trạng thái từ settlement:
`NOT_ELIGIBLE` khi chưa ACCEPTED; `PENDING` khi ACCEPTED chưa chốt (kể cả 404 chưa nhận feed);
`BATCHED` khi kỳ CLEARED; `SETTLED_LOCAL` khi sổ giả đã commit; settlement lỗi hiển thị `UNAVAILABLE`.
Không hiển thị `ACCEPTED`, `BATCHED`, `RECEIVED` hoặc HTTP 200 thành “đã quyết toán”.

Batch mẫu:

```json
{
  "id":"33333333-3333-4333-8333-333333333333",
  "request_id":"44444444-4444-4444-8444-444444444444",
  "business_date":"2026-12-13", "cycle_number":1, "cutoff_at":"2026-12-13T03:00:00+00:00",
  "cutoff_trigger":"MANUAL", "feed_watermark":1, "currency":"VND", "state":"CLEARED",
  "positions":{"BANK_A":-250000,"BANK_B":250000},
  "obligations":{"BANK_A":{"payable":250000,"receivable":0,"net":-250000,"sent_count":1,"received_count":0},
                 "BANK_B":{"payable":0,"receivable":250000,"net":250000,"sent_count":0,"received_count":1}},
  "carry_over":{"processing":{"count":0,"amount":0},"unknown":{"count":0,"amount":0},"accepted_remaining":{"count":0,"amount":0}},
  "payment_ids":["11111111-1111-4111-8111-111111111111"],
  "transaction_count":1,"gross_amount":250000,"settlement_reference":null,"mode":"LOCAL_DEMO"
}
```

Vị thế dương = được nhận, âm = phải trả. Tổng bằng 0. Khi settle, `state=SETTLED_LOCAL`,
`settlement_reference="batch:<id>"`; Payment tự phản ánh trạng thái kỳ khi đọc.
Ngày làm việc = ngày của thời điểm chốt theo UTC+7, số phiên tăng dần trong ngày; `cutoff_trigger` MANUAL/AUTO/LEGACY.
Mỗi phiên lấy tối đa 1000 lệnh ACCEPTED trước điểm chốt theo thứ tự feed; không chỉnh sửa/xóa kỳ. `payment_ids` chỉ có ở tạo/chi tiết.
Chi tiết: [chốt phiên bù trừ](../services/settlement/handbook/modules/clearing/api-chot-phien-bu-tru.md).
Funding trả `{ "id":"UUID", "request_id":"UUID", "bank":"BANK_A", "amount":1000000, "mode":"LOCAL_DEMO" }`.
Số dư tối đa mỗi tài khoản là `9000000000000000`; tổng nhiều tài khoản có thể vượt số nguyên an toàn của JavaScript,
vì vậy không cộng tổng tiền hệ thống bằng `Number` trong frontend.

## Chống trùng, lỗi và phục hồi

- Payment nhận lại cùng receipt trả kết quả hiện tại, không gọi lại ngân hàng; cùng ngân hàng gửi/MsgId và cùng nội dung trả Payment gốc.
  Khác nội dung trả 409 `PAYMENT_IDEMPOTENCY_CONFLICT`.
- `Idempotency-Key` (là `request_id` kỳ/nạp) phải giữ nguyên khi retry. Retry kỳ trả kỳ cũ, không kéo feed lại;
  đổi ngân hàng/số tiền nạp cùng khóa trả 422 `IDEMPOTENCY_KEY_REUSED` khi bản ghi còn hạn, 409 `FUNDING_IDEMPOTENCY_CONFLICT` sau khi hết hạn.
- Reconcile chỉ có ý nghĩa với adapter demo đã triển khai chống trùng bền vững; không áp dụng cơ chế gửi lại này cho ngân hàng thật chưa có hợp đồng.
  Có thể xử lý PROCESSING còn lại sau crash. Không tự retry bằng payment_id mới.
- Timeout/5xx/response sai từ ngân hàng để lại UNKNOWN; ngân hàng có thể đã ghi tiền.
  Reconcile bằng cùng ID lấy lại bằng chứng, không phát sinh debit/credit lần hai.
- Crash sau ý định trước HTTP: PROCESSING còn bền vững; crash sau bank commit trước switching commit:
  PROCESSING/UNKNOWN còn lại, reconcile đọc lại cùng kết quả từ ngân hàng.
- Thiếu nguồn quyết toán trả 409 sau khi commit lần thử REJECTED; số dư/sổ không đổi, kỳ vẫn CLEARED. Lỗi không được lưu vào
  `idempotency_records` nên nạp thêm rồi settle lại cùng kỳ (cùng hoặc khác khóa) sẽ chạy lại và ghi thêm lần thử.
- API nghiệp vụ kiểm tra key hoặc cookie operator; tắt demo trả 503 `LOCAL_DEMO_DISABLED`, sai khóa trả 401 `ADMIN_AUTHENTICATION_FAILED`.
- 404: `RECEIPT_NOT_FOUND`, `PAYMENT_NOT_FOUND`, `BATCH_NOT_FOUND`.
- 409: `PARTICIPANT_NOT_ACTIVE`, `PAYMENT_IDEMPOTENCY_CONFLICT`, `CLEARING_FEED_CONFLICT`,
  `FUNDING_IDEMPOTENCY_CONFLICT`, `NO_ELIGIBLE_PAYMENTS`, `SETTLEMENT_FUNDS_UNAVAILABLE`, `SETTLEMENT_ORDER_BLOCKED`,
  `SETTLEMENT_BALANCE_LIMIT_EXCEEDED`, `BALANCE_LIMIT_EXCEEDED`, `NETTING_INVARIANT_FAILED`.
- 400: `IDEMPOTENCY_KEY_REQUIRED`, `IDEMPOTENCY_KEY_INVALID`.
- 422: `VALIDATION_FAILED`, `UNSUPPORTED_DEMO_PROFILE`, `IDEMPOTENCY_KEY_REUSED`.
- 503: `STORAGE_UNAVAILABLE`, `GATEWAY_UNAVAILABLE`, `PARTICIPANTS_UNAVAILABLE`,
  `UPSTREAM_NOT_CONFIGURED`; settlement thêm `SWITCHING_FEED_UNAVAILABLE`,
  `CLEARING_FEED_NOT_CONFIGURED`, `OPERATOR_SESSION_UNAVAILABLE`.

Lỗi switching: `{ "detail": { "code":"SETTLEMENT_FUNDS_UNAVAILABLE", "message":"..." } }`.
Không trả lỗi SQL/HTTP gốc. Lỗi path/method mặc định của FastAPI vẫn có thể là detail chuỗi.
Frontend phải giữ nguyên ID ý định khi lỗi mạng và tra cứu trước khi tạo lệnh mới.

## Endpoint nội bộ và môi trường

Gateway bổ sung `GET /v1/gateway/receipts/{UUID}`, cần `X-Internal-Key` khớp `NAPAS_INTERNAL_KEY`.
Trả `receipt_id`, `message_id`, `claimed_participant_id`, `verification_status`, `payload_sha256`, `payload_base64`;
không trả chữ ký đã cung cấp. Nội dung XML nhạy cảm chỉ dành cho backend có quyền, `no-store`.
401 sai khóa; 503 `INTERNAL_ACCESS_NOT_CONFIGURED`; 404 `RECEIPT_NOT_FOUND`.

Mỗi ngân hàng demo có adapter `POST /internal/switch/credits`, cần `X-Switch-Key` khớp `BANK_DEMO_SWITCH_KEY` của chính ngân hàng đó.
Bắt buộc header `Idempotency-Key` (switching dùng `uuid5("bank-credit:<payment_id>")`; cùng khóa cùng nội dung phát lại,
khác nội dung 422). Body gồm `payment_id`, `message_id`, `source_bank`, `source_number`, `destination_bank` (phải là ngân hàng này), `destination_number`,
`amount`, `currency:"VND"`, `memo`, `debtor_name`. Trả `payment_id`, `message_id`, `status:ACCEPTED|REJECTED`, `reference`, `reason`
(`CREDITED_LOCAL`, `ACCOUNT_NOT_FOUND`, `ACCOUNT_LIMIT_EXCEEDED`). Cùng payment ID hoặc cùng ngân hàng gửi/MsgId với nội dung khác trả 409;
switching giữ UNKNOWN để đối soát. Sai ngân hàng nhận trả 422.
`GET /api/transfers` của ngân hàng gửi có `payment_status:null|ACCEPTED|REJECTED` và `payment_id` sau khi reconciler chốt;
`status` cũ vẫn phản ánh gateway. `GET /api/incoming` liệt kê tiền đến của người dùng tại ngân hàng nhận.
`GET /internal/switch/ready` dùng cùng X-Switch-Key, kiểm tra schema incoming_credits/accounts; switching không phụ thuộc probe này.
Readiness không xác nhận private key signer, mọi bảng participants hay khả năng thanh toán thực tế.

| Biến switching | Giá trị / mục đích |
| --- | --- |
| `NAPAS_SWITCHING_LOCAL_DEMO_ENABLED` | `false` mặc định, phải opt-in `true` |
| `NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS` | `false` mặc định manual; true yêu cầu proof LOCAL_ED25519 (V1 hoặc V2) cho payment mới |
| `NAPAS_SWITCHING_HANDOFF_WORKER_ENABLED` | `false` mặc định; true cho phép khởi động `python worker.py` riêng khi local/signed cùng bật |
| `NAPAS_SWITCHING_ADMIN_KEY` | Khóa quản trị switching, tối thiểu 32 ký tự |
| `NAPAS_SWITCHING_GATEWAY_URL`, `NAPAS_SWITCHING_GATEWAY_KEY` | Base URL gateway, khóa khớp `NAPAS_INTERNAL_KEY` |
| `NAPAS_SWITCHING_PARTICIPANTS_URL`, `NAPAS_SWITCHING_PARTICIPANTS_LOOKUP_KEY` | Base URL participants, khóa chỉ đọc khớp `NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY` (không dùng admin key) |
| `NAPAS_SWITCHING_BANK_ENDPOINTS` | JSON mã ngân hàng → base URL adapter, ví dụ `{"BANK_A":"http://127.0.0.1:8010","BANK_B":"http://127.0.0.1:8020"}` |
| `NAPAS_SWITCHING_BANK_KEYS` | JSON mã ngân hàng → khóa riêng 32–512 ký tự, khớp `BANK_DEMO_SWITCH_KEY` của từng ngân hàng; thiếu khóa cho endpoint thì từ chối khởi động |
| `NAPAS_SWITCHING_TIMEOUT` | Mặc định 5 giây, tối đa 60, áp dụng mỗi thao tác HTTP |
| `NAPAS_SWITCHING_HOST`, `NAPAS_SWITCHING_PORT` | `127.0.0.1`, `8002` |
| `NAPAS_DATABASE_URL` | Cùng database PostgreSQL toàn cục của gateway/participants/settlement |

| `NAPAS_SWITCHING_SETTLEMENT_KEY` | Khóa riêng cho settlement kéo `GET /internal/clearing-feed` (`X-Settlement-Key`) |

Biến settlement (`NAPAS_SETTLEMENT_*`: feed key, gateway key, lookup key, operator origin, auto cut-off, auto settle) ở
[setup settlement](../services/settlement/handbook/setup.md).
Không lấy URL upstream từ request/browser. Không ghi khóa/PEM/token vào log hoặc source.
Xem [setup switching](../services/switching/handbook/setup.md).

## Transaction và giới hạn đã biết

**Đã triển khai:** schema `.06` nối `.05`, dùng một head; bảng mới không sửa receipt/thành viên cũ.
Schema `.07` nối `.06`, thêm session/bộ đếm đăng nhập operator; downgrade `.07` thu hồi mọi phiên operator.
Revision `.08` thêm bằng chứng/nonce ingress, [profile ký local](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).
`.09` thêm [outbox và worker opt-in](../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md), receipt/auth/nonce/handoff commit cùng nhau.
`.11` thêm sequence feed bù trừ cho payment ACCEPTED; `.12` chuyển kỳ/sổ sang bảng `settlement_*` của service settlement;
`.16` thêm lịch sử lần thử quyết toán `settlement_attempts` ([dữ liệu](../services/settlement/handbook/modules/settlement/du-lieu.md)).
Manual mode vẫn có thể xử lý receipt PENDING chưa ký; secured local mode bật cả gateway ký và switching require proof.
Switching mở mutation bằng khóa advisory PostgreSQL phạm vi hẹp (`begin_write`: theo lệnh, theo payment, sequence bù trừ, operator); transaction service sở hữu commit/rollback,
repository chỉ đọc/flush. HTTP nằm ngoài transaction trung tâm.
Read transaction dùng REPEATABLE READ để có snapshot nhất quán. Reconciliation tái dựng entries từ fundings/kỳ đã settle,
so vị thế kỳ với payment, so số dư tài khoản với sổ, kiểm tra mỗi kỳ SETTLED_LOCAL có đúng một lần thử SETTLED và không kỳ nào
quyết toán vượt kỳ CLEARED cũ hơn; `balanced:false` kèm issues nếu sai, không tự sửa.
Endpoint đọc toàn bộ sổ local, chưa phân trang/stream hoặc thiết kế cho dữ liệu production lớn.
Ngân hàng demo có DB riêng cho tiền giả, transaction khóa ghi riêng; không có atomic transaction xuyên HTTP.
Sổ local có cặp đối ứng funding `$FUNDING`; settlement entry theo vị thế kỳ, không ghi thêm giao dịch khách hàng.

**Chưa triển khai:** xác thực theo profile ngân hàng/NAPAS thật, real bank adapter, callback pacs.002,
broker, lịch phiên/ngày nghỉ thực tế (chốt tự động hiện chỉ theo khoảng thời gian, opt-in), hạn mức nghĩa vụ chưa quyết toán, phí/FX,
hoàn trả/đảo/tra soát theo rail thật, RTGS, settlement finality, kết nối SBV/TTLNH, rút số dư quyết toán, unwind/loại thành viên
mất khả năng thanh toán, tài sản đảm bảo, cửa sổ quyết toán, báo cáo camt, IAM quản trị và chứng nhận production.
Hai ngân hàng demo có kho riêng: ngân hàng nhận ghi có trước, ngân hàng gửi trừ sổ khi đọc status ký; giữa hai bước không có transaction chung.
Legacy unsigned không có status ký nên ngân hàng gửi giữ chỗ tới khi đối soát ngoài hệ thống.
Tư cách thành viên được kiểm tra trước khi tạo payment mới, không có khóa nguyên tử với thay đổi trạng thái participants;
reconcile dùng ý định đã phê duyệt để lấy lại kết quả. Không dùng thiết kế này để khẳng định an toàn production.

## Delivery tự động và trạng thái gửi về ngân hàng

Worker dùng gateway API nội bộ có key,
claim một receipt, lease 120 giây, retry/backoff tối đa 8 lần. FAILED giữ dữ liệu để đối soát/requeue cùng receipt/payment ID;
không coi FAILED là payment REJECTED, không giải phóng tiền UNKNOWN. DELIVERED chỉ xác nhận kết quả processing đã lưu,
không phải SETTLED_LOCAL. Browser không cần/không được gọi claim/result/retry bằng key nội bộ.

Ngân hàng gửi có `POST /v1/gateway/status`, body đúng bytes JSON `{"receipt_id":"UUID"}` được ký Ed25519,
dòng path ký `/v1/gateway/status` thay `/v1/gateway/message`, còn domain/timestamp/nonce/hash giống profile local.
Ownership kiểm tra authenticated sender, không tin body; response gồm receipt_id, delivery_state,
payment_id, processing_state, settlement_state, mode. Đây là API backend signer, không cho browser giữ PEM.
Gateway cấu hình `NAPAS_SWITCHING_URL`, dùng cặp internal key hiện có để đọc live payment qua
`GET /internal/payments/receipts/{UUID}` ở switching. Lỗi upstream 503, không suy thành “chưa thanh toán”.
Đọc [hợp đồng signed status](../services/gateway/handbook/modules/ingress/api-tra-cuu-trang-thai.md)
để biết chính xác raw JSON bytes/no-store/freshness và các lỗi; chưa có callback ISO hoặc push UI.
