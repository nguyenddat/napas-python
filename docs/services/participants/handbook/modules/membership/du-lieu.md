# Dữ liệu hồ sơ và thành viên

**Đã triển khai**, cập nhật 10/12/2026. Module `membership` của service `participants` sở hữu cả ba bảng dưới đây.
Không có trường tiền hoặc số dư khách hàng.

## Thực thể

| Bảng | Trường nghiệp vụ | Ràng buộc chính |
| --- | --- | --- |
| `membership_applications` | Tên tổ chức, số đăng ký, đại diện, đầu mối kỹ thuật/email, JSON `document_refs`, trạng thái, lý do/ngày/người duyệt | Status `PENDING/APPROVED/REJECTED` |
| `participants` | `application_id`, `code`, tên tổ chức, số đăng ký, trạng thái | FK hồ sơ; unique application_id, code và registration_number; check trạng thái |
| `participant_status_events` | `participant_id`, trạng thái trước/sau, lý do | FK thành viên; index participant_id |

Các bảng dùng base UUID/audit tại `services/participants/common/base_model.py`: UUID `id`, `created_at`, `updated_at`, `created_by`, `updated_by`.
UTCDateTime chuyển thời gian về UTC khi ghi, gắn UTC cho kết quả SQLite; timestamp cập nhật do ORM, không có trigger SQL.
Actor hiện tại là `participants.admin`, không phải danh tính cán bộ riêng lẻ. Không lưu khóa quản trị vào DB.

Hồ sơ lưu số đăng ký như chuỗi đã trim, so sánh theo collation của DB; SQLite kiểm thử phân biệt hoa/thường.
Không unique số đăng ký ở bảng hồ sơ để cho phép nộp lại sau từ chối; bảng thành viên chỉ cho một bản ghi cho mỗi số đăng ký.
Mã thành viên chỉ chấp nhận chữ hoa, số, `_`, `-`; application_id duy nhất bảo đảm một hồ sơ không sinh nhiều thành viên.
Thành viên chấm dứt vẫn giữ mã/số đăng ký; chưa hỗ trợ tái gia nhập hoặc tái sử dụng mã.

`document_refs` chỉ là danh sách tham chiếu văn bản; không chứa file, không kiểm tra tài liệu tồn tại hoặc đã được cơ quan có thẩm quyền xác nhận.
Không lưu private key/public key trong các bảng này. Quyền theo dịch vụ và liên kết key chưa triển khai.

## Transaction và audit

Phê duyệt cập nhật hồ sơ, tạo thành viên và sự kiện `INACTIVE` trong cùng transaction.
Lỗi unique hoặc commit làm rollback, không để hồ sơ `APPROVED` mà thiếu thành viên.
Thay đổi trạng thái và ghi lịch sử cũng nguyên tử. Repository update có điều kiện chống ghi đè khi trạng thái đã thay đổi.
Lịch sử là append-only ở API; không có route xóa hoặc sửa sự kiện, chưa có cơ chế chống sửa trực tiếp từ DB.

Chưa có idempotency key, phân quyền theo người, mã hóa trường hoặc retention. Dùng dữ liệu giả khi phát triển.
Engine/config dùng package `napas-database`; không import code gateway hoặc truy cập bảng gateway từ nghiệp vụ service.

## Migration và dữ liệu hiện có

Revision [a10d00000003](../../../../../../database/migrations/versions/participants/membership/a10d00000003_create_membership.py)
nối `a10d00000002`, chỉ thêm ba bảng và index; không sửa hoặc chuyển dữ liệu `ingress_receipts`.
Đã đăng ký version location và metadata toàn cục. Không có migration nội bộ service và không tạo bảng khi khởi động app.

```powershell
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked alembic -c database/alembic.ini check
```

Downgrade từ `.03` về `.02` xóa ba bảng quản lý thành viên và toàn bộ dữ liệu của chúng; giữ bảng ingress.
Chỉ downgrade sau khi sao lưu và dừng bên ghi; khôi phục dữ liệu thành viên từ bản sao lưu phù hợp, không coi upgrade lại là phục hồi dữ liệu.

Kiểm thử dùng SQLite tạm: upgrade/downgrade, `alembic check`, bảo toàn bản ghi ingress qua revision mới,
unique, rollback phê duyệt và lịch sử trạng thái. Chưa chạy migration trên database thật hoặc DBMS production.
Xem [luồng API](api-quan-ly-thanh-vien.md), [setup](../../setup.md) và [migration chung](../../../../../handbook/du-lieu-va-migration.md).
