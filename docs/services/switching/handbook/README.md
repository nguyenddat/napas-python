# Switching local

**Đã triển khai, 13/12/2026:** xử lý hồ sơ gateway qua HTTP, kiểm tra thành viên ACTIVE,
gửi lệnh ghi có tới adapter riêng của ngân hàng nhận (danh bạ kết nối theo mã ngân hàng), bù trừ và sổ quyết toán local có nguồn.
Service cổng 8002, workspace `napas-switching`; không import code service khác.

- [Setup và kiểm chứng](setup.md).
- [Module thanh toán](modules/payments/README.md).
- [Module operator](modules/operator/README.md).
- [Hợp đồng frontend đầy đủ](../../../handbook/backend-frontend-integration.md).

`RECEIVED/PENDING` của gateway giữ nguyên. `ACCEPTED` chỉ xác nhận thực thi kho ngân hàng giả,
`SETTLED_LOCAL` chỉ xác nhận sổ quyết toán giả. Chưa có xác thực rail thật, HSM, RTGS hay finality pháp lý.
Các bảng switching nằm trong database toàn cục; kho tiền khách hàng giả thuộc từng ngân hàng demo riêng.
