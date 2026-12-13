# Dữ liệu payments

**Đã triển khai, 13/12/2026:** migration `.06` nối `.05`, database toàn cục một head.

| Bảng | Nội dung và ràng buộc |
| --- | --- |
| `switch_payments` | UUID receipt unique, `(source_bank,message_id)` unique, amount integer 1..999999999999, VND, fingerprint, instruction JSON nội bộ, trạng thái, bằng chứng, FK batch |
| `switch_clearing_batches` | UUID request unique, business_date, positions JSON, CLEARED/SETTLED_LOCAL, tham chiếu |
| `switch_settlement_accounts` | bank unique, balance integer 0..9000000000000000 |
| `switch_fundings` | request UUID unique, bank, số nguyên VND dương |
| `switch_ledger_entries` | `(reference,bank)` unique, amount integer khác 0; tổng theo reference bằng 0 do service kiểm tra/ghi nguyên tử |

UUID và audit timestamp UTC/actor theo base service; instruction chứa tài khoản khách hàng,
không trả ra PaymentResult. Bảo vệ DB và API nội bộ như dữ liệu nhạy cảm.
Repository chỉ đọc/flush; context transaction được service dùng để commit/rollback.
Mutation dùng SQLite `BEGIN IMMEDIATE`, DBMS khác bị từ chối 503; chưa khẳng định concurrency production.
Không transaction nguyên tử qua HTTP. Payment intent commit trước ngân hàng, bằng chứng commit sau HTTP;
reconcile cùng ID khi crash. Lỗi settle rollback tất cả. Không có API sửa/xóa payment, kỳ hoặc ledger.

Upgrade tạo bảng mới, không backfill/sửa dữ liệu gateway/thành viên cũ.
Downgrade `.06` xóa toàn bộ lịch sử switching, tuyệt đối không chạy trên DB đang dùng chỉ để thử.
Các kiểm thử migration dùng DB/thư mục tạm và `alembic check`; [setup](../../setup.md).
