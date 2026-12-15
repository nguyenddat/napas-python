# Cổng thành viên và bàn giao khóa

**Đã triển khai, cập nhật 13/12/2026.** Frontend Next.js App Router đặt tại `frontend/`, ngang cấp `services/` và `demo/src_bank/`.
Frontend chỉ chuyển tiếp các endpoint thành viên trong allowlist qua `/api/member/*`; không nhận hoặc sử dụng `X-Admin-Key`.

## Biểu đồ tuần tự — phiên thành viên và nhận khóa

[Nguồn phiên thành viên](sequence-phien-thanh-vien.puml) · [SVG phiên](sequence-phien-thanh-vien.svg).

![Phiên thành viên phía backend](sequence-phien-thanh-vien.svg)

[Nguồn nhận khóa một lần](sequence-ban-giao-khoa.puml) · [SVG nhận khóa](sequence-ban-giao-khoa.svg).

![Giải mã và commit bàn giao khóa trước HTTP response](sequence-ban-giao-khoa.svg)

[Nguồn chứng minh sở hữu khóa](sequence-dang-ky-khoa.puml) · [SVG chứng minh khóa](sequence-dang-ky-khoa.svg).

![Challenge, ký phía thành viên, ghi bằng chứng và điều kiện kích hoạt](sequence-dang-ky-khoa.svg)

Cookie thành viên chỉ bảo vệ portal/nhận khóa, không xác thực message gửi tới gateway.
Biểu đồ frontend riêng về proxy/Blob/UI được liên kết tại [frontend README](../../../../../../frontend/README.md), không sao chép vào backend.

## Cấu hình và tương thích phê duyệt

Đặt cấu hình phía participants, ngoài Git:

```dotenv
NAPAS_PARTICIPANTS_ADMIN_KEY=<ADMIN_SECRET_TOI_THIEU_32_KY_TU>
NAPAS_PARTICIPANTS_OPENBAO_URL=https://openbao:8200
NAPAS_PARTICIPANTS_OPENBAO_TOKEN_FILE=/private/app/token
NAPAS_PARTICIPANTS_OPENBAO_CA_FILE=/private/ca/ca.pem
NAPAS_PARTICIPANTS_MEMBER_ORIGIN=http://localhost:3000
NAPAS_PARTICIPANTS_SECURE_COOKIES=false
```

Thư mục token/CA nằm ngoài source, chỉ operator được ghi và app mount read-only; token được đọc lại mỗi thao tác.
Xem [runbook OpenBao local](../../kms-local.md) về bootstrap, TLS, token hữu hạn, audit và backup.
Chế độ tương thích không cấu hình OpenBao vẫn hỗ trợ `NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET`, base64 đúng 32 byte,
khác admin key và giữ ổn định khi còn escrow AES; không cần secret này trong stack Transit mới.
Chỉ đặt `SECURE_COOKIES=false` cho kiểm tra loopback HTTP; vận hành HTTPS dùng `true` (mặc định).
Frontend dùng `PARTICIPANTS_URL` và `MEMBER_ORIGIN` khớp Origin ở trên; không biến nào có tiền tố `NEXT_PUBLIC`.
Không ghi mật khẩu, cookie, khóa riêng hoặc secret vào log, ảnh, analytics, localStorage hay sessionStorage.

Khóa Ed25519 vẫn được sinh độc lập đúng lúc phê duyệt. Khi cấu hình OpenBao, một named Transit key AES-256-GCM
mã hóa trực tiếp PEM với AAD UUID thành viên; không có DEK riêng/KDF, không phải HSM phần cứng.
Public key, bản mã và hồ sơ được commit trong cùng transaction. Chế độ AES tương thích dùng secret 32 byte và nonce ngẫu nhiên 12 byte.
Phản hồi duyệt vẫn là HTTP 201, các trường hồ sơ/public key được giữ, nhưng `private_key` là `null`.
**Caller quản trị phải chấp nhận giá trị nullable này và chuyển việc nhận khóa sang thành viên.** Không có caller runtime trong repo đọc trường này;
kiểm thử hợp đồng cũ vẫn kiểm tra nhánh tương thích, kiểm thử mới kiểm tra nhánh mã hóa.

Không có OpenBao/AES thì approval mặc định trả 503. Chỉ khi đặt rõ `NAPAS_PARTICIPANTS_ALLOW_ADMIN_KEY_EXPORT=true`
mới cho nhánh cũ trả PEM một lần cho admin, không giữ escrow portal; OpenBao/AES luôn ưu tiên kể cả có opt-in.
Cấu hình OpenBao thiếu một phần hoặc lỗi TLS/token/service trả 503, tuyệt đối không fallback AES/plaintext.
Không bật escrow sau đó để mong lấy lại khóa đã loại bỏ.
Thành viên cũ có `UNAVAILABLE`; không backfill, không tự sinh lại hoặc đổi public key.
Kích hoạt yêu cầu bằng chứng sở hữu khóa ở mục dưới; chưa tích hợp HSM. Xác thực ngân hàng tại gateway dùng chữ ký request riêng, không dùng phiên portal.

## Cấp tài khoản bởi quản trị

Sau khi duyệt, quản trị gọi `PUT /v1/member/credentials/{code}` với `X-Admin-Key` hiện có và JSON `{"password":"<MAT_KHAU_RIENG>"}`.
Mật khẩu dài 12–128 ký tự, riêng cho từng tổ chức, được gửi cho đầu mối thành viên qua kênh riêng.
Endpoint không cho thành viên tự cấp tài khoản, tự duyệt hoặc quản lý tài khoản khác.
Đặt lại mật khẩu thu hồi mọi phiên cũ, không đổi khóa. DB chỉ lưu salt/hash scrypt (N=32768, r=8, p=3), không lưu mật khẩu gốc.
Có thể cấp bằng đoạn Python chạy trong terminal quản trị, không ghi secret vào đối số shell hoặc file:

```python
from getpass import getpass
import httpx

code = input("Mã thành viên: ")
admin = getpass("Khóa quản trị: ")
password = getpass("Mật khẩu riêng mới (12–128 ký tự): ")
response = httpx.put(
    f"http://127.0.0.1:8001/v1/member/credentials/{code}",
    headers={"X-Admin-Key": admin},
    json={"password": password},
    timeout=15,
)
print("HTTP", response.status_code)
```

## API và transaction

| Endpoint | Đầu vào/quyền | Kết quả |
| --- | --- | --- |
| `POST /v1/member/login` | Origin chính xác, JSON `code`, `password` | 200, cookie HttpOnly/SameSite=Strict, TTL một giờ |
| `GET /v1/member/me` | Cookie phiên | Hồ sơ, public key, `approval_status=APPROVED`, `key_status` |
| `POST /v1/member/logout` | Origin và cookie | Thu hồi phiên, xóa cookie |
| `POST /v1/member/private-key` | Origin và cookie; không nhận định danh tổ chức đích | Tệp PEM attachment hoặc 409 |
| `POST /v1/member/key-registration/challenge` | Origin và cookie; body rỗng, không query | 200, `challenge`, `expires_at` |
| `POST /v1/member/key-registration` | Origin và cookie; JSON `challenge`, `signature` | 200, `{"registered":true}` |
| `PUT /v1/member/credentials/{code}` | Khóa quản trị | 200, đã lưu hash và thu hồi phiên |

**Idempotency-Key (15/12/2026):** `private-key`, `key-registration/challenge` và `key-registration` bắt buộc header
`Idempotency-Key` (UUID chữ thường), principal `member:<code>` lấy từ phiên. Khóa được tra/lưu trong cùng transaction nghiệp vụ:
challenge gửi lại cùng khóa nhận lại đúng challenge đã cấp (không thay challenge mới); đăng ký gửi lại cùng khóa sau khi thành công
nhận `{"registered":true}` kèm `Idempotent-Replayed: true`. `private-key` không bao giờ phát lại và không lưu PEM:
gửi lại cùng khóa sau khi đã giao trả 409 `IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE`. Miễn khóa: `login`, `logout`
và `PUT /v1/member/credentials/{code}` (PUT idempotent theo ngữ nghĩa HTTP, body chứa mật khẩu nên không băm vào bản ghi).
Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

Cookie có Path `/api/member` để dùng qua frontend; client HTTP kiểm tra backend trực tiếp phải gửi Cookie header rõ ràng.
Không đổi Path thành `/v1/member` khi dùng Next proxy: trình duyệt chỉ thấy `/api/member/*`.
Backend không bật CORS cho browser gọi trực tiếp; tích hợp trình duyệt dùng cùng origin của frontend.
Token phiên ngẫu nhiên 256 bit, chỉ SHA-256 digest được lưu DB. Đăng nhập mới thu hồi phiên trước; thành viên TERMINATED không được đăng nhập/nhận khóa.
Đăng nhập sai năm lần tạm khóa tài khoản 15 phút, thông báo chung không phân biệt tài khoản không tồn tại/sai mật khẩu/đang khóa.
Đây là giới hạn theo tài khoản; chưa có hệ thống chống lạm dụng theo IP hoặc IAM/MFA.

### Ví dụ hợp đồng HTTP cho B

Ví dụ dưới đây gọi backend trực tiếp để mô tả chính xác hợp đồng; các giá trị trong dấu `<...>` là placeholder, không phải credential thật.
Frontend chuyển tiếp cùng method, JSON và cookie qua `/api/member/login`, `/api/member/me`, `/api/member/logout`, `/api/member/private-key`.
Không gửi `X-Admin-Key` từ trình duyệt. Backend nhận mã thành viên đã trim, mẫu `^[A-Z0-9][A-Z0-9_-]{0,63}$`;
login nhận mật khẩu 1–128 ký tự, không trim, không cho trường JSON thừa. Credentials yêu cầu 12–128 ký tự.

```http
POST /v1/member/login HTTP/1.1
Host: participants.example.test
Origin: https://portal.example.test
Content-Type: application/json

{"code":"BANK-A","password":"<MEMBER_PASSWORD>"}
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: napas_member_session=<OPAQUE_SESSION_TOKEN>; HttpOnly; Max-Age=3600; Path=/api/member; SameSite=strict; Secure
Content-Type: application/json

{"authenticated":true}
```

Cookie không có Domain; `Secure` chỉ vắng khi cấu hình kiểm tra HTTP cục bộ. TTL cố định 3600 giây từ login,
GET me không gia hạn; DB kiểm tra thời hạn kể cả khi client tự giữ cookie cũ. Mỗi thành viên chỉ có một phiên còn hiệu lực.

```http
GET /v1/member/me HTTP/1.1
Host: participants.example.test
Cookie: napas_member_session=<OPAQUE_SESSION_TOKEN>
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id":"11111111-1111-4111-8111-111111111111",
  "application_id":"22222222-2222-4222-8222-222222222222",
  "code":"BANK-A",
  "legal_name":"Ngân hàng ví dụ A",
  "registration_number":"EXAMPLE-REG-A",
  "status":"INACTIVE",
  "created_at":"2026-12-13T00:00:00Z",
  "updated_at":"2026-12-13T00:00:00Z",
  "public_key":"<PUBLIC_KEY_PEM_OR_NULL>",
  "key_registered_at":null,
  "key_registration_required":true,
  "approval_status":"APPROVED",
  "key_status":"AVAILABLE"
}
```

`public_key` là PEM có ký tự xuống dòng JSON escaped `\n`, hoặc JSON `null` cho dữ liệu cũ thiếu khóa.
Không trả hash mật khẩu, digest phiên, bản mã khóa hay secret. `approval_status` luôn `APPROVED` vì chỉ hồ sơ đã duyệt mới có participant;
không dùng API này để đọc hồ sơ chờ duyệt hoặc bị từ chối. `status` là `INACTIVE`, `ACTIVE`, `SUSPENDED`;
thành viên `TERMINATED` bị từ chối phiên bằng 401. `INACTIVE`/`SUSPENDED` vẫn có thể đăng nhập và nhận khóa.

| `key_status` | Ý nghĩa và cách ghép frontend |
| --- | --- |
| `AVAILABLE` | Có bản mã xác minh giải mã được với credential/secret hiện tại; cho phép xác nhận tải một lần |
| `CLAIMED` | DB có `key_claimed_at`; không cho tải lại |
| `UNAVAILABLE` | Không có bản mã, lỗi OpenBao/TLS/token/secret hoặc bản mã hỏng; khóa tải, không tự tạo khóa mới |

Việc đọc trạng thái chỉ xác minh bản mã, không claim/xóa hoặc trả PEM. `AVAILABLE` là ảnh chụp tại thời điểm GET;
yêu cầu khác vẫn có thể claim trước lần POST tiếp theo. Sau khi khôi phục KMS/credential/secret, bản mã chưa claim có thể trở lại `AVAILABLE`.

```http
POST /v1/member/private-key HTTP/1.1
Host: participants.example.test
Origin: https://portal.example.test
Cookie: napas_member_session=<OPAQUE_SESSION_TOKEN>
Idempotency-Key: <UUID_CHU_THUONG>
Content-Length: 0
```

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="napas-private-key.pem"
Cache-Control: no-store

<PRIVATE_KEY_PEM_BYTES>
```

Body thực là PEM PKCS#8 Ed25519, không phải JSON hoặc base64 envelope. Tuyệt đối không gửi JSON `{}`, query,
body, `code`, UUID hoặc đường dẫn đích để tải hộ. Body có độ dài khác 0, query bất kỳ hoặc Transfer-Encoding bị từ chối 422;
đường dẫn `/v1/member/private-key/BANK-B` không tồn tại (404).
Chỉ xử lý Blob/tệp khi HTTP 200; không xử lý JSON lỗi thành tệp PEM. Sau lỗi có thể GET me để làm mới trạng thái,
không tự POST retry và không suy đoán đã nhận thành công từ lỗi mạng.

```http
POST /v1/member/logout HTTP/1.1
Host: participants.example.test
Origin: https://portal.example.test
Cookie: napas_member_session=<OPAQUE_SESSION_TOKEN>
Content-Length: 0
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: napas_member_session=""; HttpOnly; Max-Age=0; Path=/api/member; SameSite=strict; Secure; expires=<PAST_HTTP_DATE>
Content-Type: application/json

{"authenticated":false}
```

Thứ tự thuộc tính cookie không thuộc hợp đồng. Logout có tính lặp an toàn: thiếu/phiên cũ vẫn 200 và xóa cookie;
GET me hoặc claim với token đã logout trả 401.

```http
PUT /v1/member/credentials/BANK-A HTTP/1.1
Host: participants.example.test
X-Admin-Key: <ADMIN_SECRET>
Content-Type: application/json

{"password":"<NEW_MEMBER_PASSWORD_12_TO_128_CHARACTERS>"}
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"provisioned":true}
```

Endpoint quản trị này không dùng cookie thành viên/Origin để cấp quyền; thiếu/sai admin key vẫn bị từ chối dù đã login.
Không expose endpoint qua proxy thành viên. Cấp tài khoản không tạo phiên, không claim hoặc thay public/private key.

### Lỗi và CSRF

Mutation dùng phiên (`login`, `logout`, `private-key`, `key-registration/challenge`, `key-registration`) yêu cầu header `Origin` bằng chính xác
`NAPAS_PARTICIPANTS_MEMBER_ORIGIN`, gồm scheme, host và port; thiếu Origin, `null`, khác port hoặc dấu `/` cuối đều bị từ chối.
`Sec-Fetch-Site: cross-site` cũng bị từ chối dù Origin đúng. Không có CSRF token riêng: exact Origin cộng cookie SameSite Strict là cơ chế đang dùng.
GET me không yêu cầu Origin và không thay đổi trạng thái nghiệp vụ.

Mẫu lỗi an toàn:

```http
HTTP/1.1 401 Unauthorized
Cache-Control: no-store
Content-Type: application/json

{"detail":{"code":"AUTHENTICATION_FAILED","message":"Phiên đăng nhập không hợp lệ hoặc đã hết hạn."}}
```

| HTTP | `detail.code` | Tình huống |
| --- | --- | --- |
| 401 | `AUTHENTICATION_FAILED` | Login sai/không tồn tại/chưa cấp mật khẩu/bị khóa/TERMINATED; me/claim thiếu, sai, hết hạn hoặc bị thu hồi phiên |
| 400 | `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` | `private-key`/challenge/đăng ký thiếu hoặc sai `Idempotency-Key` |
| 401 | `ADMIN_AUTHENTICATION_FAILED` | Credentials thiếu/sai admin key |
| 403 | `ORIGIN_REJECTED` | Origin thiếu/sai hoặc Fetch-Site cross-site trên mutation thành viên |
| 404 | `MEMBERSHIP_NOT_FOUND` | Credentials cho code hợp lệ nhưng không có participant |
| 409 | `MEMBERSHIP_CONFLICT` | Claim lặp, không có bản mã chờ giao, thua cạnh tranh claim; challenge/proof khi chưa claim, đã đăng ký, sai/hết hạn hoặc thua cạnh tranh |
| 409 | `IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE` | Gửi lại `private-key` với khóa của lần đã giao PEM |
| 422 | `IDEMPOTENCY_KEY_REUSED` | Cùng khóa nhưng body khác lần đầu (ví dụ proof khác) |
| 422 | `VALIDATION_FAILED` | JSON/schema/code/password/cookie/header không hợp lệ; không echo dữ liệu đầu vào |
| 422 | `UNEXPECTED_TARGET` | Claim hoặc xin challenge có query/body/Transfer-Encoding |
| 503 | `MEMBERSHIP_KEY_GENERATION_FAILED` | Crypto/cấu hình giải mã lỗi; bản mã chưa bị xóa |
| 503 | `MEMBERSHIP_STORAGE_UNAVAILABLE` | DB/commit lỗi; rollback, không trả PEM |
| 503 | `ADMIN_ACCESS_NOT_CONFIGURED` | Credentials khi chưa cấu hình admin key |

`MEMBERSHIP_KEY_GENERATION_FAILED` là mã lỗi dùng chung hiện tại cho sinh/mã hóa/giải mã, không có nghĩa backend đã tự sinh lại khóa.
Không dựa vào thứ tự validation, chuỗi message hoặc header cookie để phân nhánh UI; dùng HTTP status và `detail.code`.
Đường dẫn không có route trả 404 mặc định `{"detail":"Not Found"}`; method không hỗ trợ trả 405 mặc định của FastAPI.

1. Xác thực phiên và lấy thành viên từ DB; không tin mã thành viên phía client.
2. Giải mã và xác minh AEAD; lỗi KMS/TLS/token/secret hoặc bản mã bị sửa trả lỗi an toàn, không xóa bản mã.
3. UPDATE kiểm tra UUID, bản mã vẫn đúng bản đã giải mã, chưa claim, thành viên chưa `TERMINATED` và phiên hiện tại còn tồn tại/chưa hết hạn;
   chỉ khi tất cả điều kiện đúng mới xóa bản mã, đặt `key_claimed_at`. Phiên bị thu hồi/hết hạn hoặc termination trong lúc giải mã trả401;
   cạnh tranh claim/thay bản mã trả409, không trả PEM và không xóa escrow còn pending.
4. Commit trước khi trả PEM. Cạnh tranh đồng thời chỉ một yêu cầu thành công; lỗi commit rollback, không trả khóa.

Mọi phản hồi API thành viên, kể cả lỗi, có `Cache-Control: no-store`; lỗi validation không echo mật khẩu.
Các thao tác dùng cookie kiểm tra Origin chính xác và từ chối `Sec-Fetch-Site: cross-site` tại frontend/backend.
Backend admin API vẫn yêu cầu `X-Admin-Key`, quyền phê duyệt trung tâm không đổi.
Frontend chỉ nạp hồ sơ sau hydration; khóa riêng chỉ nằm trong response/Blob tạm phục vụ download, không nằm trong SSR props hoặc state lưu bền.

**Giới hạn một lần:** commit/xóa khóa và gửi HTTP không thể là một transaction xuyên mạng.
Nếu response bị mất, trình duyệt đóng hoặc không lưu được tệp sau commit, không thể tải lại.
UI nêu điều này trước tải và yêu cầu đánh dấu xác nhận; lỗi tải không tự retry, UI đọc lại trạng thái.
Trạng thái `CLAIMED` nghĩa đã commit việc bàn giao, không khẳng định response đã đến client hoặc người dùng đã lưu tệp thành công.
Bản sao lưu DB cũ có thể còn bản mã: phải quản lý backup/secret riêng, không coi xóa bản ghi hiện hành là xóa mọi backup vật lý.

## Chứng minh sở hữu khóa Ed25519

**Đã triển khai, cập nhật 13/12/2026.** Khôi phục từ nhánh membership đã rà soát và nối migration `.10` sau head `.09`.
Thành viên chứng minh đang giữ private key tương ứng public key hiện hành trước khi quản trị được kích hoạt `ACTIVE`.
Không tải PEM lên server, không có API ký tập trung, không import khóa ký vào OpenBao Transit.
Bước chứng minh chỉ dùng public key trong DB, không gọi KMS hoặc giải mã escrow. Claim không có nghĩa đã chứng minh sở hữu.

1. `POST /v1/member/key-registration/challenge` với Origin/cookie, body rỗng và không query.
   Phiên còn hạn, thành viên chưa TERMINATED, chưa đăng ký và có public key. Luồng escrow phải đã claim;
   nhánh không có escrow chờ giao được phép không có claim marker chỉ khi `ALLOW_ADMIN_KEY_EXPORT=true` đang bật.
   Không nhận code, UUID hoặc public key từ caller.
2. Server trả `{"challenge":"<ASCII_TEXT>","expires_at":"<UTC_TIMESTAMP>"}`. Challenge có phân miền
   `napas:member-key-registration:v1`, UUID thành viên/phiên, SHA-256 PEM public key và nonce ngẫu nhiên 256 bit.
   Hạn tối đa năm phút hoặc hết phiên, tùy mốc nào đến trước; xin mới thay challenge cũ, không gia hạn phiên.
3. Thành viên ký **đúng byte ASCII của toàn bộ chuỗi challenge**, không thêm newline, không ký JSON, không hash trước.
   Chữ ký Ed25519 64 byte, base64 chuẩn có padding thành chuỗi 88 ký tự.
4. `POST /v1/member/key-registration` với JSON chỉ có `challenge` và `signature`. Server kiểm tra challenge đang lưu
   của đúng phiên/thành viên/khóa, hạn dùng và chữ ký với public key Ed25519 đã lưu.
5. Conditional UPDATE kiểm tra lại phiên, trạng thái, khóa hiện tại, điều kiện giao khóa, hạn challenge và marker chưa đăng ký;
   cùng transaction ghi `key_registered_at`, bản public key đã kiểm chứng, audit `member:<UUID>` và xóa challenge.
   Chỉ trả `{"registered":true}` sau commit; hai proof đồng thời chỉ một yêu cầu thành công.

Frontend portal có thẻ "Xác minh sở hữu khóa" sau khi `key_status=CLAIMED`: người dùng chọn tệp PEM,
trình duyệt import PKCS#8 và ký bằng WebCrypto Ed25519 ngay trên máy, rồi gửi qua proxy action `key-challenge`/`key-registration`.
Có thể ký cục bộ bằng Python cho backend ngân hàng (chỉ đọc PEM đã nhận trên máy thành viên):

```python
import base64
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_private_key

challenge = "<CHALLENGE_FROM_SERVER>"
private_key = load_pem_private_key(Path("napas-private-key.pem").read_bytes(), password=None)
signature = base64.b64encode(private_key.sign(challenge.encode("ascii"))).decode("ascii")
proof = {"challenge": challenge, "signature": signature}
```

Kích hoạt `ACTIVE` bị từ chối 409 khi `key_registration_required=true` mà chưa có bằng chứng cho đúng public key hiện hành;
UPDATE trạng thái lặp lại điều kiện này để chặn thay đổi đồng thời. Dữ liệu `ACTIVE`/`SUSPENDED` trước revision `.10`
được đánh dấu miễn proof để giữ quyền hoạt động cũ; xem [dữ liệu](du-lieu.md#chứng-minh-sở-hữu-khóa-và-dữ-liệu-cũ).
Proof không tự kích hoạt, không chứng minh kết nối hoặc HSM, không thay chữ ký request tại gateway.

## Migration và kiểm chứng

Revision `.05` nối `.04`, thêm năm cột nullable/mặc định trên participants và bảng `member_sessions`.
Revision `.10` nối `.09`, thêm ba cột bằng chứng khóa trên participants và hai cột challenge trên `member_sessions`.
Giữ nguyên dữ liệu, public key và trạng thái cũ; không cấp mật khẩu mặc định.
Downgrade xóa phiên/hash/bản mã chờ giao, gây mất khả năng nhận các khóa đang chờ; không downgrade trên dữ liệu cần giữ.
Không chạy migration vào DB thật trong quá trình kiểm tra; unittest và fixture tự tạo DB tạm.

Setup môi trường kiểm tra riêng từ gốc repository; chỉ trỏ URL vào database dùng dữ liệu giả của chính tác vụ:

```powershell
uv sync --all-packages --locked
$env:NAPAS_DATABASE_URL = 'postgresql+psycopg://napas@127.0.0.1:55433/member_portal_disposable'
uv run --locked alembic -c database/alembic.ini upgrade head
uv run --locked alembic -c database/alembic.ini current
uv run --locked --directory services/participants python main.py
```

Thiết lập các biến participants ở phần cấu hình trước khi chạy; cần duyệt hồ sơ rồi cấp credentials bằng endpoint quản trị.
Không có tài khoản/mật khẩu mặc định. Không dùng `create_all()` thay migration. Đối với dữ liệu cũ đã có public key,
upgrade giữ nguyên public key/status, hash và envelope vẫn null; cấp mật khẩu chỉ mở truy cập hồ sơ, không khôi phục private key.

Kiểm tra nhẹ, mỗi service một tiến trình riêng để tránh trùng module phẳng:

```powershell
uv run --locked --directory services/participants python -m unittest discover -s tests -v
uv run --locked --only-group database python -m unittest discover -s database/tests -v
uv run --locked ruff check database services/participants
uv run --locked ruff format --check database services/participants
uv run --locked python -m compileall -q database services/participants
```

Unittest dùng database PostgreSQL tạm đã áp dụng migration, bao phủ credentials sai, quyền quản trị/thành viên chéo,
CSRF, expiry/logout/reprovision/termination, cạnh tranh claim, crypto/storage rollback, bảo toàn public key cũ
và chứng minh khóa ([test_key_registration.py](../../../../../../services/participants/tests/test_key_registration.py)).
Đã kiểm tra OpenBao local bằng dữ liệu giả; xem [bằng chứng KMS](../../../../../reports/kms-local-2026-12-13.md).
Chưa chứng minh trên PostgreSQL production, HSM phần cứng hoặc tải lớn; không có tự dọn phiên hết hạn theo lịch.

Xem [hướng dẫn frontend](../../../../../../frontend/README.md) và [dữ liệu](du-lieu.md).
