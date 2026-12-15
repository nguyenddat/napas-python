# Dữ liệu clearing

**Đã triển khai, 13/12/2026:** revision `a10d00000012` (settlement/clearing) nối `a10d00000011`.

| Bảng | Nội dung và ràng buộc |
| --- | --- |
| `settlement_clearing_items` | Bản sao giao dịch ACCEPTED nhận từ feed: `sequence` unique, `payment_id` unique, receipt, MsgId, ngân hàng gửi/nhận, số tiền nguyên VND 1..999999999999, `accepted_at`, FK `batch_id` (NULL = chờ phiên) |
| `settlement_clearing_batches` | `request_id` unique, `business_date` + `cycle_number` unique, `cutoff_at`, `cutoff_trigger` MANUAL/AUTO/LEGACY, `feed_watermark`, `transaction_count`/`gross_amount` > 0, `positions` (ròng), `obligations` (phải trả/phải nhận/ròng/số lệnh từng ngân hàng), `carry_over` (PROCESSING/UNKNOWN/ACCEPTED còn lại), `state` CLEARED/SETTLED_LOCAL |

`request_id` của kỳ thủ công lấy từ header `Idempotency-Key` (từ 15/12/2026), của kỳ tự động là `uuid5(interval, slot)`;
bảng `idempotency_records` dùng chung được mô tả ở [Idempotency-Key](../../../../../handbook/idempotency.md).

Revision `a10d00000016` (15/12/2026) thêm `settlement_attempts` có FK `batch_id` tới kỳ; xem
[dữ liệu module settlement](../settlement/du-lieu.md).

Item là bản sao bất biến để kỳ có chi tiết giao dịch mà không đọc bảng switching. Nhận lại bản ghi có cùng `payment_id`/`sequence`
nhưng khác nội dung trả 409 `CLEARING_FEED_CONFLICT`. Không có API sửa/xóa kỳ hoặc item.

Migration `.12` chuyển dữ liệu cũ của switching sang settlement:

- Kỳ cũ thành `cutoff_trigger=LEGACY`, `cutoff_at=created_at`, số phiên theo thứ tự tạo trong cùng `business_date`,
  nghĩa vụ/tổng tính lại từ payment của kỳ; `carry_over=NULL` (kỳ cũ không ghi nhận chuyển kỳ).
- Payment ACCEPTED (đã có sequence từ `.11`) thành item, giữ liên kết kỳ; tài khoản, nạp tiền và bút toán sổ giữ nguyên ID.
- Xóa `switch_payments.batch_id` và các bảng `switch_clearing_batches/settlement_accounts/fundings/ledger_entries`.
- Câu lệnh dùng hàm JSON của PostgreSQL (`json_object_agg`/`json_build_object`) vì database toàn cục chỉ hỗ trợ PostgreSQL.

Downgrade `.12` dựng lại bảng switching, chép kỳ/sổ về và gán lại `batch_id`; các cột phiên/nghĩa vụ mất.
Item đã nhận nhưng chưa vào kỳ chỉ tồn tại ở settlement và bị xóa khi downgrade (switching vẫn còn payment gốc).
Kiểm thử: `database/tests/test_migrations.py::test_settlement_split_moves_legacy_clearing_and_ledger_data`.
