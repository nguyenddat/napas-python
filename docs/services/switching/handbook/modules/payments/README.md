# Module payments

**Đã triển khai, 13/12/2026:** chuyển mạch local. Bù trừ/quyết toán đã tách sang [service settlement](../../../../settlement/handbook/README.md);
switching chỉ cung cấp feed giao dịch ACCEPTED.

- [Luồng xử lý thanh toán](api-thanh-toan.md).
- [Danh bạ ngân hàng có tuyến nhận tiền](../../../../gateway/handbook/modules/ingress/api-danh-ba-ngan-hang.md) qua `GET /internal/payments/participants`, chỉ dành cho Gateway.
- [Feed giao dịch ACCEPTED cho bù trừ](api-feed-bu-tru.md).
- [Tra cứu tên người nhận](../../../../gateway/handbook/modules/ingress/api-tra-cuu-nguoi-nhan.md): `POST /internal/payments/account-inquiries`, chỉ gateway; kiểm tra ACTIVE hai bên rồi hỏi adapter ngân hàng nhận, không ghi dữ liệu.
- [Dữ liệu](du-lieu.md).
- [Setup](../../setup.md).
