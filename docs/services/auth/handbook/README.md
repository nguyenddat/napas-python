# Handbook service auth

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** 1. Gateway – switching. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Xác nhận bên gửi được phép gửi lệnh này: đúng là thành viên đó gửi, thành viên đang hoạt động và lệnh nằm trong hạn mức.

## Trách nhiệm dự kiến

- Kiểm tra chữ ký thông điệp qua [hsm](../../hsm/handbook/README.md).
- Kiểm tra mã thành viên tự khai trong header khớp với thành viên sở hữu khóa.
- Hỏi [participants](../../participants/handbook/README.md) để xác nhận ngân hàng gửi đang `ACTIVE`.
- Kiểm tra hạn mức mỗi lệnh và hạn mức cộng dồn theo ngày của ngân hàng gửi.
- Hoàn lại phần hạn mức đã giữ khi giao dịch bị từ chối ở bước sau.

## Không thuộc phạm vi

- Kiểm tra cấu trúc thông điệp: thuộc [gateway](../../gateway/handbook/README.md).
- Kiểm tra ngân hàng nhận và định tuyến: thuộc [switch](../../switch/handbook/README.md).
- Chấm điểm rủi ro/gian lận: chưa quyết định có làm hay không.

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `switch` hoặc `gateway` | Yêu cầu xác thực: mã thành viên, chữ ký, nội dung được ký, số tiền, loại tiền |
| Ra | `hsm` | Kiểm tra chữ ký |
| Ra | `participants` | Tra trạng thái thành viên |
| Vào | `switch` | Hoàn lại hạn mức khi giao dịch thất bại |

Kết quả trả về: chấp nhận kèm hạn mức còn lại, hoặc từ chối kèm mã lý do.

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `participant_limits` (hạn mức mỗi lệnh, hạn mức ngày), `limit_usages` (mức đã dùng theo ngày nghiệp vụ).

## Chưa quyết định

- Gateway gọi auth trước khi trả `RECEIVED`, hay switch gọi auth khi bắt đầu xử lý.
- Hạn mức do ai cấu hình, theo thành viên hay theo dịch vụ.
- Cách xác định ngày nghiệp vụ để reset hạn mức ngày.
- Có cần chống phát lại (nonce/timestamp) ở đây hay ở gateway.

## Tham khảo

`auth-service` của repo [payment-switch](https://github.com/iamkanishka/payment-switch): `POST /v1/auth/verify`, hạn mức mỗi lệnh và theo ngày,
trả 403 kèm lý do khi vượt hạn mức hoặc thành viên bị đình chỉ. Kiểm tra chữ ký ở repo đó nằm trong orchestrator.
