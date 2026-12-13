# Tra cứu trạng thái thành viên cho gateway

**Đã triển khai, cập nhật 13/12/2026.** Service `participants`, module `membership` sở hữu dữ liệu.

`GET /internal/v1/participants/{code}/status` chỉ đọc một cột trạng thái; không đọc khóa, hồ sơ hoặc lịch sử.
Header `X-Gateway-Key` phải khớp `NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY` (32–512 ký tự).
Operator sinh secret ngẫu nhiên riêng, khác admin key, đặt ngoài Git và cấp cùng giá trị cho
`NAPAS_PARTICIPANTS_LOOKUP_KEY` phía gateway. Credential này không có quyền quản trị hoặc thay đổi trạng thái.
Settings từ chối cấu hình khi lookup key bằng admin key; thông báo validation không in lại secret đầu vào.
Không chuyển tiếp endpoint nội bộ qua proxy thành viên; dùng kết nối HTTPS tin cậy ngoài loopback.

Mã được trim, phân biệt hoa thường, theo `[A-Z0-9][A-Z0-9_-]{0,63}` như API quản trị.
Pipeline: (1) xác thực credential chuyên dụng và kiểm tra mã; (2) SELECT trạng thái theo mã trong transaction đọc;
(3) kết thúc transaction rồi trả JSON `{"status":"ACTIVE"}` và `Cache-Control: no-store`.
Trạng thái khác là `INACTIVE`, `SUSPENDED`, `TERMINATED`; mã hợp lệ không tồn tại trả 200/`UNKNOWN`.
Không trả UUID, tên, public/private key hoặc bản mã. Không có mutation, không thay audit hoặc trạng thái KMS.

| HTTP / code | Tình huống |
| --- | --- |
| 401 `LOOKUP_AUTHENTICATION_FAILED` | Thiếu/sai credential; admin key không thay thế credential này |
| 503 `LOOKUP_NOT_CONFIGURED` | Chưa cấu hình credential tra cứu |
| 422 `VALIDATION_FAILED` | Mã/header không hợp lệ, không echo input hoặc secret |
| 503 `MEMBERSHIP_STORAGE_UNAVAILABLE` | Thiếu DB/lỗi truy vấn hoặc kết thúc transaction, không lộ lỗi nội bộ |

Lỗi có dạng `{"detail":{"code":"…","message":"…"}}`. Mọi response nội bộ có `Cache-Control: no-store`.
Gateway không chuyển tiếp trạng thái chi tiết: mọi trạng thái khác ACTIVE được gom thành một 422;
lỗi hạ tầng/quyền/cấu hình/hợp đồng nội bộ thành 503. Không cache, retry hay gọi KMS khi tra cứu.
Trạng thái đọc là ảnh chụp, không khóa thành viên xuyên transaction ghi receipt ở gateway.
Đây là kiểm tra điều kiện của mã tự khai, không xác thực ngân hàng hoặc chữ ký.

Kiểm thử tại [test_membership.py](../../../../../../services/participants/tests/test_membership.py):
đủ trạng thái/UNKNOWN, credential chuyên dụng không mở quyền quản trị, admin key không mở lookup,
thiếu cấu hình, lỗi DB an toàn, SELECT duy nhất và không đọc cột escrow.
Chạy `uv run --locked --directory services/participants python -m unittest discover -s tests -v`.

Xem [API ingress](../../../../gateway/handbook/modules/ingress/api-nhan-message.md) và [mục lục](README.md).
