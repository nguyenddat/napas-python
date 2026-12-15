# Báo cáo bù trừ thành viên có chữ ký

## Thông tin chung

- **Tên luồng:** ngân hàng thành viên đọc nghĩa vụ bù trừ của chính mình theo từng kỳ.
- **Module sở hữu:** gateway `ingress` (cửa vào có chữ ký); dữ liệu thuộc service settlement, module `clearing`.
- **Trạng thái:** đã triển khai, LOCAL_DEMO.
- **Ngày cập nhật:** 13/12/2026.
- **Tác nhân và mục đích:** hệ thống backend của ngân hàng (demo: người dùng vận hành `ops`) đối chiếu nghĩa vụ phải trả/phải nhận
  sau mỗi phiên chốt trước khi quyết toán.
- **Endpoint:** `POST /v1/gateway/clearing-report`.
- **Mã nguồn liên quan:** [route gateway](../../../../../../services/gateway/modules/ingress/routes/clearing_report.py),
  [báo cáo settlement](../../../../../../services/settlement/modules/clearing/services/reports.py),
  [client demo](../../../../../../demo/src_bank/gateway.py).

## Đầu vào và điều kiện gọi

Header giống [profile ký LOCAL_ED25519, envelope V2](profile-local-ed25519.md) (dòng `Idempotency-Key` thường rỗng vì API chỉ đọc): `X-Participant-ID`, `X-Timestamp`, `X-Nonce`, `X-Signature`,
`Content-Type: application/json`. Dòng path trong envelope ký bắt buộc là `/v1/gateway/clearing-report`;
chữ ký của `/message` hoặc `/status` không dùng lại được. Ký nguyên bytes body thực sự gửi, tối đa 4096 byte.

Body là một trong hai dạng (không nhận trường khác, nhất là mã ngân hàng):

```json
{}
{"batch_id":"33333333-3333-4333-8333-333333333333"}
```

Thành viên phải ACTIVE với public key hiện hành; danh tính ngân hàng lấy từ chữ ký, không lấy từ body.
Như status ký, API chỉ đọc nên không ghi/consume nonce; đọc lặp trong cửa sổ ±300 giây không tác động tiền.

## Đầu ra

`{}` trả tối đa 20 kỳ gần nhất có giao dịch của ngân hàng (mới nhất trước):

```json
{
  "participant_id":"BANK_A",
  "batches":[{
    "id":"33333333-3333-4333-8333-333333333333",
    "business_date":"2026-12-13","cycle_number":1,"cutoff_at":"2026-12-13T03:00:00+00:00",
    "state":"CLEARED","currency":"VND",
    "obligation":{"payable":250000,"receivable":0,"net":-250000,"sent_count":1,"received_count":0},
    "settlement_reference":null,"mode":"LOCAL_DEMO"
  }],
  "mode":"LOCAL_DEMO"
}
```

`{"batch_id"}` trả `batch` gồm các trường trên và `transactions`: `payment_id`, `direction` (`SENT`/`RECEIVED`),
`counterparty`, `amount`, `accepted_at`, `sequence`; `message_id` chỉ hiển thị với lệnh ngân hàng tự gửi.
Ngân hàng không thấy vị thế hoặc nghĩa vụ của ngân hàng khác. `net = receivable - payable`; âm là ngân hàng phải trả.
`CLEARED` chưa phải quyết toán; chỉ `SETTLED_LOCAL` xác nhận sổ quyết toán giả local.

## Luồng xử lý

1. Gateway đọc body có giới hạn, xác thực chữ ký/ACTIVE/freshness qua participants (lookup chỉ đọc).
2. Kiểm tra schema body; gọi settlement `GET /internal/members/{bank}/clearing-batches[/{batch_id}]` bằng `X-Gateway-Key`.
3. Settlement đọc snapshot: chọn kỳ có giao dịch của bank (join bảng item), trả nghĩa vụ của riêng bank.
4. Gateway kiểm tra hình dạng phản hồi và gắn `participant_id`; ngân hàng demo kiểm tra lại `participant_id` trùng mã của mình.

## Biểu đồ tuần tự (PlantUML)

[Nguồn](sequence-bao-cao-bu-tru.puml) · [SVG](sequence-bao-cao-bu-tru.svg).

## Transaction và tính nhất quán

Không ghi dữ liệu. Settlement đọc trong một transaction REPEATABLE READ; gateway và settlement không có transaction chung.
Báo cáo phản ánh trạng thái tại thời điểm đọc: sau `settle-local`, cùng kỳ chuyển `SETTLED_LOCAL`.

## Các trường hợp lỗi

| Tình huống | Kết quả trả về | Trạng thái dữ liệu | Hành động tiếp theo |
| --- | --- | --- | --- |
| Profile ký tắt | 503 `SIGNED_REPORT_DISABLED` | Không đổi | Bật profile ký |
| Chữ ký, thời gian, thành viên không hợp lệ | 401 như profile | Không đổi | Ký lại đúng path/body |
| Body có trường lạ hoặc batch_id sai | 422 `INVALID_REPORT_REQUEST` | Không đổi | Sửa body |
| Kỳ không tồn tại hoặc không có giao dịch của ngân hàng | 404 `CLEARING_BATCH_NOT_FOUND` | Không đổi | Kiểm tra mã kỳ trong danh sách |
| Thiếu `NAPAS_SETTLEMENT_KEY`, settlement lỗi hoặc phản hồi sai hợp đồng | 503 `CLEARING_REPORT_UNAVAILABLE` | Không đổi | Thử lại sau |
| Body quá 4096 byte | 413 `MESSAGE_TOO_LARGE` | Không đổi | Gửi body đúng dạng |

## Quyết định thiết kế và giới hạn

- Người dùng chốt báo cáo thành viên qua API ký ở gateway (13/12/2026): ngân hàng chỉ có một cửa vào NAPAS, settlement không publish ra ngoài.
- Chưa có thông điệp ISO 20022 cho báo cáo bù trừ (ví dụ camt.*), chưa đẩy báo cáo chủ động; ngân hàng tự tra cứu.
- Báo cáo chỉ là dữ liệu mô phỏng local, không phải xác nhận nghĩa vụ pháp lý.
