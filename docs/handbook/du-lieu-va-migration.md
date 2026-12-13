# Dữ liệu và migration toàn cục

**Trạng thái:** đã có Alembic tập trung tại `database/`, cấu hình kết nối riêng và baseline `a10d00000001`.
Đã có ORM và migration bảng `ingress_receipts`; chưa chọn DBMS/driver production.
Revision `a10d00000003` thêm `membership_applications`, `participants`, `participant_status_events` do service participants sở hữu.
Revision `a10d00000005` nối `.04`, thêm bản mã chờ giao, hash mật khẩu, khóa tạm và phiên đăng nhập thành viên.
`.06` thêm [payment/bù trừ/sổ giả](../services/switching/handbook/modules/payments/du-lieu.md),
`.07` thêm [phiên operator](../services/switching/handbook/modules/operator/api-phien.md), `.08` thêm
[bằng chứng/nonce ingress ký local](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md); một chuỗi toàn cục.
`.09` thêm [outbox ký local](../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md), không backfill receipt legacy.
Head `.10` thêm [bằng chứng sở hữu khóa](../services/participants/handbook/modules/membership/du-lieu.md#chứng-minh-sở-hữu-khóa-và-dữ-liệu-cũ) cho participants/member_sessions;
revision này từng mang số `.06` trên nhánh membership và được đánh số lại khi hợp nhất để giữ một head.
Giữ public key và dữ liệu cũ, không backfill hoặc khôi phục khóa.
Xem [dữ liệu thành viên](../services/participants/handbook/modules/membership/du-lieu.md).
**Ngày cập nhật:** 12/12/2026.

## Phạm vi và cấu trúc

Dự án dùng một database toàn cục để đơn giản hóa bài tập lớn.
Các bảng/repository có trách nhiệm rõ ràng theo service/module; schema dùng một lịch sử và một head chung.
Migration nằm ngoài `services/`; chỉ đăng ký ORM từ service tại `database/metadata.py`, không import HTTP app hoặc cấu hình gateway.

```text
database/
├── .env.example
├── settings.py
├── session.py
├── metadata.py
├── alembic.ini
└── migrations/
    ├── env.py
    ├── script.py.mako
    └── versions/
        ├── a10d00000001_baseline.py
        ├── gateway/ingress/a10d00000002_create_ingress_receipts.py
        ├── participants/membership/a10d00000003_create_membership.py
        └── participants/membership/a10d00000004_add_participant_public_key.py
```

Cấu trúc revision khi phát triển: `database/migrations/versions/<service>/<module>/<revision_id>_<mo_ta>.py`.
Chỉ tạo thư mục module khi thực sự viết migration; hiện đã có revision `gateway/ingress/a10d00000002_create_ingress_receipts.py`.
Không sao chép schema toàn bộ vào các thư mục `v1`, `v2`; mỗi thay đổi là một revision mới.

`version_locations` trong `database/alembic.ini` liệt kê thư mục baseline và từng đường dẫn service/module có revision.
Khi thêm module, đăng ký đường dẫn mới tại đây để Alembic vừa đọc lịch sử vừa sinh revision đúng chỗ.
`down_revision` luôn nối tới head hiện tại của toàn database, kể cả khi thuộc service/module khác.
Tên thư mục chỉ giúp tổ chức mã, không tạo nhánh lịch sử hoặc database riêng.
Một revision chung cho nhiều module có thể đặt trực tiếp trong `versions/` và phải mô tả phạm vi thay đổi.
Bảng kỹ thuật `alembic_version` ghi revision đã áp dụng trên database.

Việc chuyển từ gateway ra `database/` giữ nguyên baseline ID và nội dung DDL, không yêu cầu stamp lại hoặc xóa database.

## Dependency và cấu hình

Nhóm dependency `database` tại `pyproject.toml` gốc chứa Alembic, SQLAlchemy và Pydantic Settings.
Nhóm này được cài mặc định cùng `dev`; Alembic là công cụ migration; SQLAlchemy đồng thời là dependency runtime của nền database và ORM gateway.

```powershell
uv sync --all-packages --locked
uv run --locked alembic -c database/alembic.ini heads
uv run --locked alembic -c database/alembic.ini history --verbose
```

Hai lệnh đọc lịch sử không cần URL database. Khi chỉ cần môi trường migration:

```powershell
uv run --locked --only-group database alembic -c database/alembic.ini heads
```

Tạo cấu hình cục bộ:

```powershell
Copy-Item database/.env.example database/.env
```

`DatabaseSettings` trong `database/settings.py` đọc `NAPAS_DATABASE_URL` kiểu `SecretStr`.
Thứ tự ưu tiên: tham số khởi tạo → biến môi trường → `database/.env` → mặc định chưa đặt.
Đường dẫn `.env` xác định theo vị trí `settings.py`, không phụ thuộc thư mục chạy lệnh.
Không đọc `.env` của gateway; không ghi URL hoặc mật khẩu thật vào `alembic.ini`, source code hoặc log.
Thiếu/để trống URL thì lệnh cần kết nối database dừng với thông báo cấu hình thiếu.
Không tự tạo database mặc định và không kết nối database của clone/hệ thống khác.

## Tạo revision theo service/module

Ví dụ dưới đây chỉ thực hiện khi bắt đầu một thay đổi schema thực sự của ingress.
Đăng ký đường dẫn trong `database/alembic.ini` trước khi tạo revision:

```ini
version_locations =
    %(here)s/migrations/versions
    %(here)s/migrations/versions/gateway/ingress
```

```powershell
New-Item -ItemType Directory -Path database/migrations/versions/gateway/ingress
uv run --locked alembic -c database/alembic.ini revision --head head --version-path database/migrations/versions/gateway/ingress -m "tao_bang_tiep_nhan"
```

Đối chiếu head và sửa `upgrade()`/`downgrade()` trước khi áp dụng; không phát hành revision rỗng.
Khi cần DDL, thêm `from alembic import op` và `import sqlalchemy as sa` tương ứng.
Template giữ type hints, không tạo module/function docstring; comment và mô tả viết tiếng Việt UTF-8.
Thêm driver bằng `uv add --group database <ten-driver>` sau khi chọn DBMS.

Nếu các nhánh phát triển cùng tạo revision từ một head, phải thống nhất lại chuỗi trước khi tích hợp,
giữ một head chung. Không sửa lịch sử đã áp dụng để thay thế dữ liệu; phát hành revision tiếp theo.

## Chạy migration

Chỉ thử trên database riêng của dự án. Ví dụ SQLite phục vụ kiểm tra, không phải lựa chọn production:

```powershell
$env:NAPAS_DATABASE_URL = 'sqlite:///napas-local.db'
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked alembic -c database/alembic.ini current
uv run --locked alembic -c database/alembic.ini downgrade base
```

URL SQLite file tương đối được `get_database_url()` quy về gốc workspace, nên Alembic và gateway dùng cùng tệp dù chạy khác thư mục.
SQLite URI có `uri=true` giữ quy tắc URI của SQLAlchemy; ví dụ hiện tại dùng file thông thường.
Baseline chỉ thiết lập mốc lịch sử; revision `a10d00000002` tạo bảng `ingress_receipts` và các ràng buộc.
Downgrade từ head về baseline sẽ xóa cả bảng ingress, hồ sơ thành viên, thành viên và lịch sử trạng thái cùng dữ liệu của chúng.
Downgrade nghiệp vụ có thể mất dữ liệu, cần đọc revision và kiểm tra bản sao lưu trước khi thực hiện.

Sinh SQL offline vẫn cần URL để xác định dialect:

```powershell
uv run --locked alembic -c database/alembic.ini upgrade head --sql
```

Đã đăng ký metadata qua `database/metadata.py` và bật đối chiếu ORM khi chạy online.
Registry nhận danh sách metadata độc lập của gateway và participants; không yêu cầu import chéo giữa các service.
Có thể dùng `alembic check` hoặc `revision --autogenerate`; luôn đọc lại DDL sinh ra trước khi áp dụng.
Thêm ORM mới vào registry metadata khi phát triển service/module, dùng import đầy đủ nhất quán để tránh khai báo trùng bảng.
Không gọi `create_all()` khi khởi động service để thay migration.

## Trách nhiệm và tài liệu dữ liệu

Nền ORM/audit/repository của gateway nằm trong `services/gateway/common/`; engine toàn cục nằm tại `database/session.py`.
`BaseModel` là abstract: UUID, timestamp UTC và actor audit nullable; không tạo bảng base/audit riêng.
`BaseRepository` chỉ có add/flush và get-by-ID, không commit. Service sở hữu session và transaction.
Timestamp cập nhật tự động qua ORM, không phải trigger cho câu SQL trực tiếp.
Root workspace đóng gói cấu hình/engine thành `napas-database`; các base của gateway giữ tại `common/` do người dùng chuẩn bị.

Route không truy vấn DB trực tiếp; repository truy cập dữ liệu và không tự commit.
Mỗi luồng phải chỉ rõ chủ sở hữu transaction, commit/rollback và hành vi lỗi.
Database chung không tạo transaction nguyên tử xuyên các tiến trình hoặc ngân hàng.
Ingress đã có transaction ghi hồ sơ sau validation; xem [dữ liệu ingress](../services/gateway/handbook/modules/ingress/du-lieu.md). Không mặc định hệ thống trung tâm quản lý số dư khách hàng tại ngân hàng.

Khi module có lưu trữ, viết `docs/services/<service>/handbook/modules/<module>/du-lieu.md`:
thực thể/trường, ràng buộc, quan hệ, đơn vị tiền, thời gian, transaction, concurrency,
migration, ảnh hưởng dữ liệu và phương án khôi phục. Cập nhật file API chịu ảnh hưởng trong cùng thay đổi.

## Kiểm chứng

Các kiểm tra migration phải dùng SQLite và bản sao cây migration trong thư mục tạm,
không để lại revision thử nghiệm trong repository hoặc chạy trên database đang sử dụng.
Đã có 8 kiểm thử database: 6 kiểm thử migration và 2 kiểm thử chuẩn hóa URL.
Bao phủ baseline/SQL offline, sinh revision nối chuỗi giữa service/module, upgrade/downgrade,
giữ dữ liệu ingress qua migration thành viên, URL thiếu/trống và ưu tiên cấu hình môi trường so với `database/.env`.
Hai bộ kiểm thử service có 16 kiểm thử gateway và 13 kiểm thử participants, dùng SQLite tạm đã chạy migration.

```powershell
uv run --locked --only-group database python -m unittest discover -s database/tests -v
```

Các revision và bảng kiểm tra chỉ tồn tại trong thư mục tạm.
Đã bổ sung kiểm thử ORM/migration khớp bằng `alembic check`, ghi/đọc hồ sơ và rollback trên SQLite tạm.
Chưa áp dụng migration trên DB thật hoặc kiểm chứng DBMS production.
Đã bổ sung kiểm thử revision `.03` bảo toàn dữ liệu ingress khi upgrade/downgrade và đối chiếu cả hai metadata bằng `alembic check`.

Tham khảo [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
và [uv dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/).
