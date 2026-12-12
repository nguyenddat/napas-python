# Handbook service simulator

**Trạng thái:** **dự kiến**, chưa có code hoặc member uv. Cập nhật 11/12/2026.
**Pipeline:** hỗ trợ chạy thử pipeline 1 và 3. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Đóng vai các hệ thống bên ngoài mà bài tập không kết nối thật, để chạy được luồng từ đầu đến cuối:

- **Ngân hàng nhận:** nhận lệnh từ [switch](../../switch/handbook/README.md) và trả chấp nhận hoặc từ chối.
- **Hệ thống quyết toán (RTGS):** nhận lệnh từ [settlement](../../settlement/handbook/README.md) và trả xác nhận.
- Có thể đóng vai **ngân hàng gửi** để tạo pacs.008 có chữ ký gửi vào [gateway](../../gateway/handbook/README.md).

## Trách nhiệm dự kiến

- Cấu hình kịch bản phản hồi: chấp nhận, từ chối kèm lý do, trả chậm, không trả lời, trả trùng.
- Dùng các kịch bản này để kiểm tra ngoại lệ: mất phản hồi, phản hồi muộn, gửi lại, thiếu nguồn quyết toán.
- Không phải thành phần của hệ thống trung tâm; chỉ dùng khi phát triển và kiểm thử.

## Không thuộc phạm vi

- Mô phỏng core banking đầy đủ hoặc số dư khách hàng.
- Đặc tả giao tiếp thật với ngân hàng hoặc NHNN; chưa có đặc tả được cấp.

## Dữ liệu dự kiến

Không ghi vào DB dùng chung. Có thể giữ trạng thái trong bộ nhớ hoặc file cấu hình kịch bản.

## Chưa quyết định

- Một service đóng nhiều vai hay tách theo vai.
- Đặt trong `services/` hay trong thư mục công cụ kiểm thử.

## Tham khảo

Repo [payment-switch](https://github.com/iamkanishka/payment-switch) không có service này: phía ngân hàng nhận chỉ là bên đọc/ghi Kafka
`partner.requests`/`partner.responses`, còn RTGS được giả lập ngay trong `go-settlement`.
Danh sách ngoại lệ cần kiểm tra: [phân tích toàn cục](../../../business/global-interbank-payment-analysis.md#7-các-tình-huống-ngoại-lệ-phải-có-trong-bài-toán).
