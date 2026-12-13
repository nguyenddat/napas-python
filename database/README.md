# Database toàn cục

Alembic và cấu hình kết nối database dùng chung nằm tại đây, độc lập với các service.
Baseline `a10d00000001` giữ nguyên; `.02` tạo bảng `ingress_receipts`, `.03` thêm ba bảng hồ sơ/thành viên,
`.04` thêm public key; `.05` thêm phiên đăng nhập, hash mật khẩu và bản mã chờ giao; head `.06` thêm proof sở hữu khóa và challenge theo phiên.
Giữ trạng thái cũ; ACTIVE/SUSPENDED có sẵn được miễn gate rõ ràng, không đánh dấu proven. Chưa chọn DBMS production.
Cấu hình/engine DB là package workspace `napas-database`, khai báo tại `pyproject.toml` gốc.
Base model/audit/repository của gateway nằm tại `services/gateway/common/`.
Participants có base riêng tại `services/participants/common/`; registry dùng danh sách metadata của cả hai service.
Xem [dữ liệu thành viên](../docs/services/participants/handbook/modules/membership/du-lieu.md).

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
        ├── participants/membership/a10d00000004_add_participant_public_key.py
        ├── participants/membership/a10d00000005_member_portal.py
        └── participants/membership/a10d00000006_key_registration.py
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
