# Database toàn cục

Alembic và cấu hình kết nối database dùng chung nằm tại đây, độc lập với các service.
Baseline `a10d00000001` giữ nguyên; `.02` tạo bảng `ingress_receipts`, `.03` thêm ba bảng hồ sơ/thành viên,
`.04` thêm public key; `.05` thêm phiên đăng nhập, hash mật khẩu và bản mã chờ giao;
`.06` thêm switching/clearing/ledger local, `.07` thêm operator, `.08` thêm bằng chứng/nonce ký ingress local,
`.09` thêm outbox receipt ký và backfill chỉ hồ sơ có authorization local;
`.10` (participants/membership) thêm bằng chứng sở hữu khóa và challenge phiên thành viên;
`.11` (switching/payments) thêm sequence feed bù trừ; `.12` (settlement/clearing) chuyển kỳ/sổ sang service settlement;
head `.13` (gateway/ingress) thêm chỉ mục một phần cho outbox đến hạn.
Giữ dữ liệu cũ, không backfill receipt thành đã xác thực. Database NAPAS chỉ chạy PostgreSQL (psycopg 3);
`transactions.py` cung cấp khóa ghi advisory theo phạm vi do service chọn, `testing.py` tạo database PostgreSQL tạm cho kiểm thử.
Xem [dữ liệu và migration](../docs/handbook/du-lieu-va-migration.md#transaction-và-khóa-ghi-trên-postgresql).
Cấu hình/engine DB là package workspace `napas-database`, khai báo tại `pyproject.toml` gốc.
Base model/audit/repository của gateway nằm tại `services/gateway/common/`.
Participants, switching và settlement có base riêng trong service; registry dùng danh sách metadata của bốn service.
Xem [dữ liệu thành viên](../docs/services/participants/handbook/modules/membership/du-lieu.md).

```text
database/
├── .env.example
├── settings.py
├── session.py
├── transactions.py
├── testing.py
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

Revision mới đặt tại `migrations/versions/<service>/<module>/` khi có thay đổi schema thực sự.
Các service/module nối một chuỗi `down_revision`, giữ một head chung cho toàn database.
Đăng ký đường dẫn revision của module trong `version_locations` tại `alembic.ini` khi bắt đầu triển khai migration của module đó.

Chạy từ gốc repository:

```powershell
uv sync --all-packages --locked
uv run --locked alembic -c database/alembic.ini heads
uv run --locked alembic -c database/alembic.ini history --verbose
```

Dependency migration thuộc nhóm `database` ở `pyproject.toml` gốc, được cài mặc định cùng nhóm `dev`.
Có thể chạy riêng với `uv run --locked --only-group database alembic -c database/alembic.ini heads`.
Migration đăng ký ORM trong `metadata.py`, không import HTTP app hoặc cấu hình gateway.

URL lấy từ `NAPAS_DATABASE_URL` hoặc `database/.env` (sao chép từ `.env.example` cạnh tệp này).
Không có URL mặc định tự tạo database. Xem [hướng dẫn dữ liệu và migration](../docs/handbook/du-lieu-va-migration.md).

Kiểm thử migration độc lập:

```powershell
uv run --locked --only-group database python -m unittest discover -s database/tests -v
```
