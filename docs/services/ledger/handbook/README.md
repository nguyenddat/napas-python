# Handbook service ledger

**Trạng thái:** **dự kiến**, chưa có code, member uv hoặc migration. Cập nhật 11/12/2026.
**Pipeline:** cuối pipeline 1, là đầu vào của pipeline 2. Xem [tổng quan](../../tong-quan-pipeline.md).

## Vai trò

Ghi lại tác động tài chính của từng giao dịch thành công theo nguyên tắc sổ kép, làm căn cứ cho bù trừ và đối chiếu.

## Trách nhiệm dự kiến

- Nhận yêu cầu ghi sổ từ [switch](../../switch/handbook/README.md) sau khi ngân hàng nhận chấp nhận.
- Ghi bút toán sổ kép: tổng nợ bằng tổng có cho mỗi giao dịch.
- Chỉ ghi thêm; điều chỉnh bằng bút toán mới, không sửa hoặc xóa bút toán cũ.
- Không ghi trùng khi cùng một giao dịch được gửi lại.
- Báo giao dịch đã ghi sổ sang [clearing](../../clearing/handbook/README.md).
- Cung cấp dữ liệu cho đối chiếu và tra soát.

## Không thuộc phạm vi

- Số dư tài khoản khách hàng: thuộc core banking của từng ngân hàng; hệ thống trung tâm không tự suy ra số dư nội bộ.
- Tính vị thế ròng: thuộc `clearing`.

## Giao tiếp dự kiến

| Chiều | Bên gọi / bên nhận | Nội dung |
| --- | --- | --- |
| Vào | `switch` | Mã giao dịch, ngân hàng gửi, ngân hàng nhận, số tiền, loại tiền |
| Ra | `clearing` | Sự kiện giao dịch đã ghi sổ |
| Vào | `clearing`, `settlement`, quản trị | Truy vấn bút toán để đối chiếu |

## Dữ liệu dự kiến

Tên bảng chỉ là gợi ý: `ledger_entries` (mã giao dịch, tài khoản sổ, nợ/có, số tiền, loại tiền, thời điểm), ràng buộc duy nhất theo mã giao dịch và chiều bút toán.

## Chưa quyết định

- Hệ thống tài khoản sổ (chart of accounts): theo thành viên, theo tài khoản quyết toán hay cả hai.
- Ghi sổ trước hay sau khi trả kết quả cho ngân hàng gửi.
- Báo sang clearing bằng HTTP hay bảng outbox.
- Có tách service hay gộp vào `switch`.

## Tham khảo

`go-ledger` của repo [payment-switch](https://github.com/iamkanishka/payment-switch): sổ kép chỉ ghi thêm trên Postgres, được ghi đồng bộ qua HTTP
ở bước cuối saga, chỉ sau khi ngân hàng nhận báo thành công.
