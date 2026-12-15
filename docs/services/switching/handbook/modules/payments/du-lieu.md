# Dữ liệu payments

**Đã triển khai, 13/12/2026:** migration `.06` nối `.05`; `.11` thêm sequence feed; `.12` chuyển bảng bù trừ/sổ sang
[service settlement](../../../../settlement/handbook/modules/clearing/du-lieu.md). Database toàn cục một head.

| Bảng | Nội dung và ràng buộc |
| --- | --- |
| `switch_payments` | UUID receipt unique, `(source_bank,message_id)` unique, amount integer 1..999999999999, VND, fingerprint, instruction JSON nội bộ, trạng thái, bằng chứng, `clearing_sequence` unique (chỉ ACCEPTED), `accepted_at` |

Các bảng `switch_clearing_batches`, `switch_settlement_accounts`, `switch_fundings`, `switch_ledger_entries` và cột `batch_id`
đã bị xóa ở `.12` sau khi chép sang bảng `settlement_*`.

UUID và audit timestamp UTC/actor theo base service; instruction chứa tài khoản khách hàng,
không trả ra PaymentResult. Bảo vệ DB và API nội bộ như dữ liệu nhạy cảm.
Repository chỉ đọc/flush; context transaction được service dùng để commit/rollback.
Mutation giữ khóa advisory PostgreSQL phạm vi hẹp (theo sender+MsgId, theo payment, khóa riêng cho sequence bù trừ; READ COMMITTED), đọc dùng REPEATABLE READ; chưa khẳng định concurrency production.
Không transaction nguyên tử qua HTTP. Payment intent commit trước ngân hàng, bằng chứng commit sau HTTP;
reconcile cùng ID khi crash. Không có API sửa/xóa payment.

AML mô phỏng (15/12/2026) dùng `instruction.source_number`, `source_bank`, `created_at` và trạng thái/bằng chứng hiện có,
không đổi schema hoặc dữ liệu cũ. Lệnh bị từ chối ghi `REJECTED` cùng reason `AML_AMOUNT_LIMIT` / `AML_VELOCITY_LIMIT`,
không có reference ngân hàng hoặc sequence feed. Khi bật giới hạn tần suất, thêm advisory lock theo ngân hàng gửi + tài khoản gửi
trong transaction tạo payment; chỉ đếm sau khi khóa và chỉ nhả khi commit/rollback. Không lưu snapshot chính sách hoặc lịch sử AML riêng;
truy vấn JSON chưa có chỉ mục chuyên biệt. Xem [quy tắc và cấu hình AML](api-thanh-toan.md#aml-mô-phỏng-opt-in).

Upgrade `.06` tạo bảng mới, không backfill/sửa dữ liệu gateway/thành viên cũ. `.11` gán sequence cho ACCEPTED cũ theo thứ tự tạo.
Downgrade `.06` xóa toàn bộ lịch sử switching, tuyệt đối không chạy trên DB đang dùng chỉ để thử.
Các kiểm thử migration dùng DB/thư mục tạm và `alembic check`; [setup](../../setup.md).
