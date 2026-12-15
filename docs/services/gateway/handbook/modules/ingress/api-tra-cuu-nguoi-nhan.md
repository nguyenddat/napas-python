# Tra cứu tên người nhận qua NAPAS

## Thông tin chung

- **Tên luồng:** tra cứu tên chủ tài khoản nhận trước khi chuyển tiền liên ngân hàng.
- **Module sở hữu:** gateway `ingress` (cửa vào có ký), switching `payments` (định tuyến), adapter ngân hàng nhận.
- **Trạng thái:** đã triển khai cho profile LOCAL_ED25519 (envelope V2) và ngân hàng demo; chưa phải dịch vụ tra cứu của rail thật.
- **Ngày cập nhật:** 15/12/2026 (khoang luồng riêng ở adapter ngân hàng demo).
- **Tác nhân và mục đích:** khách hàng ngân hàng gửi nhập số tài khoản và chọn ngân hàng nhận. Ngân hàng gửi hỏi NAPAS,
  NAPAS định tuyến tới ngân hàng nhận, ngân hàng nhận trả tên hiển thị. Khách hàng không tự gõ tên người nhận.
- **Endpoint:**
  - `POST /v1/gateway/account-inquiry` (gateway, ngân hàng gửi ký).
  - `POST /internal/payments/account-inquiries` (switching, chỉ gateway, `X-Internal-Key`).
  - `POST /internal/switch/accounts/inquiry` (adapter ngân hàng nhận, chỉ switching, `X-Switch-Key`).
- **Mã nguồn liên quan:**
  [route gateway](../../../../../../services/gateway/modules/ingress/routes/account_inquiry.py),
  [service switching](../../../../../../services/switching/modules/payments/services/inquiry.py),
  [schema switching](../../../../../../services/switching/modules/payments/schemas/payments.py),
  [adapter ngân hàng demo](../../../../../../demo/src_bank/switching.py),
  [client ký phía ngân hàng gửi](../../../../../../demo/src_bank/gateway.py).

NAPAS không giữ danh bạ chủ tài khoản. Gateway và switching chỉ xác thực, kiểm tra tư cách thành viên và định tuyến.
Tên người nhận luôn do ngân hàng giữ tài khoản trả lời. Ngân hàng gửi không gọi thẳng ngân hàng nhận.

## Đầu vào và điều kiện gọi

Body JSON, tối đa 4096 byte, không nhận trường thừa:

```json
{"destination_bank":"BANK_B","account_number":"200001"}
```

- `destination_bank`: mã thành viên nhận, `^[A-Z0-9][A-Z0-9_-]{0,63}$`.
- `account_number`: `^[A-Za-z0-9-]{1,34}$`.
- Ngân hàng gửi **không** nằm trong body. Gateway lấy ngân hàng gửi từ `X-Participant-ID` sau khi chữ ký hợp lệ.

Header và chữ ký dùng [profile ký local](profile-local-ed25519.md), nhưng dòng path phải là `/v1/gateway/account-inquiry`.
Ký trên nguyên bytes JSON gửi đi:

```text
NAPAS-LOCAL-ED25519-V2
POST
/v1/gateway/account-inquiry
<participant>
<timestamp ms>
<nonce>
<Idempotency-Key, thường rỗng>
<SHA-256 hex của nguyên bytes JSON>
```

Dòng thứ bảy là giá trị header `Idempotency-Key` đã trim nếu có gửi; API chỉ đọc không cần khóa nên thường để trống (dòng rỗng).

Gateway yêu cầu `local_signed_ingress=true`; nếu tắt thì trả 503 `SIGNED_INQUIRY_DISABLED`.
Ngân hàng gửi phải ACTIVE với public key hiện hành, như các API ký khác.

## Đầu ra

HTTP 200, `Cache-Control: no-store`:

```json
{
  "participant_id":"BANK_A",
  "inquiry_id":"33333333-3333-4333-8333-333333333333",
  "destination_bank":"BANK_B",
  "account_number":"200001",
  "status":"FOUND",
  "account_name":"TRAN BINH"
}
```

- `FOUND`: `account_name` là tên hiển thị do ngân hàng nhận trả.
  Adapter demo đổi tên sang dạng không dấu, chữ hoa, tối đa 140 ký tự, như tên hiển thị trên ứng dụng ngân hàng thật.
- `NOT_FOUND`: `account_name` là `null`.
- `inquiry_id` do switching sinh cho mỗi lần hỏi để khớp phản hồi của adapter. Giá trị này không được lưu.

Kết quả chỉ xác nhận tài khoản tồn tại tại ngân hàng nhận ở thời điểm hỏi. Nó **không** giữ chỗ, không duyệt giao dịch và không bảo đảm lệnh chuyển sau đó được ghi có.

## Luồng xử lý

1. Gateway đọc tối đa 4096 byte rồi xác thực chữ ký thành viên ACTIVE trên đúng path tra cứu. Sau đó gateway kiểm tra body.
2. Gateway gửi `{source_bank, destination_bank, account_number}` tới switching bằng `X-Internal-Key`.
3. Switching xử lý trong `inquiry.inquire`:
   1. Từ chối tra cứu trong cùng ngân hàng (422 `SAME_BANK_INQUIRY`).
   2. Từ chối ngân hàng nhận không có trong `BANK_ENDPOINTS` (404 `BANK_NOT_CONNECTED`).
   3. Gọi participants để kiểm tra cả hai bên đều ACTIVE (409 `PARTICIPANT_NOT_ACTIVE` nếu không).
   4. Sinh `inquiry_id` rồi POST tới adapter ngân hàng nhận bằng `X-Switch-Key` của ngân hàng đó. Switching kiểm tra hợp đồng phản hồi:
      `inquiry_id` phải khớp, `FOUND` phải có tên dài 1–140, `NOT_FOUND` phải có tên `null`.
4. Adapter ngân hàng nhận từ chối nếu `destination_bank` không phải chính nó hoặc `source_bank` là chính nó (422).
   Adapter chỉ đọc tên chủ tài khoản theo số tài khoản và không trả số dư hay thông tin khác.
5. Gateway kiểm tra phản hồi switching khớp với ngân hàng gửi, ngân hàng nhận và số tài khoản đã hỏi rồi trả kết quả.

Phía ngân hàng demo, `POST /api/recipient-lookup` yêu cầu phiên khách hàng và CSRF.
Endpoint ký yêu cầu bằng khóa thành viên rồi gọi gateway, sau đó chuyển kết quả thành thông báo cho khách hàng:
- `FOUND` → 200 kèm tên.
- `NOT_FOUND` → 404.
- Gateway trả 404/409 → 409.
- Lỗi khác → 503.

Giao diện tra cứu khi khách hàng ngừng gõ 600 ms hoặc khi rời ô nhập. Nút chuyển tiền chỉ bật khi đã có tên.

## Biểu đồ tuần tự (PlantUML)

```plantuml
@startuml
title Tra cứu tên người nhận qua NAPAS (LOCAL_ED25519 envelope V2, đã triển khai)
actor "Khách hàng" as C
participant "Ngân hàng gửi\n(demo/src_bank)" as A
participant "Gateway\n/v1/gateway/account-inquiry" as G
participant "Participants" as P
participant "Switching\n/internal/payments/account-inquiries" as S
participant "Adapter ngân hàng nhận\n/internal/switch/accounts/inquiry" as B
database "Sổ ngân hàng nhận" as DB

C -> A: POST /api/recipient-lookup (phiên + CSRF)
alt không phải khách hàng / ngân hàng nhận không hợp lệ
  A --> C: 403 / 422
end
A -> A: ký envelope path /v1/gateway/account-inquiry
A -> G: POST JSON đã ký
G -> P: tra cứu ACTIVE + public key (X-Gateway-Key)
alt chữ ký/timestamp/thành viên không hợp lệ
  G --> A: 401 INGRESS_*
  A --> C: 503 thử lại
end
G -> S: POST {source_bank từ chữ ký, destination_bank, account_number}\nX-Internal-Key
alt cùng ngân hàng / chưa kết nối
  S --> G: 422 / 404
  G --> A: 422 / 404 BANK_NOT_CONNECTED
  A --> C: 409 hoặc 503
end
S -> P: require_active(source), require_active(destination)
alt một bên chưa ACTIVE
  S --> G: 409 PARTICIPANT_NOT_ACTIVE
  G --> A: 409
  A --> C: 409 ngân hàng nhận tạm thời không nhận
end
S -> B: POST {inquiry_id, source_bank, destination_bank, account_number}\nX-Switch-Key
note right of B: chạy trên khoang luồng riêng cho NAPAS (16 luồng),\nkhông xếp hàng sau yêu cầu khách hàng đang chờ NAPAS
B -> DB: SELECT tên chủ tài khoản theo số tài khoản (chỉ đọc)
B --> S: FOUND + tên hiển thị / NOT_FOUND
alt timeout, lỗi mạng hoặc sai hợp đồng
  S --> G: 503 BANK_INQUIRY_UNAVAILABLE
  G --> A: 503 ACCOUNT_INQUIRY_UNAVAILABLE
  A --> C: 503 chưa kiểm tra được, thử lại
else phản hồi hợp lệ
  S --> G: 200 kết quả + inquiry_id
  G -> G: kiểm tra khớp ngân hàng/số tài khoản đã hỏi
  G --> A: 200 FOUND/NOT_FOUND (no-store)
  A --> C: 200 tên người nhận / 404 không tìm thấy
end
@enduml
```

## Transaction và tính nhất quán

Luồng này chỉ đọc. Gateway, switching và participants không ghi database. Adapter chỉ đọc sổ ngân hàng nhận.
Không có transaction nào cần commit/rollback, và không có retry tự động. Khách hàng có thể hỏi lại; hỏi lặp không ảnh hưởng tiền.

## Các trường hợp lỗi

| Tình huống | Gateway trả | Ngân hàng demo trả khách hàng | Dữ liệu |
| --- | --- | --- | --- |
| Body > 4096 byte | 413 `MESSAGE_TOO_LARGE` | 503 | Không đổi |
| Sai header/chữ ký/timestamp, thành viên không ACTIVE | 401 `INGRESS_*` | 503 | Không đổi |
| Body sai schema hoặc có trường thừa | 422 `INVALID_INQUIRY_REQUEST` | 503 | Không đổi |
| Tra cứu cùng ngân hàng | 422 `INVALID_INQUIRY_REQUEST` | 422 (chặn trước tại ngân hàng gửi) | Không đổi |
| Ngân hàng nhận chưa có trong danh bạ switching | 404 `BANK_NOT_CONNECTED` | 409 | Không đổi |
| Một bên chưa ACTIVE | 409 `PARTICIPANT_NOT_ACTIVE` | 409 | Không đổi |
| Participants, switching hoặc adapter lỗi/timeout/sai hợp đồng | 503 `ACCOUNT_INQUIRY_UNAVAILABLE` | 503 | Không đổi |
| Không có tài khoản | 200 `NOT_FOUND` | 404 | Không đổi |

## Quyết định thiết kế và giới hạn

- Định tuyến qua NAPAS: ngân hàng gửi chỉ biết gateway, giống luồng thanh toán. Switching dùng cùng danh bạ `BANK_ENDPOINTS/BANK_KEYS`.
- Khoang luồng riêng (bulkhead, sửa 15/12/2026): adapter ngân hàng demo chạy tra cứu, ghi có và `/ready` từ NAPAS trên nhóm 16 luồng riêng,
  tách khỏi nhóm luồng phục vụ khách hàng. Trước khi sửa, khi 500 khách hàng cùng tra cứu, nhóm luồng chung (40) của mỗi ngân hàng
  kín vì khách hàng chờ NAPAS; tra cứu từ NAPAS tới ngân hàng nhận xếp hàng sau chính các yêu cầu đó, các ngân hàng chờ vòng lẫn nhau
  tới hết thời gian chờ 5 giây và mọi tra cứu trả 503. Kiểm thử `InboundBulkheadTests` chặn hồi quy.
- Thời gian chờ ở ba chặng bằng nhau (ngân hàng gửi → gateway 5 giây, gateway → switching 5 giây, switching → adapter 5 giây):
  khi adapter trả gần sát 5 giây, switching vẫn ghi 200 nhưng gateway đã trả 503. Kết quả vẫn an toàn vì luồng chỉ đọc; chưa đặt ngân sách thời gian giảm dần.
- NAPAS không lưu danh bạ chủ tài khoản. Dữ liệu chủ tài khoản thuộc ngân hàng nhận, nên tên luôn phản ánh sổ ngân hàng nhận tại thời điểm hỏi.
- Yêu cầu chỉ đọc nên không ghi nonce. Một yêu cầu đã ký có thể bị phát lại trong cửa sổ 300 giây; kẻ phát lại chỉ nhận lại đúng kết quả đó.
- Chưa giới hạn tần suất và chưa chống dò tìm (enumeration) số tài khoản. Chưa lưu nhật ký tra cứu để kiểm toán.
- Lệnh chuyển tiền gửi `recipient_name` lấy từ kết quả tra cứu. Ngân hàng gửi chưa đối chiếu lại tên ở phía server khi tạo lệnh,
  và ngân hàng nhận vẫn ghi có theo số tài khoản.

## Chưa quyết định

- Giới hạn tần suất theo thành viên/khách hàng và chính sách chống dò tìm.
- Thông điệp ISO 20022 cho tra cứu (ví dụ `acmt.023/024`) khi chuyển sang rail thật.
- Có lưu nhật ký tra cứu tại NAPAS hay không, và lưu bao lâu.
