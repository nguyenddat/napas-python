# Chốt phiên bù trừ

## Thông tin chung

- **Tên luồng:** chốt phiên bù trừ ròng đa phương (luồng 3).
- **Module sở hữu:** settlement `clearing`.
- **Trạng thái:** đã triển khai, LOCAL_DEMO.
- **Ngày cập nhật:** 15/12/2026 (mã yêu cầu chuyển sang header `Idempotency-Key`).
- **Tác nhân và mục đích:** operator NAPAS (thủ công) hoặc `cutoff_worker.py` (tự động, opt-in) đóng một phiên:
  gom giao dịch ACCEPTED trước điểm chốt, tính nghĩa vụ từng ngân hàng, ghi nhận phần chuyển kỳ sau.
- **Endpoint:** `POST /v1/clearing/batches`; đọc `GET /v1/clearing/batches`, `GET /v1/clearing/batches/{id}`,
  `GET /v1/clearing/payments/{payment_id}`.
- **Mã nguồn liên quan:** [route](../../../../../../services/settlement/modules/clearing/routes/clearing.py),
  [service chốt](../../../../../../services/settlement/modules/clearing/services/cutoff.py),
  [client feed](../../../../../../services/settlement/modules/clearing/services/feed.py),
  [repository](../../../../../../services/settlement/modules/clearing/repositories/clearing.py),
  [worker](../../../../../../services/settlement/cutoff_worker.py).

## Thông lệ áp dụng

Hệ thống bù trừ trả sau (ACH/DNS) chốt theo phiên có lịch: ngày làm việc và số phiên do hệ thống gán tại điểm chốt,
giao dịch đến sau điểm chốt vào phiên sau. Dự án áp dụng như sau (lịch thực tế của NAPAS chưa được xác nhận):

- Điểm chốt là snapshot feed switching: `high_watermark` (sequence ACCEPTED lớn nhất) và `as_of` tại trang đầu.
- `business_date` = ngày của `as_of` theo UTC+7 (Việt Nam không có giờ mùa hè); chưa áp lịch nghỉ/ngày làm việc kế tiếp.
- `cycle_number` tăng dần trong cùng `business_date`.
- Chốt tự động: mỗi `NAPAS_SETTLEMENT_AUTO_CUTOFF_INTERVAL` giây là một phiên, căn theo epoch; worker chốt phiên vừa kết thúc
  tại ranh giới, `request_id = uuid5(interval, slot)` nên nhiều worker/restart chỉ tạo tối đa một kỳ mỗi phiên.

## Đầu vào và điều kiện gọi

Header bắt buộc `Idempotency-Key` (UUID chữ thường); giá trị này đồng thời là `request_id` bền vững của kỳ. Không có body:
route không đọc body (body gửi kèm chỉ đi vào dấu vân tay idempotency, không đổi hành vi), không nhận `business_date`.
Quyền: cookie phiên operator do switching cấp (settlement xác minh qua `GET /v1/operator/me`) kèm `Origin` đúng
`NAPAS_SETTLEMENT_OPERATOR_ORIGIN`, hoặc `X-Admin-Key` của settlement. Frontend giữ khóa trên biểu mẫu để thử lại khi mất phản hồi.

Lớp HTTP dùng `run_staged` (scope `settlement:cutoff`, principal `settlement.operator`): kết quả thành công được lưu 7 ngày,
gửi lại cùng khóa nhận kỳ cũ kèm `Idempotent-Replayed: true`. Sau khi bản ghi idempotency hết hạn, `request_id` unique của kỳ
vẫn chặn tạo kỳ thứ hai. Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

## Đầu ra

```json
{
  "id":"UUID","request_id":"UUID","business_date":"2026-12-13","cycle_number":1,
  "cutoff_at":"2026-12-13T03:00:00+00:00","cutoff_trigger":"MANUAL","feed_watermark":3,
  "currency":"VND","state":"CLEARED","transaction_count":3,"gross_amount":190,
  "positions":{"BANK_A":-50,"BANK_B":30,"BANK_C":20},
  "obligations":{"BANK_A":{"payable":120,"receivable":70,"net":-50,"sent_count":2,"received_count":1}},
  "carry_over":{"processing":{"count":0,"amount":0},"unknown":{"count":1,"amount":9},"accepted_remaining":{"count":0,"amount":0}},
  "settlement_reference":null,"payment_ids":["UUID"],"mode":"LOCAL_DEMO"
}
```

`payment_ids` chỉ có ở tạo/chi tiết. `GET /v1/clearing/payments/{payment_id}` trả `PENDING` (đã nhận, chưa vào kỳ),
`BATCHED` hoặc `SETTLED_LOCAL`; 404 nếu settlement chưa nhận giao dịch từ feed.

## Luồng xử lý

0. HTTP: tra `idempotency_records`; đã lưu thì phát lại, cùng khóa khác body thì 422 (lớp này không áp dụng cho worker).
1. Retry: tìm kỳ theo `request_id`; có thì trả kỳ cũ, không kéo feed. Đọc sequence lớn nhất đã nhận.
2. Kéo feed `GET /internal/clearing-feed?after=N` (trang 500); trang sau dùng `until=watermark` để không vượt điểm chốt.
   Tối đa 40 trang; vượt thì hạ watermark về phần đã kéo, phần còn lại sang phiên sau. Sequence phải tăng và nằm trong (N, watermark].
3. Transaction ghi riêng: lưu item mới, bản đã có phải khớp tuyệt đối. Dữ liệu đã kéo vẫn giữ nếu phiên không có lệnh.
4. Transaction ghi chốt: kiểm tra lại `request_id`; chọn item chưa vào kỳ có sequence ≤ watermark theo thứ tự, tối đa 1000.
5. Tính phải trả/phải nhận/ròng từng ngân hàng; kiểm tra tổng ròng = 0, tổng phải trả = tổng phải nhận = tổng gộp, giới hạn 9e15.
6. Ghi kỳ (`business_date`, `cycle_number`, `carry_over`), gắn `batch_id` cho item, commit.
7. HTTP: lưu kết quả vào `idempotency_records` trong transaction riêng; bên lưu trước thắng.

## Biểu đồ tuần tự (PlantUML)

[Nguồn](sequence-chot-phien.puml) · [SVG](sequence-chot-phien.svg).

## Transaction và tính nhất quán

Không có transaction chung với switching: feed là đọc HTTP; tính đầy đủ dựa trên con trỏ `clearing_sequence` mà switching gán trong
cùng commit chuyển ACCEPTED (switching gán sequence dưới khóa riêng `switching:clearing-sequence` giữ tới commit nên thứ tự commit trùng thứ tự sequence).
Hai transaction ghi ở settlement giữ khóa advisory phạm vi `settlement`; `request_id` unique và `(business_date, cycle_number)` unique chống trùng.
Chốt song song cùng `request_id` trả một kỳ; khác `request_id` thì phiên sau chỉ nhận phần còn lại hoặc 409 không có lệnh.
Item chỉ thuộc một kỳ; kỳ không bị sửa sau khi chốt (trừ trạng thái quyết toán ở luồng 4, theo thứ tự FIFO của
(`business_date`, `cycle_number`); xem [quyết toán](../settlement/api-quyet-toan.md)). Chốt phiên và quyết toán dùng chung khóa ghi `settlement`.

## Các trường hợp lỗi

| Tình huống | Kết quả trả về | Trạng thái dữ liệu | Hành động tiếp theo |
| --- | --- | --- | --- |
| Không có phiên/khóa hợp lệ | 401 `ADMIN_AUTHENTICATION_FAILED`; thiếu Origin 403 | Không đổi | Đăng nhập lại |
| Switching không xác minh được phiên | 503 `OPERATOR_SESSION_UNAVAILABLE` | Không đổi | Thử lại |
| Thiếu/sai `Idempotency-Key` | 400 `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` | Không đổi | Gửi UUID chữ thường |
| Cùng khóa, body khác lần đầu | 422 `IDEMPOTENCY_KEY_REUSED` | Không đổi | Dùng khóa mới |
| Thiếu khóa feed | 503 `CLEARING_FEED_NOT_CONFIGURED` | Không đổi | Cấu hình khóa |
| Feed lỗi mạng, sai hợp đồng, sequence không tăng | 503 `SWITCHING_FEED_UNAVAILABLE` | Không tạo kỳ | Thử lại cùng `Idempotency-Key` |
| Feed khác bản đã nhận hoặc watermark lùi | 409 `CLEARING_FEED_CONFLICT` | Không tạo kỳ | Đối soát switching/settlement |
| Không có ACCEPTED mới trước điểm chốt | 409 `NO_ELIGIBLE_PAYMENTS` | Item đã kéo được giữ | Chờ giao dịch mới; worker coi là phiên rỗng |
| Bất biến bù trừ sai | 409 `NETTING_INVARIANT_FAILED` | Rollback | Đối soát dữ liệu |
| Lỗi kho | 503 `STORAGE_UNAVAILABLE` | Rollback | Thử lại |

## Quyết định thiết kế và giới hạn

- PROCESSING/UNKNOWN không bao giờ vào kỳ; số lượng/số tiền tại điểm chốt được ghi vào `carry_over` để operator thấy phần chuyển kỳ.
- Không tạo kỳ rỗng; chưa có lịch phiên cố định theo giờ, ngày nghỉ, hạn mức nghĩa vụ, phí hay nhiều loại tiền.
- Worker gọi service trong cùng tiến trình/database (không qua HTTP) nên không cần phiên operator.
- Kiểm thử: [test settlement](../../../../../../services/settlement/tests/test_clearing.py) và integration 6 tiến trình của switching.
