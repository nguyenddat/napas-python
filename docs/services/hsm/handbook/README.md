# Handbook service hsm

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** 1. Gateway – switching. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Mô phỏng thiết bị bảo mật phần cứng (HSM): giữ khóa gắn với thành viên đã duyệt, ký và kiểm tra chữ ký thông điệp.
Bản bài tập dùng khóa phần mềm; không kết nối HSM thật.

## Trách nhiệm dự kiến

- Đăng ký khóa công khai của từng thành viên và khóa ký của hệ thống trung tâm.
- Kiểm tra chữ ký của thông điệp do ngân hàng gửi theo khóa của thành viên đó.
- Ký thông điệp do hệ thống trung tâm gửi đi (phản hồi, lệnh tới ngân hàng nhận).
- Ghi nhật ký mỗi lần dùng khóa để phục vụ đối soát.

## Không thuộc phạm vi

- Quyết định thành viên có được tham gia hay không: thuộc [participants](../../participants/handbook/README.md).
- Quyết định chấp nhận lệnh: `auth` chỉ dùng kết quả kiểm tra chữ ký của hsm làm một điều kiện.

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `auth` | Yêu cầu kiểm tra chữ ký: mã thành viên, nội dung được ký, chữ ký |
| Vào | `switch`, `gateway` | Yêu cầu ký thông điệp gửi ra |
| Vào | Quản trị | Đăng ký, thay hoặc thu hồi khóa của thành viên |

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `member_keys` (khóa công khai, trạng thái, hiệu lực), `key_usage_logs` (nhật ký dùng khóa).
Không lưu khóa bí mật dạng rõ trong DB dùng chung.

## Chưa quyết định

- Thuật toán ký và định dạng chữ ký; header `X-Signature` của gateway hiện chỉ được lưu, chưa kiểm tra.
- Nội dung nào được ký (toàn bộ body, body kèm header nonce/timestamp...). Xem [ingress](../../gateway/handbook/modules/ingress/README.md).
- Khóa gắn với thành viên khi nào: lúc phê duyệt hay lúc kích hoạt.
- Có tách service hay gộp vào gateway.

## Tham khảo

`go-hsm` của repo [payment-switch](https://github.com/iamkanishka/payment-switch): PKCS#11 sign/verify/MAC, dùng SoftHSM2 khi phát triển.
