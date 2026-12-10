# Dữ liệu và migration

**Trạng thái:** đã có Alembic, SQLAlchemy phục vụ migration và baseline `a10d00000001`.
Chưa có bảng nghiệp vụ, model ORM, database production hoặc driver cho database production.
**Ngày cập nhật:** 10/12/2026.

## Cấu trúc revision theo module và phiên bản

Đã tham khảo `D:\Code\Superset AI\ai-agent-superset-standalone` (đường dẫn thực tế có dấu cách),
đặc biệt `alembic.ini`, `backend/migrations/` và handbook migration.
Áp dụng cách tổ chức revision, không sao chép Python 3.14, database, schema kỹ thuật hoặc model của repo đó.

```text
services/gateway/alembic.ini
services/gateway/gateway/migrations/
├── env.py
├── script.py.mako
└── versions/
    ├── a10d00000001_baseline.py
    └── init_gateway_module/
        └── README.md
```

- Baseline chung đánh dấu điểm bắt đầu của project, chưa tạo bảng nghiệp vụ.
- Mỗi module có thư mục `versions/init_<ten_module>_module/`; chỉ thêm khi có nhu cầu migration cụ thể.
- Mỗi phiên bản schema là một tệp `<revision_id>_<mo_ta>.py` trong thư mục module.
  Không tạo thư mục `v1`, `v2` hoặc sao chép lại toàn bộ schema mỗi phiên bản.
- `revision` là ID duy nhất của phiên bản; `down_revision` trỏ tới revision trước trong service gateway.
- Giữ một chuỗi revision và một head chung trong service gateway. Thư mục module không đồng nghĩa với nhánh Alembic độc lập.
- `version_locations` trong `services/gateway/alembic.ini` liệt kê baseline và các thư mục module.
  Khi thêm module, đăng ký đường dẫn mới trong cấu hình này.
- Bảng kỹ thuật `alembic_version` ghi phiên bản đã áp dụng trên từng database, không thuộc bảng nghiệp vụ của gateway.
- Template không tạo module/function docstring. Mô tả/comment viết tiếng Việt, UTF-8.

Lệnh đọc lịch sử không cần kết nối database:

```powershell
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini heads
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini history --verbose
```

Tạo revision khi bắt đầu viết thay đổi schema thực tế:

```powershell
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini revision --head head --version-path services/gateway/gateway/migrations/versions/init_gateway_module -m "tao_bang_giao_dich"
```

Hiện gateway chưa có revision tạo bảng nghiệp vụ. `--version-path` chỉ chọn nơi lưu tệp;
`down_revision` vẫn phải nối tới head chung, kể cả head đó thuộc module khác.
Viết `upgrade()` và `downgrade()` trước khi áp dụng. Thêm `from alembic import op` và `import sqlalchemy as sa` khi dùng trong DDL.
Không phát hành revision rỗng chỉ để tạo trước khung module.

## Kết nối và chạy migration

`env.py` lấy URL qua `Settings.database_url` từ `NAPAS_DATABASE_URL`, kiểu `SecretStr`.
Không lưu URL hoặc mật khẩu thật trong `services/gateway/alembic.ini`. Chưa cấu hình URL thì lệnh truy cập database dừng với thông báo cấu hình thiếu.
Không có URL mặc định tự tạo database trong repository.

Ví dụ dưới đây chỉ dành cho database SQLite thử nghiệm riêng, không phải lựa chọn database production:

```powershell
$env:NAPAS_DATABASE_URL = 'sqlite:///E:/napas-migration-check.db'
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini upgrade head
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini current
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini downgrade base
```

Baseline chỉ tạo/cập nhật bảng phiên bản Alembic; chưa tạo các bảng nghiệp vụ.
Downgrade nghiệp vụ trong tương lai có thể mất dữ liệu, phải đọc revision và kiểm tra bản sao lưu trước khi thực hiện.
Với database khác, bổ sung driver tương ứng bằng `uv add --package napas-gateway` sau khi chọn công nghệ.
Không tự chạy migration trên database đang dùng của repository tham khảo hoặc hệ thống khác.

Sinh SQL để xem trước mà không kết nối database:

```powershell
uv run --locked --package napas-gateway alembic -c services/gateway/alembic.ini upgrade head --sql
```

Lệnh này vẫn cần `NAPAS_DATABASE_URL` để xác định dialect.
Chưa bật autogenerate: chưa có model và `target_metadata` đang là `None`.
Khi thêm model ORM, phải đăng ký metadata thực tế vào `env.py`, rồi mới dùng `revision --autogenerate` hoặc `alembic check`.
Không dùng `create_all()` trong startup để thay thế lịch sử migration.

## Trước khi thiết kế lưu trữ

Xác định dữ liệu và đơn vị sở hữu từ [phân tích nghiệp vụ](../../../business/README.md), đặc biệt phân biệt:

- Giao dịch khách hàng và thay đổi số dư tại ngân hàng quản lý tài khoản.
- Giao dịch và trạng thái xử lý tại hệ thống trung tâm.
- Nghĩa vụ bù trừ, kỳ xử lý và kết quả quyết toán.

Không mặc định hệ thống trung tâm sở hữu sổ số dư khách hàng tại các ngân hàng.

## Tài liệu dữ liệu của module

Khi module có lưu trữ, tạo `docs/services/gateway/handbook/modules/<ten_module>/du-lieu.md` gồm:

| Nội dung | Yêu cầu mô tả |
| --- | --- |
| Trạng thái | Đã triển khai, dự kiến hoặc chưa quyết định; ngày cập nhật khi có thay đổi |
| Thực thể | Ý nghĩa nghiệp vụ, bên sở hữu và vòng đời |
| Trường dữ liệu | Kiểu, bắt buộc/null, mặc định, đơn vị và ý nghĩa |
| Quan hệ | Khóa chính/ngoại, phạm vi dữ liệu và hành vi xóa/cập nhật |
| Ràng buộc | Duy nhất, chống trùng, kiểm tra giá trị và điều kiện chuyển trạng thái |
| Tiền và thời gian | Tiền tệ, đơn vị số tiền, độ chính xác, múi giờ và ngày nghiệp vụ |
| Transaction | Thao tác cần nguyên tử, chủ sở hữu transaction và kiểm soát cạnh tranh |
| Migration | Phiên bản, thay đổi schema/dữ liệu, tương thích và cách khôi phục |
| Kiểm chứng | Kiểm tra tính đúng, môi trường sử dụng và kết quả thực tế |

## Quy trình migration khi được bổ sung

**Trạng thái:** Alembic và cách tổ chức đường dẫn đã có; quy trình dưới đây áp dụng khi triển khai schema nghiệp vụ.

1. Đọc model và lịch sử migration hiện có trước khi thay đổi schema.
2. Cập nhật model và tạo revision mới bằng công cụ được chọn; kiểm tra script tạo ra.
3. Không sửa revision đã phát hành để thay thế lịch sử thay đổi.
4. Mô tả ảnh hưởng tới dữ liệu, ứng dụng đang chạy và cách chuyển đổi/khôi phục.
5. Kiểm tra nâng cấp, đối chiếu schema và hạ cấp khi có hỗ trợ trên database thử nghiệm rõ ràng.
6. Cập nhật `du-lieu.md`, tài liệu API chịu ảnh hưởng và hướng dẫn vận hành liên quan.

Nếu downgrade không thể phục hồi đầy đủ dữ liệu, phải ghi rõ giới hạn và phương án khôi phục phù hợp.
Không dùng database thật của hệ thống khác để thử migration; không ghi thông tin đăng nhập thật vào tài liệu hoặc log.

## Kết quả kiểm tra hạ tầng hiện tại

Đã kiểm tra trên database SQLite và bản sao cây migration trong thư mục tạm:

- Baseline upgrade lên `a10d00000001`, chỉ có bảng phiên bản Alembic; downgrade về base bỏ mốc đã áp dụng.
- Sinh SQL offline của baseline mà không kết nối database.
- Sinh revision vào đúng `init_gateway_module/`, nối `down_revision` tới baseline.
- Thêm DDL kiểm tra vào revision tạm, upgrade tạo bảng kiểm tra và downgrade xóa bảng đúng thứ tự.
- Thiếu hoặc để trống `NAPAS_DATABASE_URL` thì dừng trước khi mở database.

Không giữ revision hoặc bảng kiểm tra trong repository, không chạy migration trên database production.
Kết quả này chỉ kiểm chứng hạ tầng Alembic, chưa chứng minh nghiệp vụ gateway hoặc một driver production đã hoạt động.

## Phạm vi trong workspace

Alembic và baseline hiện tại thuộc member `services/gateway`, không phải lịch sử schema chung của mọi service tương lai.
Service mới sở hữu dữ liệu riêng sẽ có cấu hình và chuỗi migration riêng khi bắt đầu triển khai.
Việc chuyển thư mục không thay revision ID `a10d00000001` hoặc thay đổi schema hiện có.
