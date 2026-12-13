# Luồng 1 — xác thực ngân hàng/thành viên tại gateway

**Phạm vi 13/12/2026:** chỉ nhận diện ngân hàng gửi và kiểm tra quyền gửi message vào gateway.
Không đánh dấu switching, bù trừ hoặc quyết toán hoàn tất từ kết quả của luồng này.
[Checklist bốn luồng theo thứ tự](../reports/2026-12-13-business-flow-checklist.md) là điểm kiểm soát chuyển bước.

## Tác nhân và tiền đề

Ngân hàng gửi có backend signer, không phải trình duyệt member portal hoặc người vận hành trung tâm.
Quản trị đã đăng ký/phê duyệt hồ sơ, sinh cặp Ed25519 và lưu public key hiện hành theo participant code.
Thành viên có thể nhận khóa khi chưa ACTIVE; việc nhận khóa không tự kích hoạt ngân hàng.
Tại lúc gateway đọc registry, sender phải ACTIVE, code đúng và có public key Ed25519 hợp lệ.
Backend ngân hàng giữ private key tương ứng ở file/cấu hình riêng; không gửi PEM trong request.

Tiền đề dùng các biểu đồ chung, không lặp lại chi tiết portal trong flow gateway:

- [Hồ sơ, phê duyệt, escrow và trạng thái](../services/participants/handbook/modules/membership/api-quan-ly-thanh-vien.md).
- [Phiên member và nhận khóa một lần](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md).
- [Frontend portal/proxy/Blob](../../frontend/README.md),
  [member session](../../frontend/docs/member-session.puml), [member key](../../frontend/docs/member-key.puml).

Cookie member chỉ dùng cho portal và nhận khóa. Cookie operator/admin key chỉ cấp quyền vận hành trung tâm.
**Không danh tính nào trong hai nhóm này thay chữ ký ngân hàng gửi tại gateway.**

## Quyết định tại ranh giới nhận message

1. Ngân hàng ký nguyên bytes XML V08 gửi bằng `POST /v1/gateway/message`.
2. Gateway kiểm tra schema/header, content type/giới hạn body và XSD/parser an toàn trước ghi DB.
3. Với profile ký bật, gateway kiểm tra header và timestamp ±300 giây, HTTP đọc sender ACTIVE/current public key
   bằng credential backend đã cấu hình; lỗi registry từ chối, không tin khóa do request tự khai.
4. Gateway verify Ed25519 và kiểm tra source agent khớp sender, một message BANK_DEMO nguyên VND.
5. Trong BEGIN IMMEDIATE SQLite: kiểm tra sender+nonce và sender+MsgId, rồi commit receipt/auth/nonce/handoff nguyên tử.
   Retry trùng trả cùng receipt, conflict rollback; lỗi commit không được trả thành công.
6. Kết thúc luồng ở HTTP201 RECEIVED/PENDING. Không gọi execution hoặc quyết toán trong request này.

[PlantUML chuẩn](../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml)
và [SVG](../services/gateway/handbook/modules/ingress/sequence-ingress-local.svg) đặt cạnh API docs.

## Chính xác bytes được ký

Profile **LOCAL_ED25519_V1**, không phải đặc tả NAPAS/ngân hàng được phê duyệt.
Nội dung ASCII có bảy dòng LF, không LF cuối:

```text
NAPAS-LOCAL-ED25519-V1
POST
/v1/gateway/message
<X-Participant-ID đã trim>
<X-Timestamp ms dạng decimal chuẩn sau parse>
<X-Nonce đã trim>
<SHA-256 hex chữ thường của nguyên bytes XML thực gửi>
```

X-Signature là base64 chuẩn của signature Ed25519 64 byte; không canonicalize hoặc serialize lại XML.
Sender code và nonce giới hạn ASCII theo [profile đầy đủ](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).
Đổi bytes/path/danh tính làm chữ ký không còn hợp lệ. Sau freshness window, retry phải ký lại cùng bytes/MsgId
với timestamp/nonce mới, không tạo XML/ý định khách hàng khác chỉ vì mất response.

## Lỗi và bằng chứng

| Tình huống | Kết quả trước khi ghi receipt |
| --- | --- |
| Sender INACTIVE/SUSPENDED/TERMINATED hoặc không có registry record | 401 |
| Cookie member hợp lệ nhưng không signature | 401, không coi portal login là bank auth |
| Key khác, raw bytes bị đổi, signature thiếu/sai, timestamp cũ/tương lai ngoài cửa sổ | 401 |
| Thiếu cấu hình lookup, lỗi HTTP/timeout/khóa registry thiếu hoặc không parse được | 503 |
| XML/header/profile sai | 413/415/422 hoặc 401 theo ranh giới schema/signature thực tế |
| Sender+nonce đổi envelope hoặc sender+MsgId đổi nguyên XML bytes | 409, rollback |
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

Đã chạy ba test hiện có: crypto/profile, durable nonce/MsgId/concurrency và rollback cả bốn bảng ở
`services/gateway/tests/test_local_auth.py`, tất cả đạt. Không chạy lại toàn bộ test các luồng 2–4.

Đã chạy harness HTTP riêng với đúng hai process participants/gateway và DB tạm: đăng ký/phê duyệt INACTIVE,
AES escrow, member login/claim key một lần không admin PEM export, kích hoạt ACTIVE rồi ký/verify thật.
Các ca lỗi trong bảng được kiểm tra; thay key/NULL/malformed chỉ fault-injection vào registry của **DB tạm**,
không gọi đó là API key rotation. Cuối kiểm tra có đúng một receipt/auth/handoff, không có switch_payment;
không có worker, clearing, settlement hoặc DB thật tham gia. Process test đã dừng.
Chi tiết command/kết quả và phần frontend có tại [checklist](../reports/2026-12-13-business-flow-checklist.md).
