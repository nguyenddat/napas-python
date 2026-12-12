# Handbook service settlement

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** 3. Quyết toán. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Thực hiện chuyển tiền giữa các thành viên theo nghĩa vụ ròng do bù trừ đã chốt, theo dõi kết quả đến khi hoàn tất và đối chiếu.
Trong thực tế, bước này đi qua tài khoản của các ngân hàng tại hệ thống quyết toán (RTGS); bản bài tập dùng [simulator](../../simulator/handbook/README.md).

## Trách nhiệm dự kiến

- Nhận nghĩa vụ ròng của một kỳ đã chốt từ [clearing](../../clearing/handbook/README.md).
- Tạo lô quyết toán và gửi lệnh tới hệ thống quyết toán.
- Theo dõi trạng thái từng nghĩa vụ: chưa gửi, đã gửi, đang chờ, hoàn tất, bị từ chối, chưa rõ.
- Khi mất xác nhận, truy vấn và đối chiếu trước khi gửi lại; không quyết toán một nghĩa vụ hai lần.
- Theo dõi phần tồn đọng, ví dụ thành viên thiếu nguồn tiền quyết toán.
- Đối chiếu kết quả quyết toán với kết quả bù trừ.

## Không thuộc phạm vi

- Tính nghĩa vụ ròng: thuộc `clearing`.
- Hạch toán tài khoản khách hàng: thuộc core banking của từng ngân hàng.

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `clearing` | Mã kỳ, nghĩa vụ ròng từng thành viên |
| Ra / vào | Hệ thống quyết toán (`simulator`) | Lệnh quyết toán, xác nhận hoặc từ chối |
| Vào | Quản trị | Truy vấn lô, gửi lại phần tồn đọng |

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `settlement_batches` (mã kỳ, trạng thái lô), `settlement_instructions` (thành viên, số tiền, chiều, trạng thái, tham chiếu bên quyết toán).

## Chưa quyết định

- Quyết toán ròng theo kỳ hay từng món.
- Thời điểm thanh toán được coi là cuối cùng (settlement finality).
- Cơ chế xử lý thiếu nguồn: chờ bổ sung, hàng đợi hay loại khỏi kỳ.
- Có gộp với `clearing` như repo tham khảo hay không.

## Tham khảo

Phần settlement của `go-settlement` trong repo [payment-switch](https://github.com/iamkanishka/payment-switch): sau khi chốt kỳ, đánh dấu các vị thế đã quyết toán;
kết nối RTGS chỉ được mô phỏng. Phân tích nghiệp vụ: [ba bước chuyển tiền](../../../business/interbank-transfer-three-stages.md).
