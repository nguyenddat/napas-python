# Dữ liệu hồ sơ và thành viên

**Đã triển khai**, cập nhật 13/12/2026. Module `membership` của service `participants` sở hữu cả ba bảng dưới đây.
Không có trường tiền hoặc số dư khách hàng.

## Thực thể

| Bảng | Trường nghiệp vụ | Ràng buộc chính |
| --- | --- | --- |
| `membership_applications` | Tên tổ chức, số đăng ký, đại diện, đầu mối kỹ thuật/email, JSON `document_refs`, trạng thái, lý do/ngày/người duyệt | Status `PENDING/APPROVED/REJECTED` |
| `participants` | `application_id`, `code`, tên tổ chức, số đăng ký, trạng thái, `public_key` Text nullable, bằng chứng sở hữu khóa | FK hồ sơ; unique application_id, code và registration_number; check trạng thái |
| `participant_status_events` | `participant_id`, trạng thái trước/sau, lý do | FK thành viên; index participant_id |

Các bảng dùng base UUID/audit tại `services/participants/common/base_model.py`: UUID `id`, `created_at`, `updated_at`, `created_by`, `updated_by`.
UTCDateTime chuyển thời gian về UTC khi ghi, kết nối PostgreSQL đặt `timezone=UTC`; timestamp cập nhật do ORM, không có trigger SQL.
Actor hiện tại là `participants.admin`, không phải danh tính cán bộ riêng lẻ. Không lưu khóa quản trị vào DB.

Hồ sơ lưu số đăng ký như chuỗi đã trim, so sánh theo collation của DB; PostgreSQL với collation mặc định phân biệt hoa/thường.
Không unique số đăng ký ở bảng hồ sơ để cho phép nộp lại sau từ chối; bảng thành viên chỉ cho một bản ghi cho mỗi số đăng ký.
Mã thành viên chỉ chấp nhận chữ hoa, số, `_`, `-`; application_id duy nhất bảo đảm một hồ sơ không sinh nhiều thành viên.
Thành viên chấm dứt vẫn giữ mã/số đăng ký; chưa hỗ trợ tái gia nhập hoặc tái sử dụng mã.

`document_refs` chỉ là danh sách tham chiếu văn bản; không chứa file, không kiểm tra tài liệu tồn tại hoặc đã được cơ quan có thẩm quyền xác nhận.
`participants.public_key` lưu PEM SubjectPublicKeyInfo Ed25519 gắn trực tiếp với thành viên khi phê duyệt mới.
`key_envelope` giữ PEM PKCS#8 mã hóa: `openbao:v1:<Transit ciphertext>` hoặc `aesgcm:v1:<base64 nonce+ciphertext>`;
AES cũ không prefix vẫn đọc được. Phiên bản envelope độc lập với version khóa `vault:vN:`; prefix lạ bị từ chối.
Nhận một lần xóa bản mã và đặt `key_claimed_at`. Thiếu cấu hình mặc định từ chối duyệt; nhánh admin PEM cần opt-in, không lưu bản mã.
Không lưu plaintext private key vào DB. Không thêm Alembic cho Transit vì cột Text `.05` đã đủ.
Lệnh `services/participants/migrate_key_escrow.py` mặc định dry-run; apply riêng sau backup/dừng ghi, roundtrip và conditional update,
lỗi rollback cả lượt, không đổi public key/claim marker/cột khác; xem [runbook](../../kms-local.md).
Không lưu private key trong hồ sơ, audit hoặc lịch sử. Quyền theo dịch vụ chưa triển khai.

Revision `.05` nối `.04`, thêm `key_envelope`, `key_claimed_at`, `password_hash`, `login_failures`, `locked_until` và bảng `member_sessions`.
Các phiên chỉ lưu SHA-256 token digest, UUID thành viên, hạn dùng và audit; mật khẩu chỉ lưu scrypt salt/hash.
Thành viên cũ giữ public key/trạng thái, hash/bản mã null, số lần sai mặc định 0. Không khôi phục khóa cũ đã loại bỏ.
Downgrade `.05` mất mọi phiên/hash/bản mã chờ giao. Xem [transaction và bảo mật portal](api-cong-thanh-vien.md).

## Chứng minh sở hữu khóa và dữ liệu cũ

Revision [a10d00000010](../../../../../../database/migrations/versions/participants/membership/a10d00000010_key_registration.py) nối head `.09`, giữ một head chung.
Bản đầu được viết với số `.06` trên nhánh membership; khi ghép với nhánh payment bị trùng số `.06`, đã đổi thành `.10` (13/12/2026).
DB local từng áp dụng `.06` của nhánh membership cũ không nâng cấp được bằng chuỗi hiện tại: tạo DB dữ liệu giả mới. Không thêm bảng: participants thêm `key_registered_at` nullable,
`key_registration_public_key` Text nullable và `key_registration_required` boolean mặc định true.
`member_sessions` thêm `key_challenge` String(512) và `key_challenge_expires_at` nullable.
Challenge gắn với phiên nên logout/login mới/reset password tự thu hồi; không lưu chữ ký hoặc private material.
Bản public key đã kiểm chứng giúp gate từ chối nếu public key bị đổi sau proof; chưa có quy trình xoay khóa/đăng ký lại.

**Quyết định tương thích:** migration chỉ đặt `key_registration_required=false` cho các hàng đang ACTIVE hoặc SUSPENDED tại thời điểm upgrade.
Theo bảng chuyển trạng thái hiện có, SUSPENDED là thành viên đã từng ACTIVE. Ngoại lệ này giữ khả năng tiếp tục hoạt động/mở lại;
không đổi status/public key/audit, không tạo timestamp hoặc bản public key chứng minh giả. Không có route cấp ngoại lệ.
Hàng INACTIVE hiện có và mọi phê duyệt mới có required=true. Hàng TERMINATED giữ nguyên và không thể mở lại.
Operator cần kiểm kê các hàng miễn bằng `WHERE key_registration_required=false`; miễn không đồng nghĩa đã chứng minh.
Không suy diễn tồn tại proof từ lịch sử ACTIVE, ngày claim hoặc public key. Chưa kiểm kê DB thật trong thay đổi này.

Thành viên INACTIVE cũ hoặc mới nhận qua nhánh admin PEM có thể chứng minh bằng phiên/challenge/chữ ký riêng dù không có claim marker,
chỉ khi hiện bật `ALLOW_ADMIN_KEY_EXPORT=true` và không có escrow chờ giao. Không đánh dấu claim giả, không thêm cột hoặc miễn gate.
Hàng cũ còn private key/public key hợp lệ được áp dụng cùng chính sách opt-in; không suy diễn họ đã chứng minh chỉ vì không còn escrow.
Nếu thiếu public/private key thì cần quyết định phục hồi/đổi khóa riêng có kiểm soát; không tự sinh lại hoặc đánh dấu proven.
Không áp dụng migration trên live DB/OpenBao trong quá trình phát triển. Trước triển khai: backup, dừng bên ghi,
kiểm kê ACTIVE/SUSPENDED được miễn và INACTIVE thiếu khóa hoặc cần bàn giao ngoài escrow, rồi chốt phương án với chủ hệ thống.
Downgrade `.10` mất proof/challenge/ngoại lệ; nếu upgrade lại, các ACTIVE/SUSPENDED khi đó sẽ trở thành miễn.
Vì vậy không dùng downgrade/upgrade như cách reset đăng ký; cần kế hoạch phục hồi giữ bằng chứng và ngừng ghi khi thay phiên bản.
Kiểm thử dùng DB tạm đối chiếu toàn bộ cột cũ trước/sau, mọi trạng thái, một head, offline SQL, alembic check và downgrade.

## Transaction và audit

Phê duyệt cập nhật hồ sơ, tạo thành viên, gắn public key và sự kiện `INACTIVE` trong cùng transaction.
Chỉ sinh khóa sau khi flush thành viên để kiểm tra unique; lỗi crypto, unique hoặc commit làm rollback toàn bộ.
Không để hồ sơ `APPROVED` mà thiếu thành viên hoặc thành viên mới thiếu public key sau phê duyệt thành công.
Thay đổi trạng thái và ghi lịch sử cũng nguyên tử. Repository update có điều kiện chống ghi đè khi trạng thái đã thay đổi;
chuyển sang ACTIVE lặp lại điều kiện bằng chứng sở hữu khóa trong cùng UPDATE.
Lịch sử là append-only ở API; không có route xóa hoặc sửa sự kiện, chưa có cơ chế chống sửa trực tiếp từ DB.

Chưa có idempotency key, phân quyền theo người, mã hóa trường hoặc retention. Dùng dữ liệu giả khi phát triển.
Engine/config dùng package `napas-database`; không import code gateway hoặc truy cập bảng gateway từ nghiệp vụ service.

## Migration và dữ liệu hiện có

Revision [a10d00000003](../../../../../../database/migrations/versions/participants/membership/a10d00000003_create_membership.py)
nối `a10d00000002`, chỉ thêm ba bảng và index; không sửa hoặc chuyển dữ liệu `ingress_receipts`.
Đã đăng ký version location và metadata toàn cục. Không có migration nội bộ service và không tạo bảng khi khởi động app.

Revision [a10d00000004](../../../../../../database/migrations/versions/participants/membership/a10d00000004_add_participant_public_key.py)
nối `.03`, thêm duy nhất cột nullable `public_key`. Thành viên cũ giữ nguyên dữ liệu/trạng thái và nhận null;
không sinh khóa, backfill hay đổi timestamp của họ. Không có migration tạo private key.
Downgrade `.04 → .03` bỏ public key đã lưu, giữ nguyên thành viên/hồ sơ/lịch sử; sao lưu trước khi thực hiện.

```powershell
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked alembic -c database/alembic.ini check
```

Downgrade từ `.03` về `.02` xóa ba bảng quản lý thành viên và toàn bộ dữ liệu của chúng; giữ bảng ingress.
Chỉ downgrade sau khi sao lưu và dừng bên ghi; khôi phục dữ liệu thành viên từ bản sao lưu phù hợp, không coi upgrade lại là phục hồi dữ liệu.

Kiểm thử dùng database PostgreSQL tạm: upgrade/downgrade, `alembic check`, bảo toàn bản ghi ingress qua revision mới,
unique, rollback phê duyệt và lịch sử trạng thái. Đã chạy migration trên PostgreSQL dev (Docker); chưa kiểm chứng PostgreSQL production/HA.
Kiểm thử `.04` đối chiếu toàn bộ hàng thành viên cũ trước/sau upgrade và downgrade, xác nhận public key cũ null, không đổi dữ liệu khác.
Xem [luồng API](api-quan-ly-thanh-vien.md), [setup](../../setup.md) và [migration chung](../../../../../handbook/du-lieu-va-migration.md).
