# Hành vi và tài liệu API

**Trạng thái:** chưa triển khai API; chưa chọn framework HTTP, cách xác thực hoặc định dạng response/lỗi chung.

## Nguyên tắc tổ chức khi triển khai

- Route tiếp nhận request và tạo response; service xử lý nghiệp vụ; repository truy cập dữ liệu.
- Repository không tự commit. Mỗi luồng phải chỉ rõ bên sở hữu transaction, điểm commit và hành vi khi có exception.
- Gọi hệ thống ngoài cần có quy tắc về timeout, phản hồi muộn, retry và truy vấn trạng thái; không coi timeout là bằng chứng chưa xử lý.
- Tách kết quả tiếp nhận yêu cầu, kết quả xử lý nghiệp vụ và kết quả quyết toán khi chúng là những mốc khác nhau.
- Chỉ mô tả cơ chế xác thực, phân quyền, chống trùng hoặc mã lỗi là đã có sau khi đã triển khai và kiểm tra.

Các nguyên tắc trên là quy ước cho việc triển khai tiếp theo, không phải mô tả endpoint đang hoạt động.

## Tài liệu của từng luồng

Mỗi luồng API có file trong `docs/services/gateway/handbook/modules/<ten_module>/api-<ten-luong>.md`, tham khảo [mẫu API](templates/api-flow.md).
Một luồng có thể gồm nhiều endpoint liên quan; không bắt buộc tạo một file cho từng HTTP method nếu chúng cùng một luồng nghiệp vụ.

Tài liệu cần có:

1. Mục đích, tác nhân và trạng thái triển khai.
2. Endpoint, dữ liệu đầu vào/đầu ra và các điều kiện hợp lệ.
3. Quyền gọi và phạm vi dữ liệu được phép truy cập.
4. Luồng xử lý thành công, các thay đổi dữ liệu và tương tác ngoài hệ thống.
5. Ranh giới transaction; xử lý lỗi, gửi lại, cạnh tranh đồng thời nếu có.
6. Kết quả lỗi, nguyên nhân và thông tin an toàn trả cho bên gọi.
7. Các quyết định thiết kế, giới hạn và nội dung chưa quyết định.
8. Cách kiểm chứng và kết quả kiểm tra thực tế.

Khi có thay đổi API, cập nhật file luồng, tài liệu dữ liệu liên quan và mục lục module trong cùng thay đổi.
Tài liệu API mô tả hành vi thực tế, không thay thế phần phân tích nghiệp vụ ở `docs/business/`.

## Nội dung cần chốt trước khi có API đầu tiên

- Danh tính tác nhân, quyền gọi và cơ chế kiểm tra quyền.
- Quy ước endpoint, mã lỗi, trạng thái HTTP và định dạng dữ liệu.
- Ranh giới transaction, mã giao dịch và xử lý yêu cầu trùng.
- Phân biệt trường hợp thất bại rõ ràng với trường hợp chưa rõ kết quả.

Chưa áp đặt các lựa chọn cụ thể này từ repository tham khảo.
