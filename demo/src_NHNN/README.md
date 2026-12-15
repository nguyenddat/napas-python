# Ngân hàng Nhà nước mô phỏng

Thư mục này dành cho hệ thống NHNN mô phỏng, độc lập với NAPAS và [ngân hàng thành viên](../src_bank/README.md).

**Hiện tại**, [service settlement](../../docs/services/settlement/handbook/README.md) vẫn thực hiện cả bù trừ và quyết toán trên sổ mô phỏng. Chưa có tiến trình NHNN riêng.

**Dự kiến**, NAPAS tính nghĩa vụ ròng và gửi kết quả bù trừ theo kỳ. NHNN mô phỏng quản lý tài khoản quyết toán của các ngân hàng, kiểm tra nguồn, ghi sổ và trả kết quả cho NAPAS. Hai hệ thống trao đổi qua API và quản lý dữ liệu riêng.
