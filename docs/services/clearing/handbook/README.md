# Handbook service clearing

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** 2. Bù trừ. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Gom các giao dịch thành công trong một kỳ và tính cho mỗi thành viên một số phải thu hoặc phải trả ròng.
Bù trừ không gộp các giao dịch thành một giao dịch; kết quả là nghĩa vụ ròng của từng thành viên trong kỳ.

Ví dụ: trong kỳ, A chuyển cho B 100 và B chuyển cho A 30. Sau bù trừ, A phải trả ròng 70, B được nhận ròng 70.

## Trách nhiệm dự kiến

- Nhận giao dịch đã ghi sổ từ [ledger](../../ledger/handbook/README.md) và cộng dồn vị thế theo cặp thành viên, theo loại tiền.
- Mở, chốt và đóng kỳ bù trừ; mỗi giao dịch chỉ thuộc đúng một kỳ.
- Khi chốt kỳ, tính nghĩa vụ ròng đa phương của từng thành viên; tổng phải thu bằng tổng phải trả.
- Đối chiếu tập giao dịch của kỳ với ledger trước khi gửi sang quyết toán.
- Gửi nghĩa vụ ròng đã chốt sang [settlement](../../settlement/handbook/README.md).

## Không thuộc phạm vi

- Chuyển tiền thật theo nghĩa vụ ròng: thuộc `settlement`.
- Quyết định chấp nhận từng giao dịch: thuộc pipeline 1.

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `ledger` | Giao dịch đã ghi sổ |
| Vào | Lịch hoặc quản trị | Yêu cầu chốt kỳ |
| Ra | `settlement` | Mã kỳ, nghĩa vụ ròng của từng thành viên theo loại tiền |
| Vào | Quản trị | Truy vấn vị thế hiện tại và kết quả các kỳ |

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `clearing_cycles` (mã kỳ, thời gian mở/chốt, trạng thái), `clearing_items` (giao dịch thuộc kỳ),
`net_positions` (thành viên, loại tiền, phải thu/phải trả ròng của kỳ).

## Chưa quyết định

- Quyết toán ròng theo kỳ hay từng món; nếu từng món thì service này có thể không cần.
  Xem [hai mô hình](../../../business/interbank-transfer-three-stages.md#5-hai-mô-hình-cần-phân-biệt).
- Độ dài kỳ, chốt theo lịch hay gọi tay.
- Giao dịch đến đúng lúc chốt kỳ thuộc kỳ nào.
- Xử lý khi chốt kỳ bị lỗi giữa chừng.
- Có gộp với `settlement` như repo tham khảo hay không.

## Tham khảo

Phần netting của `go-settlement` trong repo [payment-switch](https://github.com/iamkanishka/payment-switch): mỗi giao dịch thành công cập nhật vị thế ròng
theo cặp thành viên và loại tiền; kỳ được chốt qua `POST /api/v1/settlement/trigger`.
Phân tích nghiệp vụ: [ba bước chuyển tiền](../../../business/interbank-transfer-three-stages.md).
