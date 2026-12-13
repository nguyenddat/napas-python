# Xử lý hồ sơ thanh toán local

**Đã triển khai, 13/12/2026.** Endpoint, request/response, auth và lỗi chi tiết ở
[hợp đồng frontend](../../../../../handbook/backend-frontend-integration.md).
Nhân viên vận hành local có key hoặc cookie operator gọi `POST /v1/payments`
với UUID `receipt_id` và `local_demo_authorized:true`; GET danh sách/chi tiết không trả tài khoản khách hàng.

1. Retry receipt đã có trả trạng thái hiện tại, không gửi ngân hàng lần nữa.
2. HTTP đọc receipt qua key nội bộ, đối chiếu hash/ID, đọc một lệnh XML V08 profile `CLRG/BANK_DEMO`,
   nguyên VND và hai mã ngân hàng khác nhau; HTTP kiểm tra cả hai thành viên ACTIVE.
3. Khóa ghi SQLite, chống trùng `(source_bank,message_id)` với fingerprint nội dung nghiệp vụ;
   lưu instruction và ý định PROCESSING, commit trước HTTP.
4. Gửi cùng payment UUID tới adapter demo chống trùng bền vững; HTTP ở ngoài transaction DB trung tâm.
5. Lưu ACCEPTED/REJECTED có bằng chứng, hoặc UNKNOWN nếu lỗi HTTP/phản hồi. Chỉ trả sau commit.

GET/POST lỗi storage trả 503 an toàn; receipt thiếu 404; cùng ngân hàng/MsgId khác nội dung 409;
profile không hỗ trợ 422; thành viên chưa ACTIVE 409, upstream unavailable 503.
UNKNOWN/PROCESSING không vào bù trừ. `POST /v1/payments/{id}/reconcile` dùng lại cùng ID
với adapter demo đã có chống trùng; không suy timeout thành thất bại, không tự giải phóng tiền.
Retry sau crash có thể lấy lại bằng chứng từ adapter mà không ghi tiền lần hai.

Đã có worker local opt-in đọc [outbox gateway](../../../../gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md),
dùng lại cùng service payment/reconcile; không tạo logic hạch toán mới. Chưa có callback ISO hoặc adapter hai core độc lập.
Quyền local của operator không thay xác thực ingress. Kiểm thử concurrency/crash nằm trong `test_payments.py`;
kiểm tra HTTP bốn tiến trình ở [setup](../../setup.md). [Dữ liệu](du-lieu.md).
