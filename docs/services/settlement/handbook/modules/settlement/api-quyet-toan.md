# Quyết toán kỳ bù trừ (LOCAL_DEMO)

## Thông tin chung

- **Tên luồng:** quyết toán vị thế ròng của kỳ bù trừ trên sổ giả local (luồng 4).
- **Module sở hữu:** settlement `settlement` (đọc/cập nhật kỳ của module `clearing` cùng service qua repository).
- **Trạng thái:** **đã triển khai** 15/12/2026, LOCAL_DEMO; **người dùng đã duyệt gate luồng 4** ngày 15/12/2026.
- **Ngày cập nhật:** 15/12/2026 (FIFO bắt buộc, lịch sử lần thử, worker tự động opt-in, actor audit).
- **Tác nhân và mục đích:** operator NAPAS (thủ công qua frontend `/operator` hoặc `X-Admin-Key`) hoặc `settlement_worker.py`
  (tự động, opt-in) chuyển kỳ `CLEARED` sang `SETTLED_LOCAL`: cộng/trừ vị thế ròng vào tài khoản quyết toán giả của từng ngân hàng.
  Operator nạp tiền giả để ngân hàng phải trả ròng có đủ nguồn, xem hàng đợi, lịch sử lần thử và đối soát sổ.
- **Endpoint:** `POST /v1/clearing/batches/{id}/settle-local`, `POST /v1/settlement/fundings`,
  `GET /v1/settlement/queue`, `GET /v1/settlement/attempts`, `GET /v1/settlement/accounts`, `GET /v1/settlement/entries`,
  `GET /v1/settlement/reconciliation`.
- **Mã nguồn liên quan:** [route](../../../../../../services/settlement/modules/settlement/routes/settlement.py),
  [service](../../../../../../services/settlement/modules/settlement/services/settlement.py),
  [repository](../../../../../../services/settlement/modules/settlement/repositories/settlement.py),
  [model](../../../../../../services/settlement/modules/settlement/models/settlement.py),
  [hàng đợi FIFO](../../../../../../services/settlement/modules/clearing/repositories/clearing.py),
  [xác thực operator](../../../../../../services/settlement/core/security.py),
  [worker](../../../../../../services/settlement/settlement_worker.py),
  [proxy frontend](../../../../../../frontend/app/api/operator/[...path]/route.ts),
  [giao diện](../../../../../../frontend/components/settlement.tsx).

## Thông lệ áp dụng

Bù trừ trả sau (DNS) quyết toán các kỳ theo thứ tự đã chốt: kỳ trước chưa quyết toán thì kỳ sau phải chờ, vì vị thế của kỳ sau
được tính trên giả định kỳ trước đã hoàn tất. Ngân hàng phải trả ròng cần đủ số dư tại tài khoản quyết toán; thiếu thì cả kỳ
không quyết toán (không quyết toán một phần). Dự án áp dụng trên sổ giả local; lịch/cửa sổ quyết toán thật của NAPAS/SBV **chưa quyết định**.

## Đầu vào và điều kiện gọi

**Xác thực (mọi endpoint):** `NAPAS_SETTLEMENT_LOCAL_DEMO_ENABLED=true`, sau đó một trong hai:

- `X-Admin-Key` khớp `NAPAS_SETTLEMENT_ADMIN_KEY` → actor `admin-key`. Gửi key sai không fallback sang cookie.
- Cookie `napas_operator_session`: settlement gọi `GET /v1/operator/me` của switching; chỉ nhận `role=LOCAL_OPERATOR`
  và `username` 1..55 ký tự → actor `operator:<username>`. Mutation (POST) bằng cookie cần `Origin` đúng
  `NAPAS_SETTLEMENT_OPERATOR_ORIGIN` và không có `Sec-Fetch-Site: cross-site`.

**`POST /v1/clearing/batches/{id}/settle-local`:** `id` là UUID kỳ; không body. Header `Idempotency-Key` (UUID chữ thường) bắt buộc.

**`POST /v1/settlement/fundings`:** body `{"bank":"BANK_A","amount":1000000}` (mã ngân hàng `^[A-Z0-9][A-Z0-9_-]{0,63}$`,
số nguyên VND 1..999999999999, không nhận trường khác); `Idempotency-Key` đồng thời là `request_id` bền vững của lần nạp.

**`GET /v1/settlement/queue?limit=20`:** `limit` 1..100. **`GET /v1/settlement/attempts?batch_id=&limit=50&offset=0`:**
`batch_id` UUID tùy chọn, `limit` 1..100, `offset` ≥ 0. `GET /v1/settlement/entries` cùng phân trang.

Qua frontend: proxy [`/api/operator/[...path]`](../../../../../../frontend/app/api/operator/[...path]/route.ts) chỉ allowlist
`GET settlement/(accounts|entries|reconciliation|queue|attempts)` và `POST clearing/batches/{uuid}/settle-local`, `POST settlement/fundings`;
chỉ chuyển `limit`, `offset` và `batch_id` (chỉ với `settlement/attempts`, phải là UUID, sai thì 400 trước khi gọi backend).

## Đầu ra

`settle-local` thành công (HTTP 200) trả Batch như [chốt phiên](../clearing/api-chot-phien-bu-tru.md#đầu-ra) với
`state="SETTLED_LOCAL"`, `settlement_reference="batch:<id>"`. Từ chối (HTTP 409):

```json
{"detail":{"code":"SETTLEMENT_FUNDS_UNAVAILABLE","message":"Nguồn quyết toán local không đủ; kỳ vẫn CLEARED, bổ sung nguồn rồi thử lại.",
  "batch_id":"UUID","attempt_id":"UUID",
  "shortfalls":[{"bank":"BANK_A","required":100,"available":60,"shortfall":40}]}}
```

`SETTLEMENT_BALANCE_LIMIT_EXCEEDED` và `NETTING_INVARIANT_FAILED` có cùng dạng với `shortfalls=[]`.
`SETTLEMENT_ORDER_BLOCKED` trả `blocking_batch` (`id`, `business_date`, `cycle_number`, `cutoff_at`, `transaction_count`,
`gross_amount`, `positions` của kỳ CLEARED cũ nhất), không có `attempt_id`.

`GET /v1/settlement/queue`:

```json
{"size":2,
 "batches":[{"id":"UUID","business_date":"2026-12-15","cycle_number":1,"cutoff_at":"2026-12-15T02:00:00+00:00",
             "transaction_count":3,"gross_amount":190,"positions":{"BANK_A":-50,"BANK_B":50}}],
 "head_last_attempt":{"id":"UUID","batch_id":"UUID","trigger":"AUTO","outcome":"REJECTED","reason":"SETTLEMENT_FUNDS_UNAVAILABLE",
   "shortfalls":[{"bank":"BANK_A","required":50,"available":0,"shortfall":50}],
   "actor":"settlement.auto-settle-worker","attempted_at":"2026-12-15T02:01:00+00:00"},
 "mode":"LOCAL_DEMO"}
```

`GET /v1/settlement/attempts` trả mảng Attempt cùng dạng `head_last_attempt`, mới nhất trước. `trigger`: `MANUAL` (API),
`AUTO` (worker), `LEGACY` (bản bù của migration cho kỳ đã quyết toán trước 15/12/2026).

`POST /v1/settlement/fundings` trả `{"id","request_id","bank","amount","mode":"LOCAL_DEMO"}`.
`GET /v1/settlement/reconciliation` trả `{"balanced","issues","checked_entries","checked_accounts","checked_attempts","mode"}`.

`SETTLED_LOCAL` chỉ xác nhận sổ giả local đã commit; không phải chuyển tiền thật, không có finality pháp lý.

## Luồng xử lý

Quyết toán thủ công (`settle-local`):

0. Xác thực: `X-Admin-Key` hoặc cookie (kiểm tra Origin, rồi `GET /v1/operator/me` ở switching) → actor.
1. `run_staged` bước 1: transaction riêng tra `idempotency_records` (scope `settlement:settle-local`, principal `settlement.operator`);
   đã lưu thì phát lại kèm `Idempotent-Replayed: true`, cùng khóa khác dấu vân tay thì 422.
2. Transaction ghi với `pg_advisory_xact_lock` phạm vi `settlement` (cùng khóa với chốt phiên, nạp tiền và worker):
   1. Đọc kỳ; không có thì 404. Kỳ đã `SETTLED_LOCAL` thì trả kết quả cũ (không kiểm tra FIFO, không ghi gì).
   2. FIFO: lấy kỳ `CLEARED` đứng đầu theo (`business_date`, `cycle_number`); khác kỳ yêu cầu thì 409 `SETTLEMENT_ORDER_BLOCKED`, rollback.
   3. Đọc số dư các ngân hàng có vị thế (chưa có tài khoản tính 0); kiểm tra tổng vị thế = 0, số dư + vị thế ≥ 0, ≤ 9e15.
   4. Đủ điều kiện: cập nhật số dư, ghi bút toán `batch:<id>` cho vị thế khác 0, lần thử `SETTLED`, kỳ `SETTLED_LOCAL`; commit.
   5. Bị từ chối: ghi lần thử `REJECTED` (lý do, thiếu hụt, actor) rồi commit; số dư/sổ/kỳ không đổi.
3. Bị từ chối: trả 409 **sau** commit để lần thử không bị rollback. Lỗi không được lưu vào `idempotency_records`.
4. Thành công: `run_staged` bước 3 lưu kết quả trong transaction riêng; yêu cầu đồng thời cùng khóa lưu trước thì trả bản đã lưu.

Quyết toán tự động (`settlement_worker.py`, opt-in):

1. Mỗi chu kỳ (`NAPAS_SETTLEMENT_AUTO_SETTLE_INTERVAL`, mặc định 60 giây, tối thiểu 5) đọc kỳ đứng đầu hàng đợi trong transaction đọc.
2. Gọi trực tiếp `settle(head, "settlement.auto-settle-worker", trigger="AUTO")` trong tiến trình (không qua HTTP, không có
   Idempotency-Key); lặp tối đa 100 kỳ mỗi chu kỳ.
3. Dừng lượt khi hàng đợi rỗng hoặc kỳ đầu bị 409 (`SETTLEMENT_FUNDS_UNAVAILABLE`, `SETTLEMENT_BALANCE_LIMIT_EXCEEDED`,
   `NETTING_INVARIANT_FAILED`, `SETTLEMENT_ORDER_BLOCKED`); không thử kỳ sau.
4. Worker không ghi lần thử `REJECTED` mới nếu lý do và danh sách thiếu hụt trùng lần thử gần nhất của kỳ (409 trả `attempt_id` của lần đó);
   khi thiếu hụt đổi (ví dụ đã nạp thêm một phần) thì ghi lần thử mới. Thủ công (`MANUAL`) luôn ghi.
5. Lỗi khác (database, 404…) chỉ ghi log; kỳ vẫn `CLEARED`, chu kỳ sau thử lại. SIGINT/SIGTERM dừng sau chu kỳ hiện tại.

Nạp tiền (`fundings`): `run_staged` tra khóa → transaction đọc tìm `request_id` (đã có và khớp thì trả lại, không gọi participants) →
tra participants `GET /internal/v1/participants/{bank}` bằng `X-Settlement-Key` (phải ACTIVE) → transaction ghi khóa `settlement`:
kiểm tra lại `request_id`, giới hạn số dư, ghi `settlement_fundings`, cộng tài khoản, hai bút toán `funding:<id>` (ngân hàng, `$FUNDING`) → lưu kết quả.

Đối soát (`reconciliation`, một snapshot REPEATABLE READ, chỉ đọc):

1. Dựng bút toán mong đợi từ `settlement_fundings` và kỳ `SETTLED_LOCAL`; tính lại vị thế/nghĩa vụ/tổng từ item của mọi kỳ
   (`BATCH_POSITION_MISMATCH:<id>`); so với sổ (`LEDGER_ENTRIES_MISMATCH`).
2. Cộng sổ theo ngân hàng (trừ `$FUNDING`) so với số dư tài khoản (`ACCOUNT_BALANCE_MISMATCH`).
3. Mỗi kỳ `SETTLED_LOCAL` có đúng một lần thử `SETTLED`, kỳ `CLEARED` không có (`SETTLEMENT_ATTEMPT_MISMATCH:<id>`);
   lần thử `SETTLED` không phải `LEGACY` của kỳ xếp sau một kỳ còn `CLEARED` là vi phạm FIFO (`SETTLEMENT_ORDER_VIOLATION:<id>`).

## Biểu đồ tuần tự (PlantUML)

[Nguồn](sequence-quyet-toan.puml) · [SVG](sequence-quyet-toan.svg) — gồm quyết toán thủ công qua proxy, các nhánh
`SETTLED`/`REJECTED`/`ORDER_BLOCKED`, và vòng lặp worker tự động.

## Transaction và tính nhất quán

| Bước | Transaction | Ghi chú |
| --- | --- | --- |
| Xác minh phiên operator | Không có (HTTP tới switching) | Trước mọi truy cập DB |
| Tra `Idempotency-Key` | Riêng, khóa tư vấn `idempotency:settlement:settle-local:settlement.operator:<key>` | Đọc |
| Quyết toán | Ghi, `pg_advisory_xact_lock('settlement')` là lệnh đầu tiên | Kiểm tra trạng thái, FIFO, nguồn và ghi cùng một transaction |
| Lưu kết quả idempotency | Riêng | Chỉ khi thành công; bên lưu trước thắng |

- Khóa `settlement` tuần tự hóa mọi ghi của service (chốt phiên, nạp tiền, quyết toán thủ công/tự động). Sau khi có khóa,
  READ COMMITTED cho thấy dữ liệu bên giữ khóa trước đã commit, nên số dư và trạng thái kỳ đọc được là mới nhất.
- Yêu cầu song song cùng kỳ (nhiều operator, nhiều bản worker, khóa khác nhau): bên đầu ghi sổ, các bên sau thấy `SETTLED_LOCAL`
  và trả kết quả cũ; sổ chỉ ghi một lần (kiểm thử 6 luồng song song). Unique index một phần `uq_settlement_attempt_settled`
  và unique `(reference, bank)` của bút toán là lớp chặn cuối.
- Lần thử `REJECTED` là dữ liệu bền vững duy nhất của nhánh từ chối; được commit trước khi trả 409.
- Kỳ bị chặn FIFO rollback hoàn toàn: không có lần thử.
- Không có transaction chung với switching/participants; số dư chỉ thay đổi trong database toàn cục dưới khóa `settlement`.

## Các trường hợp lỗi

| Tình huống | Kết quả trả về | Trạng thái dữ liệu | Hành động tiếp theo |
| --- | --- | --- | --- |
| Tắt demo | 503 `LOCAL_DEMO_DISABLED` | Không đổi | Bật cấu hình |
| Không có cookie/khóa, khóa sai, phiên hết hạn | 401 `ADMIN_AUTHENTICATION_FAILED` | Không đổi | Đăng nhập lại |
| Mutation bằng cookie sai Origin | 403 `ORIGIN_REJECTED` | Không đổi | Gọi từ origin vận hành |
| Switching không xác minh được phiên | 503 `OPERATOR_SESSION_UNAVAILABLE` | Không đổi | Thử lại |
| Thiếu/sai `Idempotency-Key` | 400 `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` | Không đổi | Gửi UUID chữ thường |
| Cùng khóa, body khác | 422 `IDEMPOTENCY_KEY_REUSED` | Không đổi | Dùng khóa mới |
| Path/query/body sai kiểu | 422 `VALIDATION_FAILED` | Không đổi | Sửa đầu vào |
| Kỳ không tồn tại | 404 `BATCH_NOT_FOUND` | Rollback | Kiểm tra ID |
| Kỳ không đứng đầu hàng đợi | 409 `SETTLEMENT_ORDER_BLOCKED` + `blocking_batch` | Rollback, không ghi lần thử | Quyết toán kỳ cũ hơn trước |
| Ngân hàng phải trả thiếu nguồn | 409 `SETTLEMENT_FUNDS_UNAVAILABLE` + `batch_id`, `attempt_id`, `shortfalls` | Lần thử `REJECTED` đã commit; kỳ `CLEARED`, số dư/sổ không đổi | Nạp thêm rồi thử lại (cùng hoặc khác khóa) |
| Số dư sau quyết toán vượt 9e15 | 409 `SETTLEMENT_BALANCE_LIMIT_EXCEEDED` | Như trên | Đối soát |
| Tổng vị thế kỳ khác 0 | 409 `NETTING_INVARIANT_FAILED` | Như trên | Đối soát, không quyết toán |
| Nạp: thành viên không ACTIVE hoặc chưa đăng ký (participants trả 404) | 409 `PARTICIPANT_NOT_ACTIVE` | Không đổi | Kích hoạt thành viên |
| Nạp: participants lỗi/không phản hồi/thiếu lookup key | 503 `PARTICIPANTS_UNAVAILABLE` | Không đổi | Thử lại cùng khóa |
| Nạp: vượt giới hạn số dư | 409 `BALANCE_LIMIT_EXCEEDED` | Rollback | Giảm số tiền |
| Nạp: `request_id` đã dùng với nội dung khác (bản ghi idempotency đã hết hạn) | 409 `FUNDING_IDEMPOTENCY_CONFLICT` | Không đổi | Dùng khóa mới |
| Lỗi kho | 503 `STORAGE_UNAVAILABLE` | Rollback | Thử lại cùng khóa |
| Proxy: path ngoài allowlist / `batch_id` sai / mất kết nối settlement | 404 / 400 / 502 | Không đổi | Sửa yêu cầu hoặc thử lại |

Mất phản hồi sau khi quyết toán đã commit: gửi lại cùng khóa nhận kết quả đã lưu, hoặc nếu chưa kịp lưu thì kỳ đã `SETTLED_LOCAL`
nên trả lại kỳ, không ghi sổ lần hai. Frontend giữ khóa theo thao tác tới khi nhận trạng thái < 500.

## Quyết định thiết kế và giới hạn

- FIFO, lịch sử lần thử và worker opt-in là quyết định của người dùng ngày 15/12/2026.
- Kỳ thiếu nguồn chặn toàn bộ hàng đợi; không có bỏ qua kỳ, unwind hoặc loại thành viên mất khả năng thanh toán.
- Thiếu hụt được tính trên số dư tại thời điểm khóa; không có hạn mức tín dụng nội ngày, tài sản đảm bảo hay quyết toán một phần.
- Kiểm tra `SETTLEMENT_ORDER_VIOLATION` bỏ qua lần thử `LEGACY` vì kỳ quyết toán trước revision `.16` không bị ràng buộc FIFO.
- Không phải RTGS; không kết nối SBV/TTLNH; chưa có rút số dư, cửa sổ quyết toán/lịch ngày làm việc, báo cáo camt.
- Đối soát đọc toàn bộ bảng, chưa phân trang hay thiết kế cho dữ liệu lớn.

## Chưa quyết định

- Lịch/cửa sổ quyết toán, hành động khi thành viên không bổ sung nguồn (unwind, loại khỏi kỳ, dùng tài sản đảm bảo).
- Hình thức báo cáo quyết toán cho thành viên (camt) và kênh kết nối hệ thống thanh toán thật.

## Kiểm chứng

Kiểm thử trong [test settlement](../../../../../../services/settlement/tests/test_clearing.py) (PostgreSQL tạm qua
`NAPAS_TEST_DATABASE_URL`): `test_local_settlement_funding_and_ledger_reconciliation`, `test_settlement_is_fifo_and_records_attempts_with_operator`,
`test_reconciliation_detects_settlement_out_of_fifo_order`, `test_concurrent_settlement_writes_ledger_once`,
`test_auto_settle_worker_drains_fifo_queue_and_waits_for_funding`; migration `.16` trong
[test migration](../../../../../../database/tests/test_migrations.py). Frontend: `frontend/tests/settlement.test.mjs`,
`frontend/tests/reconciliation.test.mjs`. Kết quả chạy và gate luồng 4 ghi ở checklist nghiệp vụ, không ghi “đạt” tại đây.

Liên quan: [module settlement](README.md), [dữ liệu](du-lieu.md), [chốt phiên bù trừ](../clearing/api-chot-phien-bu-tru.md),
[Idempotency-Key](../../../../../handbook/idempotency.md).
