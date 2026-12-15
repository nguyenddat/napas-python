# Bàn giao receipt ký local tự động

**Đã triển khai, cập nhật 14/12/2026.** Chỉ profile LOCAL_ED25519 (receipt V1 hoặc V2), PostgreSQL local và kho tiền giả.
Outbox là bảng việc cần bàn giao; worker là tiến trình riêng đọc việc và gọi nghiệp vụ payment hiện có.
Không cần broker hoặc dependency mới. Bù trừ/nạp/quyết toán vẫn do operator thực hiện thủ công.

## Transaction và dữ liệu

Revision `.09` nối `.08`, thêm `ingress_handoffs`: receipt FK unique, state, attempts 0..8,
available_at UTC, lease_token UUID, lease_expires_at UTC, last_error, payment_id và processing_state.
Receipt, authorization, nonce và handoff mới commit **cùng transaction** sau xác thực.
Retry cùng receipt không tạo việc mới. Rollback không để lại receipt/proof/nonce/handoff riêng lẻ.
Migration chỉ backfill receipt đã có authorization ký local, không đưa receipt legacy vào backlog.
Downgrade `.09` xóa outbox, giữ receipt/proof/nonce; có thể mất tiến độ/lease delivery, không chạy trên DB đang dùng để thử.
Upgrade lại tái dựng backlog từ proof; payment/bank idempotency vẫn phải giữ nguyên dữ liệu cũ.

## API nội bộ gateway

Tất cả endpoint cần `X-Internal-Key` khớp `NAPAS_INTERNAL_KEY`; chỉ backend, không expose proxy browser.
Thiếu config 503, sai key 401; storage lỗi 503. POST thành công 200.
Mọi POST bắt buộc `Idempotency-Key` (thiếu/sai 400; cùng khóa khác nội dung 422), principal `switching.worker`;
kết quả được lưu cùng transaction với thay đổi outbox, gửi lại cùng khóa nhận đúng kết quả kèm `Idempotent-Replayed: true`.
Worker dùng khóa ngẫu nhiên mới cho mỗi lần claim (gửi lại cùng khóa nhận đúng lease đã cấp, không giữ thêm việc; claim
không có việc thì không lưu) và khóa `uuid5("handoff-result:<lease_token>")` cho ack vì một lease chỉ có một kết quả.
Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

| Endpoint | Nội dung |
| --- | --- |
| `POST /v1/gateway/handoffs/claim` | Không body; trả một việc có receipt_id/lease_token/attempts/... hoặc null nếu chưa có việc |
| `GET /v1/gateway/handoffs/{receipt_id}` | Trạng thái delivery, attempts, lịch, lỗi gần nhất và payment ID nếu đã biết |
| `POST /v1/gateway/handoffs/{receipt_id}/result` | Ghi kết quả với token đúng lease |
| `POST /v1/gateway/handoffs/{receipt_id}/retry` | Không body; chỉ FAILED mới được requeue sau đối soát, giữ receipt/payment ID |

Result mẫu:

```json
{
  "lease_token":"11111111-1111-4111-8111-111111111111",
  "delivery_state":"DELIVERED",
  "payment_id":"22222222-2222-4222-8222-222222222222",
  "processing_state":"ACCEPTED",
  "reason":"PAYMENT_ACCEPTED"
}
```

`delivery_state` request: DELIVERED/RETRY/FAILED. DELIVERED cần payment UUID và processing ACCEPTED/REJECTED;
RETRY có thể mang PROCESSING/UNKNOWN hoặc chưa biết payment; reason là code uppercase/underscore tối đa 64 ký tự.
API không cho thay payment ID đã biết, không xóa ID khi lần thử sau chưa lấy được kết quả.
DELIVERED là đã ghi nhận kết quả xử lý payment, **không phải settlement**.

## Lease, cạnh tranh và phục hồi

1. Gateway khóa dòng bằng `FOR UPDATE SKIP LOCKED` (dòng worker khác đang giữ bị bỏ qua, nhiều worker claim song song), claim một việc PENDING đến hạn hoặc LEASED hết hạn.
   Lease 120 giây, token mới mỗi claim, tăng attempts bền vững, commit trước response/HTTP xử lý.
2. Switching worker đọc receipt qua HTTP/profile ký nếu payment chưa có, tạo ý định và dùng adapter hiện có.
   Nếu receipt đã có payment PROCESSING/UNKNOWN, reconcile cùng payment ID; không tạo ý định khác.
3. ACCEPTED/REJECTED có bằng chứng thì ack DELIVERED. UNKNOWN/PROCESSING/lỗi tạm gửi RETRY.
   Lỗi 400/404/422 khi xử lý ghi FAILED để vận hành kiểm tra; lỗi 409/503 được thử lại.
4. RETRY đặt available_at = hiện tại + min(2^attempts,300) giây. Tối đa 8 claim tự động;
   hết lượt hoặc lease cuối hết hạn chuyển FAILED và giữ dữ liệu để đối soát.
5. Result token sai/hết hạn hoặc thuộc claim cũ trả 409 HANDOFF_LEASE_LOST, không ghi đè worker mới.
   Ack DELIVERED lặp cùng token/payment/bằng chứng trả kết quả cũ. Payment ID khác trả 409 HANDOFF_PAYMENT_CONFLICT.
6. Requeue chỉ FAILED, đặt attempts=0/lịch hiện tại, giữ receipt/payment ID. Không gọi ngân hàng hoặc giải phóng tiền ở bước này.

FAILED là **lỗi bàn giao**, không xác nhận payment REJECTED, không xác nhận chưa ghi nợ, không bỏ hold.
Bank có thể đã commit; luôn tra cứu payment và execution trước khi vận hành requeue.
Không giữ transaction DB khi gọi HTTP. Crash trước/giữa HTTP để lại lease/ý định có thể phục hồi;
crash sau bank commit hoặc mất ack được xử lý bằng cùng ID và chống trùng ngân hàng demo.
Không khẳng định exactly-once transport; tác động tiền được chống trùng bền vững trong adapter giả.

Worker chạy tối đa một claim mỗi vòng, chờ một giây trước poll kế tiếp; lỗi HTTP không in URL/key.
SIGINT/SIGTERM yêu cầu dừng sau thao tác hiện tại; kill đột ngột để lease hết hạn rồi worker khác xử lý.
Timeout upstream cấu hình quá dài có thể vượt lease: fencing vẫn bảo vệ ack và adapter vẫn chống trùng tiền;
local nên giữ timeout mặc định 5 giây. Chưa có lease renewal, lịch tự động hoặc vận hành HA production.

## Chạy và đối soát

Bật gateway `NAPAS_LOCAL_SIGNED_INGRESS=true`, kết nối participants/khóa nội bộ như
[profile ký](profile-local-ed25519.md). Switching cần:

```text
NAPAS_SWITCHING_LOCAL_DEMO_ENABLED=true
NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS=true
NAPAS_SWITCHING_HANDOFF_WORKER_ENABLED=true
```

Gateway/switching dùng cùng DB toàn cục đã có `.09`, khóa cặp gateway đúng và adapter demo đang chạy.
HTTP app switching không tự tạo worker. Chạy terminal riêng:

```powershell
uv run --locked --directory services/switching python worker.py
```

`/ready` gateway chỉ kiểm tra cấu hình và bảng receipt/auth/nonce/handoff; `/ready/dependencies` thêm tra cứu participants.
Switching tương tự: `/ready` chỉ bảng và quyền local, `/ready/dependencies` thêm gateway/participants qua key.
Worker claim liên tục khi còn việc, chỉ chờ `NAPAS_SWITCHING_HANDOFF_WORKER_IDLE_SECONDS` (mặc định 1 giây) khi outbox rỗng hoặc lỗi;
có thể chạy nhiều bản song song (Kubernetes dùng KEDA theo backlog). Trong một tiến trình, `NAPAS_SWITCHING_HANDOFF_WORKER_CONCURRENCY`
(mặc định 1, tối đa 16; Kubernetes đặt 8) là số luồng claim song song: mỗi luồng giữ lease riêng, SKIP LOCKED bảo đảm không trùng receipt;
SIGTERM chỉ ngừng claim mới, việc đang chạy được ack rồi mới thoát. Số luồng không vượt pool DB mỗi tiến trình.
Readiness không chứng minh worker đang chạy, hàng đợi không tồn hoặc đủ nguồn settlement.
Tra cứu outbox theo receipt ID bằng API key nội bộ, tra cứu payment qua operator API;
nếu FAILED, kiểm tra last_error/payment/adapter, sửa nguyên nhân rồi POST retry cùng receipt.

## Kiểm chứng

`test_handoffs.py`: một claim khi đồng thời, stale token sau hết lease, backoff/exhaustion/requeue,
auth API và yêu cầu bằng chứng ack; `test_local_auth.py`: rollback nguyên tử cả bốn bảng.
`test_payments.py`: ack mất sau payment commit, worker mới giữ cùng ID; UNKNOWN retry dùng cùng ID.
Migration tests: `.09` backfill chỉ signed, downgrade bảo toàn receipt/proof, single head và ORM parity.

```powershell
uv run --locked --directory services/switching python tests/integration_local.py --signed --automatic --response-loss
```

Integration đã chạy HTTP thật: proxy **chỉ trong test** cho bank commit rồi bỏ response, worker đầu để UNKNOWN,
tiến trình mới lấy lại kết quả cùng payment ID, hai lần claim nhưng một execution và một debit/credit.
Không có fault route trong sản phẩm. Xem [setup đầy đủ](../../../../switching/handbook/setup.md).
