# Luồng 1 — xác thực ngân hàng/thành viên tại gateway

**Phạm vi 13/12/2026:** chỉ nhận diện ngân hàng gửi và kiểm tra quyền gửi message vào gateway.
**Rà soát lại cùng ngày:** HEAD `7f7ec73` đã làm hỏng luồng này (ghép mất một nửa `870b15a`); đã hợp nhất và kiểm chứng lại,
xem [checklist](../reports/2026-12-13-business-flow-checklist.md#rà-soát-lại-luồng-1-trên-head-7f7ec73).
Không đánh dấu switching, bù trừ hoặc quyết toán hoàn tất từ kết quả của luồng này.
[Checklist bốn luồng theo thứ tự](../reports/2026-12-13-business-flow-checklist.md) là điểm kiểm soát chuyển bước.

## Tác nhân và tiền đề

Ngân hàng gửi có backend signer, không phải trình duyệt member portal hoặc người vận hành trung tâm.
Quản trị đã đăng ký/phê duyệt hồ sơ, sinh cặp Ed25519 và lưu public key hiện hành theo participant code.
Thành viên có thể nhận khóa khi chưa ACTIVE; việc nhận khóa không tự kích hoạt ngân hàng.
Thành viên phải [chứng minh sở hữu khóa](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md#chứng-minh-sở-hữu-khóa-ed25519)
(ký challenge bằng private key) trước khi quản trị được kích hoạt ACTIVE; kích hoạt sớm trả 409.
Tại lúc gateway đọc registry, sender phải ACTIVE, code đúng và có public key Ed25519 hợp lệ; ngân hàng nhận phải ACTIVE.
Backend ngân hàng giữ private key tương ứng ở file/cấu hình riêng; không gửi PEM trong request.

Tiền đề dùng các biểu đồ chung, không lặp lại chi tiết portal trong flow gateway:

- [Hồ sơ, phê duyệt, escrow và trạng thái](../services/participants/handbook/modules/membership/api-quan-ly-thanh-vien.md).
- [Phiên member, nhận khóa một lần và chứng minh sở hữu khóa](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md),
  [sơ đồ chứng minh khóa](../services/participants/handbook/modules/membership/sequence-dang-ky-khoa.puml).
- [Frontend portal/proxy/Blob](../../frontend/README.md),
  [member session](../../frontend/docs/member-session.puml), [member key](../../frontend/docs/member-key.puml).

Cookie member chỉ dùng cho portal và nhận khóa. Cookie operator/admin key chỉ cấp quyền vận hành trung tâm.
**Không danh tính nào trong hai nhóm này thay chữ ký ngân hàng gửi tại gateway.**

## Quyết định tại ranh giới nhận message

1. Ngân hàng ký nguyên bytes XML V08 (bắt buộc UETR UUIDv4) gửi bằng `POST /v1/gateway/message` kèm header `Idempotency-Key`.
2. Gateway kiểm tra schema/header, content type/giới hạn body và XSD/parser an toàn trước ghi DB.
3. Với profile ký bật, gateway kiểm tra header và timestamp ±300 giây, rồi đọc sender ACTIVE/current public key qua
   [tra cứu nội bộ](../services/participants/handbook/modules/membership/api-tra-cuu-noi-bo.md) bằng lookup key chỉ đọc
   (gateway không giữ admin key participants); lỗi registry từ chối, không tin khóa do request tự khai.
4. Gateway verify Ed25519 (`DbtrAgt` đã được kiểm tra khớp sender ở bước 2), kiểm tra một message BANK_DEMO nguyên VND,
   rồi tra cứu ngân hàng nhận: khác ACTIVE trả một 422 chung, không nêu bên nào.
5. Trong transaction giữ khóa theo thứ tự Idempotency-Key → sender+nonce → sender+MsgId → UETR (advisory PostgreSQL),
   rồi commit receipt/auth/nonce/handoff/bản ghi idempotency nguyên tử. **Cập nhật 15/12/2026:** gửi lại cùng khóa + cùng bytes
   (nonce mới) trả lại receipt cũ kèm `Idempotent-Replayed: true`; nonce đã dùng luôn 409 `INGRESS_NONCE_REPLAYED`;
   khóa mới nhưng MsgId cũ 409 `INGRESS_DUPLICATE_MESSAGE` kèm `receipt_id`; UETR cũ 409 `INGRESS_DUPLICATE_UETR`.
   Lỗi commit không được trả thành công. Xem [Idempotency-Key](idempotency.md).
6. Kết thúc luồng ở HTTP201 RECEIVED/PENDING. Không gọi execution hoặc quyết toán trong request này.

[PlantUML chuẩn](../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml)
và [SVG](../services/gateway/handbook/modules/ingress/sequence-ingress-local.svg) đặt cạnh API docs.

## Chính xác bytes được ký

Profile **LOCAL_ED25519** envelope V2 (từ 15/12/2026, thay V1 bảy dòng), không phải đặc tả NAPAS/ngân hàng được phê duyệt.
Nội dung ASCII có tám dòng LF, không LF cuối:

```text
NAPAS-LOCAL-ED25519-V2
POST
/v1/gateway/message
<X-Participant-ID đã trim>
<X-Timestamp ms dạng decimal chuẩn sau parse>
<X-Nonce đã trim>
<Idempotency-Key UUID chữ thường; rỗng với API chỉ đọc>
<SHA-256 hex chữ thường của nguyên bytes XML thực gửi>
```

X-Signature là base64 chuẩn của signature Ed25519 64 byte; không canonicalize hoặc serialize lại XML.
Sender code và nonce giới hạn ASCII theo [profile đầy đủ](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).
Đổi bytes/path/danh tính/Idempotency-Key làm chữ ký không còn hợp lệ. Retry phải ký lại cùng bytes/MsgId/UETR và cùng
Idempotency-Key với timestamp/nonce mới, không tạo XML/ý định khách hàng khác chỉ vì mất response.

## Lỗi và bằng chứng

| Tình huống | Kết quả trước khi ghi receipt |
| --- | --- |
| Sender INACTIVE/SUSPENDED/TERMINATED hoặc không có registry record | 401 |
| Ngân hàng nhận INACTIVE/SUSPENDED/TERMINATED/UNKNOWN (sau khi chữ ký hợp lệ) | 422 `PARTICIPANT_UNACCEPTABLE` |
| Cookie member hợp lệ nhưng không signature | 401, không coi portal login là bank auth |
| Key khác, raw bytes bị đổi, signature thiếu/sai, timestamp cũ/tương lai ngoài cửa sổ | 401 |
| Thiếu cấu hình lookup (`PARTICIPANT_LOOKUP_NOT_CONFIGURED`), lỗi HTTP/timeout/khóa registry thiếu hoặc không parse được (`PARTICIPANT_LOOKUP_UNAVAILABLE`) | 503 |
| XML/header/profile sai | 413/415/422 hoặc 401 theo ranh giới schema/signature thực tế |
| Thiếu/sai `Idempotency-Key` | 400 `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` |
| Cùng `Idempotency-Key`, bytes khác | 422 `IDEMPOTENCY_KEY_REUSED`, rollback |
| Nonce đã dùng; MsgId hoặc UETR đã có | 409 `INGRESS_NONCE_REPLAYED` / `INGRESS_DUPLICATE_MESSAGE` (+`receipt_id`) / `INGRESS_DUPLICATE_UETR`, rollback |
| Ghi/commit lỗi | 503, rollback receipt/auth/nonce/handoff |

Auth evidence giữ key fingerprint và receipt gốc; `verification_status` vẫn PENDING theo hợp đồng hiện có,
`local_security_profile` ở API receipt nội bộ mới phân biệt proof local với legacy.

## Mức sẵn sàng và các quyết định còn lại

Entry point bình thường mặc định `NAPAS_LOCAL_SIGNED_INGRESS=true`; runtime bên dưới không đặt flag,
dùng trực tiếp default và kiểm tra fail-closed. Không signature/identity hợp lệ trả 401;
có envelope hợp lệ nhưng thiếu cấu hình lookup/upstream lỗi trả 503, readiness thiếu key cũng 503.
`false` chỉ là opt-out **demo legacy UNSIGNED không an toàn** phải đặt rõ ràng, không dùng dữ liệu thật.
Caller unsigned cũ phải cấu hình signer/member ACTIVE/key hoặc opt-out demo có chủ ý; fixture legacy đã đặt false rõ ràng.
Không đổi schema/receipt cũ. Gate chuyển sang luồng 2 vẫn thuộc coordinator, không tự suy từ test luồng 1.

Registry được đọc mới cho từng request/retry, không cache. Guarantee hiện có là ACTIVE/current key **tại lần HTTP lookup**;
không có atomic transaction với thay đổi trạng thái/key trong participants sau lookup nhưng trước gateway commit.
Key fingerprint giúp truy vết, không khóa quyền đồng thời. Thêm một GET nữa không tạo tính nguyên tử.
Để chấp nhận local cần chốt mốc kiểm tra là lookup; nếu yêu cầu thu hồi có hiệu lực tuyệt đối tại commit,
cần hợp đồng authority/version/grant giữa hai bên, không giả định distributed transaction hoặc tự thêm ở bước docs.

Thay public key hiện hành làm signature cũ bị từ chối ở request sau, nhưng **chưa có workflow xoay/thu hồi key**, key ID/version,
chứng thư/CRL/OCSP hoặc chính sách thời điểm hiệu lực. SUSPENDED/TERMINATED là chặn tư cách thành viên hiện có,
không phải triển khai đầy đủ PKI revocation. Production còn cần quy tắc kết nối/TLS/mTLS, IAM và vòng đời khóa được phê duyệt.

## Kiểm chứng riêng luồng 1

**Chạy lại trên PostgreSQL, 14/12/2026** (sau khi bỏ hỗ trợ SQLite cho database NAPAS): unit test gateway 40, participants 52,
database 12 đều đạt trên database PostgreSQL tạm; harness HTTP 40 ca bên dưới chạy lại trên PostgreSQL tạm đã migrate head `.12`,
40/40 đạt. Đoạn dưới giữ mô tả lượt 13/12 trên SQLite làm lịch sử.

Bằng chứng hiện hành là lượt rà soát lại trên HEAD `7f7ec73` + bản hợp nhất (Linux, 13/12/2026), thay cho bằng chứng Windows trước đó
vì code tại HEAD đã không còn khớp. Unit test: gateway 37, participants 51 (gồm `test_key_registration.py`), database 10 đều đạt;
`test_local_auth.py` bao phủ chữ ký/freshness, sender và receiver ACTIVE, replay/idempotency đồng thời, rollback bốn bảng,
readiness và entrypoint HTTP mặc định fail-closed.

Harness HTTP riêng ngoài source chạy đúng hai process participants/gateway trên DB SQLite tạm đã migrate head `.10`,
không đặt `NAPAS_LOCAL_SIGNED_INGRESS`, AES escrow tạm, credential ngẫu nhiên; 40/40 ca đạt: phê duyệt INACTIVE không xuất PEM,
kích hoạt trước proof 409, claim một lần, proof sai khóa 409, proof đúng rồi kích hoạt, INACTIVE ký đúng 401, ACTIVE 201 và retry cùng receipt,
đổi bytes/sai khóa/thiếu chữ ký kèm cookie portal/timestamp ±301 giây 401, nonce/MsgId conflict 409, giả danh bằng khóa khác 401,
bên nhận SUSPENDED 422, bên gửi SUSPENDED/TERMINATED 401, admin key và lookup key không thay thế nhau, participants offline 503.
Cuối kiểm tra: một receipt/auth/handoff, `switch_payments=0`, verification PENDING; process test đã dừng.
Chi tiết lệnh và phần frontend tại [checklist](../reports/2026-12-13-business-flow-checklist.md).
