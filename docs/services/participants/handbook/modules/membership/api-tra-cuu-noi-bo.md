# Tra cứu thành viên cho gateway và switching

**Đã triển khai, cập nhật 13/12/2026.** Service `participants`, module `membership` sở hữu dữ liệu.

`GET /internal/v1/participants/{code}` chỉ đọc trạng thái và public key hiện hành; không đọc escrow, mật khẩu, phiên hoặc lịch sử.
Mỗi bên gọi có header và credential riêng (32–512 ký tự), cùng quyền chỉ đọc:

| Bên gọi | Header | Cấu hình participants | Cấu hình bên gọi |
| --- | --- | --- | --- |
| Gateway | `X-Gateway-Key` | `NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY` | `NAPAS_PARTICIPANTS_LOOKUP_KEY` |
| Switching | `X-Switching-Key` | `NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY` | `NAPAS_SWITCHING_PARTICIPANTS_LOOKUP_KEY` |
| Settlement | `X-Settlement-Key` | `NAPAS_PARTICIPANTS_SETTLEMENT_LOOKUP_KEY` | `NAPAS_SETTLEMENT_PARTICIPANTS_LOOKUP_KEY` |

Gửi nhiều hơn một header, gửi credential của bên này dưới header bên kia hoặc dùng admin key đều trả 401.
Settlement (13/12/2026) dùng lookup khi nạp tiền giả và trong readiness.
Switching dùng lookup này để kiểm tra ACTIVE trước khi tạo payment và trong readiness; switching không giữ admin key participants.
Operator sinh secret ngẫu nhiên riêng, khác admin key, đặt ngoài Git và cấp cùng giá trị cho
`NAPAS_PARTICIPANTS_LOOKUP_KEY` phía gateway. Credential này không có quyền quản trị hoặc thay đổi trạng thái;
gateway không còn giữ admin key participants.
Settings từ chối cấu hình khi một lookup key bằng admin key hoặc hai lookup key trùng nhau; thông báo validation không in lại secret đầu vào.
Không chuyển tiếp endpoint nội bộ qua proxy thành viên; dùng kết nối HTTPS tin cậy ngoài loopback.

Mã được trim, phân biệt hoa thường, theo `[A-Z0-9][A-Z0-9_-]{0,63}` như API quản trị.
Pipeline: (1) xác thực credential chuyên dụng và kiểm tra mã; (2) một SELECT `status, public_key` theo mã trong transaction đọc;
(3) kết thúc transaction rồi trả JSON và `Cache-Control: no-store`.

```json
{"status":"ACTIVE","public_key":"-----BEGIN PUBLIC KEY-----\n<BASE64>\n-----END PUBLIC KEY-----\n"}
```

`status` là `INACTIVE`, `ACTIVE`, `SUSPENDED`, `TERMINATED`; mã hợp lệ không tồn tại trả 200 với
`{"status":"UNKNOWN","public_key":null}`. `public_key` là PEM SubjectPublicKeyInfo hoặc `null` với dữ liệu cũ.
Public key không phải bí mật; không trả UUID, tên, private key hoặc bản mã. Không có mutation, không gọi KMS.

| HTTP / code | Tình huống |
| --- | --- |
| 401 `LOOKUP_AUTHENTICATION_FAILED` | Thiếu/sai credential; admin key không thay thế credential này |
| 503 `LOOKUP_NOT_CONFIGURED` | Chưa cấu hình credential tra cứu nào |
| 422 `VALIDATION_FAILED` | Mã/header không hợp lệ, không echo input hoặc secret |
| 503 `MEMBERSHIP_STORAGE_UNAVAILABLE` | Thiếu DB/lỗi truy vấn hoặc kết thúc transaction, không lộ lỗi nội bộ |

Lỗi có dạng `{"detail":{"code":"…","message":"…"}}`. Mọi response nội bộ có `Cache-Control: no-store`.

## Cách gateway dùng kết quả

Gateway gọi endpoint này qua [client tra cứu](../../../../../../services/gateway/modules/ingress/services/participants.py),
không redirect/proxy môi trường, deadline tổng `NAPAS_PARTICIPANTS_TIMEOUT_SECONDS` (mặc định 3 giây), body tối đa 2048 byte.
Chỉ thử lại khi **chưa kết nối được** (tối đa 3 lượt, mỗi lượt hạn kết nối `NAPAS_PARTICIPANTS_CONNECT_TIMEOUT_SECONDS`, mặc định 0,5 giây,
vẫn trong deadline tổng): request chưa tới participants và GET chỉ đọc nên an toàn; mỗi lượt ClusterIP chọn lại pod,
vượt được pod/node chết trước khi endpoint bị gỡ. Đã có phản hồi hoặc timeout đọc thì không thử lại.
JSON phải có đúng hai trường `status`/`public_key`; sai hợp đồng, HTTP khác 200 hoặc timeout trả 503 `PARTICIPANT_LOOKUP_UNAVAILABLE`.

- **Ngân hàng gửi (chế độ ký, mặc định):** khác `ACTIVE` hoặc `UNKNOWN` trả 401; public key thiếu/không parse được Ed25519 trả 503;
  chữ ký được kiểm bằng public key này, không nhận khóa do request tự khai.
- **Ngân hàng nhận:** chỉ tra cứu sau khi chữ ký bên gửi hợp lệ; khác `ACTIVE` gom thành một 422 `PARTICIPANT_UNACCEPTABLE`.
- **Chế độ legacy UNSIGNED (opt-out):** mọi mã tự khai phải `ACTIVE`, không phải xác thực ngân hàng.
- **Readiness gateway:** tra cứu mã thăm dò `READINESS-PROBE` để kiểm tra cấu hình, credential và kết nối; kết quả `UNKNOWN` là bình thường.

Trạng thái đọc là ảnh chụp tại lúc tra cứu, không khóa thành viên xuyên transaction ghi receipt ở gateway.
Đổi trạng thái/khóa sau lookup nhưng trước commit receipt không chặn request đang xử lý; xem [luồng 1](../../../../../handbook/luong-1-xac-thuc-thanh-vien.md).

Kiểm thử tại [test_membership.py](../../../../../../services/participants/tests/test_membership.py):
đủ trạng thái/UNKNOWN và public key, credential chuyên dụng không mở quyền quản trị, admin key không mở lookup,
thiếu cấu hình, lỗi DB an toàn, SELECT duy nhất và không đọc cột escrow/hash mật khẩu.
Chạy `uv run --locked --directory services/participants python -m unittest discover -s tests -v`.

Xem [API ingress](../../../../gateway/handbook/modules/ingress/api-nhan-message.md) và [mục lục](README.md).
