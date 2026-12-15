# Bàn giao backend switching/payment local

**Ghi chú lần rà soát sau:** đây là bằng chứng kỹ thuật của milestone trước, không phải nghiệm thu cả bốn luồng nghiệp vụ.
Theo [checklist tuần tự](2026-12-13-business-flow-checklist.md), hiện chỉ luồng 1 được đánh giá lại, gateway đã đổi default
sang bắt buộc chữ ký; luồng 2–4 giữ code để chờ gate riêng, không suy hoàn tất từ tổng 93 test bên dưới.

**Ngày:** 13/12/2026. **Kết quả:** hoàn thiện milestone local từ ingress ký đến payment,
bàn giao tự động có phục hồi, bù trừ, quyết toán sổ giả có nguồn và tra cứu trạng thái.
Tiếp tục code dirty đã có, giữ thay đổi không liên quan; không sửa frontend hoặc code participants,
không commit/push, không migrate DB đang dùng, không reset dữ liệu/volume hay vận hành KMS thật.

## Checklist đã kiểm chứng

| Hạng mục | Kết quả và giới hạn |
| --- | --- |
| XML V08/XSD và bytes gốc | Giữ validation hiện có, chống DTD/entity, hash/lưu nguyên bytes; không tự đổi namespace |
| Sender/signature | Ed25519 public key từ ACTIVE participant qua HTTP, domain/method/path/timestamp/nonce/raw-body hash; profile local opt-in |
| Freshness/replay/idempotency | ±300 giây, sender+nonce binding, sender+MsgId exact-byte conflict, concurrent retry một receipt |
| Profile nghiệp vụ | Một BANK_DEMO VND nguyên dương, source agent khớp identity, account Othr/Id, hai ngân hàng khác nhau |
| Payment | Durable intent trước HTTP, bằng chứng sau HTTP, idempotency source+MsgId, không coi RECEIVED/PENDING là settled |
| Bank adapter | Khớp lệnh/hold gốc, debit/credit một transaction SQLite riêng, execution chống trùng bền vững |
| UNKNOWN/crash | Không tự bỏ hold; reconcile cùng payment ID, lấy lại bằng chứng khi response mất sau bank commit |
| Outbox `.09` | Receipt/auth/nonce/handoff commit nguyên tử; backfill chỉ signed; một head và bảo toàn receipt/proof khi downgrade |
| Worker | Opt-in tiến trình riêng, mỗi vòng một claim; lease 120s/token fencing, backoff tối đa 8 lượt, FAILED hiển thị/requeue cùng IDs |
| Ack loss/restart | Payment đã commit, ack mất, worker mới dùng cùng ID; stale worker không ghi đè claim mới |
| Clearing/settlement | Netting cân bằng, thiếu nguồn rollback toàn bộ, funding/settle idempotent, SETTLED_LOCAL chỉ sổ giả |
| Reconciliation | Snapshot đối chiếu payment-vị thế-kỳ, nguồn/entries/số dư; cố tình sửa entry phải báo mismatch, không tự sửa |
| Final status | Signed raw JSON/path riêng, ownership source bank; lấy live payment/settlement qua HTTP, lỗi mạng không suy thành thất bại tiền |
| Operator | Tài khoản riêng, scrypt, HttpOnly/Strict/expiry, Origin mutation, lockout, token digest; saved cookie sau logout/expiry/config rotation bị từ chối |
| Readiness | Gateway schema/auth/nonce/outbox/participants key; switching schema/quyền local và ba upstream qua key; không chứng minh worker liveness/thanh khoản |

## Bằng chứng kiểm thử

| Bộ kiểm thử | Kết quả |
| --- | --- |
| Gateway | **24 đạt**, gồm signature/domain/ownership, lease/auth/retry/fencing, atomic rollback |
| Switching/operator/worker | **13 đạt**, gồm saved-cookie replay, ack loss, UNKNOWN retry cùng ID, money/netting/reconciliation |
| Database | **9 đạt**, full `.09` upgrade/downgrade/SQL offline/preservation/single-head/ORM parity/backfill signed-only |
| Bank demo | **12 đạt**, concurrent execution một lần, rejected không đổi sổ, signer lỗi không gửi unsigned, numeric receipt_id sai hợp đồng giữ UNKNOWN |
| Participants regression | **35 đạt** trên kho tạm, không gọi KMS thật |

Tổng **93 kiểm thử** ở các tiến trình riêng. Bộ database `.09` đạt trong 24.943 giây;
timeout từng subprocess Alembic tăng từ 20 lên 60 giây sau các lần host chậm timeout, không thay semantics migration.
FastAPI/Starlette phát deprecation warning về httpx trong TestClient; kiểm thử vẫn đạt, không thêm dependency chỉ để bỏ warning.

Integration HTTP thật đã đạt:

```powershell
uv run --locked --directory services/switching python tests/integration_local.py --signed --automatic --response-loss
```

Bốn service HTTP + worker, hai DB mới tạm, khóa ngẫu nhiên riêng, không đọc service `.env` đang dùng.
Bank commit debit/credit rồi proxy **chỉ trong test** bỏ response đầu; worker đầu lưu UNKNOWN và thoát,
worker process mới reconcile cùng ID: hai claim, một execution/debit/credit. Signed status trước clearing là
ACCEPTED/PENDING, sau funded settlement là SETTLED_LOCAL; tổng tiền khách hàng giữ nguyên,
bốn entries đối ứng cân bằng và reconciliation true. Không có fault route trong sản phẩm.
Các fixture manual/signed UNKNOWN phục vụ frontend cũng đã đạt HTTP; frontend acceptance được coordinator xác nhận riêng.

Đã chạy Ruff check/format, compileall `database services demo/src_bank`, git diff check và kiểm tra UTF-8/link nội bộ.
Không còn worker/fixture HTTP do tác vụ này tạo chạy nền. Các process fixture chỉ được dừng theo PID tree đã xác minh,
không dừng stack không liên quan. Evidence frontend được giữ tại frontend/report của worker frontend.

## File thuộc phạm vi bàn giao

| Nhóm | File/module |
| --- | --- |
| Switching app/config | `services/switching/main.py`, `worker.py`, `pyproject.toml`, `.env.example`, `core/settings.py`, `core/security.py`, `common/base_model.py`, `common/type_formatters.py` |
| Payment | `services/switching/modules/payments/models/payments.py`, `schemas/payments.py`, `routes/payments.py`, `exceptions.py`, `repositories/payments.py`, `repositories/settlement.py`, `services/payments.py`, `services/clients.py`, `services/settlement.py`, `services/handoff_worker.py` |
| Operator | `services/switching/modules/operator/models/access.py`, `repositories/access.py`, `services/access.py`, `routes/access.py` |
| Gateway | `services/gateway/main.py`, `core/settings.py`, `core/security.py`, `.env.example`, `pyproject.toml`, `modules/health/routes.py`, ingress `models/local_auth.py`, `repositories/receipts.py`, `repositories/handoffs.py`, `schemas/handoffs.py`, `services/receipts.py`, `services/local_auth.py`, `services/handoffs.py`, `routes/messages.py`, `routes/handoffs.py`, `routes/status.py` |
| Migration | `database/alembic.ini`, `metadata.py`, `tests/test_migrations.py`; revisions `.06` switching/payments, `.07` switching/operator, `.08`/`.09` gateway/ingress |
| Demo bank | `demo/src_bank/switching.py`, `gateway.py`, `config.py`, `store.py`, `banking.py`, `main.py`, `pyproject.toml`, `.env.example`, `README.md` |
| Test | `services/gateway/tests/test_local_auth.py`, `test_handoffs.py`; `services/switching/tests/test_payments.py`, `test_operator.py`, `test_clients.py`, `integration_local.py`; `demo/src_bank/tests/test_switching.py` và regression hiện có |
| Workspace/docs | `pyproject.toml`, `uv.lock`, `AGENTS.md`, README/index/data/architecture chung; handbook switching, profile/receipt/delivery/status/readiness gateway, report này |

Danh sách bao gồm code dirty đã có được tiếp tục/kiểm chứng; không coi toàn bộ dirty tree là thay đổi mới của tác vụ.
Handoff frontend chính xác: **[docs/handbook/backend-frontend-integration.md](../handbook/backend-frontend-integration.md)**.

## Chạy và phục hồi local

Theo [setup switching](../services/switching/handbook/setup.md), tạo **DB demo mới**, cấu hình khóa cặp backend,
thành viên ACTIVE và signer server file riêng. Không sao chép mật khẩu/key thật vào tài liệu/source.

```powershell
uv sync --all-packages --locked
# Chỉ đặt URL tới DB demo mới, tuyệt đối không áp dụng vào DB thật đang dùng.
$env:NAPAS_DATABASE_URL = 'sqlite:///napas-switching-new-demo.db'
uv run --locked alembic -c database/alembic.ini upgrade head
# Các lệnh sau chạy ở terminal riêng, dùng cùng URL DB trung tâm:
uv run --locked --directory services/gateway python main.py
uv run --locked --directory services/participants python main.py
uv run --locked --directory demo/src_bank python main.py --seed
uv run --locked --directory demo/src_bank python main.py
uv run --locked --directory services/switching python main.py
uv run --locked --directory services/switching python worker.py
```

Gateway bật `NAPAS_LOCAL_SIGNED_INGRESS=true`, có NAPAS_INTERNAL_KEY, URL/key participants và NAPAS_SWITCHING_URL.
Switching bật LOCAL_DEMO_ENABLED/REQUIRE_SIGNED_INGRESS/HANDOFF_WORKER_ENABLED cùng prefix NAPAS_SWITCHING_,
có URL/key gateway/participants/bank demo. HTTP app không tự tạo worker.
FAILED delivery: GET outbox theo receipt bằng X-Internal-Key, tra payment/adapter, sửa nguyên nhân,
POST `.../handoffs/{receipt_id}/retry` cùng ID; UNKNOWN không tự giải phóng tiền hoặc tạo payment khác.
Chi tiết [delivery/recovery](../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md),
[signed status](../services/gateway/handbook/modules/ingress/api-tra-cuu-trang-thai.md).

## Chưa triển khai/chưa kiểm chứng

- Rail/profile ngân hàng/NAPAS thật, chứng nhận production, HSM phần cứng, mTLS/PKI governance, RTGS và finality pháp lý.
- Hai core độc lập hoặc transaction phân tán: hai ngân hàng demo vẫn dùng chung một kho giả.
- Callback pacs.002/push trạng thái sang ngân hàng; hiện caller chủ động signed status hoặc operator GET.
- Lịch clearing/settlement tự động, phí/FX, nghĩa vụ/hạn mức thanh khoản chưa quyết toán, trả/đảo/tra soát rail thật.
- Broker/HA/deployment production, DBMS khác SQLite, lease renewal, stress/load/chaos quy mô lớn, TTL dọn nonce/outbox.
- MFA/IAM nhiều operator/role hoặc chống DoS phân tán; frontend đã có phiên local riêng, không phải IAM production.
- Readiness không xác nhận worker đang chạy/đủ thanh khoản; FAILED delivery có thể đi kèm payment đã ghi tiền.

Không còn blocker local đã biết trong phạm vi đã kiểm chứng; các giới hạn trên không được mô tả là đã hoàn tất.
