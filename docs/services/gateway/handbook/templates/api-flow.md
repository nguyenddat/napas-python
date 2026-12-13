# Mẫu tài liệu luồng API

**Trạng thái:** mẫu để sử dụng khi có luồng API; chưa mô tả một API đã triển khai.

Sao chép nội dung sang `docs/services/gateway/handbook/modules/<ten_module>/api-<ten-luong>.md` rồi điền thông tin thực tế.
Phần không áp dụng cần nêu rõ; không giữ giá trị minh họa như một quyết định đã được chốt.

## Thông tin chung

- **Tên luồng:** điền tên theo nghiệp vụ.
- **Module sở hữu:** điền module.
- **Trạng thái:** đã triển khai / dự kiến / chưa quyết định.
- **Ngày cập nhật:** điền ngày cập nhật thực tế.
- **Tác nhân và mục đích:** ai gọi, cần đạt kết quả gì.
- **Endpoint:** method và path thực tế khi đã xác định.
- **Mã nguồn liên quan:** liên kết tương đối tới route, service, repository và schema khi đã tồn tại.

## Đầu vào và điều kiện gọi

Mô tả path/query/header/body, trường bắt buộc, kiểu, giới hạn, đơn vị và giá trị mặc định.
Nêu cơ chế xác thực, quyền gọi, phạm vi dữ liệu và điều kiện trạng thái trước khi thực hiện.
Ví dụ phải dùng dữ liệu giả, không chứa secret hoặc thông tin tài khoản thật.

## Đầu ra

Mô tả trạng thái HTTP, schema response, ý nghĩa từng trường và mốc nghiệp vụ mà kết quả xác nhận.
Nếu chỉ tiếp nhận yêu cầu hoặc xếp hàng xử lý, phân biệt với giao dịch đã hoàn thành.

## Luồng xử lý

Viết các bước theo thứ tự từ tiếp nhận đến trả kết quả. Nêu lớp chịu trách nhiệm, dữ liệu được đọc/ghi và các hệ thống ngoài được gọi.
Với luồng quan trọng, bắt buộc bổ sung biểu đồ tuần tự PlantUML theo
[quy ước chung](../../../../handbook/quy-uoc-code.md#biểu-đồ-tuần-tự-cho-luồng-quan-trọng).

## Biểu đồ tuần tự (PlantUML)

Đặt khối `plantuml` trực tiếp tại đây hoặc liên kết file `.puml` cạnh trang tài liệu.
Thể hiện tác nhân, service/DB thực tế, thứ tự request/response, xác thực, commit/rollback và nhánh lỗi/timeout/retry quan trọng.
Giữ method/path, trạng thái và ranh giới transaction khớp code; không giữ tên minh họa khi sao chép mẫu.
Với endpoint đơn giản không thuộc luồng quan trọng, ghi rõ lý do không áp dụng.
Biểu đồ không thay thế mô tả các điều kiện nghiệp vụ.

## Transaction và tính nhất quán

Nêu phạm vi nguyên tử, chủ sở hữu transaction, điểm commit/rollback và điều kiện dữ liệu sau mỗi bước.
Nếu có yêu cầu gửi lại, xử lý nền hoặc cạnh tranh đồng thời, mô tả khóa nghiệp vụ chống trùng, thứ tự và cách khôi phục.

## Các trường hợp lỗi

| Tình huống | Kết quả trả về | Trạng thái dữ liệu | Hành động tiếp theo |
| --- | --- | --- | --- |
| Điền tình huống thực tế | Mã lỗi/status/event đã xác định | Không đổi, rollback hoặc phần đã ghi rõ | Truy vấn, sửa dữ liệu hoặc thử lại theo quy tắc |

Mô tả cả lỗi hệ thống ngoài, timeout và phản hồi muộn khi có. Không trả thông tin nội bộ hoặc secret cho bên gọi.

## Quyết định thiết kế và giới hạn

Giải thích lựa chọn ảnh hưởng tới nghiệp vụ và vận hành. Phân biệt hành vi hiện tại, giới hạn đã biết và phương án tương lai.

## Chưa quyết định

Ghi những lựa chọn còn mở; không mô tả chúng như cơ chế đã triển khai.

## Kiểm chứng

Ghi kiểm thử/lệnh đã chạy, môi trường, kết quả và phần chưa kiểm tra. Chỉ ghi “đạt” khi đã có bằng chứng thực tế.
Liên kết tài liệu dữ liệu, luồng liên quan và mục lục module bằng đường dẫn tương đối hợp lệ.
