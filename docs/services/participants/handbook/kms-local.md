# KMS dev: OpenBao Transit

**13/12/2026 — triển khai local bằng dữ liệu giả, chưa review implementation độc lập.**
**14/12/2026:** stack chuyển database participants sang PostgreSQL (service `postgres`, volume `postgres-data`); toàn bộ phase acceptance
và diễn tập restore bên dưới đã chạy lại đạt trên kho mới.
Quyết định và giới hạn nằm ở [ADR](../../../architecture/adr-key-management.md);
[bằng chứng thực thi](../../../reports/kms-local-2026-12-13.md) phân biệt kiểm tra đã chạy với phần chưa kiểm chứng.
Không phải HSM phần cứng, chứng nhận NAPAS/PCI/FIPS, HA hoặc cơ chế ký giao dịch gateway.

## Hợp đồng và cấu hình

Participants sinh Ed25519 riêng theo thành viên; một Transit key `napas-member-escrow` kiểu `aes256-gcm96`
mã hóa trực tiếp PEM với associated_data là base64 UUID chuẩn lowercase có dấu gạch lấy từ DB.
Không derive khóa ngân hàng, không DEK trung gian. App vẫn thấy PEM trong bộ nhớ lúc sinh/giao;
thành viên nhận PEM một lần sau commit, giữ public key. Endpoint/cookie/Origin/no-store/mã lỗi không đổi.
Trước lưu, client kiểm tra `vault:vN:` với N nguyên dương, base64 chuẩn và độ dài AES-GCM96 bằng plaintext+12 byte nonce+16 byte tag;
response sai trả503/rollback approval. Đây là kiểm tra cấu trúc, không thay thế xác thực tag khi giải mã.

| Cấu hình participants | Hành vi |
| --- | --- |
| `OPENBAO_URL`, `OPENBAO_TOKEN_FILE`, `OPENBAO_CA_FILE` đủ, prefix `NAPAS_PARTICIPANTS_` | HTTPS/CA/SAN bắt buộc; write dùng Transit, không fallback |
| Bất kỳ trường OpenBao đã đặt nhưng thiếu/sai trường khác, token lỗi, sealed/outage | Approval/claim 503, rollback; GET me 200/UNAVAILABLE |
| Không OpenBao, có `KEY_DELIVERY_SECRET` base64 32 byte | AES-GCM tương thích; nonce 12 byte/AAD UUID |
| Không OpenBao/AES | Mặc định approval503; chỉ `ALLOW_ADMIN_KEY_EXPORT=true` mới cho admin PEM cũ |
| Có OpenBao/AES và có opt-in admin | Escrow ưu tiên; không trả PEM cho admin |

Token/CA chỉ nằm ngoài Git/build context. Compose mount **directory** named volume read-only vào app,
root operator ghi atomic replace, directory root:1000/0750 và file root:1000/0640; recovery directory root:root/0700.
Đọc token từng operation; mất/rỗng/không đọc được không dùng token cũ. Không redirect, env proxy hay retry tự động.
HTTPX giới hạn connect2s/read4s và response16KiB; timeout là từng thao tác I/O, không phải deadline toàn bộ request.
Browser HTTP chỉ trên loopback; ngoài loopback cần HTTPS và cookie Secure.

## Khởi tạo kho mới, không áp dụng lại cho volume hiện có

Kiểm tra Docker Linux engine, RAM/CPU và không có build cạnh tranh; chỉ chạy serial.
Project mặc định `napas-kms-local`, app publish **127.0.0.1:8119**, Bao không publish port,
network internal, Bao Raft một node/non-dev, PostgreSQL riêng của stack (không publish, mật khẩu dev cố định), dữ liệu và audit volume riêng, root filesystem read-only,
`/tmp` tmpfs32MiB để API snapshot restore có chỗ ghi tạm.

```powershell
docker compose -f compose.kms-local.yaml build participants
docker compose -f compose.kms-local.yaml run --rm --no-deps operator prepare
docker compose -f compose.kms-local.yaml up -d --no-deps openbao
docker compose -f compose.kms-local.yaml run --rm --no-deps operator init --test-expiry
docker compose -f compose.kms-local.yaml up -d --no-deps --wait postgres participants
docker compose -f compose.kms-local.yaml run --rm --no-deps operator verify
```

`prepare` chỉ cho volume rỗng: sinh TLS CA/server có SAN, admin/password giả và đặt quyền; từ chối thay trust material đã có.
`init` tạo 3 shares/threshold2 và lưu recovery ngoài app, chờ health200 sau unseal trước ghi Raft/audit.
Nó tạo policy/role, operator orphan TTL24h/explicit max24h/nonrenewable, app **child** TTL8h/nonrenewable,
không default/root policy. App chỉ update encrypt/decrypt đúng named key; không create/upsert, export, backup, rotate, token-create/renew.
Operator chỉ issue qua fixed role/payload, rotate, snapshot/restore và revoke-accessor; không decrypt/export hoặc sửa role/policy.

**Trước khi init đi đến revoke root:** phải có backup được kiểm tra, recovery shares đọc được,
và recovery/restore đã diễn tập trong kho tách biệt nếu đang resume kho cũ.
`init` thu hồi các root accessor còn lại trong **kho local cô lập này**, revoke chính bootstrap root, xóa file bootstrap,
rồi kiểm tra operator/app còn hoạt động. Không trỏ helper vào kho dùng chung/production.
`--test-expiry` thêm probe token1s, đợi2s và kiểm tra Transit403; không thay TTL8h của token app bình thường.

OpenBao2.7.3 đánh giá ACL `allowed_parameters` trên giá trị JSON trước chuẩn hóa API:
payload `policies` dùng scalar `napas-member-app`, không dùng list; list từng gây403 với ACL hiện tại.
Không sửa ACL thành wildcard để chữa lỗi. API tạo/config/rotate key trả200 ở binary đã pin;
helper phải kiểm tra đúng status và TTL/policy/orphan/renewable trả về.

## Restart, token và gián đoạn

```powershell
docker compose -f compose.kms-local.yaml up -d --no-deps openbao
docker compose -f compose.kms-local.yaml run --rm --no-deps operator unseal
docker compose -f compose.kms-local.yaml run --rm --no-deps operator issue
docker compose -f compose.kms-local.yaml run --rm --no-deps operator verify
```

Sau restart Bao sealed, unseal thủ công2 shares. Không gọi `prepare`/reset volume hoặc bật dev mode.
Helper đọc token từ file, không truyền secret qua argv/env/log; output chỉ metadata TTL/kết quả.
`issue` ghi `.next` trong cùng directory, fsync/chmod/chown rồi replace; app nhận token mới ở request tiếp theo, không cần restart.
`revoke-app` thu hồi accessor app hiện tại; API claim503 giữ ciphertext, `issue` phục hồi nếu operator còn hạn.
TTL chạy xuyên reboot: app tối đa8h, operator24h; thay app trước hết hạn, không self-renew.
Revoke/expiry operator thu hồi app con. Sau `issue`, token app cũ có thể còn hiệu lực tới expiry nếu chưa revoke accessor cũ;
chỉ thay file không đồng nghĩa thu hồi credential bị lộ.

Operator hết hạn cần người giữ quorum recovery tái cấp qua generate-root, rồi revoke root mới sau setup.
Không tự động giữ root thường trực hoặc bật API recovery public thường trực.
Trong cửa sổ recovery local đã kiểm tra backup, dừng app, chỉ cho network nội bộ tin cậy,
tạm cho phép `/sys/generate-root` bằng `disable_unauthed_generate_root_endpoints=false`, restart/unseal,
chạy `operator recover-bootstrap --apply`, trả flag về **true**, restart/unseal rồi chạy `init`.
Chỉ sau khi xác minh root đã revoke/operator/app hợp lệ mới mở app lại; không gửi token/shares ra terminal.
Tất cả shares hiện cùng một operator local giữ, không phải kiểm soát kép thực tế.

Audit declarative `log_raw=false`, không exempt secret khỏi HMAC. Theo dõi dung lượng/quyền volume `bao-audit`;
lỗi ghi/đầy đĩa có thể chặn crypto, không tắt audit để chạy tiếp. Retention/đưa log ra kho bảo vệ do operator làm thủ công,
chưa có daemon log rotation. Single host/backup cùng ổ không bảo vệ khỏi mất host hoặc root OS bị chiếm.

## Backup và restore tách biệt

```powershell
docker compose -f compose.kms-local.yaml run --rm --no-deps operator snapshot
```

Snapshot nằm ở volume `bao-backup:/private/backup/raft.snap`. Sao lưu DB nhất quán sau dừng app/ghi,
snapshot Bao, TLS/CA/config cùng manifest và recovery shares riêng, giữ owner/mode và ACL ngoài repo.
Snapshot không gồm token/CA/unseal directory, audit hoặc DB; DB sao lưu riêng bằng `pg_dump` sau khi dừng app. Không in/export Transit key.
Backup ở `D:/Backups/NAPAS/checkpoint-20261213-015724/` là checkpoint lịch sử có cold archives8 volume;
hash/owner/mode đã được đối chiếu lại trước resume, không ghi đè backup này. Archive secret không mã hóa, dựa vào ACL owner/SYSTEM.

Restore chỉ vào project **napas-kms-restore** với volume mới mang prefix riêng, không chạy participants ở project đó.
Kiểm tra target rỗng trước giải nén cold archive, member path chỉ trong volume đúng, không symlink/path traversal;
giữ uid/gid/mode. Sau unseal bằng shares bản sao, dùng operator bản sao restore snapshot tương ứng:

```powershell
docker compose -p napas-kms-restore -f compose.kms-local.yaml up -d --no-deps openbao
docker compose -p napas-kms-restore -f compose.kms-local.yaml run --rm --no-deps operator unseal
docker compose -p napas-kms-restore -f compose.kms-local.yaml run --rm --no-deps operator restore --apply
docker compose -f compose.kms-local.yaml run --rm --no-deps --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py export
docker compose -p napas-kms-restore -f compose.kms-local.yaml run --rm --no-deps -v napas-kms-local_escrow-export:/source-data:ro --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py restored
docker compose -p napas-kms-restore -f compose.kms-local.yaml stop openbao
```

Các lệnh này **không tự tạo bản sao backup/recovery**: chuẩn bị và kiểm tra chúng trước, không bootstrap mới lên volume restore.
Khi dùng snapshot mới hơn cold backup, chép snapshot vào backup volume của project restore, giữ nguyên original/archives;
credential bản sao phải còn hợp lệ trong snapshot đó. Phase `export` (chạy ở project gốc) đọc PostgreSQL và ghi UUID/ciphertext/public key escrow chờ giao vào volume `escrow-export`
(root 0600, không có PEM/token); `restored` mount bản xuất đó read-only và đối chiếu PEM/public key trong bộ nhớ.
Không restore DB cũ lên hệ thống đang chạy: backup có thể mở lại quyền nhận khóa đã claim; cần dừng ghi và bảo toàn claim marker qua đối soát.
Rollback code phải dùng bản đọc cả AES/Transit; code cũ không đọc được envelope Transit. Không giảm min_decryption_version/xóa key versions còn cần.

## Migrate escrow AES riêng, không tự chạy khi startup

Sau backup/dừng ghi và cấu hình đúng DB, AES secret cũ cùng OpenBao:

```powershell
uv run --locked --directory services/participants python migrate_key_escrow.py
uv run --locked --directory services/participants python migrate_key_escrow.py --apply
```

Dry-run chỉ đếm; apply giải mã AES, encrypt/decrypt Transit so khớp PEM rồi conditional update UUID+ciphertext gốc+chưa claim.
Lỗi giữa lượt/commit/cạnh tranh rollback toàn bộ. Không đổi public key/hash/phiên/trạng thái/audit, bỏ qua Transit/null/claimed,
không sinh lại Ed25519. Chưa chạy apply trên DB thật; chỉ unittest dùng DB tạm.

## Kiểm tra lặp lại trên fixture giả riêng

`acceptance.py provision` tạo ba hồ sơ ngẫu nhiên, hai member và state0600 trong operator volume;
từ chối nếu state đã tồn tại, không reset kho. Chỉ dùng trong stack giả có quyền operator.
Các phase tiếp theo cần đúng state ban đầu và thứ tự; `claim` tiêu thụ vĩnh viễn hai escrow thử.

```powershell
docker compose -f compose.kms-local.yaml run --rm --no-deps --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py provision
docker compose -f compose.kms-local.yaml run --rm --no-deps --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py credentials
docker compose -f compose.kms-local.yaml stop openbao
docker compose -f compose.kms-local.yaml run --rm --no-deps --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py unavailable
docker compose -f compose.kms-local.yaml up -d --no-deps openbao
docker compose -f compose.kms-local.yaml run --rm --no-deps operator unseal
docker compose -f compose.kms-local.yaml run --rm --no-deps --entrypoint /app/.venv/bin/python operator /app/ops/openbao/acceptance.py rotation
```

Chạy snapshot/restore kiểm tra trước khi claim; sau đó phase `claim` chứng minh PEM khớp public, anonymous/cross/repeat denial và concurrent loser409.
Phase `credentials` làm lỗi token/CA tạm trong `try/finally`, xác nhận503/ciphertext giữ nguyên và atomic replacement;
không chạy nó trên kho có người dùng thật. Kiểm tra app không ghi được mount và CA/SAN bằng uid thật, không chỉ mock.
Khi dùng image helper cũ, thêm `-v D:/Code/RIPT/NAPAS/napas-python/ops/openbao:/app/ops/openbao:ro`;
so SHA256 source/image trước khi bỏ mount. Không coi image tag đổi là container đang chạy đã được cập nhật.

Nguồn đối chiếu: [Token API](https://openbao.org/docs/api/auth/token/),
[ACL parameters](https://openbao.org/docs/concepts/policies/#parameter-constraints),
[Raft snapshot](https://openbao.org/docs/commands/operator/raft/),
[generate-root](https://openbao.org/docs/api/system/generate-root/).
