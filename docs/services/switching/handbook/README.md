# Switching local

**Đã triển khai, 13/12/2026:** xử lý hồ sơ gateway qua HTTP, kiểm tra thành viên ACTIVE,
gửi lệnh ghi có tới adapter riêng của ngân hàng nhận (danh bạ kết nối theo mã ngân hàng), cấp phiên operator
và cung cấp feed giao dịch ACCEPTED cho [service settlement](../../settlement/handbook/README.md) (bù trừ/quyết toán đã tách ra ngày 13/12/2026).
Service cổng 8002, workspace `napas-switching`; không import code service khác.

- [Setup và kiểm chứng](setup.md).
- [Module thanh toán](modules/payments/README.md).
- [Module operator](modules/operator/README.md) — phiên operator cũng được settlement xác minh qua `GET /v1/operator/me`.
- [Hợp đồng frontend đầy đủ](../../../handbook/backend-frontend-integration.md).

`RECEIVED/PENDING` của gateway giữ nguyên. `ACCEPTED` chỉ xác nhận thực thi kho ngân hàng giả.
Chưa có xác thực rail thật, HSM, RTGS hay finality pháp lý.
Các bảng switching nằm trong database toàn cục; kho tiền khách hàng giả thuộc từng ngân hàng demo riêng.
