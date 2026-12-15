# Kiến trúc workspace

**Trạng thái:** uv workspace có gateway, participants, switching và settlement; thanh toán/bù trừ/quyết toán chỉ mô phỏng local trên PostgreSQL (database toàn cục).

```text
napas-python/
├── pyproject.toml
├── uv.lock
├── database/
│   ├── alembic.ini
│   ├── settings.py
│   └── migrations/versions/
├── services/
│   ├── participants/       # main.py, core/, common/, modules/
│   ├── switching/          # chuyển mạch, operator, feed ACCEPTED
│   ├── settlement/         # bù trừ (clearing) và quyết toán giả (settlement)
│   └── gateway/
│       ├── pyproject.toml
│       ├── main.py
│       ├── core/
│       ├── modules/health/
│       └── modules/ingress/
└── docs/
    ├── business/
    ├── handbook/
    └── services/
        ├── gateway/handbook/
        └── participants/handbook/
```

## Ranh giới service

Mỗi service có project uv, mã Python và cấu hình riêng.
Gateway dùng cấu trúc phẳng và `tool.uv.package = false`, chạy trực tiếp từ thư mục service.
Gốc workspace khai báo `members = ["services/*"]`, công cụ phát triển và dùng chung `uv.lock`.
Service mới chỉ được tạo khi có code thực sự cần triển khai.

Gateway hiện có FastAPI/Uvicorn, health, ingress validation/ghi hồ sơ và ORM bảng `ingress_receipts`.
[Participants](../services/participants/handbook/README.md) sở hữu hồ sơ đăng ký, phê duyệt/từ chối, thành viên và lịch sử trạng thái.
Service này chạy riêng cổng 8001, cùng cấu trúc ứng dụng phẳng. Chưa có client/event nối participants với gateway hoặc HSM.
Escrow dev dùng [OpenBao Transit local](../services/participants/handbook/kms-local.md) qua HTTPS để bảo vệ PEM chờ bàn giao,
giữ AES tương thích; không phải HSM phần cứng, không thêm dịch vụ ký/xác thực gateway hoặc schema database riêng.
[Switching](../services/switching/handbook/README.md) chạy cổng 8002, xử lý payment qua HTTP gateway/participants (lookup chỉ đọc) và adapter riêng của ngân hàng nhận,
cấp phiên operator và mở feed giao dịch ACCEPTED. Không thay thế RTGS hoặc xác thực ngân hàng thật.
[Settlement](../services/settlement/handbook/README.md) chạy cổng 8003 (tách khỏi switching ngày 13/12/2026 để scale độc lập):
kéo feed switching theo con trỏ, chốt phiên bù trừ, nghĩa vụ từng ngân hàng, báo cáo thành viên qua gateway và sổ quyết toán giả
(quyết toán theo FIFO, lưu lịch sử lần thử; luồng 4 đã duyệt gate 15/12/2026).
Các service giao tiếp qua hợp đồng HTTP/thông điệp khi triển khai, không import trực tiếp package của nhau.
Môi trường Docker dev tách NAPAS và từng ngân hàng thành deployment riêng, xem [docker-local](docker-local.md).
Database dùng chung cho toàn hệ thống theo quyết định đơn giản hóa bài tập lớn.
Các bảng/repository vẫn có module chịu trách nhiệm rõ ràng.

Workspace dùng chung môi trường phát triển và tập phiên bản dependency;
không tự tạo tiến trình, container hoặc kết nối giữa service.
Gateway dùng FastAPI/Uvicorn; database production và broker chưa được chốt.

## Cơ sở dữ liệu dùng chung

**Đã chốt:** một database toàn cục cho các service, không yêu cầu database hoặc tài khoản riêng theo service.
Giữ một lịch sử migration và một head chung để các service không áp dụng schema mâu thuẫn.
Alembic và baseline `a10d00000001` nằm trong `database/`; `.02` tạo `ingress_receipts`, `.03` thêm hồ sơ và thành viên,
`.04` thêm public key, `.05` thêm phiên thành viên và bản mã khóa chờ giao,
`.06` thêm payment/bù trừ/sổ giả, `.07` thêm phiên operator, `.08` thêm auth/nonce của
profile ký local (hiện mặc định bắt buộc ký), `.09` thêm outbox, `.10` thêm bằng chứng sở hữu khóa thành viên,
`.11` thêm sequence feed bù trừ, `.12` chuyển kỳ/sổ sang bảng `settlement_*`, `.13` thêm chỉ mục outbox,
`.14` thêm bảng dùng chung `idempotency_records` ([Idempotency-Key](idempotency.md)), `.15` thêm UETR cho bằng chứng ký ingress,
head `.16` thêm lịch sử lần thử quyết toán `settlement_attempts` (quyết toán FIFO, worker tự động opt-in);
worker switching và worker chốt phiên/quyết toán của settlement là tiến trình riêng opt-in, database toàn cục là PostgreSQL.
Frontend Next.js tại `frontend/` gọi HTTP participants qua proxy chỉ dành cho thành viên; [setup](../../frontend/README.md).
Không khởi tạo thêm baseline độc lập trên cùng database khi thêm service.

Đây là lựa chọn để giảm công việc triển khai/vận hành cho bài tập lớn.
Các service sẽ phải phối hợp khi thay đổi schema chung; không giả định có transaction nguyên tử xuyên các tiến trình.
Revision theo `database/migrations/versions/<service>/<module>/`, đăng ký trong `version_locations` và nối head chung.
Migration dùng cấu hình độc lập với service; xem [hướng dẫn](du-lieu-va-migration.md).
Route không truy vấn DB trực tiếp; truy cập dữ liệu qua repository và logic qua service của module tương ứng.
Ingress đã ghi hồ sơ sau validation; service quản lý transaction và trả kết quả sau commit.
Base ORM/audit/repository của gateway nằm tại `services/gateway/common/`; cấu hình/engine DB nằm trong package workspace `napas-database` ở root.
Participants có base cùng quy ước trong `services/participants/common/`, không import base từ gateway.
Registry migration nhận danh sách metadata của cả hai service; ORM được import độc lập với HTTP app và security/settings của service.

## Tổ chức tài liệu

- `docs/business/`: phân tích nghiệp vụ và tác nhân toàn hệ thống.
- `docs/handbook/`: workspace, setup và quy ước chung.
- `docs/services/<ten-service>/handbook/`: kiến trúc, setup, dữ liệu, module và từng luồng API của service.
- Báo cáo chỉ tạo tại `docs/reports/` khi có yêu cầu; thư mục này hiện chưa có trong cây tài liệu.

Mỗi handbook service giữ cách viết hiện tại: mô tả đầu vào/đầu ra, điều kiện gọi,
luồng xử lý, lỗi, transaction, cách kiểm chứng và giới hạn.
Ghi rõ đã triển khai, dự kiến hoặc chưa quyết định.

Xem [handbook gateway](../services/gateway/handbook/README.md),
[setup workspace](setup.md) và [quy ước code](quy-uoc-code.md).
