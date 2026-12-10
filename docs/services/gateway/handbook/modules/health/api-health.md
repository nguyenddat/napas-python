# Luồng kiểm tra health và readiness

## Thông tin chung

- **Module sở hữu:** `health` của gateway.
- **Trạng thái:** đã triển khai.
- **Ngày cập nhật:** 10/12/2026.
- **Tác nhân:** công cụ giám sát, bộ cân bằng tải hoặc người phát triển.
- **Endpoint:** `GET /health`, `GET /ready`; không có tiền tố `/v1`, theo clone.
- **Mã nguồn:** [router health](../../../../../../services/gateway/modules/health/routes.py),
  [ứng dụng HTTP](../../../../../../services/gateway/main.py).

## Đầu vào và điều kiện gọi

Không yêu cầu path parameter, query, body, token hoặc chữ ký.
Hai endpoint không trả cấu hình kết nối, secret hoặc thông tin giao dịch.

## Đầu ra

`GET /health` trả HTTP 200, JSON:

```json
{"status": "healthy", "service": "napas-gateway", "timestamp": "2026-12-10T00:00:00+00:00"}
```

`status` xác nhận tiến trình đang phục vụ HTTP; `service` lấy từ `NAPAS_APP_NAME`.
`timestamp` là thời điểm xử lý request, định dạng ISO 8601 theo UTC.

`GET /ready` trả HTTP 200, JSON:

```json
{"ready": true, "timestamp": "2026-12-10T00:00:00+00:00"}
```

Hiện readiness chỉ xác nhận ứng dụng đã khởi động và phục vụ HTTP.
Ingress đã phụ thuộc database để ghi hồ sơ, nhưng probe này chưa kiểm tra DB hoặc bảng `ingress_receipts`.
Kết quả không xác nhận khả năng tiếp nhận hoặc thực hiện một lệnh chuyển tiền.

## Luồng xử lý

1. Uvicorn nhận kết nối và chuyển request tới FastAPI.
2. Router health xử lý đường dẫn, tạo timestamp UTC tại thời điểm gọi.
3. Trả JSON theo endpoint; không gọi hệ thống ngoài.

## Transaction và tính nhất quán

Không đọc/ghi database, không tạo transaction, không phát thông điệp.
Các request độc lập; không lưu kết quả kiểm tra vào bảng hoặc bộ nhớ đệm.

## Các trường hợp lỗi

| Tình huống | Kết quả | Trạng thái dữ liệu |
| --- | --- | --- |
| Gọi đường dẫn chưa đăng ký | HTTP 404 theo FastAPI | Không thay đổi |
| Gọi POST thay cho GET | HTTP 405 theo FastAPI | Không thay đổi |
| Tiến trình dừng hoặc chưa mở cổng | Lỗi kết nối tại bên gọi | Không thay đổi |
| Cấu hình ứng dụng không hợp lệ | Dừng khởi động; không phục vụ HTTP | Không thay đổi |

## Quyết định thiết kế và giới hạn

Chỉ có router; chưa cần lớp service hoặc repository vì không có nghiệp vụ hoặc lưu trữ.
Liveness không phụ thuộc dịch vụ ngoài để tránh khởi động lại gateway khi hệ thống khác gặp lỗi.
Readiness cơ bản hiện vẫn chỉ kiểm tra tiến trình, chưa kiểm tra DB dù ingress đã cần DB để lưu hồ sơ.
Chưa dùng probe này làm tín hiệu sẵn sàng nghiệp vụ; bổ sung DB probe có timeout trước khi triển khai health monitoring nghiệp vụ.

## Chưa quyết định

Cổng giám sát riêng, giới hạn mạng truy cập health và probe orchestration khi triển khai production.

## Kiểm chứng

Đã chạy Uvicorn bằng `main.py` và gọi HTTP thực tế trên loopback với cổng thử nghiệm:
hai probe trả 200/JSON, `service` nhận cấu hình, timestamp là UTC, POST trả 405,
đường dẫn không tồn tại trả 404 và OpenAPI có cả hai endpoint.
Đã xác nhận cổng cấu hình không hợp lệ làm khởi động thất bại.
Chưa kiểm tra deployment production hoặc kết nối ngân hàng/broker thật. Probe chưa kiểm tra DB;
việc ghi hồ sơ ingress được kiểm chứng riêng trong [luồng ingress](../ingress/api-nhan-message.md).
Xem [setup](../../setup.md) và [mục lục module](README.md).
