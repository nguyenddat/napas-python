# Module health

**Trạng thái:** đã triển khai endpoint kiểm tra hoạt động và sẵn sàng của gateway.

Module chỉ phục vụ giám sát tiến trình, không truy cập hoặc thay đổi dữ liệu nghiệp vụ.
Kế thừa hai đường dẫn `/health` và `/ready` từ gateway trong clone.

Riêng module này dùng cấu trúc phẳng `modules/health/routes.py`, không tạo lớp service/repository
vì không có xử lý nghiệp vụ hoặc lưu trữ. Các module nghiệp vụ khác vẫn phân lớp theo
[kiến trúc gateway](../../kien-truc.md); không lấy cấu trúc health làm mẫu chung.

- [Luồng kiểm tra health và readiness](api-health.md).
- [Setup gateway](../../setup.md).

Ingress đã ghi hồ sơ vào database, nhưng readiness của gateway vẫn chỉ kiểm tra tiến trình,
chưa kiểm chứng kết nối DB hoặc khả năng ghi hồ sơ. Broker chưa được tích hợp.
