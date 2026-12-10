# Luồng health và readiness của participants

**Đã triển khai**, cập nhật 10/12/2026. Tác nhân: công cụ giám sát và người phát triển.
Mã nguồn: [router health](../../../../../../services/participants/modules/health/routes.py).

## Đầu vào và đầu ra

Hai endpoint không yêu cầu header quản trị, body hoặc query.

| Endpoint | HTTP | JSON |
| --- | --- | --- |
| `GET /health` | 200 | `status: healthy`, `service: napas-participants`, `timestamp` UTC ISO 8601 |
| `GET /ready` | 200 | `ready: true`, `service: napas-participants` |
| `GET /ready` khi thiếu khóa hoặc DB chưa sẵn sàng | 503 | `ready: false`, `service: napas-participants` |

## Luồng xử lý và transaction

Health tạo timestamp UTC và trả kết quả, không truy cập DB.
Readiness kiểm tra khóa quản trị đã được đặt, mở connection DB và chạy `SELECT id FROM participants WHERE 1 = 0`.
Probe không đọc nội dung hồ sơ, không ghi dữ liệu hoặc tạo transaction nghiệp vụ. Connection được đóng sau truy vấn.
Thiếu URL, bảng chưa migrate hoặc lỗi kết nối/truy vấn trả 503; không trả credential, SQL hoặc exception gốc.

Đường dẫn/method không hợp lệ trả 404/405 mặc định FastAPI; tiến trình chưa chạy thì bên gọi nhận lỗi kết nối.
Cấu hình không hợp lệ khiến ứng dụng không khởi động được khi chạy entrypoint.

## Giới hạn và kiểm chứng

Readiness chỉ xác nhận khóa đã cấu hình và truy vấn bảng thành viên thành công; không kiểm tra quyền ghi,
toàn bộ schema, HSM, gateway hoặc khả năng hoàn tất onboarding. Không cache kết quả.
Kiểm thử tại [test_membership.py](../../../../../../services/participants/tests/test_membership.py) bao phủ health,
readiness với DB tạm đã migrate và trường hợp thiếu cấu hình DB.
Xem [setup và lệnh kiểm thử](../../setup.md), [mục lục module](README.md).
