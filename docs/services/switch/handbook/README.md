# Handbook service switch

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** 1. Gateway – switching. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Trung tâm chuyển mạch: nhận lệnh đã qua gateway, quản lý vòng đời giao dịch, xác định ngân hàng nhận,
gửi lệnh đi, nhận phản hồi và điều phối các bước còn lại.

## Trách nhiệm dự kiến

- Nhận lệnh từ gateway sau khi đã lưu hồ sơ tiếp nhận.
- Chống trùng: cùng mã lệnh và cùng nội dung trả lại kết quả cũ; cùng mã lệnh nhưng khác nội dung là xung đột.
- Tạo giao dịch và quản lý trạng thái xử lý lệnh.
- Điều phối các bước theo thứ tự: xác thực (`auth`), định tuyến, gửi tới ngân hàng nhận, ghi sổ (`ledger`).
- Định tuyến: xác định ngân hàng nhận từ thông điệp và kiểm tra ngân hàng đó đang `ACTIVE` qua `participants`.
- Gửi lệnh tới ngân hàng nhận (khi chạy thử là [simulator](../../simulator/handbook/README.md)) và nhận phản hồi.
- Khi một bước thất bại, hoàn lại các bước trước theo thứ tự ngược (ví dụ hoàn hạn mức ở `auth`).
- Khi mất phản hồi, giữ trạng thái chưa rõ và truy vấn lại; không tự tạo lệnh mới hoặc hoàn tiền chỉ vì hết thời gian chờ.

## Không thuộc phạm vi

- Kết nối, kiểm tra định dạng và lưu thông điệp thô: thuộc [gateway](../../gateway/handbook/README.md).
- Sổ kép: thuộc [ledger](../../ledger/handbook/README.md).
- Bù trừ và quyết toán: thuộc [clearing](../../clearing/handbook/README.md) và [settlement](../../settlement/handbook/README.md).

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `gateway` | Lệnh đã kiểm tra cấu trúc, mã hồ sơ tiếp nhận |
| Ra | `auth` | Xác thực bên gửi, hạn mức; hoàn hạn mức khi thất bại |
| Ra | `participants` | Tra ngân hàng nhận |
| Ra / vào | Ngân hàng nhận (`simulator`) | Gửi lệnh, nhận chấp nhận/từ chối |
| Ra | `ledger` | Yêu cầu ghi sổ khi ngân hàng nhận chấp nhận |
| Ra | `gateway` | Kết quả cuối để trả cho ngân hàng gửi |

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `transactions` (mã lệnh, bên gửi, bên nhận, số tiền, trạng thái), `transaction_events` (lịch sử chuyển trạng thái),
khóa chống trùng theo mã lệnh của bên gửi.

## Chưa quyết định

- Gateway gọi switch đồng bộ hay ghi hàng đợi/outbox; hiện gateway trả `RECEIVED` ngay sau khi lưu hồ sơ.
- Ngân hàng gửi nhận kết quả cuối bằng cách nào: chờ trên cùng request, gọi truy vấn hay được gọi lại.
- Danh sách trạng thái giao dịch và quy tắc chuyển trạng thái.
- Thông điệp gửi tới ngân hàng nhận và phản hồi (ví dụ pacs.008 chuyển tiếp, pacs.002 phản hồi).
- Thời gian chờ và cách truy vấn khi mất phản hồi.

## Tham khảo

Gộp từ `core-switch` (chống trùng, trạng thái, bảng định tuyến) và `elixir-orchestrator` (saga Auth → Risk → Route → Ledger, bù hoàn ngược)
của repo [payment-switch](https://github.com/iamkanishka/payment-switch). Phân tích ngoại lệ: [phân tích toàn cục](../../../business/global-interbank-payment-analysis.md).
