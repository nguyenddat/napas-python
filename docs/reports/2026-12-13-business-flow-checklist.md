# Checklist nghiệp vụ theo thứ tự — 13/12/2026

Đánh giá **từng luồng nghiệp vụ**, không thay bằng checklist service/công nghệ hay tổng số test lịch sử.
Luồng 1 đã được coordinator rà bằng chứng và chốt trong phạm vi local ngày 13/12/2026.
Luồng 2 được mở để đánh giá riêng; luồng 3–4 tiếp tục chờ, không suy hoàn tất từ code/test lịch sử.

| Thứ tự | Luồng nghiệp vụ | Trạng thái đánh giá hiện tại |
| --- | --- | --- |
| 1 | Xác thực ngân hàng/thành viên tại gateway | **Đạt phạm vi local sau khi sửa hồi quy** (rà soát lại bên dưới); HEAD `7f7ec73` trước sửa không đạt |
| 2 | Chuyển mạch/xử lý lệnh | **Đã sửa, chờ người dùng duyệt gate** (rà soát bên dưới); không suy hoàn tất từ receipt hoặc test lịch sử |
| 3 | Bù trừ | **Chờ đánh giá riêng** sau luồng 2 |
| 4 | Quyết toán | **Chờ đánh giá riêng** sau luồng 3; không suy từ ACCEPTED hoặc bù trừ |

## Rà soát lại luồng 1 trên HEAD 7f7ec73

**Ngày 13/12/2026, Linux, theo yêu cầu khảo sát lại phần đã duyệt.** Kết luận: tại HEAD `7f7ec73`, luồng 1 **chưa thực sự xong**.
Bằng chứng Windows ở các mục dưới được tạo trên working tree khác và không tái lập được trên commit đã lưu.

| Phát hiện tại HEAD | Bằng chứng | Hệ quả |
| --- | --- | --- |
| `7f7ec73` được tạo từ cây chưa có `870b15a`, ghi đè một nửa thay đổi của commit đó | `git diff 870b15a 7f7ec73`: settings/route/main gateway, model/service participants mất phần lookup và proof | Hai nửa code không khớp |
| Route gọi `validate_message(payload)` trong khi hàm yêu cầu `claimed_code` và trả tuple | 25/35 test gateway lỗi `TypeError` | Mọi `POST /v1/gateway/message` lỗi 500 |
| Repository kích hoạt tham chiếu cột `key_registration_*` không còn trong model | Smoke test DB tạm: `PATCH .../status ACTIVE` → 500 `AttributeError` | Không kích hoạt được thành viên |
| Hai revision cùng số `a10d00000006` (participants key registration và switching payments) | `alembic upgrade head` báo nhiều head; 31/36 test participants, 6/9 test database lỗi | Không migrate được DB mới |
| Gateway đọc public key bằng admin key toàn quyền participants; endpoint tra cứu quyền hẹp không được gắn router | `local_auth.py` dùng `X-Admin-Key`; `routes/lookup.py` không include | Vi phạm phân quyền tối thiểu đã rà soát ở `870b15a` |
| Bên nhận không được kiểm tra ACTIVE tại gateway ở chế độ ký | `require_active_participants` không còn được gọi | Khác hợp đồng `870b15a` |

**Hướng sửa người dùng chọn: hợp nhất đầy đủ.**

- Participants: khôi phục bản `870b15a` (proof sở hữu khóa, gate kích hoạt, lookup key riêng), giữ `tests/portal_fixture.py` của `7f7ec73`.
  Lookup đổi thành `GET /internal/v1/participants/{code}` trả `status` + `public_key`.
- Migration key registration đổi số thành `a10d00000010`, nối head `.09`; một head chung.
- Gateway: thêm `services/messages.py` điều phối; `local_auth` dùng client tra cứu đồng bộ với `X-Gateway-Key`, deadline tổng và giới hạn body;
  bên nhận kiểm tra ACTIVE sau chữ ký; bỏ `NAPAS_PARTICIPANTS_KEY`, thêm `NAPAS_PARTICIPANTS_LOOKUP_KEY`/`TIMEOUT_SECONDS`; readiness dùng mã thăm dò.
- Frontend: proxy allowlist `key-challenge`/`key-registration`; portal ký challenge bằng WebCrypto Ed25519 tại trình duyệt.
- Script tích hợp demo/switching cấu hình lookup key và nộp proof trước kích hoạt.

| Kiểm chứng sau sửa | Kết quả |
| --- | --- |
| Unit test từng service (tiến trình riêng) | gateway 37, participants 51, switching 15, demo 12, database 10: tất cả đạt |
| `ruff check`, `ruff format --check`, `compileall database services src_demo`, `git diff --check` | Đạt |
| Harness HTTP luồng 1 ngoài source (participants + gateway thật, DB tạm head `.10`, default ký) | 40/40 ca đạt, xem [handbook luồng 1](../handbook/luong-1-xac-thuc-thanh-vien.md#kiểm-chứng-riêng-luồng-1) |
| `src_demo/tests/integration_local.py` (legacy UNSIGNED có chủ ý + participants thật) | 4/4 PASS, gồm receiver SUSPENDED 422 và participants offline 503 |
| `services/switching/tests/integration_local.py` không cờ và `--signed` | PASS cả hai (chạy để kiểm tra tương thích; **không** dùng làm nghiệm thu luồng 2–4) |
| Frontend: `typecheck`, `lint`, `build` (Node 22) | Đạt |
| `tests/member.integration.mjs` với fixture backend thật qua Next dev | 1/1 đạt, gồm 403/422/404 và proof 200/409 qua proxy |
| Logic WebCrypto của portal (import PKCS#8, ký Ed25519) chạy trên `crypto.subtle` Node 22 qua proxy thật | Server chấp nhận proof, thành viên vẫn INACTIVE |

**Chưa kiểm chứng:** thao tác click giao diện trong trình duyệt thật (máy không có driver tự động); trình duyệt cần hỗ trợ
WebCrypto Ed25519. DB local từng áp dụng `.06` của nhánh membership cũ không nâng cấp được bằng chuỗi hiện tại.
Giới hạn lookup-time, chưa có xoay/thu hồi khóa có version và chưa có PKI/mTLS/HSM vẫn giữ nguyên như mục cuối.

## Rà soát luồng 2 — chuyển mạch giữa hai ngân hàng độc lập

**Ngày 13/12/2026, Linux, trên nhánh `fix/luong-1-hop-nhat` sau commit `1f845d5`.** Các phát hiện trước khi sửa:

| Phát hiện | Bằng chứng | Hệ quả |
| --- | --- | --- |
| Hai ngân hàng demo dùng chung một kho, switching gọi một adapter ghi nợ + ghi có cùng transaction | `src_demo/switching.py` `/internal/switch/executions` | Không mô phỏng được hai hệ thống ngân hàng độc lập, không triển khai tách được |
| Switching giữ admin key participants để kiểm tra ACTIVE và readiness | `clients.require_active`, `main.ready` dùng `X-Admin-Key` | Thừa quyền: switching có thể phê duyệt/đổi trạng thái thành viên |
| Receipt bị từ chối trước khi tạo payment (bên nhận hết ACTIVE) không có trạng thái cuối | 409 → worker RETRY tới FAILED, không có payment | Tiền ngân hàng gửi bị giữ vô thời hạn |
| Readiness switching phụ thuộc ngân hàng demo | `main.ready` gọi `/internal/switch/ready` | Một ngân hàng sập làm NAPAS mất sẵn sàng |

**Người dùng chốt: triển khai như thật**, NAPAS và từng ngân hàng là deployment riêng, không chung compose/network (chuẩn bị bài toán scale).

- Participants: lookup nội bộ nhận thêm `X-Switching-Key` (`NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY`), credential riêng, khác admin/gateway.
- Switching: danh bạ `BANK_ENDPOINTS`/`BANK_KEYS` theo mã ngân hàng; gọi `POST /internal/switch/credits` của **ngân hàng nhận**;
  thành viên không ACTIVE hoặc ngân hàng nhận chưa kết nối tạo payment `REJECTED` cuối với lý do, không gọi ngân hàng;
  readiness chỉ kiểm tra bảng, gateway và lookup participants; bỏ `PARTICIPANTS_KEY`, `BANK_DEMO_URL/KEY`.
- Bank demo: mỗi tiến trình một ngân hàng (kho, khóa ký, khóa switch riêng); adapter ghi có chống trùng; reconciler chốt ghi nợ
  bằng status ký qua gateway; `onboard.py` nhận khóa/chứng minh sở hữu qua cổng thành viên; UI nhập ngân hàng/tài khoản/tên người nhận, xem tiền đến.
- Gateway: cờ opt-in `NAPAS_PARTICIPANTS_ALLOW_PRIVATE_HTTP` cho mạng Docker nội bộ chưa TLS (mặc định false).
- Deploy: `deploy/napas`, `deploy/bank` (+ `bank-a.env`, `bank-b.env`), `deploy/up.sh`/`down.sh`; công cụ quản trị `ops/napas/admin.py`.

| Kiểm chứng sau sửa | Kết quả |
| --- | --- |
| Unit test từng service (tiến trình riêng) | gateway 38, participants 52, switching 19, demo 17, database 10: tất cả đạt |
| `ruff check`, `ruff format --check`, `compileall database services src_demo ops`, `git diff --check` | Đạt |
| `services/switching/tests/integration_local.py`: không cờ, `--signed`, `--signed --automatic --response-loss`, `--signed --unknown`, `--signed --switching-only` | 5/5 PASS với năm tiến trình HTTP (BANK_A, BANK_B riêng) |
| `src_demo/tests/integration_local.py` | 4/4 PASS |
| Docker ba deployment (`deploy/up.sh`), kịch bản E2E ngoài source | 14/14 đạt: A→B, B→A, tài khoản nhận sai, bên nhận SUSPENDED sau tiếp nhận, ngân hàng nhận sập rồi phục hồi (ghi có một lần), operator thấy lý do |
| PlantUML `sequence-thanh-toan`, `sequence-phuc-hoi-worker`, `payment-submit`, `payment-recovery`, docker-local | `-checkonly` đạt, SVG render lại offline |

**Giới hạn còn lại:** ngân hàng nhận ghi có trước khi ngân hàng gửi trừ sổ (không có transaction chung, bù bằng quyết toán luồng 3–4);
legacy unsigned không có status ký nên ngân hàng gửi giữ chỗ tới đối soát ngoài hệ thống; chưa có pacs.002/callback, tra soát/hoàn trả;
tư cách thành viên đánh giá tại lookup, không nguyên tử với thay đổi trạng thái; SQLite dùng chung chặn scale ngang nhiều máy.
Chưa kiểm tra click giao diện bằng trình duyệt thật (chỉ HTTP API của chính UI).

## Luồng 1 — ranh giới và điều kiện nghiệm thu local

Ngân hàng gửi dùng backend signer với private key tương ứng public key hiện hành của participant ACTIVE.
Member portal cookie chỉ dùng portal/nhận khóa; operator cookie/admin key không xác thực ngân hàng với gateway.
Gateway kết thúc ở receipt RECEIVED/PENDING và proof local, không xác nhận đã xử lý tiền.
Xem [mô tả nghiệp vụ duy nhất](../handbook/luong-1-xac-thuc-thanh-vien.md),
[profile bytes ký](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).

| Tiêu chí luồng 1 | Code/bằng chứng đối chiếu | Kết quả |
| --- | --- | --- |
| Đăng ký/phê duyệt, public key và private key tương ứng | participants membership/member_access/member_security; runtime thật escrow AES và member claim, không admin PEM export | Đạt local; approval là INACTIVE |
| Quyền gửi tại gateway khác portal/operator login | gateway local_auth; runtime gửi portal cookie nhưng không signature vẫn401 | Đạt |
| Entry point bình thường không nhận unsigned | Settings.local_signed_ingress=true; env example true; HTTP default test không ghi DB khi thiếu signature/config | Đạt; false chỉ opt-out legacy UNSIGNED rõ ràng, không an toàn |
| ACTIVE và current key lấy từ nguồn có quyền | HTTP participants có key backend, không nhận key từ caller; không cache | Đạt tại thời điểm lookup |
| Domain/method/path/sender/body được ràng buộc | LOCAL_ED25519_V1, POST, /v1/gateway/message, sender, decimal ms, nonce, hash nguyên XML; signature Ed25519/base64 chuẩn | Đạt local, không phải profile NAPAS thật |
| Timestamp/nonce/replay/idempotency | ±300 giây; sender+nonce bind timestamp/hash; sender+MsgId bind nguyên bytes; retry trả cùng receipt | Đạt; 5-thread test chỉ một receipt |
| Inactive/suspended/terminated/invalid signature/key/upstream | Runtime riêng luồng 1, lỗi401/503/409 như bảng dưới | Đạt với phân biệt identity/signature và cấu hình/upstream |
| Auth boundary trước dữ liệu bền vững | Validate/auth/profile trước DB write; BEGIN IMMEDIATE commit receipt/auth/nonce/handoff cùng nhau | Đạt; test commit lỗi rollback cả bốn bảng |
| Default readiness | Có key nội bộ/participants, bảng và dependency; thiếu cấu hình trả503, không coi health là auth readiness | Đạt local |
| Frontend cần cho tiền đề | frontend README và member-session/member-key PUML+SVG | Đã được frontend worker kiểm tra; không coi portal sample-signing là fresh gateway runtime |
| Docs/diagram editable | Bốn backend PUML+SVG, API links, guide nghiệp vụ và report sequence | Đã đối chiếu code, syntax/render offline |
| Giới hạn/khả năng chưa có | Lookup-to-commit race, lifecycle rotation/revocation/PKI, legacy opt-out | Ghi rõ bên dưới; không khẳng định đã triển khai |

## Code/default/caller thay đổi trong luồng này

- `services/gateway/core/settings.py`: default ký true; `.env.example` ký true và ghi rõ false là UNSIGNED legacy không an toàn.
- `services/gateway/tests/test_local_auth.py`: thêm HTTP default fail-closed, missing-config503/no-storage và readiness503.
- `services/gateway/tests/test_ingress.py`: legacy validation tests chọn false rõ ràng, không phụ thuộc default cũ.
- `src_demo/tests/integration_local.py` và nhánh non-signed của `services/switching/tests/integration_local.py`:
  fixture giả chủ động chọn false; **không chạy các business flow switching/clearing/settlement trong lượt này**.
- Setup/caller docs gateway và demo cập nhật tương thích: caller unsigned cũ cần signer/ACTIVE/key hoặc opt-out demo có chủ ý.
- Không đổi schema, dependency ứng dụng, dữ liệu/khóa thật, code xử lý luồng 2–4; không commit/push.

## Lệnh và bằng chứng mới, riêng luồng 1

21 test gateway/common/legacy-validation/auth và 2 test demo client/signer đạt.
Lệnh thực tế dùng `uv` từ gốc, `UV_CACHE_DIR` chọn cache local vì máy có cấu hình cache cũ ở ổ không còn tồn tại:

```powershell
$env:UV_CACHE_DIR = "$env:LOCALAPPDATA/uv/cache"
uv run --locked --directory services/gateway python -c "import sys,unittest; sys.path.insert(0,'tests'); import test_common,test_ingress; from test_local_auth import LocalIngressTests; names=['test_signature_exact_bytes_identity_freshness_and_profile','test_durable_nonce_and_message_idempotency_conflicts_and_concurrency','test_commit_failure_rolls_back_receipt_nonce_and_authorization','test_readiness_checks_schema_and_signed_participants_dependency','test_default_entrypoint_fails_closed_without_signature_or_auth_configuration']; suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(test_common),unittest.defaultTestLoader.loadTestsFromModule(test_ingress),unittest.TestSuite(LocalIngressTests(name) for name in names)]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
uv run --locked --directory src_demo python -c "import sys,unittest; sys.path.insert(0,'tests'); from test_demo import DemoTests; from test_switching import ExecutionTests; suite=unittest.TestSuite([DemoTests('test_gateway_http_contract_timeout_error_and_xml_escaping'),ExecutionTests('test_configured_signer_failure_does_not_send_unsigned')]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
```

Runtime harness tạm nằm ngoài source tại `C:/Users/dinhd/AppData/Local/Temp/napas-stage1-auth-check.py`;
đã chạy sau khi đổi default, **không đặt NAPAS_LOCAL_SIGNED_INGRESS**, không đọc `.env` service đang dùng:

```powershell
.venv/Scripts/python.exe C:/Users/dinhd/AppData/Local/Temp/napas-stage1-auth-check.py
```

Hai HTTP process thật (participants, gateway), DB SQLite mới tạm dùng global migration head hiện có,
credential/key ngẫu nhiên, AES escrow tạm; không có OpenBao thật hoặc worker.
Kết quả runtime được giữ ở report này, không chứa credential, private key hoặc cookie:

| Ca runtime | Kết quả thực tế |
| --- | --- |
| Onboarding/approval escrow/member login/claim một lần | 201 INACTIVE, private_key=null khi approval; claim200, PEM khớp public key; claim lần hai409 |
| INACTIVE ký đúng key | 401 |
| ACTIVE ký đúng | 201 RECEIVED/PENDING; exact retry và nonce mới cùng XML trả cùng receipt |
| Đổi raw bytes nhưng giữ signature / wrong private key / missing hoặc invalid base64 signature | 401 |
| Cookie portal thật nhưng không signature | 401 |
| Timestamp -301s hoặc +301s | 401 |
| Nonce cũ với timestamp khác / cùng MsgId nhưng bytes khác và ký lại đúng | 409 |
| Registry public key NULL/malformed | 503; chỉ fault injection vào DB tạm |
| Registry chuyển sang public key khác, request ký key cũ | 401; không gọi đây là workflow rotation đã triển khai |
| SUSPENDED, khôi phục ACTIVE, rồi TERMINATED | 401, 201 cùng receipt, 401 |
| Participants offline | 503 |
| Kiểm tra cuối | Một receipt/auth/handoff; switch_payments=0; PENDING; process test đã dừng |

Concurrency và commit rollback dùng 3 test có sẵn trong nhóm auth; runtime HTTP không fault-inject commit failure.
Không dùng “93 test lịch sử” để nghiệm thu bốn luồng. Không chạy execution, worker, clearing hoặc settlement trong runtime luồng 1 này.

## Frontend và sơ đồ

Frontend worker đã bàn giao [README](../../frontend/README.md),
[member-session.puml](../../frontend/docs/member-session.puml)/[SVG](../../frontend/docs/member-session.svg),
[member-key.puml](../../frontend/docs/member-key.puml)/[SVG](../../frontend/docs/member-key.svg).
Theo báo cáo frontend: offline PlantUML/SVG XML/UTF-8 và 26 README links đạt;
không có fresh runtime gateway auth từ browser trong lượt frontend. Runtime gateway mới là harness hai service ở trên.
Backend diagrams, vị trí API docs và command render có tại [coverage sequence](2026-12-13-sequence-diagrams.md).

## Guarantee và gap cần giữ khi duyệt gate

**Đủ cho hợp đồng local hiện tại:** đọc registry mới mỗi request/retry, ACTIVE và current key được đánh giá tại lookup;
verify exact bytes; giữ fingerprint key làm bằng chứng; commit chỉ dữ liệu gateway nguyên tử.
Coordinator đã chọn giữ hợp đồng lookup-time cho local, không thêm second GET hoặc protocol grant mới.
Entry point mới default fail-closed, nhưng `.env` cũ ghi false vẫn là opt-out rõ ràng: phải kiểm tra lại khi triển khai.

**Ngoài guarantee đã kiểm chứng:** trạng thái/key đổi sau GET nhưng trước commit có thể không ngăn request đang xử lý.
Không hứa immediate revocation-at-commit, không có transaction xuyên participants/gateway.
Nếu nghiệp vụ yêu cầu mốc thu hồi khác, cần quyết định authority/version/time hiệu lực riêng trước khi thiết kế tiếp.
Current-key replacement test không phải key rotation/revocation lifecycle: chưa có key ID/version,
quy trình đổi/thu hồi khóa, chứng thư/CRL/OCSP, mTLS/PKI governance hoặc HSM phần cứng.
Mô hình local không phải chứng nhận NAPAS/production, chưa test tải lớn/DoS phân tán/TTL dọn nonce.

**Kết luận gate:** coordinator đã đối chiếu bằng chứng và duyệt luồng 1 trong hợp đồng local lookup-time nêu trên.
Luồng 2 được mở để đánh giá nghiệp vụ riêng; luồng 3–4 vẫn chờ theo bảng đầu trang, dù code từ lần trước đã tồn tại.
