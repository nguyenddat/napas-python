# Profile local LOCAL_ED25519 (envelope V2)

**Đã triển khai, 13/12/2026; envelope V2 có `Idempotency-Key` và UETR bắt buộc từ 15/12/2026.** Đây là quyết định tương tác **local của bài tập**, không phải đặc tả
được NAPAS/ngân hàng phê duyệt. Mặc định `NAPAS_LOCAL_SIGNED_INGRESS=true`: ingress bắt buộc chữ ký,
thiếu cấu hình/khóa/chữ ký phải từ chối, không fallback unsigned.
`false` chỉ là opt-out **demo legacy UNSIGNED không an toàn**, phải cấu hình rõ ràng trên loopback với dữ liệu giả;
receipt legacy không có bằng chứng xác thực, không được coi là ngân hàng đã đăng nhập.

## Biểu đồ tuần tự — xác thực ngân hàng gửi

[Nguồn PlantUML](sequence-ingress-local.puml) · [SVG](sequence-ingress-local.svg).

![Xác thực gateway, chống replay và transaction receipt](sequence-ingress-local.svg)

Biểu đồ chỉ kết thúc ở RECEIVED/PENDING và bản ghi handoff, không chạy switching/clearing/settlement.
Tiền đề, bằng chứng và giới hạn được tổng hợp theo [luồng nghiệp vụ 1](../../../../../handbook/luong-1-xac-thuc-thanh-vien.md).

## Danh tính, khóa và nội dung ký

Gateway lấy `status` và `public_key` SPKI PEM Ed25519 từ
[`GET /internal/v1/participants/{X-Participant-ID}`](../../../../participants/handbook/modules/membership/api-tra-cuu-noi-bo.md)
qua HTTP backend với `X-Gateway-Key` = `NAPAS_PARTICIPANTS_LOOKUP_KEY` (credential chỉ đọc, khác admin key participants).
Chỉ thành viên ACTIVE được xác thực; không nhận public key trong request.
Không có cache khóa hoặc HSM trong profile này; thành viên thiếu/khác ACTIVE trả 401, thiếu cấu hình hoặc participants lỗi
và public key thiếu/không phải Ed25519 trả 503. Sau chữ ký hợp lệ và profile nghiệp vụ, gateway tra cứu thêm mọi ngân hàng nhận:
khác ACTIVE trả 422 `PARTICIPANT_UNACCEPTABLE`.
ACTIVE chỉ đạt được sau khi thành viên [chứng minh sở hữu khóa](../../../../participants/handbook/modules/membership/api-cong-thanh-vien.md#chứng-minh-sở-hữu-khóa-ed25519).
Khóa được sinh bởi quy trình participants hiện có; không có thay đổi escrow/KMS đang dùng.

`X-Participant-ID` khớp `[A-Z0-9][A-Z0-9_-]{0,63}`; `X-Nonce` khớp `[A-Za-z0-9_-]{16,128}`.
`Idempotency-Key` bắt buộc với `POST /v1/gateway/message` (UUID chuẩn chữ thường, cho phép dạng có ngoặc kép;
route chuẩn hóa trước khi xác thực), quy ước chung tại [Idempotency-Key](../../../../../handbook/idempotency.md).
Header chuỗi được trim như schema hiện có. Timestamp sau parse được biểu diễn thành số thập phân Unix milliseconds,
không dấu cộng/zero padding trong nội dung ký. X-Signature là base64 chuẩn, đúng 64 byte signature Ed25519.

Nội dung ký (envelope V2) là ASCII gồm **tám dòng**, nối bằng LF byte `0a`, **không newline ở cuối**:

```text
NAPAS-LOCAL-ED25519-V2
POST
/v1/gateway/message
<participant đã trim>
<timestamp Unix milliseconds dạng decimal chuẩn>
<nonce đã trim>
<Idempotency-Key đã chuẩn hóa, không ngoặc kép; chuỗi rỗng với API chỉ đọc>
<SHA-256 hex chữ thường của nguyên bytes HTTP XML>
```

Cùng envelope dùng cho các API chỉ đọc có ký (`/v1/gateway/status`, `/v1/gateway/account-inquiry`, `/v1/gateway/participants`,
`/v1/gateway/clearing-report`) với path tương ứng và dòng khóa rỗng. Đổi khóa sau khi ký làm hỏng chữ ký.
Envelope V1 (bảy dòng, không có dòng khóa) không còn được nhận.

Không ký JSON envelope, không canonicalize/re-serialize XML; đổi bất kỳ byte XML đều đổi hash.
Sign bằng Ed25519 trực tiếp trên nội dung trên, không prehash thêm. Method/path/domain được ràng buộc cố định.
Gateway không thêm/đổi namespace V08 và vẫn kiểm tra XSD an toàn trước xác thực.

## Freshness, profile nghiệp vụ và chống replay

Chênh lệch timestamp với thời điểm gateway bắt đầu nhận request phải trong **±300000 ms**, kể cả tương lai.
Sai cửa sổ trả 401 `INGRESS_TIMESTAMP_EXPIRED`; không lưu nonce hay receipt.
Chữ ký/identity sai trả 401 `INGRESS_AUTHENTICATION_FAILED`; thiếu config trả 503 `INGRESS_AUTH_NOT_CONFIGURED`.

Sau chữ ký: một `CdtTrfTxInf`, `NbOfTxs=1`, amount nguyên VND 1..999999999999,
`CLRG/BANK_DEMO`, source agent khớp sender, destination code hợp lệ và khác source,
tài khoản Othr/Id không rỗng, EndToEndId bằng MsgId, `PmtId/UETR` có mặt dạng UUIDv4 chữ thường.
Sai trả 422 `UNSUPPORTED_LOCAL_PROFILE`.
Đây là profile mô phỏng tiền giả, chưa có hạn mức nghĩa vụ/AML/FX/phí của rail thật.

Trong **cùng một transaction**, khóa advisory PostgreSQL theo thứ tự cố định Idempotency-Key → sender+nonce →
sender+MsgId → UETR (message khác khóa ghi song song, không có vòng chờ):

1. Idempotency-Key đã có với bytes khác: 422 `IDEMPOTENCY_KEY_REUSED`.
2. Sender+nonce đã dùng: luôn 409 `INGRESS_NONCE_REPLAYED`, kể cả request ký giống hệt — nonce chỉ chống replay.
3. Idempotency-Key đã có với cùng bytes: ghi nonce mới vào receipt cũ, trả 201 receipt cũ kèm `Idempotent-Replayed: true`.
4. Sender+MsgId đã có (khóa mới): 409 `INGRESS_DUPLICATE_MESSAGE` kèm `receipt_id` của chính ngân hàng gửi.
5. UETR đã có: 409 `INGRESS_DUPLICATE_UETR`, không trả receipt của lệnh kia.
6. Lệnh mới: receipt, bằng chứng key fingerprint + UETR, nonce, handoff và bản ghi idempotency được commit cùng nhau.
   Bất kỳ lỗi nào rollback toàn bộ.

Retry luôn xác thực lại ACTIVE/khóa hiện hành và freshness. Gửi lại phải giữ **cùng bytes XML và Idempotency-Key**,
ký lại với timestamp/nonce mới; không tái tạo CreDtTm/XML hoặc tạo lệnh khách hàng mới chỉ vì mất phản hồi.
Bản ghi idempotency giữ 7 ngày; sau đó lớp MsgId/UETR vẫn chặn lệnh trùng.
Nonce giữ bền vững, chưa có dọn TTL; không tái dùng nonce. Chưa có giới hạn lưu trữ/chống DoS production.
Legacy receipts không được backfill thành đã xác thực. Bằng chứng local nằm ở bảng riêng, không đổi
`verification_status=PENDING`; HTTP 201/RECEIVED vẫn chỉ là tiếp nhận.

## Bàn giao và phục hồi

Gateway có API nội bộ có key `GET /v1/gateway/receipts/{UUID}`, no-store;
thêm `local_security_profile` = `"LOCAL_ED25519_V2"` khi receipt có bằng chứng kèm UETR,
`"LOCAL_ED25519_V1"` cho receipt ký trước envelope V2 (không có UETR), null nếu legacy; switching nhận cả hai giá trị đã ký.
Switching bật `NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS=true` để từ chối tạo payment mới từ legacy
bằng 409 `INGRESS_NOT_AUTHENTICATED`; demo vẫn phải opt-in local và dùng operator/key.
Đổi cấu hình này không hồi tố payment đã có. Đã có [outbox transaction và worker local opt-in](api-ban-giao-tu-dong.md)
cho receipt ký; vẫn hỗ trợ vận hành chuyển receipt ID thủ công. Ý định switching và adapter có chống trùng bền vững.
Mất phản hồi sau bank commit phục hồi bằng reconcile cùng payment ID, không tự retry thành lệnh mới.

Hai bảng mới của revision `.08` nối `.07`:

- `ingress_local_authorizations`: receipt FK unique, sender+MsgId unique, fingerprint SHA256 PEM public key dùng xác thực;
  revision `.15` thêm cột `uetr` unique (null với lệnh cũ).
- `ingress_local_nonces`: sender+nonce unique, receipt FK, timestamp ms, hash bytes payload.

Database toàn cục chỉ hỗ trợ PostgreSQL; đã kiểm tra trên PostgreSQL local. Upgrade không đổi dữ liệu cũ.
Downgrade `.08` xóa bằng chứng/nonce; receipt còn PENDING, secured switching sẽ từ chối chúng.
Không downgrade DB đang dùng để thử lỗi. Thay đổi tư cách thành viên trong lúc HTTP/commit vẫn có race;
không dùng mô hình này để khẳng định production an toàn.

## Signer ngân hàng demo và kiểm chứng

Mỗi tiến trình ngân hàng demo là một ngân hàng; `BANK_DEMO_SIGNING_KEY_FILE` là đường dẫn PEM riêng phía server của chính ngân hàng đó,
ví dụ đường dẫn giả `C:/private/BANK_A.pem`. Cùng khóa dùng cho gửi lệnh và cho reconciler tra cứu status ký để chốt ghi nợ.
Chỉ dùng PEM đã nhận hợp lệ từ quy trình thành viên, file quyền riêng, không đưa vào source/browser/log.
Key được đọc lại mỗi lần, giới hạn 4096 byte; lỗi signer giữ UNKNOWN và không gửi unsigned.
Mỗi lệnh lưu UETR và Idempotency-Key riêng; bộ đối soát gửi lại lệnh chưa rõ kết quả với cùng bytes/khóa và nonce mới
(xem [Idempotency-Key](../../../../../handbook/idempotency.md#ngân-hàng-demo-mất-phản-hồi-và-gửi-lại-an-toàn)).
Không có cấu hình signer vẫn unsigned để giữ demo legacy; signed gateway sẽ từ chối, tiền giữ để đối soát.
Đã có [tra cứu trạng thái ký theo nguyên JSON bytes](api-tra-cuu-trang-thai.md), path riêng để chống dùng lẫn chữ ký message.

`services/gateway/tests/test_local_auth.py` kiểm tra đổi bytes/headers, khóa thiếu/sai, inactive,
stale/future, đổi Idempotency-Key sau khi ký, UETR thiếu/sai phiên bản, nonce replay, khóa dùng lại với bytes khác,
trùng MsgId/UETR, gửi đồng thời cùng khóa và rollback receipt/auth/nonce/idempotency khi commit lỗi.
`services/switching/tests/integration_local.py --signed` đã chạy năm HTTP process thật (hai ngân hàng) với key ngẫu nhiên trong
file riêng có ACL, đăng ký thành viên thật và gateway kiểm tra qua HTTP, sau đó payment/clearing/settlement.
Test opt-in admin PEM **chỉ trong kho tạm**; không thay KMS cấu hình thật. Xem [setup switching](../../../../switching/handbook/setup.md).
