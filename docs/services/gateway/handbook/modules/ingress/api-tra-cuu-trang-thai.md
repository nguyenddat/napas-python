# Tra cứu trạng thái bằng chữ ký của ngân hàng gửi

**Đã triển khai, 13/12/2026.** `POST /v1/gateway/status`, bật profile LOCAL_ED25519 (envelope V2 từ 15/12/2026), body JSON
đúng một receipt UUID: `{"receipt_id":"11111111-1111-4111-8111-111111111111"}`. Giới hạn raw body 4096 byte.
Chỉ ngân hàng gửi đã xác thực ACTIVE được xem receipt ký local của mình; sai chủ sở hữu/không tồn tại trả cùng 404.
Không nhận public key hoặc ngân hàng đích từ body, không cung cấp dữ liệu của thành viên khác.

Ký **nguyên bytes JSON thực sự gửi**, không tái serialize ở gateway, cùng Ed25519/header/freshness ±300 giây
như [profile ký](profile-local-ed25519.md), nhưng dòng path bắt buộc `/v1/gateway/status`:

```text
NAPAS-LOCAL-ED25519-V2
POST
/v1/gateway/status
<participant đã trim>
<timestamp ms decimal chuẩn>
<nonce đã trim>
<Idempotency-Key, thường rỗng>
<SHA-256 hex chữ thường của nguyên bytes JSON>
```

Nối bằng LF, không LF cuối. Dòng thứ bảy là giá trị header `Idempotency-Key` đã trim nếu có gửi; API chỉ đọc không cần khóa nên thường để trống (dòng rỗng). Chữ ký của `/message` không dùng lại cho `/status`.
Khác whitespace/order key JSON sẽ có hash khác; ngân hàng phải ký đúng buffer gửi.
Tra cứu chỉ đọc, không ghi/consume nonce vào bảng replay; đọc lặp trong freshness không gây tác động tiền.
Không gửi private key/token/admin key vào browser để gọi API này.

Response 200/no-store:

```json
{
  "receipt_id":"11111111-1111-4111-8111-111111111111",
  "delivery_state":"DELIVERED",
  "payment_id":"22222222-2222-4222-8222-222222222222",
  "processing_state":"ACCEPTED",
  "settlement_state":"PENDING",
  "mode":"LOCAL_DEMO"
}
```

Delivery: PENDING/LEASED/DELIVERED/FAILED. Payment có thể chưa tồn tại (payment_id và processing_state null,
settlement NOT_ELIGIBLE). UNKNOWN/PROCESSING vẫn chưa có kết quả cuối. ACCEPTED chỉ thực thi kho ngân hàng giả;
BATCHED chưa settle, chỉ SETTLED_LOCAL xác nhận sổ local. FAILED delivery không phải REJECTED payment.
Gateway đọc ownership/outbox trong snapshot, rồi HTTP tới switching để lấy trạng thái xử lý payment,
không đọc bảng switching trực tiếp. Không có transaction nguyên tử giữa hai lần đọc/HTTP.

**Cập nhật 13/12/2026 (luồng 3):** bù trừ/quyết toán đã tách sang [service settlement](../../../../settlement/handbook/README.md).
Khi payment `ACCEPTED`, gateway gọi `GET /internal/payments/{payment_id}/clearing` ở settlement bằng
`NAPAS_SETTLEMENT_KEY` (header `X-Gateway-Key`): 404 (settlement chưa nhận từ feed) là `PENDING`, 200 trả `PENDING/BATCHED/SETTLED_LOCAL`.
Settlement lỗi/chưa cấu hình trả `settlement_state="UNAVAILABLE"`, không chặn ngân hàng chốt kết quả xử lý.
Payment chưa ACCEPTED luôn `NOT_ELIGIBLE`.

Gateway cấu hình `NAPAS_SWITCHING_URL` (mặc định http://127.0.0.1:8002).
`GET /internal/payments/receipts/{UUID}` ở switching dùng X-Internal-Key bằng cặp
gateway `NAPAS_INTERNAL_KEY` / switching `NAPAS_SWITCHING_GATEWAY_KEY`; đây là API backend, không proxy browser.
Switching trả PaymentResult (không còn settlement_state/batch_id) hoặc 404 nếu chưa có payment; thiếu/sai key 503/401.
Gateway lỗi upstream trả 503 STATUS_UPSTREAM_UNAVAILABLE, không suy lỗi mạng thành chưa thanh toán.
Signed profile tắt trả 503 SIGNED_STATUS_DISABLED; JSON sai 422 INVALID_STATUS_REQUEST; quá lớn 413;
signature/identity/freshness sai 401 như profile; storage lỗi 503.

Chưa có callback/pacs.002 hoặc tự động cập nhật UI ngân hàng từ endpoint này; caller chủ động tra cứu.
Unit tests kiểm tra domain/path, ownership và processing/settlement; integration automatic/response-loss
kiểm tra trạng thái qua HTTP trước clearing, BATCHED sau chốt phiên và SETTLED_LOCAL sau settlement. [Bàn giao](api-ban-giao-tu-dong.md).
Báo cáo nghĩa vụ bù trừ theo kỳ: [API báo cáo bù trừ có ký](api-bao-cao-bu-tru.md).
