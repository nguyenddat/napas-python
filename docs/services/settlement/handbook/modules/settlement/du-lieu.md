# Dữ liệu module settlement

**Đã triển khai, cập nhật 15/12/2026.** Bốn bảng do module `settlement` của service settlement sở hữu, nằm trong database
toàn cục PostgreSQL. Ba bảng đầu được chuyển từ switching ở revision `a10d00000012` (xem [dữ liệu clearing](../clearing/du-lieu.md));
`settlement_attempts` thêm ở revision `a10d00000016` (head hiện tại), nối `a10d00000015`.

Mọi bảng có cột audit chung `id` (UUID), `created_at`, `updated_at`, `created_by`, `updated_by`. Actor ghi vào `created_by`/`updated_by`:
`operator:<username>` (phiên operator do switching xác minh), `admin-key`, `settlement.auto-settle-worker` hoặc `migration:a10d00000016`.

| Bảng | Nội dung và ràng buộc |
| --- | --- |
| `settlement_accounts` | Tài khoản quyết toán giả mỗi ngân hàng: `bank` unique, `balance` BIGINT VND, check `0 <= balance <= 9000000000000000`. Tạo khi nạp tiền hoặc quyết toán lần đầu |
| `settlement_fundings` | Lần nạp tiền giả: `request_id` unique (lấy từ `Idempotency-Key`), `bank`, `amount` 1..999999999999 |
| `settlement_ledger_entries` | Bút toán: `reference` (`funding:<id>` hoặc `batch:<id>`), `bank` (mã ngân hàng hoặc nguồn giả `$FUNDING`), `amount` khác 0 (âm = trừ); unique `(reference, bank)` nên mỗi kỳ chỉ ghi sổ một lần |
| `settlement_attempts` | Lịch sử lần thử quyết toán: FK `batch_id` → `settlement_clearing_batches.id` (chỉ mục `ix_settlement_attempts_batch_id`), `trigger` `MANUAL`/`AUTO`/`LEGACY`, `outcome` `SETTLED`/`REJECTED`, `reason` (NULL khi và chỉ khi `SETTLED`), `shortfalls` JSON |

`shortfalls` là danh sách `{"bank","required","available","shortfall"}` của các ngân hàng phải trả ròng không đủ số dư
(số nguyên VND), sắp theo mã ngân hàng; NULL khi lý do không phải thiếu nguồn hoặc khi `SETTLED`.

Ràng buộc của `settlement_attempts`:

- `ck_settlement_attempt_outcome`, `ck_settlement_attempt_trigger`: giới hạn giá trị.
- `ck_settlement_attempt_reason`: `(outcome = 'SETTLED') = (reason IS NULL)`.
- `uq_settlement_attempt_settled`: unique index một phần `batch_id WHERE outcome = 'SETTLED'` — mỗi kỳ tối đa một lần `SETTLED`.
- Số lần `REJECTED` không giới hạn: mỗi lần thử thủ công ghi một dòng; worker chỉ ghi khi lý do/thiếu hụt khác lần thử gần nhất.

Bất biến mà [đối soát](api-quyet-toan.md#luồng-xử-lý) kiểm tra (không có trigger DB ép buộc): kỳ `SETTLED_LOCAL` có đúng một lần
`SETTLED`, kỳ `CLEARED` không có; tổng bút toán theo ngân hàng (trừ `$FUNDING`) bằng số dư; mọi lần `SETTLED` không phải `LEGACY`
không đứng sau một kỳ còn `CLEARED`. Không có API sửa/xóa tài khoản, nạp tiền, bút toán hay lần thử.

## Revision `a10d00000016`

[Mã nguồn](../../../../../../database/migrations/versions/settlement/settlement/a10d00000016_settlement_attempts.py),
đặt tại `database/migrations/versions/settlement/settlement/` và đăng ký trong `version_locations` của `database/alembic.ini`.

- **Upgrade:** tạo `settlement_attempts`, chỉ mục `batch_id` và unique index một phần. Bù dữ liệu: mỗi kỳ đang `SETTLED_LOCAL`
  nhận đúng một lần thử `trigger=LEGACY`, `outcome=SETTLED`, `created_by='migration:a10d00000016'`, `created_at=updated_at` của kỳ
  (dùng `gen_random_uuid()` của PostgreSQL). Kỳ `CLEARED` không có lần thử. Lịch sử từ chối trước revision này không tồn tại nên không tái tạo.
- **Ảnh hưởng dữ liệu hiện có:** không sửa kỳ, tài khoản hay bút toán. Kỳ đã quyết toán trước revision không bị kiểm tra FIFO
  (lần thử `LEGACY` được bỏ qua ở `SETTLEMENT_ORDER_VIOLATION`).
- **Downgrade:** xóa hai chỉ mục và bảng `settlement_attempts`; toàn bộ lịch sử lần thử (kể cả `REJECTED`, actor, thiếu hụt) mất,
  kỳ/sổ/số dư giữ nguyên. Code trước revision không đọc bảng này.

Kiểm thử: `database/tests/test_migrations.py::test_settlement_split_moves_legacy_clearing_and_ledger_data`
(bản bù `LEGACY`/`SETTLED`), `test_baseline_round_trip_and_offline_sql` (head `a10d00000016`, upgrade/downgrade toàn chuỗi).

Liên quan: [module settlement](README.md), [luồng API quyết toán](api-quyet-toan.md),
[dữ liệu và migration toàn cục](../../../../../handbook/du-lieu-va-migration.md).
