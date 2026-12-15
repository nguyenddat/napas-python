# Feed giao dịch ACCEPTED cho bù trừ

## Thông tin chung

- **Tên luồng:** switching cung cấp giao dịch đã có kết quả cuối ACCEPTED cho service settlement (luồng 3).
- **Module sở hữu:** switching `payments`.
- **Trạng thái:** đã triển khai, LOCAL_DEMO.
- **Ngày cập nhật:** 13/12/2026.
- **Tác nhân và mục đích:** service settlement kéo feed khi chốt phiên; switching không gọi settlement.
- **Endpoint:** `GET /internal/clearing-feed?after=0&until=&limit=500`.
- **Mã nguồn liên quan:** [route](../../../../../../services/switching/modules/payments/routes/payments.py),
  [service feed](../../../../../../services/switching/modules/payments/services/clearing_feed.py),
  [gán sequence](../../../../../../services/switching/modules/payments/services/payments.py).

## Đầu vào và điều kiện gọi

Header `X-Settlement-Key` khớp `NAPAS_SWITCHING_SETTLEMENT_KEY` (khác khóa gateway/admin). `after` ≥ 0 là sequence cuối đã nhận,
`until` (tùy chọn) giới hạn watermark của snapshot, `limit` 1–500. Thiếu khóa/tắt demo 503 `CLEARING_FEED_DISABLED`, sai khóa 401.

## Đầu ra

```json
{
  "as_of":"2026-12-13T03:00:00+00:00","high_watermark":3,
  "unresolved":{"PROCESSING":{"count":0,"amount":0},"UNKNOWN":{"count":1,"amount":120000}},
  "items":[{"sequence":1,"payment_id":"UUID","receipt_id":"UUID","message_id":"MSG1","source_bank":"BANK_A",
            "destination_bank":"BANK_B","amount":250000,"currency":"VND","accepted_at":"2026-12-13T02:59:00+00:00"}],
  "has_more":false,"mode":"LOCAL_DEMO"
}
```

Chỉ trả giao dịch ACCEPTED trong `(after, high_watermark]` theo sequence tăng dần; REJECTED/UNKNOWN/PROCESSING không có trong `items`.
`unresolved` là số lượng/tổng tiền PROCESSING và UNKNOWN tại snapshot, để settlement ghi nhận phần chuyển kỳ sau.
Không trả tài khoản khách hàng hay instruction.

## Luồng xử lý

1. Khi `dispatch` lưu kết quả ACCEPTED, cùng transaction (đã giữ khóa payment) lấy thêm khóa `switching:clearing-sequence` rồi gán `clearing_sequence = max + 1` và `accepted_at`.
2. Feed đọc trong một transaction: watermark (giới hạn bởi `until`), số chưa có kết quả cuối, rồi các item.

Biểu đồ: luồng chốt phiên ở settlement thể hiện cả lời gọi feed — [sequence chốt phiên](../../../../settlement/handbook/modules/clearing/sequence-chot-phien.puml).

## Transaction và tính nhất quán

Mọi transaction gán sequence giữ khóa `switching:clearing-sequence` từ lúc đọc `MAX` tới commit nên chạy tuần tự:
sequence được gán và commit theo đúng thứ tự, không có giao dịch sequence nhỏ hơn commit sau watermark
(payment khác nhau vẫn xử lý song song ở các bước còn lại); settlement dùng `after` làm con trỏ mà không bỏ sót.
Không sửa/xóa sequence; ACCEPTED là kết quả cuối.

## Các trường hợp lỗi

| Tình huống | Kết quả trả về | Trạng thái dữ liệu | Hành động tiếp theo |
| --- | --- | --- | --- |
| Thiếu/sai khóa | 401, hoặc 503 khi chưa cấu hình | Không đổi | Cấu hình khóa riêng |
| `limit` ngoài 1–500 hoặc tham số âm | 422 | Không đổi | Sửa tham số |
| Lỗi kho | 503 `STORAGE_UNAVAILABLE` | Không đổi | Thử lại |

## Quyết định thiết kế và giới hạn

Người dùng chọn kéo feed HTTP (13/12/2026) thay cho đẩy sự kiện/broker; repo tham khảo dùng Kafka `settlement.events`.
Migration `.11` gán sequence cho payment ACCEPTED cũ theo thứ tự tạo; `accepted_at` cũ lấy xấp xỉ bằng `updated_at`.
