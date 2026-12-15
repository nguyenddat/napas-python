# Setup switching local

**Đã triển khai, cập nhật 14/12/2026.** Chỉ tiền giả, PostgreSQL local, cùng database toàn cục gateway/participants/settlement.
Không chạy migration thử nghiệm vào DB đang dùng; các lệnh ví dụ yêu cầu database PostgreSQL mới, rỗng.

```powershell
uv sync --all-packages --locked
Copy-Item services/switching/.env.example services/switching/.env
# Nếu UV_CACHE_DIR hiện trỏ ổ không có, chọn cache local trong terminal này:
$env:UV_CACHE_DIR = "$env:LOCALAPPDATA/uv/cache"
$env:NAPAS_DATABASE_URL = 'postgresql+psycopg://napas@127.0.0.1:55433/napas_switching_demo'
uv run --locked alembic -c database/alembic.ini upgrade head
```

Các tiến trình gateway, participants, switching, settlement dùng cùng NAPAS_DATABASE_URL PostgreSQL.
`demo/src_bank` dùng BANK_DEMO_DATABASE_URL riêng, chạy seed lặp không reset dữ liệu.
Chọn các khóa ngẫu nhiên khác nhau ở server, không đưa vào frontend:

| Cặp cấu hình phải khớp | Mục đích |
| --- | --- |
| Gateway `NAPAS_INTERNAL_KEY` / switching `NAPAS_SWITCHING_GATEWAY_KEY` | Đọc receipt chứa XML |
| Participants `NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY` / switching `NAPAS_SWITCHING_PARTICIPANTS_LOOKUP_KEY` | Tra cứu thành viên chỉ đọc; khác admin key và lookup key của gateway |
| Mỗi ngân hàng `BANK_DEMO_SWITCH_KEY` / switching `NAPAS_SWITCHING_BANK_KEYS[mã]` | Gửi lệnh ghi có tới adapter của ngân hàng đó |
| Switching `NAPAS_SWITCHING_BANK_ENDPOINTS[mã]` | Base URL adapter từng ngân hàng (không phải secret) |
| Switching `NAPAS_SWITCHING_ADMIN_KEY` | CLI vận hành; frontend dùng phiên operator riêng |
| Switching `NAPAS_SWITCHING_SETTLEMENT_KEY` / settlement `NAPAS_SETTLEMENT_SWITCHING_FEED_KEY` | Settlement kéo feed ACCEPTED (`X-Settlement-Key`) |

Đặt `NAPAS_SWITCHING_LOCAL_DEMO_ENABLED=true`, URL upstream đúng cổng và các khóa tối thiểu 32 ký tự;
copy `.env.example` không tự cấp quyền. Tạo BANK_A/BANK_B qua quy trình đăng ký/phê duyệt/kích hoạt
[participants](../../participants/handbook/setup.md). Dùng escrow đã cấu hình; không sửa/xóa KMS đang dùng.
Approval mặc định INACTIVE; chỉ người vận hành xác nhận điều kiện mới chuyển ACTIVE.

AML mô phỏng mặc định tắt từng quy tắc. Để thử giới hạn 1.000.000 VND/lệnh và 3 lệnh/60 giây, đặt
`NAPAS_SWITCHING_AML_MAX_AMOUNT=1000000`, `NAPAS_SWITCHING_AML_MAX_TRANSACTIONS=3`,
`NAPAS_SWITCHING_AML_WINDOW_SECONDS=60` đồng nhất trên HTTP app và mọi worker/pod rồi khởi động lại.
Đặt `0` cho hạn mức hoặc số lệnh để tắt quy tắc tương ứng. Xem [ngữ nghĩa, khóa và giới hạn AML](modules/payments/api-thanh-toan.md#aml-mô-phỏng-opt-in).

Tạo hash mật khẩu operator bằng nhập kín trong terminal local, lưu kết quả vào .env riêng:

```powershell
uv run --locked --directory services/switching python -c "from getpass import getpass; from modules.operator.services.access import hash_password; print(hash_password(getpass('Operator password: ')))"
```

Đặt `NAPAS_SWITCHING_OPERATOR_USERNAME`, `NAPAS_SWITCHING_OPERATOR_PASSWORD_HASH`,
`NAPAS_SWITCHING_OPERATOR_ORIGIN` chính xác theo frontend. HTTP loopback cần `NAPAS_SWITCHING_SECURE_COOKIES=false`;
HTTPS giữ true. Frontend cấu hình server-only `SWITCHING_URL` và `OPERATOR_ORIGIN` cùng Origin backend.
Không có mật khẩu demo mặc định cho operator; không dùng chung mật khẩu member.

Chạy mỗi lệnh trong terminal riêng:

```powershell
uv run --locked --directory services/gateway python main.py
uv run --locked --directory services/participants python main.py
uv run --locked --directory services/switching python main.py
# Mỗi ngân hàng một bộ biến BANK_DEMO_* riêng (mã, cổng, kho, khóa ký, khóa switch); xem demo/src_bank/README.md.
uv run --locked --directory demo/src_bank python main.py --seed
uv run --locked --directory demo/src_bank python main.py
uv run --locked --directory demo/src_bank python reconciler.py
```

Cách dựng đầy đủ bằng Docker, NAPAS và từng ngân hàng là deployment riêng: [môi trường Docker dev](../../../handbook/docker-local.md).
Health ở /health; /ready chỉ kiểm tra bảng switching và quyền local (dùng cho LB), /ready/dependencies thêm gateway và lookup participants qua key, không ghi tiền;
không phụ thuộc ngân hàng thành viên nào.
Probe không xác nhận private key signer, mọi bảng participants, hạn mức hoặc khả năng quyết toán rail thật.
Ngân hàng demo gửi lệnh, giữ tiền, trả receipt; operator dùng receipt để xử lý. Chốt phiên/nạp/settle thuộc [settlement](../../settlement/handbook/setup.md).
Đọc [hợp đồng API, trạng thái và phục hồi](../../../handbook/backend-frontend-integration.md).

## Kiểm tra cô lập

```powershell
uv run --locked --directory services/switching python -m unittest discover -s tests -v
uv run --locked --directory services/switching python tests/integration_local.py
uv run --locked --directory services/switching python tests/integration_local.py --signed
uv run --locked --directory services/switching python tests/integration_local.py --signed --automatic --response-loss
uv run --locked --only-group database python -m unittest discover -s database/tests -v
uv run --locked --directory services/gateway python -m unittest discover -s tests -v
uv run --locked --directory services/participants python -m unittest discover -s tests -v
uv run --locked --directory demo/src_bank python -m unittest discover -s tests -v
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services demo/src_bank
```

Unit test dùng database PostgreSQL tạm qua `NAPAS_TEST_DATABASE_URL`. Integration khởi động năm HTTP process (gateway, participants, switching, BANK_A, BANK_B) với cổng động,
vô hiệu .env của service, khóa ngẫu nhiên, một DB PostgreSQL trung tâm tạm và một kho PostgreSQL riêng cho mỗi ngân hàng.
Tạo thành viên thật qua HTTP với AES escrow tạm, không chạm OpenBao; tạo lệnh qua XML/XSD gateway,
kiểm tra ngân hàng nhận ghi có đúng một lần, ngân hàng gửi (chế độ ký, có reconciler) trừ sổ đúng một lần,
tổng tiền hai kho bảo toàn, rollback thiếu nguồn, ledger cân bằng và operator login/logout.
Các process/DB tạm tự dọn, không xóa volume hoặc dừng service đang dùng.

`--signed` bật profile LOCAL_ED25519 (envelope V2) và secured switching; chỉ fixture này opt-in admin PEM với khóa ngẫu nhiên
trong ACL riêng để kiểm tra signer, không sử dụng KMS hoặc dữ liệu đang dùng.
`--serve` giữ các process sau kiểm tra để frontend tích hợp, in đường dẫn state JSON có ACL riêng
chứa thông tin đăng nhập thử; không in mật khẩu/khóa ra stdout. Ctrl+C dọn duy nhất fixture này.
Frontend phải dùng đúng Origin trong state (mặc định http://127.0.0.1:3000).

## Worker tự động local

Bật gateway profile ký và `NAPAS_INTERNAL_KEY`, cặp key participants; cấu hình signer demo hợp lệ như
[profile ký](../../gateway/handbook/modules/ingress/profile-local-ed25519.md).
Gateway thêm `NAPAS_SWITCHING_URL` trỏ switching để phục vụ tra cứu trạng thái có chữ ký.
Switching bật cả `NAPAS_SWITCHING_LOCAL_DEMO_ENABLED=true`, `NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS=true`
và `NAPAS_SWITCHING_HANDOFF_WORKER_ENABLED=true`, dùng DB toàn cục mới đã upgrade `.09`.
Chạy thêm terminal riêng, HTTP app không tự tạo worker:

```powershell
uv run --locked --directory services/switching python worker.py
```

Tùy chọn: `NAPAS_SWITCHING_HANDOFF_WORKER_IDLE_SECONDS` (chờ khi outbox rỗng/lỗi, mặc định 1) và
`NAPAS_SWITCHING_HANDOFF_WORKER_CONCURRENCY` (số luồng claim song song trong một tiến trình, mặc định 1, tối đa 16).

Worker chỉ đưa receipt ký vào xử lý và phục hồi cùng payment ID; chốt phiên và quyết toán ở settlement (thủ công hoặc `cutoff_worker.py`/`settlement_worker.py` opt-in).
Lease, retry, FAILED và requeue theo receipt ID được mô tả tại
[bàn giao tự động](../../gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md).
FAILED delivery không bỏ hold/khẳng định REJECTED. Không requeue bằng payment ID mới khi lỗi mạng.
`--automatic --response-loss` dùng proxy chỉ trong test để ngân hàng nhận commit ghi có rồi mất response;
tiến trình worker mới phục hồi cùng ID, một lần ghi có/trừ sổ và ledger vẫn cân bằng.
