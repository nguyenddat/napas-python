# Checklist nghiệp vụ theo thứ tự — 13/12/2026

Đánh giá **từng luồng nghiệp vụ**, không thay bằng checklist service/công nghệ hay tổng số test lịch sử.
Luồng 1 đã được coordinator rà bằng chứng và chốt trong phạm vi local ngày 13/12/2026.
Luồng 2 được người dùng duyệt gate ngày 13/12/2026. Ngày 14/12/2026 database NAPAS chuyển hẳn sang PostgreSQL theo yêu cầu người dùng;
luồng 1–2 đã chạy lại trên PostgreSQL, luồng 3 đạt trên PostgreSQL và **được người dùng duyệt gate ngày 14/12/2026**;
luồng 4 được rà soát riêng ngày 15/12/2026 (mục [Rà soát luồng 4](#rà-soát-luồng-4--quyết-toán-15122026)), **được người dùng duyệt gate ngày 15/12/2026**.

| Thứ tự | Luồng nghiệp vụ | Trạng thái đánh giá hiện tại |
| --- | --- | --- |
| 1 | Xác thực ngân hàng/thành viên tại gateway | **Đạt phạm vi local sau khi sửa hồi quy** (rà soát lại bên dưới); chạy lại đạt trên PostgreSQL 14/12/2026 |
| 2 | Chuyển mạch/xử lý lệnh | **Đạt phạm vi local, người dùng duyệt gate 13/12/2026** (commit `fb33b54`); chạy lại đạt trên PostgreSQL 14/12/2026 |
| 3 | Bù trừ | **Đạt phạm vi local trên PostgreSQL, người dùng duyệt gate 14/12/2026** (chưa commit, rà soát bên dưới) |
| 4 | Quyết toán | **Đạt phạm vi local trên PostgreSQL/k3s, người dùng duyệt gate 15/12/2026** (chưa commit, rà soát bên dưới) |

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
| `ruff check`, `ruff format --check`, `compileall database services demo/src_bank`, `git diff --check` | Đạt |
| Harness HTTP luồng 1 ngoài source (participants + gateway thật, DB tạm head `.10`, default ký) | 40/40 ca đạt, xem [handbook luồng 1](../handbook/luong-1-xac-thuc-thanh-vien.md#kiểm-chứng-riêng-luồng-1) |
| `demo/src_bank/tests/integration_local.py` (legacy UNSIGNED có chủ ý + participants thật) | 4/4 PASS, gồm receiver SUSPENDED 422 và participants offline 503 |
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
| Hai ngân hàng demo dùng chung một kho, switching gọi một adapter ghi nợ + ghi có cùng transaction | `demo/src_bank/switching.py` `/internal/switch/executions` | Không mô phỏng được hai hệ thống ngân hàng độc lập, không triển khai tách được |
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
| `ruff check`, `ruff format --check`, `compileall database services demo/src_bank ops`, `git diff --check` | Đạt |
| `services/switching/tests/integration_local.py`: không cờ, `--signed`, `--signed --automatic --response-loss`, `--signed --unknown`, `--signed --switching-only` | 5/5 PASS với năm tiến trình HTTP (BANK_A, BANK_B riêng) |
| `demo/src_bank/tests/integration_local.py` | 4/4 PASS |
| Docker ba deployment (`deploy/up.sh`), kịch bản E2E ngoài source | 14/14 đạt: A→B, B→A, tài khoản nhận sai, bên nhận SUSPENDED sau tiếp nhận, ngân hàng nhận sập rồi phục hồi (ghi có một lần), operator thấy lý do |
| PlantUML `sequence-thanh-toan`, `sequence-phuc-hoi-worker`, `payment-submit`, `payment-recovery`, docker-local | `-checkonly` đạt, SVG render lại offline |

**Giới hạn còn lại:** ngân hàng nhận ghi có trước khi ngân hàng gửi trừ sổ (không có transaction chung, bù bằng quyết toán luồng 3–4);
legacy unsigned không có status ký nên ngân hàng gửi giữ chỗ tới đối soát ngoài hệ thống; chưa có pacs.002/callback, tra soát/hoàn trả;
tư cách thành viên đánh giá tại lookup, không nguyên tử với thay đổi trạng thái; SQLite dùng chung chặn scale ngang nhiều máy.
Chưa kiểm tra click giao diện bằng trình duyệt thật (chỉ HTTP API của chính UI).

## Rà soát luồng 3 — bù trừ tại service settlement riêng

**Ngày 13/12/2026, Linux, working tree sau commit `fb33b54` (chưa commit).** Phát hiện trước khi sửa:

| Phát hiện | Bằng chứng | Hệ quả |
| --- | --- | --- |
| Bù trừ, quyết toán và sổ giả nằm trong switching, cùng bảng `switch_*` | `switching/services/settlement.py`, bảng `switch_clearing_batches` | Không tách được thành phần bù trừ/quyết toán như hệ thống tham khảo (`go-settlement` riêng) |
| Kỳ bù trừ do operator tự nhập ngày, chọn mọi payment ACCEPTED chưa có `batch_id` | `BatchCreate.business_date`, query theo `batch_id IS NULL` | Không có điểm chốt hệ thống gán; lệnh ACCEPTED trong lúc chốt có thể vào hoặc không vào kỳ tùy thời điểm |
| Lệnh PROCESSING/UNKNOWN tại thời điểm chốt không được ghi nhận | Kết quả kỳ chỉ có positions/obligations | Operator không biết giá trị đang treo chuyển kỳ sau |
| Ngân hàng thành viên không xem được nghĩa vụ bù trừ | Chỉ có API operator | Thành viên không đối chiếu được kỳ với sổ riêng |

**Quyết định người dùng:** chốt theo chuẩn ACH/DNS (hệ thống gán ngày làm việc UTC+7 và số phiên, lệnh sau điểm chốt vào phiên sau);
PROCESSING/UNKNOWN chỉ ghi nhận và chuyển kỳ sau; báo cáo thành viên qua API ký tại gateway; cut-off tự động opt-in;
tách service `settlement` riêng (cổng 8003), kéo feed HTTP từ switching.

| Thay đổi | Nội dung |
| --- | --- |
| Switching | Gán `clearing_sequence`/`accepted_at` cùng commit ACCEPTED; `GET /internal/clearing-feed` với `X-Settlement-Key`; bỏ toàn bộ route/bảng bù trừ, quyết toán |
| Settlement (mới) | Snapshot feed theo watermark, nhập item trong transaction riêng (xung đột → 409), chốt tối đa 1000 item ≤ watermark, kiểm tra bất biến `sum(net)=0`, `sum(payable)=sum(receivable)=gross`; idempotency `request_id`; `carry_over`; trigger MANUAL/AUTO/LEGACY; xác minh phiên operator qua switching |
| `cutoff_worker.py` | Opt-in, slot theo `interval`, `request_id` uuid5 theo slot nên nhiều worker/restart không tạo trùng kỳ; phiên rỗng bỏ qua |
| Gateway | `POST /v1/gateway/clearing-report` ký LOCAL_ED25519_V1 (không tiêu thụ nonce), chỉ trả nghĩa vụ của ngân hàng ký; `settlement_state` trong status đọc từ settlement |
| Participants | Lookup nội bộ nhận thêm `X-Settlement-Key` (đúng một header) |
| Migration | `.11` thêm sequence feed và backfill ACCEPTED; head `.12` chuyển kỳ/item/sổ sang `settlement_*`, bỏ `batch_id`, có downgrade |
| Ngân hàng demo | Vai trò vận hành `ops`, `GET /api/clearing` gọi báo cáo ký; khách hàng 403 |
| Frontend NAPAS | Proxy `clearing/*`, `settlement/*` tới settlement; bỏ ô nhập ngày; bảng nghĩa vụ và `carry_over` từng kỳ |
| Docker | Service `settlement`, `auto-cutoff` (profile `auto-clearing`, `NAPAS_AUTO_CLEARING=1`); image ngân hàng copy thêm pyproject settlement để `uv sync --locked` |

| Kiểm chứng | Kết quả |
| --- | --- |
| Unit test từng service (tiến trình riêng) | gateway 39, participants 52, switching 18, settlement 11, demo 18, database 11: tất cả đạt |
| `ruff check`, `ruff format --check` (223 tệp), `compileall database services demo/src_bank ops`, `git diff --check`, liên kết nội bộ Markdown | Đạt |
| `services/switching/tests/integration_local.py` năm biến thể | 5/5 PASS với sáu tiến trình HTTP (thêm settlement): chốt qua settlement, báo cáo thành viên, rollback quyết toán |
| `demo/src_bank/tests/integration_local.py` | PASS |
| Docker: `deploy/up.sh` trên volume dev cũ | Migration lên `a10d00000012`, bảng `switch_clearing*` đã bỏ; DB cũ không có kỳ legacy nên chưa thấy bản sao LEGACY thật (đã có unit test migration) |
| Docker E2E bù trừ ngoài source (`/tmp/napas-audit/docker_e2e_clearing.py`) | 25/25 đạt: 401/403 chốt phiên, A→B/B→A, item chưa nhập feed 404 (UI hiển thị PENDING), ngân hàng B sập → chốt thủ công ghi nhận UNKNOWN vào `carry_over`, bất biến, retry cùng kỳ, 409 phiên rỗng, BATCHED, báo cáo ops A/B chỉ nghĩa vụ của mình, khách hàng 403, B phục hồi → worker AUTO chốt kỳ kế tiếp chứa lệnh chuyển kỳ |
| Docker E2E luồng 2 chạy lại trên image mới | 14/14 đạt (hồi quy) |
| PlantUML `sequence-chot-phien`, `sequence-bao-cao-bu-tru`, `sequence-thanh-toan` | `-checkonly` đạt, SVG render offline |
| Frontend `tsc --noEmit`, `eslint` | Đạt |

**Chạy lại 14/12/2026 trên SQLite, Linux, working tree sau `fb33b54` (chưa commit).** Giữ làm lịch sử;
khi đó code còn từ chối DBMS khác SQLite nên lượt này không dùng cho gate (xem lượt PostgreSQL bên dưới):

| Kiểm tra | Kết quả |
| --- | --- |
| Unit test từng service (tiến trình riêng) | gateway 40, participants 52, switching 19, settlement 11, demo 22, database 11: tất cả đạt |
| Docker E2E bù trừ (`/tmp/napas-audit/docker_e2e_clearing_otp.py`, bản sao gửi lệnh qua OTP của ngân hàng gửi) | 25/25 đạt; các kỳ cũ (11 kỳ) giữ bất biến; sau kịch bản, ngân hàng B và auto cut-off đã chạy lại |

Thay đổi giữa hai lần chạy chỉ ở ngân hàng demo và tra cứu tên người nhận (gateway/switching); không đổi code bù trừ.

**Chạy lại 14/12/2026 trên PostgreSQL 18 (bằng chứng cho gate), Linux, working tree sau `fb33b54` (chưa commit).**
Database NAPAS chỉ còn PostgreSQL: driver psycopg 3, URL khác PostgreSQL bị từ chối; `BEGIN IMMEDIATE` được thay bằng
`pg_advisory_xact_lock` theo phạm vi service (ghi READ COMMITTED, đọc REPEATABLE READ), nên sequence feed vẫn commit theo thứ tự.
Migration `.12` đổi câu chuyển dữ liệu JSON sang `json_object_agg`/`json_build_object` (chưa từng áp dụng trên PostgreSQL trước đó).
Kho ngân hàng demo vẫn là SQLite riêng, ngoài phạm vi database NAPAS.

| Kiểm tra | Kết quả |
| --- | --- |
| Unit test (mỗi test một database PostgreSQL tạm qua `NAPAS_TEST_DATABASE_URL`) | gateway 40, participants 52, switching 19, settlement 11, database 12 (gồm upgrade/downgrade, `alembic check`, chép kỳ legacy qua `.12`): tất cả đạt; demo 22 đạt |
| `services/switching/tests/integration_local.py` (DB trung tâm PostgreSQL tạm) | 5/5 biến thể PASS: mặc định, `--signed`, `--signed --automatic --response-loss`, `--signed --unknown`, `--switching-only --signed --unknown` |
| `demo/src_bank/tests/integration_local.py` | 4/4 PASS (gửi lệnh qua OTP) |
| Docker `deploy/up.sh` với service `postgres` mới | Migration lên `a10d00000012`; BANK_A/BANK_B onboarding lại và ACTIVE (volume khóa ngân hàng tạo lại; volume SQLite cũ `napas_central-data` giữ làm bản đối chiếu, không mount) |
| Luồng 1 runtime (`/tmp/napas-audit/flow1_runtime_pg.py`) | 40/40 đạt |
| Luồng 2 Docker E2E (`/tmp/napas-audit/docker_e2e_otp.py`) | 14/14 đạt |
| Luồng 3 Docker E2E (`/tmp/napas-audit/docker_e2e_clearing_otp.py`) | 25/25 đạt, `E2E_CLEARING=PASS` |
| Stack KMS local (`compose.kms-local.yaml`, PostgreSQL riêng) | provision, credentials, unavailable, rotation, snapshot, export, restore ở project tách biệt, claim: tất cả PASS |
| Trình duyệt (Playwright) chuyển tiền DAT A → B | Biên nhận chuyển trạng thái cuối sau ~2,3 s, không lỗi |
| `ruff check`, `ruff format --check` (229 tệp), `compileall database services demo/src_bank ops`, `git diff --check`, liên kết nội bộ | Đạt |
| PlantUML đổi nhãn khóa/DB | SVG render lại bằng image `plantuml/plantuml`, không lỗi cú pháp |

**Giới hạn còn lại:** lịch cut-off thật của NAPAS chưa xác nhận (interval cố định, mặc định 300 s, Docker 120 s);
một database PostgreSQL dùng chung (chưa HA/replication), ghi mỗi service tuần tự qua khóa advisory; settlement đọc feed qua HTTP nhưng chung DB vật lý; chưa có báo cáo file/thông điệp ISO (camt) cho thành viên;
chưa có hủy/unwind kỳ khi thành viên mất khả năng thanh toán; UNKNOWN chỉ chuyển kỳ, đối soát vẫn ngoài hệ thống;
quyết toán (luồng 4) giữ nguyên code đã chuyển sang settlement, **chưa rà soát**. Chưa click giao diện bằng trình duyệt thật.

## Chạy lại luồng 1–3 sau thay đổi phục vụ autoscale (14/12/2026)

Thay đổi chạm luồng đã duyệt, theo quyết định của người dùng khi chuẩn bị Kubernetes/nginx
([thiết kế](../handbook/kubernetes-nginx.md)):
- Khóa ghi gateway thu hẹp theo sender+nonce và sender+MsgId (ban đầu theo ngân hàng gửi); outbox claim bằng `FOR UPDATE SKIP LOCKED`.
- Khóa switching chuyển sang theo sender+MsgId và theo payment, cộng khóa `switching:clearing-sequence` riêng.
- Worker xử lý liên tục khi còn việc.
- `/ready` chỉ xét chính service; kiểm tra sâu chuyển sang `/ready/dependencies`.
- Pool DB cấu hình được; revision `.13` thêm chỉ mục outbox.

| Kiểm tra (PostgreSQL) | Kết quả |
| --- | --- |
| Unit test | gateway 41, participants 52, switching 20, settlement 11, database 12, demo 22: đạt (thêm claim song song SKIP LOCKED, sequence 1..N khi song song, readiness hai mức) |
| `integration_local.py` switching 5 biến thể, `demo/src_bank` integration | Tất cả PASS |
| Docker `deploy/up.sh` (code mới) | Migration lên `a10d00000013`, hai chỉ mục outbox có mặt; BANK_A/BANK_B ACTIVE |
| Luồng 1 runtime | 42/42 (harness cập nhật hợp đồng readiness: participants offline thì `/ready` 200, `/ready/dependencies` 503) |
| Luồng 2 Docker E2E | 14/14 |
| Luồng 3 Docker E2E | `E2E_CLEARING=PASS` |

Đợt sửa thứ hai sau khi đo trên cụm kind (chi tiết số liệu tại [Kubernetes/nginx](../handbook/kubernetes-nginx.md#kiểm-chứng)):
- SSLContext httpx tạo một lần mỗi tiến trình (`common/http_client.py` của gateway/switching/settlement).
- Worker switching chạy `NAPAS_SWITCHING_HANDOFF_WORKER_CONCURRENCY` luồng claim song song (mặc định 1, Kubernetes 8).
- Tra cứu participants của gateway: hạn kết nối 0,5 giây, thử kết nối lại tối đa 3 lượt trong deadline 3 giây; vẫn không cache,
  không thử lại khi đã có phản hồi/timeout đọc, lỗi vẫn fail closed 503.

| Kiểm tra lại (PostgreSQL, image mới) | Kết quả |
| --- | --- |
| Unit test gateway/switching/settlement | 42 (thêm test thử lại chỉ khi lỗi kết nối) / 20 / 11: đạt |
| Luồng 1 runtime | 42/42 |
| Luồng 2 E2E trên cụm kind | 14 PASS |
| Luồng 3 E2E trên cụm kind | `E2E_CLEARING=PASS` (gồm kỳ chốt tự động) |
| Toàn vẹn sau load test, mất node, rolling update | 246.143 handoff DELIVERED, mỗi receipt đúng một payment |

## Chạy lại luồng 1–3 sau PostgreSQL HA và chuyển sang k3s (15/12/2026)

Thay đổi theo quyết định của người dùng: CloudNativePG 1 primary + 2 standby, replication đồng bộ quorum `ANY 1`
([PostgreSQL HA](../handbook/postgresql-ha.md)); môi trường Kubernetes chuyển từ kind sang k3s một node.
Thay đổi chạm code chung: engine DB thêm keepalive/`tcp_user_timeout`; probe Kubernetes tách readiness khỏi database;
`k8s_grants.py` thoát lỗi khi chưa có vai trò KEDA.

| Kiểm tra (PostgreSQL HA) | Kết quả |
| --- | --- |
| Unit test database | 12: đạt |
| Luồng 1 runtime | 42/42 (kind và k3s) |
| Luồng 2 E2E | 14 PASS (kind và k3s) |
| Luồng 3 E2E | `E2E_CLEARING=PASS` (kind và k3s) |
| Failover dưới tải, đối chiếu từng MsgId nhận 201 | Không mất lệnh nào ở mọi kịch bản (xóa pod primary trên kind và k3s, dừng node chứa primary trên kind) |

## Chạy lại luồng 1–3 sau khi áp dụng Idempotency-Key (15/12/2026)

Thay đổi theo quyết định của người dùng: Idempotency-Key bắt buộc cho mọi API ghi, tách hai lớp, lưu giữ 7 ngày
([thiết kế](../handbook/idempotency.md)). Thay đổi hợp đồng luồng 1: envelope ký `NAPAS-LOCAL-ED25519-V2` có thêm
Idempotency-Key; nonce chỉ dùng chống replay (nonce đã dùng luôn bị từ chối); trong profile local, UETR là bắt buộc
và không được trùng. Migration `a10d00000014` (bảng `idempotency_records`) và `a10d00000015` (cột UETR), head `a10d00000015`.
Mọi bằng chứng dưới đây chạy trên PostgreSQL; E2E chạy trên k3s sau khi `deploy/k8s/up.sh` triển khai lại.

| Kiểm tra | Kết quả |
| --- | --- |
| Unit test | gateway 43, participants 53, switching 21, settlement 11, ngân hàng demo 24, database 14: tất cả đạt |
| Luồng 1 runtime, hai tiến trình riêng (`flow1_runtime_pg.py`) | 49/49 PASS. 7 kiểm tra mới: gửi lại nguyên request (nonce cũ) bị 409; ký lại cùng khóa trả về receipt cũ kèm `Idempotent-Replayed`; cùng khóa nhưng bytes khác bị 422; khóa mới cùng MsgId bị 409 kèm receipt; trùng UETR bị 409 không kèm receipt; thiếu khóa bị 400; đổi khóa sau khi ký bị 401 |
| Luồng 2 E2E k3s | 14 kiểm tra cũ và 9 kiểm tra mới đều PASS (`E2E_FLOW2=PASS`), gồm: thiếu khóa bị 400; cùng khóa phát lại kết quả; khóa mới cùng receipt về cùng payment; cùng khóa khác receipt bị 422; gateway ngừng khi ngân hàng A gửi thì lệnh giữ tiền ở UNKNOWN, khi gateway lên lại bộ đối soát gửi lại cùng bytes và cùng khóa, kết quả ACCEPTED, A trừ sổ một lần, B ghi có một lần, NAPAS có đúng 1 payment |
| Luồng 3 E2E k3s | 26 PASS (`E2E_CLEARING=PASS`): thiếu khóa bị 400; `request_id` của kỳ bằng Idempotency-Key; gửi lại cùng khóa trả cùng kỳ kèm `Idempotent-Replayed` |
| Đối chiếu dữ liệu sau E2E | Bản ghi tách đúng theo phạm vi và bên gọi, thời hạn 7 ngày; UETR có ở 9 lệnh mới (397.410 lệnh cũ để trống, nhãn V1); 6 lệnh ghi có tại ngân hàng B mang khóa đúng bằng `uuid5(payment_id)` |

Giới hạn: lệnh SUBMITTING/UNKNOWN tạo trước nâng cấp không có khóa nên vẫn phải đối soát tay; với các thao tác
nhiều transaction (switching, settlement), kết quả được phát lại là kết quả đầu tiên đã lưu, không phải trạng thái
hiện tại; khóa bị xóa sau 7 ngày, từ đó chỉ còn lớp chống trùng nghiệp vụ.

## Rà soát luồng 4 — quyết toán (15/12/2026)

**Linux, working tree sau `0b3f7b5` (chưa commit), PostgreSQL, k3s.** Code quyết toán chuyển nguyên từ switching ngày 13/12 và chưa từng qua gate.
Phát hiện khi rà soát:

| Phát hiện | Bằng chứng | Hệ quả |
| --- | --- | --- |
| Quyết toán kỳ theo thứ tự tùy ý | `settle()` chỉ đọc kỳ theo ID | Kỳ sau có thể đi trước kỳ đang thiếu nguồn; không có hàng đợi nghĩa vụ tồn đọng |
| Thiếu nguồn chỉ trả 409 chung, không lưu gì | `failure(409, "SETTLEMENT_FUNDS_UNAVAILABLE")` trong transaction bị rollback; UI báo "Kiểm tra nguồn tiền của từng ngân hàng" | Operator không biết ngân hàng nào thiếu bao nhiêu; không có bằng chứng lần thử bị từ chối |
| Không ghi người thao tác | `created_by/updated_by` để trống ở kỳ, sổ, nạp tiền; `require_operator` không trả danh tính | Không truy vết được ai quyết toán/nạp tiền |
| Không có quyết toán tự động | Chỉ có nút thủ công | Kỳ chốt tự động 120 giây vẫn phải chờ người bấm |
| Nạp tiền cho mã ngân hàng chưa đăng ký trả 503 | `raise_for_status()` biến 404 của participants thành lỗi hạ tầng | Lỗi nghiệp vụ bị báo như sự cố, operator thử lại vô ích |
| Chỉ 1 unit test, không có E2E, không có tài liệu luồng API/sequence | `tests/test_clearing.py`, README "chờ rà soát" | Không đạt điều kiện hoàn thành theo AGENTS.md |

**Quyết định của người dùng ngày 15/12/2026:** FIFO bắt buộc; lưu lịch sử lần thử; thêm worker quyết toán tự động opt-in.

Thay đổi ([API quyết toán](../services/settlement/handbook/modules/settlement/api-quyet-toan.md),
[sơ đồ tuần tự](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml),
[dữ liệu](../services/settlement/handbook/modules/settlement/du-lieu.md)):
- Revision `a10d00000016` thêm bảng `settlement_attempts` (SETTLED/REJECTED, MANUAL/AUTO/LEGACY, lý do, thiếu hụt từng ngân hàng, người thao tác);
  tối đa một lần SETTLED mỗi kỳ (unique index một phần); kỳ đã quyết toán trước đó được bù một lần thử LEGACY. Head mới `a10d00000016`.
- FIFO theo (ngày làm việc, số phiên): kỳ không đứng đầu trả 409 `SETTLEMENT_ORDER_BLOCKED` kèm kỳ đang chặn, không ghi lần thử.
- Thiếu nguồn: ghi lần thử REJECTED và commit trước, rồi mới trả 409 kèm `shortfalls`; kỳ vẫn CLEARED, không tạo tài khoản/bút toán.
- Người thao tác: `operator:<username>` (switching xác minh phiên) hoặc `admin-key`, ghi vào cột audit của lần thử, bút toán, nạp tiền, kỳ.
- `GET /v1/settlement/queue` (hàng đợi FIFO, lần thử gần nhất của kỳ đầu), `GET /v1/settlement/attempts`.
- Worker `settlement_worker.py` (opt-in): mỗi chu kỳ xả hàng đợi tới khi hết hoặc kỳ đầu bị từ chối; không ghi lặp lần thử khi thiếu hụt không đổi.
  k3s: Deployment `settlement-autosettle` mặc định 0 bản; Docker: profile `auto-settlement`.
- Đối soát thêm: mỗi kỳ SETTLED_LOCAL đúng một lần SETTLED, kỳ CLEARED không có; kỳ quyết toán sau `.16` không được vượt kỳ CLEARED cũ hơn.
- Nạp tiền: participants trả 404 (chưa đăng ký) thành 409 `PARTICIPANT_NOT_ACTIVE`.
- Frontend: khu vực hàng đợi FIFO, nút quyết toán chỉ ở kỳ đứng đầu, thông báo thiếu hụt từng ngân hàng, bảng 20 lần thử gần nhất;
  proxy cho phép đọc `settlement/queue`, `settlement/attempts` (kiểm tra `batch_id` là UUID).

| Kiểm tra (PostgreSQL) | Kết quả |
| --- | --- |
| Unit test settlement | 15 đạt (5 mới: FIFO và lịch sử theo operator, phát hiện vượt FIFO khi đối soát, 6 luồng quyết toán song song chỉ ghi sổ một lần, worker xả hàng đợi và chờ nạp nguồn, nạp cho ngân hàng chưa đăng ký) |
| Unit test các service khác | gateway 43, participants 53, switching 21, ngân hàng demo 24, database 14 (thêm kiểm tra bù lần thử LEGACY và `alembic check`): đạt |
| Frontend | typecheck, lint, `node --test` (đối soát, diễn giải lỗi quyết toán), build image: đạt |
| `deploy/k8s/up.sh` | Exit 0; migration lên `a10d00000016`; `settlement-autosettle` 0/0 |
| **E2E luồng 4 trên k3s** (`/tmp/napas-audit/k8s_e2e_settlement.py`, nay là `ops/e2e/flow4_settlement.py`) | **Toàn bộ PASS, `E2E_FLOW4=PASS`** (chi tiết bên dưới) |
| Chạy lại luồng 1 (`flow1_runtime_pg.py`) | 49/49 PASS |
| Chạy lại luồng 2 E2E k3s | `E2E_FLOW2=PASS` |
| Chạy lại luồng 3 E2E k3s | 26/26 PASS |
| ruff, format, compileall, `git diff --check`, UTF-8, liên kết nội bộ | Đạt (404 liên kết trong 44 file Markdown đã đổi) |

Kịch bản E2E luồng 4 đi xuyên cả bốn luồng theo ví dụ TX1/TX2 của [phân tích nghiệp vụ](../business/interbank-transfer-three-stages.md):
1. Xả 15 kỳ CLEARED tồn đọng từ các lần chạy trước theo FIFO (nạp đúng phần thiếu); sổ cân bằng trước kịch bản.
2. An (BANK_A) chuyển Bình 100.339, Bình chuyển An 70.339 qua giao diện ngân hàng có OTP: cả hai ACCEPTED, số dư khách hàng đổi theo từng giao dịch.
3. Chốt kỳ: đúng hai lệnh, vị thế ròng A −30.000, B +30.000.
4. Quyền: không có phiên operator 401, thiếu Origin 403, thiếu Idempotency-Key 400, `batch_id` sai 400, khách hàng không xem được báo cáo bù trừ.
5. Thiếu nguồn: 409 kèm thiếu hụt BANK_A 30.000; kỳ vẫn CLEARED, số dư và sổ không đổi; hàng đợi ghi lần thử REJECTED của `operator:operator`;
   ngân hàng A thấy kỳ chưa quyết toán qua báo cáo ký tại gateway.
6. FIFO: kỳ thứ hai bị 409 `SETTLEMENT_ORDER_BLOCKED` chỉ ra kỳ đầu, không ghi lần thử.
7. Nạp thiếu 1 đồng rồi thử lại cùng Idempotency-Key: vẫn 409, thiếu hụt 1 (lỗi không được lưu để phát lại nên chạy lại); nạp đủ: SETTLED_LOCAL.
   Cùng khóa phát lại kèm `Idempotent-Replayed`; khóa mới vẫn trả SETTLED_LOCAL; sổ đúng hai bút toán A −30.000, B +30.000;
   payment TX1 SETTLED_LOCAL; ngân hàng A thấy tham chiếu `batch:<id>`; số dư khách hàng không đổi do quyết toán.
8. Bật 2 bản worker tự động: quyết toán kỳ hai (AUTO), dừng ở kỳ ba thiếu 195.000; sau hơn hai chu kỳ vẫn chỉ một lần thử;
   nạp đủ thì worker quyết toán kỳ ba. Hàng đợi trống; đối soát cân bằng (72 bút toán, 36 lần thử). Cụm trả về mặc định (worker 0 bản, chốt tự động 2 bản).

**Giới hạn còn lại:** sổ quyết toán là mô phỏng local (`LOCAL_DEMO`), không kết nối TTLNH/NHNN, không có settlement finality pháp lý;
không có rút số dư quyết toán, tài sản bảo đảm, hạn mức nợ ròng, loại trừ/unwind thành viên mất khả năng thanh toán, cửa sổ/lịch quyết toán;
nạp tiền là nguồn giả `$FUNDING`. Một kỳ thiếu nguồn chặn toàn bộ hàng đợi cho tới khi được nạp đủ (đúng FIFO, chưa có cơ chế xử lý ngoại lệ).
Chưa chạy bước quyết toán trên Docker dev (chỉ k3s); chưa click giao diện bằng trình duyệt thật (kiểm tra qua proxy HTTP).

## Kịch bản bổ sung: mất phản hồi ghi có và đồng thời cùng khóa (15/12/2026)

Hai kịch bản còn thiếu khi rà soát phạm vi trước báo cáo cuối, chạy trên k3s + PostgreSQL HA, ngân hàng là deployment Docker riêng
(`/tmp/napas-audit/k8s_e2e_resilience.py`, nay là `ops/e2e/resilience.py`). Để tái lập mất phản hồi, ngân hàng demo có thêm cấu hình chỉ dùng cho kiểm thử
`BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY` (mặc định 0): ghi có commit xong mới chờ rồi trả lời; lần phát lại không bị trễ
([README demo](../../demo/src_bank/README.md), unit test `test_fault_delay_answers_after_commit_and_retry_replays_without_second_credit`, demo 25 test đạt).

| Kịch bản | Kết quả |
| --- | --- |
| B trả lời chậm 8 giây (timeout switching 5 giây) sau khi đã ghi có | Switching ghi UNKNOWN, không coi là thất bại; lúc NAPAS còn UNKNOWN thì B đã ghi có. Gateway giao lại lần 2, worker gửi lại cùng khóa `bank-credit:{payment_id}`, B phát lại kết quả, payment ACCEPTED. A trừ sổ một lần, B ghi có một lần, B có đúng một bản ghi tiền đến, NAPAS có đúng một payment |
| Gateway: 12 request song song cùng khóa và nội dung (mỗi request ký lại với nonce mới) | Cả 12 trả 201 cùng receipt; 1 lần xử lý gốc, 11 lần phát lại kèm `Idempotent-Replayed`; 1 receipt trong DB |
| Gateway: 8 nội dung khác nhau song song cùng một khóa | 1 trả 201, 7 trả 422 `IDEMPOTENCY_KEY_REUSED`; 1 receipt |
| Gateway: 8 khóa khác nhau song song cùng MsgId và UETR | 1 trả 201, 7 trả 409 `INGRESS_DUPLICATE_MESSAGE` trỏ cùng receipt |
| Switching: 8 request xử lý lệnh song song cùng khóa | 200 cùng payment (B từ chối vì tài khoản không tồn tại, REJECTED); 1 payment, 1 bản ghi idempotency |
| Settlement: 8 lần nạp tiền song song cùng khóa | 200 cùng mã nạp; số dư chỉ tăng một lần; 1 bản ghi nạp; sổ cân bằng |

Kết quả: `E2E_RESILIENCE=PASS` (23 kiểm tra). Giới hạn: độ trễ giả lập chỉ mô phỏng mất phản hồi HTTP sau khi ghi có,
không mô phỏng mất gói ở tầng mạng, phân vùng mạng hay ngân hàng nhận trả kết quả trái ngược.

## Đưa kịch bản E2E vào source (15/12/2026)

Các script trước đây nằm ngoài source tại `/tmp/napas-audit/` được chuyển vào [`ops/e2e/`](../../ops/e2e/) để chạy lại được
([hướng dẫn](../handbook/kiem-thu-e2e.md)). Phần lặp lại tách vào `harness.py`; địa chỉ, kubeconfig và mật khẩu demo đổi được qua biến môi trường.
Giữ nguyên các kiểm tra; bỏ `--build` khi khởi động lại ngân hàng B vì image đã có cấu hình chèn lỗi. Chạy lại trên HEAD 9e36a5e, cụm k3s và PostgreSQL HA:

| Script (tên cũ) | Kết quả |
| --- | --- |
| `flow1_member_auth.py` (`flow1_runtime_pg.py`) | 49/49 PASS |
| `flow2_switching.py` (`k8s_e2e_otp.py`) | 23 PASS, `E2E_FLOW2=PASS` |
| `flow3_clearing.py` (`k8s_e2e_clearing_otp.py`) | 26 PASS, `E2E_CLEARING=PASS` |
| `flow4_settlement.py` (`k8s_e2e_settlement.py`) | 45 PASS, `E2E_FLOW4=PASS`; đối soát cân bằng (118 bút toán, 58 lần thử) |
| `resilience.py` (`k8s_e2e_resilience.py`) | 23 PASS, `E2E_RESILIENCE=PASS` |

Sau khi chạy: `settlement-autosettle` 0 bản, `settlement-cutoff` 2 bản, `switching-worker` 1 bản, gateway 3 bản,
ngân hàng B chạy với `BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY=0`. Các bản Docker E2E cũ (`docker_e2e_*.py`) đã được thay bằng bản k3s, không đưa vào source.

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
| Auth boundary trước dữ liệu bền vững | Validate/auth/profile trước DB write; khóa ghi gateway (PostgreSQL advisory) commit receipt/auth/nonce/handoff cùng nhau | Đạt; test commit lỗi rollback cả bốn bảng |
| Default readiness | Có key nội bộ/participants, bảng và dependency; thiếu cấu hình trả503, không coi health là auth readiness | Đạt local |
| Frontend cần cho tiền đề | frontend README và member-session/member-key PUML+SVG | Đã được frontend worker kiểm tra; không coi portal sample-signing là fresh gateway runtime |
| Docs/diagram editable | Bốn backend PUML+SVG, API links, guide nghiệp vụ và report sequence | Đã đối chiếu code, syntax/render offline |
| Giới hạn/khả năng chưa có | Lookup-to-commit race, lifecycle rotation/revocation/PKI, legacy opt-out | Ghi rõ bên dưới; không khẳng định đã triển khai |

## Code/default/caller thay đổi trong luồng này

- `services/gateway/core/settings.py`: default ký true; `.env.example` ký true và ghi rõ false là UNSIGNED legacy không an toàn.
- `services/gateway/tests/test_local_auth.py`: thêm HTTP default fail-closed, missing-config503/no-storage và readiness503.
- `services/gateway/tests/test_ingress.py`: legacy validation tests chọn false rõ ràng, không phụ thuộc default cũ.
- `demo/src_bank/tests/integration_local.py` và nhánh non-signed của `services/switching/tests/integration_local.py`:
  fixture giả chủ động chọn false; **không chạy các business flow switching/clearing/settlement trong lượt này**.
- Setup/caller docs gateway và demo cập nhật tương thích: caller unsigned cũ cần signer/ACTIVE/key hoặc opt-out demo có chủ ý.
- Không đổi schema, dependency ứng dụng, dữ liệu/khóa thật, code xử lý luồng 2–4; không commit/push.

## Lệnh và bằng chứng mới, riêng luồng 1

21 test gateway/common/legacy-validation/auth và 2 test demo client/signer đạt.
Lệnh thực tế dùng `uv` từ gốc, `UV_CACHE_DIR` chọn cache local vì máy có cấu hình cache cũ ở ổ không còn tồn tại:

```powershell
$env:UV_CACHE_DIR = "$env:LOCALAPPDATA/uv/cache"
uv run --locked --directory services/gateway python -c "import sys,unittest; sys.path.insert(0,'tests'); import test_common,test_ingress; from test_local_auth import LocalIngressTests; names=['test_signature_exact_bytes_identity_freshness_and_profile','test_durable_nonce_and_message_idempotency_conflicts_and_concurrency','test_commit_failure_rolls_back_receipt_nonce_and_authorization','test_readiness_checks_schema_and_signed_participants_dependency','test_default_entrypoint_fails_closed_without_signature_or_auth_configuration']; suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromModule(test_common),unittest.defaultTestLoader.loadTestsFromModule(test_ingress),unittest.TestSuite(LocalIngressTests(name) for name in names)]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
uv run --locked --directory demo/src_bank python -c "import sys,unittest; sys.path.insert(0,'tests'); from test_demo import DemoTests; from test_switching import ExecutionTests; suite=unittest.TestSuite([DemoTests('test_gateway_http_contract_timeout_error_and_xml_escaping'),ExecutionTests('test_configured_signer_failure_does_not_send_unsigned')]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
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
