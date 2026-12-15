# ADR: OpenBao Transit cho khóa riêng thành viên chờ bàn giao

**Ngày:** 13/12/2026. **Trạng thái:** thiết kế đã review độc lập và Supervisor chấp nhận R1/R2;
implementation local và acceptance đã chạy, đang chờ review implementation độc lập.
Xem [runbook](../services/participants/handbook/kms-local.md) và [kết quả thực thi](../reports/kms-local-2026-12-13.md).
**Phạm vi:** máy local, dữ liệu giả, bài tập lớn `napas-python`. Chủ bài toán đã cho phép chốt kiến trúc và triển khai trong phạm vi;
cổng review dưới đây nhằm tránh xung đột sở hữu và kiểm tra thiết kế, không yêu cầu chủ bài toán duyệt lại lựa chọn thường lệ.

## 1. Bài toán và mốc hiện tại

Mục tiêu dài hạn là mô phỏng chuyển tiền tài khoản VND liên ngân hàng: tiếp nhận/xác thực/chuyển mạch,
bù trừ nghĩa vụ và theo dõi quyết toán. [Phân tích toàn cục](../business/global-interbank-payment-analysis.md),
[ba bước](../business/interbank-transfer-three-stages.md) và [tác nhân](../business/interbank-transfer-actors.md)
phân biệt giao dịch khách hàng với nghĩa vụ giữa ngân hàng. Chúng không phải đặc tả NAPAS được cấp hay chứng nhận kết nối.
[Khảo sát core banking](../business/core-banking-vietnam-and-integration-standards.md) chưa chọn core/ngân hàng thật;
trung tâm không mặc định được gọi API ghi nợ/ghi có của ngân hàng.

| Năng lực | Bằng chứng mã hiện tại | Còn thiếu / giới hạn liên quan quyết định |
| --- | --- | --- |
| Hồ sơ đăng ký, duyệt/từ chối, thành viên INACTIVE/ACTIVE/SUSPENDED/TERMINATED, lịch sử | `services/participants/modules/membership/services/membership.py`, `repositories/membership.py`, `models/membership.py` | Một admin secret chung, actor `participants.admin`; chưa có danh tính cán bộ/maker–checker; kích hoạt thủ công |
| Sinh cặp Ed25519 độc lập khi duyệt, lưu public PEM | `approve_application`, migration `.04` | Chưa ký/xác minh giao dịch, chứng thư, thu hồi/đổi khóa ký; không được sinh lại khóa cũ để chữa thiếu PEM |
| Giữ hộ tạm PEM bằng AES-256-GCM | `services/member_security.py:encrypt_key/decrypt_key` trong module membership | Secret base64 32 byte ở cấu hình app, nonce 12 byte, AAD UUID; chưa KMS/HSM, chưa DEK riêng |
| Portal đăng nhập, phiên digest/scrypt, tải PEM một lần | `services/member_access.py`, `repositories/member_access.py`, `routes/member_access.py`, `tests/test_member_access.py` | GET me hiện giải mã để xác định AVAILABLE; commit trước trả PEM; mất response sau commit không tải lại |
| Proxy/UX thành viên | `frontend/app/api/member/[action]/route.ts`, `frontend/components/member-portal.tsx` | Allowlist bốn endpoint, no-store, không admin secret; B đang xác minh image dựng lại; không đổi UI trong ADR này |
| Ingress XML pacs.008.001.08, XSD/header và lưu receipt | `services/gateway/modules/ingress/routes/messages.py`, `services/receipts.py`, `models/receipt.py` trong ingress | Nguồn tự khai, chữ ký chỉ được lưu; `RECEIVED/PENDING`, chưa xác thực thành viên hoặc chuyển tiền |
| Ngân hàng giả lập | `demo/src_bank/gateway.py`, `banking.py`, `store.py`, `README.md` | SQLite riêng, giữ tiền SUBMITTING/RECEIVED/UNKNOWN; chưa signer, không ghi có người nhận hay quyết toán |
| DB chung và migration | `database/settings.py`, `session.py`, `metadata.py`, revisions `.01`–`.05` | Một head toàn cục, DBMS production chưa chọn; `.05` giữ envelope Text nullable; downgrade mất dữ liệu giao khóa |
| Chuyển mạch, clearing, settlement, HSM | Không có package nghiệp vụ triển khai tương ứng trong workspace | `napas-clone` chỉ tham khảo, không được coi năng lực Go/Java đó là code Python đã chạy |

Đường dẫn ngắn `services/...` trong các dòng membership ở bảng trên thuộc
`services/participants/modules/membership/`. Các kiểm thử hiện có là bằng chứng về ý định/hợp đồng được viết;
giai đoạn khảo sát này chưa chạy lại kiểm thử hoặc khẳng định kết quả runtime.

## 2. Tác nhân, custody và luồng tin cậy

- Chủ bài toán/giảng viên cần mô hình có thể giải thích và chạy tại local; người vận hành chịu trách nhiệm init/unseal/backup,
  cấp danh tính app và khôi phục. Supervisor điều phối review và lượt build; B sở hữu frontend và kiểm tra trình duyệt.
- Admin participants duyệt hồ sơ/cấp mật khẩu. Thành viên đăng nhập chỉ thấy hồ sơ/khóa của mình; người dùng chuyển tiền
  ở `demo/src_bank` là danh tính khác, không dùng cookie portal và chưa dùng private key được giao.
- Participants sinh PEM trong bộ nhớ, gửi qua TLS tới Transit để mã hóa; DB chỉ lưu public key và ciphertext.
  Khi claim, phiên xác định UUID → Transit giải mã với AAD UUID → UPDATE có điều kiện → commit → Next proxy → browser tải PEM.
  OpenBao giữ khóa AES bảo vệ; thành viên giữ PEM sau giao. Private Ed25519 không phải khóa Transit và không được dẫn xuất từ AES.
- DB reader chỉ có ciphertext; app có credential encrypt/decrypt; operator OpenBao có quyền quản trị riêng.
  Một máy local vẫn là một miền tin cậy quản trị: tách container không tạo phần cứng chống trích xuất hoặc nhiều tổ chức độc lập.
- Kênh gateway/demo độc lập luồng giao khóa. Không thêm RPC gateway/participants, ký giao dịch hoặc IAM ngân hàng trong tác vụ này.

## 3. Quyết định và phương án so sánh

**Chọn một OpenBao self-hosted, một named Transit key `napas-member-escrow`, mã hóa trực tiếp PEM chờ giao.**
Giữ Ed25519 ngẫu nhiên độc lập theo thành viên và tải private PEM PKCS#8 một lần theo yêu cầu.
Không triển khai DEK/KEK nhiều tầng, KDF theo ngân hàng hoặc lớp trừu tượng nhiều provider.
PEM nhỏ và vòng đời escrow ngắn không cần framework mã hóa dữ liệu tổng quát. Một khóa chung vẫn có blast radius tới
mọi escrow chưa claim; quyền dịch vụ và audit là lợi ích chính so với giữ AES secret trong app, không phải bảo đảm app không thấy PEM.

| Phương án | Ưu điểm theo phạm vi thật | Đánh đổi / kết luận |
| --- | --- | --- |
| AES secret cấu hình hiện có | Ít vận hành, dùng offline, đã có AAD và transaction/tests | App giữ trực tiếp secret mở mọi escrow, luân chuyển/backup/audit thủ công; giữ tương thích có chủ đích, không chọn cho stack KMS mới |
| Managed cloud KMS, ví dụ AWS KMS symmetric encrypt/decrypt | Nhà cung cấp vận hành kho khóa, có policy/audit | Cần account/IAM, mạng ngoài và phí; thêm phụ thuộc ngoài local; có thể bảo vệ PEM như dữ liệu nhưng không cần ở mốc này |
| OpenBao Transit local | Ranh giới dịch vụ encrypt/decrypt, ACL, audit và key versions, tự host | Thêm init/unseal/credential/backup/TLS, một điểm gián đoạn; chọn vì bài tập cần quản lý khóa tập trung chạy local |
| Thành viên tự sinh và đăng ký public key | Giảm custody của trung tâm, phù hợp mô hình ngân hàng tự chủ | Đổi onboarding và yêu cầu trung tâm sinh/giao PEM; chưa có proof-of-possession hoặc luồng đăng ký khóa; không chọn |
| Ký không xuất khóa trong HSM/Transit | Giảm bản sao private key ngoài kho | Đổi thành viên sang remote signer, cần profile ký và auth/API mới; trái yêu cầu download PEM hiện tại; không chọn |

AWS mô tả customer managed key có chi phí và quyền quản lý/audit riêng tại
[AWS KMS concepts](https://docs.aws.amazon.com/kms/latest/developerguide/concepts.html).
Quyết định không khẳng định mọi KMS đều cấm export hoặc OpenBao có chứng nhận phần cứng.

## 4. Phiên bản và hợp đồng Transit cần triển khai

Ngày khảo sát, [release chính thức v2.7.3](https://github.com/openbao/openbao/releases/tag/v2.7.3),
`GET https://api.github.com/repos/openbao/openbao/releases/latest` trả `v2.7.3`, published `2026-11-19T19:25:54Z`.
Chọn **2.7.3**, không dùng `latest` hoặc tài liệu `/next` làm chuẩn adoption. Cần xác minh tag/digest OCI chính thức
trước pull/build trong lượt được Supervisor cấp; giai đoạn này chưa kiểm tra registry/image hay chạy binary.

Đã đối chiếu [API Transit tại tag v2.7.3](https://github.com/openbao/openbao/blob/v2.7.3/website/content/docs/api/secret/transit.mdx)
và [tài liệu stable 2.7.x](https://openbao.org/docs/api/secret/transit/):

| Thao tác | Hợp đồng được chọn |
| --- | --- |
| Operator tạo khóa | `POST /v1/transit/keys/napas-member-escrow`, type `aes256-gcm96`, `derived=false`, `exportable=false`, `allow_plaintext_backup=false` |
| App mã hóa | `POST /v1/transit/encrypt/napas-member-escrow`; `plaintext=base64(PEM)`, `associated_data=base64(ASCII(str(UUID)))` |
| App giải mã | `POST /v1/transit/decrypt/napas-member-escrow`; ciphertext opaque và cùng `associated_data` |
| Kết quả | `data.ciphertext` / `data.plaintext`; không tự tạo nonce, không gửi `context` vì không dùng derivation |
| Chặn tạo ngầm | App chỉ capability `update`, không `create`; operator đặt `transit/config/keys` → `disable_upsert=true` |

UUID lấy từ DB, chuẩn chuỗi lowercase có dấu gạch, không từ body/query claim. Sai AAD phải thất bại.
Tên thuật toán tạo khóa là `aes256-gcm96`; không chép nhầm tên rút gọn trong đoạn mô tả AAD thành enum tạo khóa.
Client đồng bộ nhỏ đặt cùng module membership, tái sử dụng HTTPX đang có trong lock/dev và demo,
khai báo HTTPX là runtime dependency participants. Timeout hữu hạn ngắn hơn proxy 15 giây, không retry tự động,
không redirect, `trust_env=false`, TLS verify bằng CA local. Kiểm tra cấu trúc JSON/base64 và PEM Ed25519 nhận về;
timeout/403/5xx/TLS/response lỗi đều thành lỗi crypto an toàn 503, không log body/token/PEM.

## 5. Tương thích API, envelope và dữ liệu cũ

Hợp đồng frozen: [API portal](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md).
Giữ endpoint, cookie/Origin, `key_status`, nullable `private_key`, tên tệp, no-store và mã lỗi hiện có.
GET me tiếp tục trả 200/UNAVAILABLE nếu không giải mã được; POST claim trả 503
`MEMBERSHIP_KEY_GENERATION_FAILED` khi KMS lỗi. Không buộc B đổi API/UI; thông báo Supervisor nếu cần đổi khác.

| Cấu hình/dữ liệu | Hành vi có chủ đích |
| --- | --- |
| Có cấu hình OpenBao hợp lệ | Mọi write mới dùng Transit; AES secret chỉ phục vụ đọc/migrate legacy; tuyệt đối không fallback AES hoặc admin PEM khi lỗi |
| OpenBao cấu hình một phần, mất token/CA, URL sai | Fail closed 503; không diễn giải là chưa bật KMS |
| Không cấu hình OpenBao, có AES secret | Giữ luồng AES cũ để không ép chuyển DB hiện có; ghi rõ đây là chế độ tương thích local, không phải KMS |
| Không có OpenBao/AES | Mặc định từ chối approval 503; chỉ trả admin PEM khi explicit opt-in `allow_admin_key_export=true` |
| Có opt-in admin nhưng cũng có KMS/AES | Escrow thắng; không trả admin PEM. Test tránh opt-in biến thành fallback |
| Bản ghi null envelope hoặc đã claim | Giữ nguyên UNAVAILABLE/CLAIMED; không tái tạo khóa hoặc thay public key |

Việc thu hẹp nhánh cấu hình trống là thay đổi hành vi có chủ ý: caller cũ muốn nhận admin PEM phải bật opt-in riêng,
tests nhánh cũ cũng phải bật rõ. Không suy luận cấu hình trống là quyền xuất khóa an toàn.

Dùng chính cột Text `key_envelope`, không cần Alembic mới. Định dạng mới đã triển khai `openbao:v1:<ciphertext Transit>`;
phiên bản ứng dụng `v1` độc lập với phiên bản khóa có trong ciphertext Transit. Tên khóa/mount cố định trong triển khai này,
không cho đổi tên rồi âm thầm mở cùng ciphertext ở kho khác. AES mới có prefix `aesgcm:v1:`, AES cũ không prefix vẫn đọc
đúng nonce+ciphertext base64 và AAD UUID. Prefix lạ/hỏng bị từ chối, không đoán provider sau decrypt thất bại.

Migration/rewrap là lệnh **opt-in riêng**, mặc định dry-run chỉ đếm, không in PEM/ciphertext/secret.
Sau backup và maintenance window, operator chỉ định DB thử cùng cờ apply; từng hàng pending AES được giải mã bằng secret cũ,
mã hóa Transit với cùng UUID, giải mã kiểm tra bằng nhau, rồi UPDATE so sánh UUID + ciphertext gốc + chưa claim.
Lỗi bất kỳ rollback toàn bộ lượt; hàng bị claim/đổi cạnh tranh khiến hủy lượt, không ghi đè.
Chạy lại bỏ qua Transit/claimed/null, không sinh Ed25519, không đổi public key/hash/phiên/trạng thái/audit nghiệp vụ.
Không tự chạy lúc app khởi động hoặc Alembic upgrade. Không chạy DB thật khi chưa có ủy quyền riêng.

Rollback triển khai phải dùng phiên bản mới đọc được hai định dạng; code cũ không đọc Transit.
Giữ AES secret và snapshot DB trước chuyển đổi ở kho tách biệt cho đến khi hết nhu cầu phục hồi.
Không restore nguyên DB cũ để rollback khi đã có claim mới: sẽ tái mở quyền download; cần dừng ghi và bảo toàn claim marker
qua đối soát có kiểm soát. Không đưa ciphertext đã claim trở lại pending; không xóa data/volume để sửa lỗi migration.

## 6. Threat model và giới hạn

| Đe dọa | Kiểm soát và giới hạn |
| --- | --- |
| Đọc/tráo ciphertext DB, claim chéo | AEAD AAD UUID từ DB, phiên xác định member, không nhận target, conditional claim; DB writer đặc quyền vẫn có thể sửa public key/trạng thái hoặc phá dữ liệu |
| Trộm cookie/phishing thành viên | HttpOnly/SameSite/Origin/expiry/lockout hiện có; chưa MFA; chiếm phiên hợp lệ vẫn có thể claim khóa của phiên |
| Chiếm backend/token app | Token chỉ encrypt/decrypt đúng named key, không admin/export; kẻ chiếm app vẫn yêu cầu giải mã mọi escrow đọc được, AAD không hạn chế runtime theo từng thành viên |
| Chiếm host/operator OpenBao | Tách credential và audit giảm nhầm quyền; cùng host không chống root/OS/memory compromise; operator rộng có thể cấp lại quyền |
| Sao chép PEM sau tải | Không ngăn được; một lần là giới hạn API, không DRM hay độc quyền custody. PEM xuất là plaintext ở hai đầu |
| Mất response/DB commit lỗi | Commit trước trả PEM, conditional UPDATE; commit lỗi giữ ciphertext, response mất sau commit không giao lại |
| Backup cũ/ransomware/mất unseal shares | Snapshot DB và Bao + shares độc lập, restore diễn tập; backup cũ còn escrow, restore DB có thể replay quyền claim; mất kho/shares có thể mất vĩnh viễn escrow |
| Mạng/credential hết hạn/sealed/audit disk đầy | Approval/claim 503 rollback, me UNAVAILABLE; không degrade plaintext. Login/profile không escrow không nhất thiết cần KMS |

Transport dùng HTTPS với CA được kiểm chứng cho app↔Bao. Browser↔portal dùng HTTPS khi vượt loopback;
HTTP/cookie không Secure chỉ dành test loopback có cấu hình rõ. Chưa có TLS trình duyệt production hoặc public deploy.
Offline với Internet vẫn chạy nếu image/dependency đã có và local Bao đã unseal; mất Bao thì không duyệt/giao escrow.
PEM đã giao có thể dùng offline ngoài hệ thống, nhưng demo/gateway hiện chưa có signer/verifier.

## 7. Vận hành tối thiểu và lý do phải có

Một container Bao **non-dev**, Raft một node, named volume dữ liệu và audit riêng, cấu hình/TLS mount read-only.
Raft cho persistence và snapshot mà không thêm DB KMS riêng; một node không có HA và không chịu mất host.
`cluster_addr` phải cấu hình theo [Raft storage](https://openbao.org/docs/configuration/storage/raft/).
Không `server -dev`, không publish Bao ra mọi interface; compose project riêng, không dừng container/volume tác vụ B.
Tài nguyên host đang hạn chế nên chỉ chạy kiểm tra lần lượt sau khi Supervisor xác nhận slot.

Init một lần; Shamir 3 shares, ngưỡng 2, giữ ngoài repo/volume/ảnh/log và ở hai người nếu có người giữ độc lập.
Nếu một người giữ tất cả thì không được gọi là kiểm soát kép. Mỗi restart phải unseal thủ công;
unseal không bắt nhiều người duyệt từng decrypt. [Seal/unseal](https://openbao.org/docs/concepts/seal/) mô tả cơ chế này.

**R1 đã chốt:** bootstrap root tạo operator **orphan**, TTL 24 giờ, explicit max TTL 24 giờ, không renewable,
không default/root policy. Operator có quyền issue duy nhất `auth/token/create/napas-member-app`, qua role cố định
`allowed_policies=[napas-member-app]`, `disallowed_policies=[default,root,napas-operator]`,
`token_no_default_policy=true`, `token_explicit_max_ttl=8h`, `renewable=false`, `orphan=false`.
ACL issuance ràng buộc payload policy/TTL/renewable/no_default_policy; không cho operator sửa role/policy hoặc gọi create chung.
Token app là **child của operator orphan**, TTL tối đa 8 giờ, không renewable; revoke/expiry operator cố ý thu hồi app con,
nhưng revoke bootstrap root không thu hồi operator/app. Operator thay token trước hết hạn, không renew app.
Kiểm tra TTL/policy/renewable/orphan thực trả về, không chỉ tin payload. Operator hết 24 giờ phải tái cấp qua quorum
generate-root và thu hồi root mới sau setup; local có người vận hành, không làm daemon auto-renew.
App chỉ hai path update ở mục 4, không default/root/admin, token-create/self-renew, sys, keys, export, backup, rotate hay rewrap.
Operator có thêm quyền snapshot/restore và rotate named key để diễn tập; không có decrypt/export hoặc cấp policy khác.
Quyền revoke token qua accessor dành operator là quyền vận hành nhạy cảm, không cấp app.
Semantics được đối chiếu [Token API/role](https://openbao.org/docs/api/auth/token/),
[token create](https://openbao.org/docs/commands/token/create/) và [root token](https://openbao.org/docs/concepts/tokens/).

**R2 đã chốt:** token và CA nằm trong **thư mục private ngoài repo/build context**, chỉ operator tin cậy được ghi,
app chỉ được đọc; mount **cả directory read-only**, không bind một token file inode riêng.
App đọc token file mỗi operation, không cache hoặc fallback token cũ khi file thiếu/rỗng/không đọc được.
Operator ghi file tạm trong cùng directory với ACL/mode đúng rồi atomic replace; request kế tiếp đọc inode mới.
Thư mục CA được bảo vệ tương tự; HTTPS bắt buộc, xác minh CA và hostname/SAN, không verify=false,
không redirect/proxy environment. Phải kiểm tra rotation bằng đúng mount/ACL thực, invalid CA/partial config → 503.
Secret không ở CLI arguments, compose literal, Next env, source hoặc logs. Read-only mount không chống operator/host root bị chiếm.
Trên Docker local, thư mục token private được giữ trong named volume ngoài source, mount ro vào app và rw chỉ vào
operator helper chạy khi cần; POSIX owner root, group app, directory 0750/file 0640. CA công khai vẫn phải được bảo vệ tính toàn vẹn.

Bật audit bằng HCL declarative, `log_raw` không bật, không exempt plaintext/token khỏi HMAC;
log file riêng có retention/ACL, kiểm tra không lộ dữ liệu nhạy cảm bằng dữ liệu giả.
Một audit device là giới hạn tối thiểu local: đầy đĩa/lỗi ghi chặn thao tác; không tự tắt audit để tiếp tục.
[Declarative audit](https://openbao.org/docs/configuration/audit/) và [audit failure semantics](https://openbao.org/docs/audit/)
là cơ sở; không bật unsafe API audit creation chỉ để chạy lệnh cũ.

Backup bằng Raft snapshot có quyền operator, không plaintext export Transit; ghép kế hoạch backup DB + Bao + TLS/ACL/config,
giữ unseal shares tách snapshot. Restore thử vào stack dùng dữ liệu giả, không ghi đè kho đang chạy;
theo [operator raft snapshot](https://openbao.org/docs/commands/operator/raft/). Runbook phải ghi lệnh setup,
unseal, cấp/thu hồi token, snapshot/restore, dung lượng audit, outage/recovery và giới hạn anti-replay của DB backup.
Chỉ operator được rotate khóa AES; không tự tăng min_decryption_version/xóa version cũ vì escrow/backup còn cần.
Kiểm thử rotation chỉ trong kho disposable được ủy quyền, không bổ sung tự động hóa vòng đời ngoài yêu cầu.

## 8. Kế hoạch và quyền sở hữu sau review

| Bước / owner | File/phạm vi phải chạm | Tương thích / bằng chứng |
| --- | --- | --- |
| A, giai đoạn 1 hiện tại | Chỉ ADR này và liên kết từ `docs/analysis/kms-management-location.md` | Không build, không sửa dirty backend/dependency/compose/frontend |
| Supervisor/reviewer độc lập | Đọc ADR, phản biện lựa chọn/legacy/auth/migration; trả bàn giao backend và compose, slot build | A gửi câu hỏi Orca rồi chờ, chưa bắt đầu implementation |
| A sau handoff | `services/participants/core/settings.py`, `.env.example`, `modules/membership/services/member_security.py`, client Transit nhỏ cùng thư mục nếu cần | Giữ hàm encrypt/decrypt dùng chung; rà mọi caller trước đổi; chỉ cấu hình thật cần dùng |
| A sau handoff | `services/membership.py`, `services/member_access.py`, exceptions và tests membership/member_access/client | Giữ transaction/conditional approval/claim, 503 hiện có; default không xuất admin PEM; không đổi repository nếu không cần |
| A sau handoff | `services/participants/pyproject.toml`, `uv.lock` và root dependency chỉ nếu resolver bắt buộc | HTTPX runtime dùng phiên bản đã có; không SDK/provider abstraction |
| A sau handoff | Lệnh migrate trong participants, tests dữ liệu migration | Không đổi Alembic/schema vì Text envelope đủ; dry-run/apply rõ, DB giả và thất bại giữ nguyên |
| A sau handoff | Compose KMS cô lập mới, HCL/policy và script setup tối thiểu, integration disposable | Không sửa stack B khi chưa bàn giao; secrets ở thư mục private ngoài repo, không hard-code token/root |
| A sau handoff | Runbook, setup/API/dữ liệu/kiến trúc handbook, docs index/AGENTS liên quan, báo cáo Việt | Tách thiết kế khỏi bằng chứng đã chạy; ghi chính xác lệnh và kết quả, không secret |
| B | `frontend/` và browser verification nếu cần | Không cần sửa contract hiện tại; mọi thay đổi hợp đồng đi qua Supervisor và file API frozen |
| Reviewer độc lập sau implementation | Diff + evidence + rollback/runbook | Bắt buộc review trước kết luận hoàn thành; A sửa findings, không commit/push/PR/deploy |

Chưa cần chạm callers gateway/demo, database model/export/schema, fixtures B hoặc `napas-clone`;
đối chiếu chúng để bảo đảm giới hạn, không kéo tích hợp tương lai vào thay đổi hiện tại.

## 9. Tiêu chí nghiệm thu có thể kiểm tra

1. Unit client: encrypt/decrypt đúng payload/AAD; sai member/tamper, token thiếu/403, timeout, TLS/mạng/5xx,
   JSON/base64/PEM lỗi đều fail closed; không retry/redirect/proxy env, không lộ secret trong lỗi/log.
2. Approval: duplicate và cạnh tranh cùng hồ sơ chỉ một member/cặp khóa committed; KMS lỗi/commit lỗi
   giữ application PENDING, không member/event/key mới và không trả PEM. Hai member độc lập có public key khác nhau.
3. Claim: own member nhận PEM khớp public key đúng một lần, lặp/cạnh tranh chỉ một thành công; anonymous,
   phiên hết hạn/terminated, cross-member target bị từ chối; AAD swap không xóa ciphertext.
4. Outage/403 khi claim trả 503, ciphertext và claimed_at giữ nguyên; phục hồi credential/service cho claim được;
   GET me trong lỗi là UNAVAILABLE. Preserve lỗi DB commit và giới hạn response mất của portal.
5. Compatibility: AES legacy unprefixed và AES v1 đọc đúng; unknown format fail; KMS cấu hình có lỗi không
   fallback dù AES/opt-in admin hiện diện; absent config mặc định không xuất, explicit admin opt-in có test riêng.
6. Tool migration: dry-run không ghi, AES→Transit decrypt cùng PEM/public key; chạy lại an toàn;
   lỗi giữa batch/commit/claim cạnh tranh giữ dữ liệu nguyên; không động null/claimed hoặc key đã bàn giao.
7. Docker disposable thật: non-dev init/unseal, approve giữ envelope; restart đúng volume rồi unseal vẫn decrypt được;
   token app encrypt/decrypt được nhưng create/admin/export/backup/rotate bị từ chối; kiểm tra không root trong app.
8. Docker: outage Bao → API 503 không mất pending; khôi phục → own download thành công và claim lặp/chéo bị từ chối.
   Operator rotate trong kho thử → ciphertext cũ vẫn mở với AAD đúng, ciphertext mới dùng version mới;
   snapshot/restore vào kho thử bảo toàn khả năng decrypt, không phục hồi claim vào DB hoạt động.
9. Chạy tests từng bước, Ruff/format/compileall theo AGENTS; từng service riêng process. Chỉ một build/service run
   sau clearance tài nguyên; ghi tên compose project/container/volume và lệnh chính xác trong evidence report.
10. R1/R2: revoke bootstrap root xong operator/app còn hoạt động; expired/revoked app 503 giữ pending, thay file atomic
    qua directory mount ro khôi phục được; app không ghi directory. Operator không issue policy root/admin/default hoặc TTL vượt 8h;
    invalid CA/hostname, token thiếu/rỗng/không đọc được và partial config đều fail closed, không dùng token cũ.

Không đưa vào: chứng nhận NAPAS/PCI/FIPS, ngân hàng thật, HA/cluster nhiều node, HSM vật lý, PKI/MPC,
maker–checker, remote signing, tự thu hồi PEM đã xuất, gateway signature, bù trừ/quyết toán hoặc công cụ KMS nhiều provider.
Các giới hạn này không được che bằng tên sản phẩm hoặc kết quả kiểm thử local.
