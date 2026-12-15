# Module settlement (luồng 4 — quyết toán, đã duyệt gate)

**Đã triển khai, cập nhật 15/12/2026; người dùng đã duyệt gate luồng 4 ngày 15/12/2026.** Code chuyển từ switching sang service
settlement ngày 13/12/2026 (bảng `settlement_*`). Ngày 15/12/2026 bổ sung quyết toán FIFO, lịch sử lần thử, worker tự động opt-in
và ghi người thao tác vào cột audit. Mọi kết quả chỉ là sổ giả `LOCAL_DEMO`, không phải RTGS hay finality pháp lý.

- [Luồng API quyết toán](api-quyet-toan.md) — đầu vào/đầu ra, lỗi, ranh giới transaction, worker.
- [Sequence quyết toán](sequence-quyet-toan.puml) · [SVG](sequence-quyet-toan.svg).
- [Dữ liệu và revision `a10d00000016`](du-lieu.md).
- Luồng trước: [chốt phiên bù trừ](../clearing/api-chot-phien-bu-tru.md) tạo kỳ `CLEARED` làm đầu vào cho module này.

## Endpoint (quyền operator)

Quyền: cookie phiên operator do switching cấp (settlement xác minh qua `GET /v1/operator/me`, mutation cần `Origin` đúng
`NAPAS_SETTLEMENT_OPERATOR_ORIGIN`) hoặc `X-Admin-Key` của settlement. Frontend chỉ gọi qua proxy `/api/operator/...`.

| Endpoint | Hành vi hiện tại |
| --- | --- |
| `POST /v1/clearing/batches/{id}/settle-local` | Bắt buộc `Idempotency-Key`; khóa ghi `settlement`, chỉ kỳ CLEARED cũ nhất được quyết toán (FIFO), kiểm tra nguồn mọi ngân hàng; đủ nguồn thì ghi sổ `batch:<id>`, lần thử `SETTLED`, kỳ thành `SETTLED_LOCAL`; thiếu nguồn ghi lần thử `REJECTED` rồi trả 409 kèm thiếu hụt |
| `POST /v1/settlement/fundings` | Body `{bank, amount}`, `Idempotency-Key` làm `request_id` (body có `request_id` bị 422); kiểm tra thành viên ACTIVE qua participants, cộng tài khoản và ghi đối ứng `$FUNDING`; cùng `request_id` khác nội dung 409 |
| `GET /v1/settlement/queue?limit=1..100` | Hàng đợi FIFO các kỳ CLEARED (mặc định 20), tổng số kỳ chờ và lần thử gần nhất của kỳ đứng đầu |
| `GET /v1/settlement/attempts?batch_id=&limit=&offset=` | Lịch sử lần thử, mới nhất trước; lọc theo kỳ nếu có `batch_id` |
| `GET /v1/settlement/accounts`, `GET /v1/settlement/entries` | Số dư tài khoản quyết toán giả và sổ bút toán |
| `GET /v1/settlement/reconciliation` | Đối soát chỉ đọc: bút toán, số dư, vị thế kỳ, lần thử và thứ tự FIFO; không tự sửa |

## Quyết định người dùng (15/12/2026)

1. **FIFO bắt buộc:** chỉ kỳ `CLEARED` cũ nhất theo (`business_date`, `cycle_number`) được quyết toán; kỳ sau trả 409
   `SETTLEMENT_ORDER_BLOCKED` kèm `blocking_batch`, không ghi lần thử.
2. **Lưu lịch sử lần thử:** bảng `settlement_attempts` (kết quả `SETTLED`/`REJECTED`, nguồn kích hoạt `MANUAL`/`AUTO`/`LEGACY`,
   lý do, danh sách thiếu hụt, người thao tác). Lần bị từ chối được commit trước khi trả 409; kỳ vẫn `CLEARED`, không có bút toán.
   Mỗi kỳ tối đa một lần `SETTLED` (unique index một phần).
3. **Worker tự động opt-in:** [`settlement_worker.py`](../../../../../../services/settlement/settlement_worker.py) xả hàng đợi FIFO mỗi chu kỳ
   tới khi hết kỳ hoặc kỳ đầu bị từ chối. Nhiều bản chạy song song an toàn nhờ khóa ghi `settlement` và kiểm tra trạng thái kỳ.

## Người thao tác và audit

`require_operator` trả định danh ghi vào `created_by`/`updated_by` của lần thử, bút toán và tài khoản:
`operator:<username>` (username lấy từ `GET /v1/operator/me` của switching) hoặc `admin-key` khi dùng `X-Admin-Key`.
Worker ghi `settlement.auto-settle-worker`; bản ghi bù của migration ghi `migration:a10d00000016`.
Phạm vi `Idempotency-Key` vẫn dùng chung principal vai trò `settlement.operator`, không theo từng tài khoản operator.

## Idempotency-Key

Hai endpoint ghi dùng `run_staged` với scope `settlement:settle-local` / `settlement:funding`, principal `settlement.operator`:
thiếu/sai khóa 400, cùng khóa khác body 422, đã lưu thì phát lại kèm `Idempotent-Replayed: true`. Lỗi (kể cả 409 thiếu nguồn)
**không** được lưu, nên gửi lại cùng khóa sau khi nạp thêm sẽ chạy lại quyết toán và ghi thêm một lần thử. Kỳ đã `SETTLED_LOCAL`
trả lại kết quả cũ cho mọi khóa, không ghi sổ lần hai. Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

## Giới hạn (chưa triển khai)

- Không có RTGS, finality pháp lý hay kết nối thật tới SBV/hệ thống TTLNH; `SETTLED_LOCAL` chỉ xác nhận sổ giả local.
- Chưa có rút số dư quyết toán, unwind/loại thành viên mất khả năng thanh toán, tài sản đảm bảo/hạn mức,
  cửa sổ quyết toán/lịch ngày làm việc, báo cáo camt.
- Kỳ thiếu nguồn chặn toàn bộ hàng đợi tới khi operator nạp thêm; không có cơ chế bỏ qua kỳ.
- Nạp tiền là nguồn giả `$FUNDING`, không phản ánh tiền thật.
