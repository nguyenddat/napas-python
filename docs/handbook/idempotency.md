# Idempotency-Key và chống trùng hai lớp

**Trạng thái:** đã triển khai (15/12/2026) cho mọi API ghi nghiệp vụ của gateway, participants, switching, settlement,
adapter ghi có của ngân hàng demo và các bên gọi (worker switching, frontend, công cụ `ops/`, ngân hàng demo).
**Migration:** `a10d00000014` (bảng `idempotency_records`), `a10d00000015` (cột `uetr` của lệnh ký local); head hiện tại `a10d00000016`
(lịch sử lần thử quyết toán, không đổi cơ chế idempotency).

Trang này mô tả quy ước chung. Chi tiết từng API nằm trong tài liệu luồng API của service tương ứng.

## Hai lớp, ba cơ chế khác nhau

| Cơ chế | Mục đích | Phạm vi | Lặp lại thì sao |
| --- | --- | --- | --- |
| `Idempotency-Key` (lớp HTTP) | Bên gọi gửi lại **cùng một thao tác** sau khi mất phản hồi mà không tạo tác động thứ hai | (API, bên gọi đã xác thực, khóa) | Cùng nội dung: phát lại đúng kết quả đã commit, kèm `Idempotent-Replayed: true`. Khác nội dung: 422 |
| Khóa nghiệp vụ (MsgId, UETR, `receipt_id`, `payment_id`, `request_id`) | Chặn **lệnh trùng** dù bên gọi dùng khóa mới hoặc bản ghi idempotency đã hết hạn | Toàn hệ thống, không hết hạn | Trả lỗi trùng (gateway) hoặc kết quả hiện tại của đối tượng đã có (switching, settlement, adapter ngân hàng) |
| Nonce ký local (`X-Nonce`) | **Chống replay** request đã ký | Theo ngân hàng gửi | Luôn bị từ chối (409 `INGRESS_NONCE_REPLAYED`), kể cả request ký giống hệt |

Gửi lại đúng cách tại gateway: giữ nguyên bytes XML và `Idempotency-Key`, ký lại với nonce và timestamp mới.
Nonce không còn là cơ chế phát lại receipt như trước envelope V2.

## Định dạng khóa và lỗi

- Header `Idempotency-Key`, giá trị UUID dạng chuẩn chữ thường (`8e03978e-40d5-43e8-bc93-6894a57f9324`).
  Chấp nhận dạng sf-string có ngoặc kép theo bản nháp IETF `draft-ietf-httpapi-idempotency-key-header`;
  không tự chuẩn hóa chữ hoa, dạng không gạch nối, `{...}` hoặc `urn:uuid:`.
- Bên gọi tạo khóa mới cho mỗi thao tác nghiệp vụ và **giữ khóa** khi thử lại thao tác đó.
- Lỗi dùng định dạng chung `{"detail": {"code", "message"}}`:

| HTTP | `code` | Khi nào |
| --- | --- | --- |
| 400 | `IDEMPOTENCY_KEY_REQUIRED` | API ghi thiếu header |
| 400 | `IDEMPOTENCY_KEY_INVALID` | Không phải UUID dạng chuẩn chữ thường |
| 422 | `IDEMPOTENCY_KEY_REUSED` | Khóa đã dùng cho yêu cầu có dấu vân tay khác |
| 409 | `IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE` | Kết quả chứa bí mật, chỉ giao một lần (nhận khóa riêng, duyệt hồ sơ có xuất khóa riêng opt-in) |

## Lưu trữ và ngữ nghĩa

Mã nguồn: [`database/idempotency.py`](../../database/idempotency.py) (thư viện dùng chung, không phụ thuộc FastAPI),
`services/<service>/core/idempotency.py` (dependency đọc header, `respond`, `run_staged`, handler lỗi; mỗi service một bản, không import chéo).

- Bảng `idempotency_records`, khóa chính `(scope, principal, request_key)`; lưu `request_sha256`, `response_status`,
  `response_body` (JSONB, `NULL` nếu không phát lại được), `replayable`, `created_at`, `expires_at`; chỉ mục `expires_at`.
- **Scope** là tên API cố định (ví dụ `gateway:message`); **principal** là bên gọi đã xác thực (ngân hàng ký, thành viên
  theo phiên, vai trò vận hành/quản trị, worker nội bộ). Cùng khóa ở bên gọi hoặc API khác là yêu cầu độc lập.
- **Dấu vân tay:** `sha256(method, path, sha256(body))`; body JSON được chuẩn hóa (sắp khóa, không khoảng trắng), body khác
  giữ nguyên bytes. Gateway dùng đúng bytes XML đã ký. Path là path backend nhận (`/v1/...`).
- `lookup` lấy khóa tư vấn `idempotency:<scope>:<principal>:<key>` trước, nên yêu cầu đồng thời cùng khóa chờ nhau rồi phát lại.
- **Chỉ lưu kết quả thành công** đã commit; lỗi không lưu để bên gọi sửa nguyên nhân rồi thử lại cùng khóa.
- **Lưu giữ 7 ngày.** Bản ghi quá hạn coi như chưa có (xóa và chèn lại trong cùng transaction). Lớp nghiệp vụ vẫn chặn lệnh trùng sau hạn.
  Dọn theo lô bằng [`ops/napas/idempotency_purge.py`](../../ops/napas/idempotency_purge.py): k3s chạy CronJob
  [`idempotency-purge`](../../deploy/k8s/base/idempotency-purge.yaml) lúc 03:17 giờ Việt Nam hằng ngày; Docker dev chạy tay:

```bash
docker compose -f deploy/napas/compose.yaml run --rm --entrypoint python migrate ops/napas/idempotency_purge.py
```

### Hai kiểu ghi kết quả

- **Atomic** — tra khóa, tác động nghiệp vụ và bản ghi idempotency nằm trong **một transaction**: gateway nhận message và outbox
  handoff, mọi API ghi của participants. Crash trước commit thì không có gì được ghi; sau commit thì lần gửi lại chắc chắn phát lại.
- **Staged** (`run_staged`) — cho thao tác nhiều transaction hoặc có HTTP ra ngoài: switching `/payments`, `/payments/{id}/reconcile`;
  settlement chốt kỳ, nạp tiền, quyết toán. Bước 1 tra khóa; bước 2 chạy thao tác; bước 3 lưu kết quả, nếu đã có bản ghi
  (yêu cầu đồng thời cùng khóa lưu trước) thì trả bản đã lưu. Tác động không bị nhân đôi nhờ lớp nghiệp vụ
  (`receipt_id`/ngân hàng gửi+MsgId, gửi ngân hàng nhận theo `payment_id`, `request_id` duy nhất, kỳ đã `SETTLED_LOCAL`).
  Giới hạn: không trả 409 "đang xử lý" cho yêu cầu đồng thời cùng khóa; cả hai cùng chạy qua lớp nghiệp vụ và nhận kết quả lưu trước.

## Danh mục API

| Service | API | Scope | Principal | Kiểu |
| --- | --- | --- | --- | --- |
| gateway | `POST /v1/gateway/message` | `gateway:message` | mã ngân hàng gửi (đã xác thực chữ ký; chế độ legacy là mã tự khai) | atomic |
| gateway | `POST /v1/gateway/handoffs/claim` | `gateway:handoff-claim` | `switching.worker` | atomic; không có việc thì không lưu |
| gateway | `POST /v1/gateway/handoffs/{receipt_id}/result` | `gateway:handoff-result` | `switching.worker` | atomic |
| gateway | `POST /v1/gateway/handoffs/{receipt_id}/retry` | `gateway:handoff-retry` | `switching.worker` | atomic |
| participants | `POST /v1/membership-applications` | `participants:application-submit` | `participants.admin` | atomic |
| participants | `POST /v1/membership-applications/{id}/approve` | `participants:application-approve` | `participants.admin` | atomic; có `private_key` thì không phát lại |
| participants | `POST /v1/membership-applications/{id}/reject` | `participants:application-reject` | `participants.admin` | atomic |
| participants | `PATCH /v1/participants/{code}/status` | `participants:status-change` | `participants.admin` | atomic |
| participants | `POST /v1/member/private-key` | `participants:member-private-key` | `member:<mã>` | atomic; không lưu PEM, luôn không phát lại |
| participants | `POST /v1/member/key-registration/challenge` | `participants:member-key-challenge` | `member:<mã>` | atomic |
| participants | `POST /v1/member/key-registration` | `participants:member-key-registration` | `member:<mã>` | atomic |
| switching | `POST /v1/payments` | `switching:payment-process` | `switching.operator` | staged |
| switching | `POST /v1/payments/{id}/reconcile` | `switching:payment-reconcile` | `switching.operator` | staged |
| settlement | `POST /v1/clearing/batches` | `settlement:cutoff` | `settlement.operator` | staged; khóa đồng thời là `request_id` |
| settlement | `POST /v1/settlement/fundings` | `settlement:funding` | `settlement.operator` | staged; khóa đồng thời là `request_id` |
| settlement | `POST /v1/clearing/batches/{id}/settle-local` | `settlement:settle-local` | `settlement.operator` | staged; 409 từ chối không lưu (lần thử REJECTED vẫn commit ở `settlement_attempts`), gửi lại cùng khóa sau khi nạp thêm sẽ chạy lại |
| ngân hàng demo | `POST /internal/switch/credits` | cột `incoming_credits.idempotency_key` (PostgreSQL riêng) | NAPAS (`X-Switch-Key`) | atomic |

`X-Admin-Key` và phiên operator cùng là một vai trò vận hành local nên dùng chung principal; bài tập chỉ có một operator.
Từ 15/12/2026 settlement ghi người thao tác cụ thể vào cột audit (`operator:<username>` hoặc `admin-key`), không đổi principal idempotency.
Settlement không nhận `request_id` trong body nữa: khóa header được dùng làm mã yêu cầu bền vững, nên dù bản ghi idempotency
hết hạn, chốt kỳ/nạp tiền vẫn không bị nhân đôi (khác nội dung với `request_id` cũ trả 409 `FUNDING_IDEMPOTENCY_CONFLICT`).

**Miễn trừ:** đăng nhập/đăng xuất (phiên, không phải tác động nghiệp vụ); POST chỉ đọc có ký
(`/v1/gateway/status`, `/v1/gateway/account-inquiry`, `/v1/gateway/participants`, `/v1/gateway/clearing-report`, tra cứu tài khoản nội bộ);
`PUT /v1/member/credentials/{code}` vì PUT idempotent theo ngữ nghĩa HTTP và body chứa mật khẩu (không băm vào bản ghi).
Lệnh của khách hàng trên ngân hàng demo (`/api/transfers`) giữ `request_id` riêng của ngân hàng, không thuộc NAPAS.

## Khóa từng chặng

| Chặng | Khóa | Lý do |
| --- | --- | --- |
| Ngân hàng demo → gateway | UUID ngẫu nhiên lưu theo lệnh (`transfers.idempotency_key`), nằm trong envelope ký V2 | Gửi lại bằng bộ đối soát dùng đúng khóa và bytes |
| Worker switching → claim | UUID ngẫu nhiên mỗi lần claim | Mỗi lần claim là việc mới; gửi lại cùng khóa nhận đúng lease đã cấp |
| Worker switching → ack | `uuid5(namespace, "handoff-result:<lease_token>")` | Một lease chỉ có một kết quả |
| Switching → ngân hàng nhận | `uuid5(namespace, "bank-credit:<payment_id>")` | Mọi lần dispatch/reconcile cùng payment dùng một khóa |
| Frontend → proxy → backend | [`frontend/lib/idempotency.ts`](../../frontend/lib/idempotency.ts) giữ khóa theo thao tác tới khi có phản hồi < 500 | Mất phản hồi/5xx thử lại cùng khóa |

Proxy Next.js chỉ chuyển tiếp khóa UUID hợp lệ (sai định dạng trả 400 ngay), thiếu khóa thì backend trả 400; proxy trả lại
`Idempotent-Replayed`. Công cụ `ops/napas/admin.py`, `ops/napas/loadtest.py` và `demo/src_bank/onboard.py` sinh khóa mới cho mỗi lệnh ghi.

## Gateway: envelope V2, nonce, MsgId và UETR

Profile ký local chuyển sang envelope `NAPAS-LOCAL-ED25519-V2`: thêm dòng `Idempotency-Key` trước hash body
(rỗng với API chỉ đọc); xem [profile ký local](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).
Profile nghiệp vụ bắt buộc `PmtId/UETR` dạng UUIDv4 chữ thường, duy nhất toàn hệ thống.
Thứ tự khóa cố định trong một transaction: Idempotency-Key → ngân hàng gửi+nonce → ngân hàng gửi+MsgId → UETR.

```plantuml
@startuml
title Gateway nhận pacs.008 với Idempotency-Key (envelope V2) — đã triển khai
actor "Ngân hàng gửi" as Bank
participant "Gateway\nPOST /v1/gateway/message" as GW
participant "Participants\n/internal/v1/participants/{code}" as P
database "PostgreSQL" as DB

Bank -> GW: XML + X-Participant-ID/X-Nonce/X-Timestamp/X-Signature + Idempotency-Key
alt thiếu hoặc sai định dạng khóa
  GW --> Bank: 400 IDEMPOTENCY_KEY_REQUIRED / INVALID
end
GW -> GW: XSD, khớp DbtrAgt
GW -> P: tra cứu ACTIVE + public key
P --> GW: status, public_key
GW -> GW: verify Ed25519 trên envelope V2 (có Idempotency-Key)
alt chữ ký/timestamp sai
  GW --> Bank: 401
end
GW -> GW: profile local + UETR UUIDv4, bên nhận ACTIVE
GW -> DB: BEGIN; khóa idempotency, đọc idempotency_records
alt khóa đã dùng với bytes khác
  GW -> DB: ROLLBACK
  GW --> Bank: 422 IDEMPOTENCY_KEY_REUSED
end
GW -> DB: khóa sender+nonce; nonce đã dùng?
alt nonce đã dùng
  GW -> DB: ROLLBACK
  GW --> Bank: 409 INGRESS_NONCE_REPLAYED
else đã có kết quả cho khóa này
  GW -> DB: ghi nonce mới vào receipt cũ; COMMIT
  GW --> Bank: 201 receipt cũ + Idempotent-Replayed: true
else khóa mới
  GW -> DB: khóa sender+MsgId; MsgId đã có?
  alt MsgId trùng
    GW -> DB: ROLLBACK
    GW --> Bank: 409 INGRESS_DUPLICATE_MESSAGE (+ receipt_id)
  end
  GW -> DB: khóa UETR; UETR đã có?
  alt UETR trùng
    GW -> DB: ROLLBACK
    GW --> Bank: 409 INGRESS_DUPLICATE_UETR (không kèm receipt)
  end
  GW -> DB: receipt + authorization(uetr) + nonce + handoff + idempotency_records; COMMIT
  GW --> Bank: 201 RECEIVED/PENDING
end
@enduml
```

## Switching và settlement: `run_staged`

```plantuml
@startuml
title run_staged cho thao tác nhiều transaction (switching/settlement) — đã triển khai
actor "Operator\n(frontend proxy hoặc X-Admin-Key)" as Op
participant "Route + core/idempotency.py" as R
participant "Service nghiệp vụ" as S
participant "Ngân hàng nhận / feed switching" as Ext
database "PostgreSQL" as DB

Op -> R: POST + Idempotency-Key
R -> DB: tx1: khóa idempotency, đọc bản ghi
alt đã có, cùng dấu vân tay
  R --> Op: kết quả đã lưu + Idempotent-Replayed: true
else khác dấu vân tay
  R --> Op: 422 IDEMPOTENCY_KEY_REUSED
end
R -> S: chạy thao tác
S -> DB: transaction nghiệp vụ (chống trùng receipt_id/MsgId, request_id, SETTLED_LOCAL)
S -> Ext: HTTP (switching: /internal/switch/credits với khóa uuid5(payment_id); settlement: feed)
Ext --> S: kết quả hoặc lỗi/timeout
S -> DB: transaction ghi kết quả nghiệp vụ
alt thao tác lỗi (4xx/5xx)
  S --> R: lỗi
  R --> Op: lỗi, không lưu idempotency
else thành công
  S --> R: kết quả
  R -> DB: tx2: khóa idempotency, lưu nếu chưa có
  alt yêu cầu đồng thời cùng khóa đã lưu trước
    R --> Op: kết quả đã lưu + Idempotent-Replayed: true
  else
    R --> Op: kết quả
  end
end
@enduml
```

Crash giữa bước 2 và 3: lần gửi lại chạy lại thao tác; lớp nghiệp vụ trả trạng thái hiện tại thay vì tạo tác động mới.

## Ngân hàng demo: mất phản hồi và gửi lại an toàn

Mỗi lệnh chuyển (`transfers`) có `uetr` và `idempotency_key` cố định, sinh lúc ghi `SUBMITTING`; bytes XML dựng lại xác định
từ dữ liệu đã lưu. Bộ đối soát (`reconciler.resubmit_once`) gửi lại lệnh `SUBMITTING`/`UNKNOWN` chưa có receipt sau 10 giây,
tối đa 20 lệnh mỗi vòng. Mỗi ngân hàng dùng lịch sử Alembic riêng trong `demo/src_bank/database/`.

```plantuml
@startuml
title Ngân hàng demo gửi lại lệnh chưa rõ kết quả với cùng Idempotency-Key — đã triển khai
actor "Khách hàng" as C
participant "Bank demo\n/api/transfers" as B
participant "Bộ đối soát\nreconciler.py" as R
database "PostgreSQL ngân hàng" as S
participant "Gateway NAPAS" as GW

C -> B: chuyển tiền (OTP)
B -> S: SUBMITTING, giữ chỗ tiền, lưu uetr + idempotency_key
B -> GW: XML (UETR) + khóa, nonce N1, chữ ký V2
GW --> B: timeout (gateway có thể đã commit)
B -> S: UNKNOWN, receipt NULL (vẫn giữ tiền)
B --> C: chưa rõ kết quả
... sau ≥ 10 giây ...
R -> S: lệnh SUBMITTING/UNKNOWN, chưa receipt, có khóa
R -> GW: cùng bytes + cùng khóa, nonce N2 mới, ký lại
alt lần trước đã commit
  GW --> R: 201 receipt cũ + Idempotent-Replayed
else lần trước chưa tới
  GW --> R: 201 receipt mới
else MsgId đã nhận dưới khóa khác (khóa cũ hết hạn)
  GW --> R: 409 INGRESS_DUPLICATE_MESSAGE + receipt_id
else 422 IDEMPOTENCY_KEY_REUSED / lỗi khác
  GW --> R: lỗi
  R -> S: giữ UNKNOWN, không giải phóng tiền
end
R -> S: RECEIVED + receipt_id (chỉ khi còn SUBMITTING/UNKNOWN và receipt NULL)
R -> GW: status ký (vòng sau) để chốt ghi nợ hoặc giải phóng
@enduml
```

Ánh xạ phản hồi gateway trong `gateway.submit`: 201 → `RECEIVED`; 409 `INGRESS_DUPLICATE_MESSAGE` → `RECEIVED` với receipt cũ;
413/415 hoặc 422 khác `IDEMPOTENCY_KEY_REUSED` → `REJECTED` (giải phóng giữ chỗ); còn lại → `UNKNOWN` (giữ tiền, gửi lại sau).

Adapter `/internal/switch/credits` bắt buộc khóa: cùng khóa cùng nội dung phát lại kết quả ghi có, khác nội dung 422;
khóa mới cho `payment_id` hoặc ngân hàng gửi+MsgId đã có trả kết quả cũ nếu cùng nội dung, khác nội dung 409.

## Kiểm thử

- `database/tests/test_idempotency.py`: định dạng khóa, cô lập scope/principal, 422, hết hạn, không phát lại, dọn theo lô.
- Gateway `test_local_auth.py`: 5 lần gửi đồng thời cùng khóa (1 receipt, 4 phát lại), nonce replay, 422, trùng MsgId đồng thời, trùng UETR,
  chữ ký hỏng khi đổi khóa, HTTP 400/replay header; `test_handoffs.py`: claim/ack phát lại cùng lease.
- Participants `test_membership.py`/`test_member_access.py`: phát lại hồ sơ/đổi trạng thái, approve có khóa riêng và private-key không phát lại.
- Switching `test_payments.py`/`test_clients.py`: phát lại `/v1/payments` không gọi ngân hàng lần hai, khóa suy ra theo payment/lease.
- Settlement `test_clearing.py`: chốt kỳ bằng header, nạp tiền phát lại/422, quyết toán phát lại.
- Ngân hàng demo `test_switching.py`: ghi có đúng một lần cùng khóa, 400/422, gửi lại cùng bytes/khóa với nonce mới, ánh xạ phản hồi.

## Giới hạn

- Staged không có trạng thái "đang xử lý"; yêu cầu đồng thời cùng khóa cùng chạy và dựa vào lớp nghiệp vụ.
- Principal của quản trị/vận hành ở mức vai trò, chưa theo từng người vận hành.
- Bản ghi idempotency của chặng NAPAS → ngân hàng nằm trong kho PostgreSQL của ngân hàng demo, không thuộc bảng dùng chung.
- Profile V2, UETR và cách gửi lại là quy ước local của bài tập, không phải đặc tả kết nối NAPAS thật.
