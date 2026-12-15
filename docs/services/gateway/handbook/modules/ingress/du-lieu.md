# Dữ liệu hồ sơ tiếp nhận ingress

**Trạng thái:** đã có migration, ORM, repository, service và ghi hồ sơ qua API.
**Ngày cập nhật:** 10/12/2026.
**Bảng:** `ingress_receipts` trong database toàn cục.

## Phạm vi

Một hồ sơ tương ứng một lần gọi ingress có header/XML qua validation/profile và mọi mã sender/receiver tự khai được tra cứu ACTIVE.
Đây là bằng chứng gateway đã nhận và lưu message; không phải hồ sơ lệnh chuyển tiền hoặc xác nhận ngân hàng gửi đã được xác thực.
Message có thể chứa nhiều giao dịch theo XSD V08; vẫn tạo một hồ sơ cho toàn message.
Request sai định dạng không tạo hồ sơ ở bước này.

**Cập nhật 13/12/2026:** các mô tả “mỗi lần gọi” và nhiều giao dịch áp dụng legacy.
Profile ký local chỉ nhận một giao dịch, retry trả receipt cũ; revision `.08` thêm bằng chứng và nonce
trong bảng riêng cùng transaction, không đổi PENDING hoặc dữ liệu cũ.
Xem [dữ liệu và phục hồi profile ký](profile-local-ed25519.md), [tra cứu receipt](api-tra-cuu-receipt.md).

**Cập nhật 15/12/2026:** chống trùng chuyển sang hai lớp. Revision `.14` thêm bảng dùng chung `idempotency_records`
(lớp `Idempotency-Key`, xem [Idempotency-Key](../../../../../handbook/idempotency.md)); revision `.15` thêm cột `uetr` unique
vào `ingress_local_authorizations`. Retry ký lại cùng khóa/bytes với nonce mới trả receipt cũ; nonce đã dùng luôn bị từ chối;
ngân hàng gửi+MsgId và UETR là khóa chống trùng nghiệp vụ.

## Trường dữ liệu

| Trường | Kiểu/giới hạn | Ý nghĩa |
| --- | --- | --- |
| `id` | UUID, PK | ID nội bộ của lần nhận; tạo bằng `uuid4` khi ORM insert |
| `created_at`, `updated_at` | Datetime UTC, bắt buộc | Thời điểm tạo/cập nhật bản ghi |
| `created_by`, `updated_by` | Chuỗi tối đa 64 ký tự, nullable | Audit actor; luồng nhận hiện ghi `gateway.ingress` |
| `message_id` | Chuỗi tối đa 35 ký tự | `GrpHdr/MsgId` từ XML đã hợp XSD, giữ nguyên giá trị |
| `message_type` | Chuỗi tối đa 35 ký tự | `pacs.008.001.08` |
| `claimed_participant_id` | Chuỗi tối đa 64 ký tự | `X-Participant-ID` tự khai, chưa xác thực |
| `nonce` | Chuỗi tối đa 128 ký tự | Nonce đã qua kiểm tra hình thức; chưa kiểm tra phát lại |
| `sent_at_ms` | Bigint dương | Timestamp phía gửi, Unix milliseconds; chưa kiểm tra độ mới |
| `received_at` | Datetime UTC, bắt buộc | Thời điểm handler bắt đầu xử lý sau validation header, trước đọc body |
| `provided_signature` | Text, nullable | Chữ ký bên gọi cung cấp; chưa kiểm tra định dạng/chữ ký/khóa |
| `payload` | Binary, bắt buộc | XML nguyên bytes đã nhận; không tái serialize trước khi lưu |
| `payload_sha256` | Chuỗi 64 ký tự | SHA-256 trên đúng bytes của `payload` |
| `verification_status` | Chuỗi tối đa 16 ký tự | Hiện chỉ hỗ trợ `PENDING`, chờ xác thực nguồn gửi |

`created_at`/`updated_at` có default ORM và server default khi insert.
`updated_at` tự cập nhật qua ORM; không có trigger để tự cập nhật timestamp/actor cho câu SQL viết tay.
`UTCDateTime` chuẩn hóa timezone khi ghi/đọc, kết nối PostgreSQL đặt `timezone=UTC`.
Audit actor không lấy từ mã ngân hàng tự khai; các trường này không thay thế nhật ký lịch sử audit.

## Ràng buộc và ID

PK UUID xác định riêng từng lần nhận. `message_id`, nonce và hash **chưa unique**:
hai lần gửi giống nhau tạo hai hồ sơ khác ID; chống trùng thông điệp/lệnh được triển khai sau.
Không dùng `MsgId` làm PK hoặc đánh đồng với mã lệnh chuyển tiền.

Database kiểm tra `sent_at_ms > 0`, hash dài 64 và `verification_status = 'PENDING'`.
Header timestamp giới hạn tối đa `9223372036854775807` để vừa bigint.
Chưa có FK tới thành viên hoặc bảng lệnh; không tạo bảng giả cho các phần chưa triển khai.
Khi thêm trạng thái xác thực mới, cần migration cập nhật ràng buộc và logic tương ứng.

## Base model và repository

Base ORM/audit/repository đặt trong `services/gateway/common/`; engine/cấu hình dùng chung nằm trong package workspace `napas-database`:

- [Base/BaseModel](../../../../../../services/gateway/common/base_model.py): registry ORM và abstract model có UUID.
- [AuditMixin](../../../../../../services/gateway/common/base_model.py): nằm cùng file base model, cung cấp timestamp và actor audit; không tạo bảng audit riêng.
- [UTCDateTime/formatter](../../../../../../services/gateway/common/type_formatters.py): chuẩn hóa thời gian và kiểu dữ liệu dùng chung.
- [BaseRepository](../../../../../../services/gateway/common/base_repository.py): `add()` và `get_by_id()`; `add()` flush để lấy ID/default, không commit.
- [Engine dùng chung](../../../../../../database/session.py): engine lazy theo `NAPAS_DATABASE_URL` hoặc `database/.env`, không có URL mặc định.

Model và repository ingress đặt tại `models/receipt.py` và `repositories/receipts.py`.
Chưa thêm list/update/delete, soft delete hoặc bảng audit history khi chưa có nhu cầu nghiệp vụ.
Giữ base model và base repository tại `gateway/common/` theo vị trí người dùng đã tạo sẵn. Không tự di chuyển các file này khi chưa có yêu cầu.

## Transaction và pipeline

Route chỉ kiểm tra header/body rồi gọi `services/messages.py:accept_message()`; service này điều phối:

1. Validation XML/XSD, profile agent, `DbtrAgt` khớp claim header, lấy `MsgId` và các mã ngân hàng; chưa mở DB.
2. Mặc định ký: xác thực header/freshness, tra cứu sender ACTIVE/public key qua credential chỉ đọc và verify Ed25519.
3. Profile local một giao dịch; tra cứu ngân hàng nhận, chỉ ACTIVE tiếp tục (legacy: mọi mã phải ACTIVE).
   Không lưu raw XML/receipt nếu xác thực (401), profile/thành viên (422) hoặc dependency (503) không đạt.
4. `create_receipt()` mở session/transaction; khóa Idempotency-Key → nonce → MsgId → UETR; tạo hồ sơ với verification `PENDING`,
   authorization (kèm UETR)/nonce/handoff khi ký và bản ghi idempotency, flush.
5. Commit transaction trước khi trả HTTP 201 kèm `receipt_id`.

Không thêm cột hoặc migration trong bước lookup: `claimed_participant_id` vẫn là claim chưa xác thực, verification vẫn PENDING.
Trạng thái ACTIVE là ảnh chụp từ service participants trước transaction receipt; không đảm bảo không thay đổi giữa lookup và commit.

Service sở hữu transaction; repository không commit. Lỗi flush/commit làm rollback và trả HTTP 503,
không trả ID của bản ghi chưa được commit và không lộ SQL/payload trong response lỗi.
Thiếu URL, thiếu migration hoặc DB không truy cập được cũng không được báo đã lưu thành công.
Không gọi `create_all()` khi khởi động hoặc xử lý request.

## Migration

[Revision a10d00000002](../../../../../../database/migrations/versions/gateway/ingress/a10d00000002_create_ingress_receipts.py)
nối từ baseline `a10d00000001`, tạo bảng và các ràng buộc.
Downgrade revision này xóa bảng hồ sơ và toàn bộ dữ liệu trong bảng.

[Revision a10d00000013](../../../../../../database/migrations/versions/gateway/ingress/a10d00000013_handoff_due_indexes.py)
(14/12/2026) thêm hai chỉ mục một phần trên `ingress_handoffs`: `(available_at, id) WHERE state='PENDING'` và
`(lease_expires_at) WHERE state='LEASED'`, để claim `FOR UPDATE SKIP LOCKED` và truy vấn backlog của KEDA không quét
các dòng `DELIVERED` tích lũy. Không đổi dữ liệu; downgrade chỉ xóa chỉ mục.

[Revision a10d00000015](../../../../../../database/migrations/versions/gateway/ingress/a10d00000015_ingress_uetr.py)
(15/12/2026, nối `a10d00000014` tạo `idempotency_records`) thêm `ingress_local_authorizations.uetr` (UUID, nullable) và ràng buộc
`uq_ingress_local_uetr`. Lệnh ký trước đó giữ `uetr` null và được báo `local_security_profile=LOCAL_ED25519_V1`;
lệnh mới bắt buộc UETR và được báo `LOCAL_ED25519_V2`. Downgrade xóa ràng buộc và cột.

```powershell
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked alembic -c database/alembic.ini check
```

Metadata toàn cục đăng ký ORM tại `database/metadata.py`; không import HTTP app hoặc cấu hình gateway vào Alembic.
Xem [hướng dẫn migration toàn cục](../../../../../handbook/du-lieu-va-migration.md).

## Dữ liệu nhạy cảm và giới hạn

Trong phạm vi bài tập lớn, XML/chữ ký được lưu nguyên dạng trong DB, chưa mã hóa payload ở tầng ứng dụng.
Chỉ dùng dữ liệu mô phỏng; cần mã hóa, kiểm soát truy cập và chính sách lưu/xóa trước khi sử dụng dữ liệu thật.
Chưa có endpoint đọc payload, chưa log toàn bộ XML/chữ ký và không trả chúng trong response.
Lưu hash không đồng nghĩa đã xác thực chữ ký hoặc bảo đảm dữ liệu chưa bị chỉnh sửa bởi người có quyền DB.

## Kiểm chứng

Đã kiểm tra trên database PostgreSQL tạm: upgrade/downgrade, metadata khớp migration qua `alembic check`,
ghi/đọc hồ sơ nguyên bytes/hash, UUID và UTC, audit update, rollback sau flush, gửi lặp có ID khác nhau,
request sai không mở DB, lỗi storage trả 503 và không lộ thông tin DB.
Chưa áp dụng migration vào DB thật hoặc kiểm thử trên DBMS production.

Xem [luồng API](api-nhan-message.md) và [mục lục ingress](README.md).
