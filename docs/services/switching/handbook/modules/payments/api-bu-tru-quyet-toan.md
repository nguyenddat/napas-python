# Bù trừ và quyết toán local

**Đã triển khai, 13/12/2026.** Auth, schema, endpoint và ví dụ ở
[hợp đồng frontend](../../../../../handbook/backend-frontend-integration.md).

`POST /v1/clearing/batches` nhận UUID request_id và business_date (nhãn local).
Khóa ghi SQLite chọn tối đa 1000 payment ACCEPTED chưa vào kỳ; trừ ngân hàng gửi, cộng ngân hàng nhận,
kiểm tra tổng vị thế bằng 0 và giới hạn số dư rồi gắn payment vào kỳ CLEARED trong một commit.
Không có lệnh đủ điều kiện trả 409. Retry ID cùng ngày trả kỳ gốc, khác ngày 409.
GET danh sách/chi tiết trả kỳ, nghĩa vụ và payment IDs; CLEARED chưa phải quyết toán.

`POST /v1/settlement/fundings` nhận UUID request_id, bank, amount nguyên VND dương;
kiểm tra thành viên ACTIVE, khóa ghi và kiểm tra lại idempotency; tăng tài khoản và ghi hai đối ứng
ngân hàng/`$FUNDING` trong một commit. Cùng ID khác nội dung trả 409, giới hạn số dư 9e15 VND.

`POST /v1/clearing/batches/{id}/settle-local` khóa ghi, kiểm tra tổng vị thế bằng 0,
kiểm tra mọi tài khoản đủ nguồn/không vượt giới hạn, cộng vị thế và ghi ledger theo `batch:<UUID>`.
Trạng thái SETTLED_LOCAL và bằng chứng cập nhật cùng commit; retry trả kết quả cũ không ghi sổ lần hai.
Thiếu nguồn trả 409 `SETTLEMENT_FUNDS_UNAVAILABLE`, rollback cả tài khoản mới, entries và kỳ.
Nạp tiền giả rồi thử lại cùng kỳ. Không chuyển thêm tiền giữa tài khoản khách hàng khi quyết toán.

Sổ giả không thay RTGS, chưa có lịch kỳ, hạn mức nghĩa vụ chưa thanh toán hay finality pháp lý.
`GET /v1/settlement/reconciliation` đọc snapshot, dựng entries mong đợi từ fundings và kỳ đã settle,
đối chiếu vị thế với payments và số dư với ledger. Trả balanced/issues/counts, không tự sửa sai lệch.
Chưa tối ưu dữ liệu lớn; đọc toàn bộ sổ local. Test cố tình sửa một entry phải báo MISMATCH.
Các test kiểm tra netting 100/70 ra 30, rollback, chống trùng và tổng ledger=0; xem [setup](../../setup.md).
[Dữ liệu](du-lieu.md).
