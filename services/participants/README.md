# Service quản lý thành viên

**Đã triển khai:** hồ sơ đăng ký, phê duyệt/từ chối, tra cứu thành viên, thay đổi trạng thái và lịch sử trạng thái.
Ứng dụng FastAPI không đóng gói; `main.py`, `core/`, `common/`, `modules/` nằm trực tiếp trong thư mục service.

```powershell
uv sync --all-packages --locked
uv run --locked --directory services/participants python main.py
```

Mặc định chạy tại `http://127.0.0.1:8001`. Cần cấu hình database, chạy migration và thiết lập khóa quản trị trước khi gọi API nghiệp vụ.
Xem [setup](../../docs/services/participants/handbook/setup.md) và [handbook](../../docs/services/participants/handbook/README.md).

Service hiện phục vụ quản trị viên tiếp nhận hồ sơ thay mặt ngân hàng, chưa có cổng tự đăng ký, upload tài liệu, IAM hoặc tích hợp HSM/gateway.
