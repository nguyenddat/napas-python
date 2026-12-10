# Thiết kế switching

**Trạng thái:** chỉ có thiết kế dự kiến; chưa có member uv, package, service, API hoặc bảng nghiệp vụ.
Khung service đã được đổi tên thành `gateway`; thiết kế switching được giữ riêng để tham khảo.

Switching dự kiến quản lý hồ sơ lệnh, chống trùng nghiệp vụ, điều phối kiểm tra,
định tuyến, theo dõi phản hồi và trả kết quả qua gateway.
Module chỉ sở hữu hồ sơ lệnh, thông điệp, kết quả kiểm tra, lịch sử và công việc gửi của chính nó.
Ledger, bù trừ và quyết toán nằm ngoài phạm vi.

- [Dữ liệu dự kiến và đối chiếu clone](du-lieu.md).
- [Phân tích nghiệp vụ tổng thể](../../../business/global-interbank-payment-analysis.md).

Chưa đăng ký migration riêng cho switching. Khi bắt đầu triển khai service,
thiết kế dữ liệu và migration thuộc service đó; không đưa các bảng switching vào gateway.
