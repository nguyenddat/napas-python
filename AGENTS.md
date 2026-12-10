# Hướng dẫn làm việc với napas-python

## Phạm vi

Phát triển trong repository `napas-python`. `napas-clone` chỉ dùng để tham khảo, không sửa khi chưa có yêu cầu riêng.
Repository là uv workspace; member hiện tại nằm tại `services/gateway`, dùng distribution `napas-gateway` và package `gateway`.
Mỗi service có `pyproject.toml`, package Python, cấu hình cục bộ và migration riêng; công cụ phát triển và `uv.lock` dùng chung ở gốc.
Không import trực tiếp package của service khác. Chỉ thêm member khi có code thực sự cần dùng.
Phân tích module theo nghiệp vụ trước khi quyết định cách chia service và công nghệ.

## Đọc tài liệu trước khi sửa

- [Mục lục tài liệu](docs/README.md).
- [Phân tích nghiệp vụ](docs/business/README.md).
- [Mục lục handbook](docs/handbook/README.md).
- [Kiến trúc](docs/handbook/kien-truc.md).
- [Quy ước viết mã và tài liệu](docs/handbook/quy-uoc-code.md).
- [Setup và kiểm tra](docs/services/gateway/handbook/setup.md).
- [Hành vi API](docs/services/gateway/handbook/hanh-vi-api.md).
- [Dữ liệu và migration](docs/services/gateway/handbook/du-lieu-va-migration.md).

## Cấu trúc và trách nhiệm

- Chỉ thêm thư mục, package và module khi triển khai code thực sự cần dùng; không tạo sẵn khung rỗng.
- Hiện mã nguồn có entrypoint mẫu trong `services/gateway/gateway/__init__.py` và cấu hình chung tại `services/gateway/gateway/core/settings.py`.
- Đọc cấu hình qua `get_settings()` từ `gateway.core.settings`; chỉ thêm trường khi có nhu cầu thực tế.
- Đã có Alembic trong `services/gateway/gateway/migrations/`, baseline chung chưa tạo bảng nghiệp vụ.
- Revision của module đặt tại `versions/init_<ten_module>_module/` và đăng ký trong `services/gateway/alembic.ini`.
  Các module nối một chuỗi `down_revision` và một head chung trong service gateway; không tạo nhánh/baseline riêng cho từng module.
- Gateway là cửa vào kết nối ngân hàng; hiện mới có khung service, chưa triển khai API hoặc nghiệp vụ.
  Thiết kế quản lý lệnh/chuyển mạch giữ riêng tại `docs/services/switching/`; không đưa bảng switching vào gateway.
- Khi phát sinh nhu cầu: `common/` cho thành phần dùng chung, `core/` cho cấu hình/hạ tầng,
  `modules/<ten_module>/` cho từng nghiệp vụ. Hiện đã có `core/` cho settings; các vùng khác chưa tạo.
- Khi có API: route xử lý HTTP, service xử lý nghiệp vụ, repository truy cập dữ liệu; repository không tự commit.
- Trong cùng service, module sử dụng lớp nghiệp vụ của module sở hữu dữ liệu, không gọi route nội bộ để tái sử dụng logic.
  Giữa các service phải dùng hợp đồng HTTP/thông điệp; không import trực tiếp mã nguồn của nhau.
- Không tự thêm framework, database hoặc hạ tầng chỉ vì repository tham khảo đã dùng.

## Cập nhật tài liệu trong cùng thay đổi

- Thêm module: tạo `docs/services/<ten_service>/handbook/modules/<ten_module>/README.md`, cập nhật mục lục và tài liệu dữ liệu khi có lưu trữ.
- Thêm hoặc sửa luồng API: tạo/cập nhật file riêng cho luồng đó trong thư mục tài liệu module.
  Dùng [mẫu tài liệu API](docs/services/gateway/handbook/templates/api-flow.md), mô tả đầu vào/đầu ra, luồng xử lý, lỗi và ranh giới transaction.
- Setup hoặc đổi công cụ/hạ tầng: cập nhật hướng dẫn setup, cấu hình, lệnh chạy và cách kiểm tra.
- Thay đổi dữ liệu: cập nhật tài liệu dữ liệu của module, migration và ảnh hưởng tới dữ liệu hiện có.
- Đổi kiến trúc, quy ước hoặc hành vi chung: cập nhật trang handbook tương ứng và liên kết liên quan.
- Ghi rõ **đã triển khai**, **dự kiến** và **chưa quyết định**; không mô tả thiết kế dự kiến như code đang chạy.
- `docs/business/` giữ phân tích nghiệp vụ toàn hệ thống; `docs/handbook/` giữ hướng dẫn workspace và quy ước chung.
  `docs/services/<ten_service>/handbook/` giữ kiến trúc, setup, dữ liệu, module và từng luồng API của service, theo cách viết hiện tại.
  `docs/reports/` dành cho báo cáo theo yêu cầu, không bắt buộc tạo báo cáo cho mỗi thay đổi.

## Quy ước viết mã và kiểm tra

Python mặc định của môi trường là 3.12; dùng `uv` từ gốc repository. Thêm dependency chạy bằng `uv add --package napas-gateway`, công cụ chung bằng `uv add --dev` để cập nhật cả cấu hình và lockfile.
Ruff giới hạn 150 ký tự mỗi dòng Python. Không viết module docstring hoặc function docstring trừ khi người dùng yêu cầu.
Giữ type hints và tên định danh rõ nghĩa. Comment và Markdown viết tiếng Việt có dấu, lưu UTF-8; không ghi secret thật vào mã hoặc tài liệu.

Trước khi hoàn thành, kiểm tra liên kết nội bộ, UTF-8, `git diff --check` và các lệnh phù hợp:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q services
```

Khi thêm thư mục mã Python khác, mở rộng phạm vi biên dịch. Chạy kiểm thử phù hợp khi thay đổi hành vi; không thêm kiểm thử chỉ để kiểm tra lại nội dung cấu hình.
Không tự commit hoặc push khi chưa được yêu cầu. Khi có yêu cầu commit, dùng Conventional Commits: `<type>(<scope>): <description>`.
