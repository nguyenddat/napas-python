# Hướng dẫn làm việc với napas-python

## Phạm vi

Phát triển trong repository `napas-python`. `napas-clone` chỉ dùng để tham khảo, không sửa khi chưa có yêu cầu riêng.
Repository là uv workspace; có `services/gateway` (`napas-gateway`) và `services/participants` (`napas-participants`), đều không đóng gói (`tool.uv.package = false`).
Mỗi service có `pyproject.toml`, mã Python và cấu hình cục bộ; công cụ phát triển và `uv.lock` dùng chung ở gốc.
Đã chốt một database toàn cục dùng chung cho bài tập lớn; không tự tách database/tài khoản riêng theo service.
Giữ trách nhiệm bảng/repository rõ ràng theo module. Schema dùng một lịch sử Alembic và một head chung;
cấu hình/migration nằm tại `database/` cùng cấp `services/`, đã có migration bảng `ingress_receipts`; đã chốt chỉ PostgreSQL (psycopg),
ghi dùng `begin_write` khóa advisory theo service, test dùng `NAPAS_TEST_DATABASE_URL` tạo DB tạm; mỗi ngân hàng demo có PostgreSQL riêng.
Service participants sở hữu hồ sơ đăng ký, phê duyệt/từ chối, thành viên và lịch sử trạng thái; revision `a10d00000003` nối head `.02`.
Đọc `docs/services/participants/handbook/README.md` và setup/API/dữ liệu liên quan khi sửa service này.
API nghiệp vụ participants chỉ dành cho quản trị, xác thực `X-Admin-Key` với `NAPAS_PARTICIPANTS_ADMIN_KEY`; thiếu cấu hình phải từ chối.
Ngoại lệ đã triển khai: `/v1/member/login|me|logout|private-key` dùng phiên HttpOnly riêng, kiểm tra Origin cho mutation;
`PUT /v1/member/credentials/{code}` vẫn chỉ dành cho quản trị. Xem tài liệu `api-cong-thanh-vien.md` trong module membership.
Frontend Next.js tại `frontend/`, ngang `services/`; không đưa admin key/secret vào frontend. Migration head `.05` thêm phiên/hash/bản mã khóa chờ giao.
Escrow dev có OpenBao Transit; đọc `docs/services/participants/handbook/kms-local.md` trước khi vận hành.
Không có OpenBao/AES mặc định từ chối duyệt; admin PEM cần opt-in riêng, không fallback khi KMS lỗi.
Token/CA chỉ ở directory private ngoài source, app mount read-only và đọc token mỗi thao tác; không reset volume hoặc restore DB cũ để chữa claim.
Phê duyệt tạo thành viên `INACTIVE`; kích hoạt thủ công sau proof sở hữu khóa, chưa kiểm tra HSM. Gateway đọc ACTIVE/public key qua
`/internal/v1/participants/{code}` với `X-Gateway-Key`, không giữ admin key participants.
Không import trực tiếp package của service khác. Chỉ thêm member khi có code thực sự cần dùng.
Switching local tại `services/switching`, cổng 8002; payments qua HTTP, operator session riêng, feed ACCEPTED cho settlement.
Đọc `docs/services/switching/handbook/README.md` và `docs/handbook/backend-frontend-integration.md` khi sửa.
Switching gọi adapter ngân hàng nhận theo danh bạ `BANK_ENDPOINTS/BANK_KEYS`, tra participants bằng lookup key riêng, không giữ admin key.
Docker dev: NAPAS và mỗi ngân hàng là deployment riêng tại `deploy/`, không chung compose/network; đọc `docs/handbook/docker-local.md`.
Schema `.06` thêm payments/ledger, `.07` thêm operator; chạy PostgreSQL local, không tuyên bố RTGS/finality.
Revision `.08` thêm auth/nonce profile LOCAL_ED25519_V1 ở gateway; mặc định bắt buộc ký, giữ RECEIVED/PENDING,
switching có require_signed_ingress để từ chối receipt legacy. Xem tài liệu profile ingress trước khi sửa signer.
`.09` thêm outbox receipt ký, worker switching opt-in riêng tại `worker.py`, lease/retry/FAILED/requeue và status có chữ ký.
`.10` thêm bằng chứng sở hữu khóa: kích hoạt ACTIVE cần thành viên ký challenge; gateway tra cứu status/public key bằng lookup key riêng.
Settlement (bù trừ/quyết toán) là service riêng `services/settlement`, cổng 8003, tách khỏi switching theo quyết định người dùng;
kéo feed `/internal/clearing-feed` bằng khóa riêng, xác minh phiên operator qua switching. Đọc `docs/services/settlement/handbook/README.md`.
Chốt phiên: hệ thống gán ngày làm việc UTC+7/số phiên; PROCESSING/UNKNOWN chỉ ghi nhận, chuyển kỳ sau; auto cut-off opt-in (`cutoff_worker.py`).
Báo cáo bù trừ thành viên qua `POST /v1/gateway/clearing-report` có ký. `.11` thêm sequence feed, `.12` chuyển kỳ/sổ sang `settlement_*`, `.13` thêm chỉ mục outbox.
Kubernetes dev là k3s một node (overlay `deploy/k8s/k3s`, registry local, cài k3s cần sudo): nginx L7, HPA, KEDA; đọc `docs/handbook/kubernetes-nginx.md`.
PostgreSQL trong cụm do CloudNativePG quản lý (1 primary + 2 standby, đồng bộ quorum ANY 1), app dùng `napas-db-rw`; đọc `docs/handbook/postgresql-ha.md`.
Khóa ghi hẹp (sender+nonce, sender+MsgId, UETR, payment; sequence riêng), outbox SKIP LOCKED; `/ready` chỉ xét chính service, `/ready/dependencies` kiểm tra sâu.
Mọi API ghi bắt buộc `Idempotency-Key` (UUID, lưu 7 ngày, `.14` bảng `idempotency_records`), tách khỏi chống trùng nghiệp vụ (MsgId/UETR/receipt/payment_id);
nonce chỉ chống replay. Envelope ký gateway là V2 (ký cả khóa), `.15` thêm UETR; đọc `docs/handbook/idempotency.md` trước khi sửa.
Head `.16` thêm `settlement_attempts`: quyết toán FIFO, lịch sử lần thử, worker opt-in `settlement_worker.py`.
E2E bằng chứng từng luồng tại `ops/e2e/` (thao tác thật trên cụm dev); đọc `docs/handbook/kiem-thu-e2e.md` trước khi sửa hoặc chạy.
Đọc `docs/services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md` trước khi sửa delivery/recovery; FAILED không phải REJECTED.
Phân tích module theo nghiệp vụ trước khi quyết định cách chia service và công nghệ.

## Thứ tự hoàn thiện nghiệp vụ

Thực hiện và báo cáo theo thứ tự người dùng đã chốt:

1. Luồng xác thực thành viên tại gateway.
2. Luồng switching.
3. Luồng bù trừ.
4. Luồng quyết toán.

Mỗi luồng có thể đi qua nhiều service; không chia tiến độ theo công nghệ hoặc coi mỗi service là một nghiệp vụ hoàn chỉnh.
Hoàn thiện và rà soát luồng đang làm trước khi chuyển sang luồng tiếp theo. Giữ code đã có của các luồng sau để rà lần lượt;
không coi code hoặc tổng số test chung là bằng chứng cả bốn luồng đã hoàn thành.
Code, kiểm thử hành vi thành công/lỗi, frontend nếu nghiệp vụ cần, tài liệu và sequence diagram là các điều kiện hoàn thành
của từng luồng. Báo cáo rõ phạm vi, bằng chứng và giới hạn nghiệp vụ trước khi đánh dấu hoàn thành.
Phân biệt đăng nhập cổng thành viên, xác thực ngân hàng gửi tại gateway và phiên operator; không thay thế các quyền này cho nhau.

## Đọc tài liệu trước khi sửa

- [Mục lục tài liệu](docs/README.md).
- [Phân tích nghiệp vụ](docs/business/README.md).
- [Mục lục handbook](docs/handbook/README.md).
- [Kiến trúc](docs/handbook/kien-truc.md).
- [Quy ước viết mã và tài liệu](docs/handbook/quy-uoc-code.md).
- [Setup và kiểm tra](docs/services/gateway/handbook/setup.md).
- [Hành vi API](docs/services/gateway/handbook/hanh-vi-api.md).
- [Dữ liệu và migration](docs/handbook/du-lieu-va-migration.md).

## Cấu trúc và trách nhiệm

- Chỉ thêm thư mục, package và module khi triển khai code thực sự cần dùng; không tạo sẵn khung rỗng.
- Hiện mã nguồn có HTTP entrypoint trong `services/gateway/main.py` và cấu hình chung tại `services/gateway/core/settings.py`.
- Đọc cấu hình qua `get_settings()` từ `core.settings`; chỉ thêm trường khi có nhu cầu thực tế.
- Alembic nằm trong `database/migrations/`; baseline `a10d00000001` nối tới `a10d00000002` tạo bảng `ingress_receipts`.
- Revision đặt tại `database/migrations/versions/<service>/<module>/` và đăng ký trong `database/alembic.ini`.
  Dependency migration thuộc nhóm `database` ở root; URL lấy qua `database/settings.py` từ `NAPAS_DATABASE_URL` hoặc `database/.env`.
  Không import cấu hình/HTTP app của service vào Alembic; đăng ký ORM tại `database/metadata.py`.
  Các module nối một chuỗi `down_revision` và một head chung cho database toàn cục; không tạo baseline độc lập theo service/module.
- Gateway là cửa vào kết nối ngân hàng; mặc định xác thực ký local trước khi ghi hồ sơ tiếp nhận; không sở hữu nghiệp vụ payment.
  Chuyển mạch thuộc service riêng; không đưa bảng switching vào gateway.
  Cập nhật luồng 1: gateway mặc định local_signed_ingress=true, kiểm tra ACTIVE/current key qua HTTP và signature;
  false chỉ demo legacy UNSIGNED không an toàn phải opt-out rõ ràng. Quyền được đánh giá tại lookup, không atomic với đổi member/key trước commit.
- Khi phát sinh nhu cầu: `common/` cho thành phần dùng chung, `core/` cho cấu hình/hạ tầng,
  `modules/<ten_module>/` cho từng nghiệp vụ. Hiện có `core/` cho settings, `modules/health/` và `modules/ingress/`; đã có `common/` cho các base, formatter và exception dùng chung.
- Base ORM/audit/repository của gateway nằm tại `services/gateway/common/`; giữ vị trí các file người dùng đã chuẩn bị.
  Participants có base độc lập tại `services/participants/common/`, cùng quy ước, không import code gateway.
  Registry Alembic nhận danh sách metadata của hai service; chỉ import model và thành phần ORM, không import HTTP app/security.
  `AuditMixin` nằm cùng `Base`/`BaseModel` trong `common/base_model.py`, không tách file audit riêng.
  `common/type_formatters.py` thống nhất UTC, định dạng thời gian ISO 8601 và kiểu chuỗi dùng chung; tái sử dụng thay vì tự định dạng rải rác.
  `common/app_exceptions.py` định nghĩa AppException và các nhóm AuthException/NotFoundException/ValidationException/StorageException.
  Module định nghĩa exception riêng trong `exceptions.py`, kế thừa nhóm phù hợp (ví dụ ReceiptNotFoundException), có code/message/status_code.
  Engine/cấu hình DB toàn cục nằm ở `database/`, package workspace `napas-database`; gateway khai báo dependency workspace.
  BaseRepository chỉ add/flush và get_by_id, không commit. Audit actor trước xác thực dùng định danh thành phần, không dùng mã ngân hàng tự khai.
- Khi có API: route xử lý HTTP, service xử lý nghiệp vụ và commit/rollback, repository truy cập dữ liệu; repository không tự commit.
- Chỉ module `health` dùng cấu trúc phẳng `modules/health/routes.py` vì probe đơn giản, không có nghiệp vụ hoặc lưu trữ.
  Các module nghiệp vụ khác tổ chức theo lớp `routes/`, `schemas/`, `services/`, `repositories/`, `models/` khi có trách nhiệm tương ứng;
  không áp dụng ngoại lệ health cho các module này và không tạo lớp/thư mục rỗng.
- Trong cùng service, module sử dụng lớp nghiệp vụ của module sở hữu dữ liệu, không gọi route nội bộ để tái sử dụng logic.
  Giữa các service phải dùng hợp đồng HTTP/thông điệp; không import trực tiếp mã nguồn của nhau.
- Không tự thêm framework, database hoặc hạ tầng chỉ vì repository tham khảo đã dùng.
- Đã chốt ISO 20022 làm chuẩn thông điệp thanh toán nhận tại ingress, phiên bản đầu tiên là `pacs.008.001.08` (FIToFICustomerCreditTransferV08).
  Ingress dùng `POST /v1/gateway/message`, XML trực tiếp và header theo clone; validation và ghi hồ sơ; trả HTTP 201/`RECEIVED`, verification `PENDING` sau commit.
  Profile kết nối, nội dung được ký và xử lý ID/khóa chưa chốt; xem `docs/services/gateway/handbook/modules/ingress/README.md`.
  Chỉ hỗ trợ V08 khi triển khai ban đầu; không tự đổi namespace hoặc tự nhận nhiều phiên bản khi chưa có yêu cầu.
  Không coi JSON envelope hoặc XML placeholder của clone là đặc tả ISO 20022 đã hợp lệ.

## Cập nhật tài liệu trong cùng thay đổi

- Thêm module: tạo `docs/services/<ten_service>/handbook/modules/<ten_module>/README.md`, cập nhật mục lục và tài liệu dữ liệu khi có lưu trữ.
- Thêm hoặc sửa luồng API: tạo/cập nhật file riêng cho luồng đó trong thư mục tài liệu module.
  Dùng [mẫu tài liệu API](docs/services/gateway/handbook/templates/api-flow.md), mô tả đầu vào/đầu ra, luồng xử lý, lỗi và ranh giới transaction.
- API, service hoặc luồng quan trọng bắt buộc có **biểu đồ tuần tự (sequence diagram) PlantUML** trong docs liên quan.
  Áp dụng cho xác thực/phân quyền, khóa, thanh toán, thay đổi dữ liệu nghiệp vụ, tương tác liên service và xử lý nền/retry.
  Biểu đồ phải khớp code: thể hiện bên gọi, service/DB, thứ tự gọi và phản hồi, commit/rollback cùng nhánh lỗi/timeout/retry quan trọng.
  Lưu mã nguồn PlantUML có thể chỉnh sửa trong khối `plantuml` của Markdown hoặc file `.puml` được liên kết từ trang docs;
  không chỉ lưu ảnh. Cập nhật biểu đồ trong cùng thay đổi code, phân biệt rõ luồng đã triển khai với dự kiến.
  Xem chi tiết tại [quy ước tài liệu](docs/handbook/quy-uoc-code.md#biểu-đồ-tuần-tự-cho-luồng-quan-trọng).
- Setup hoặc đổi công cụ/hạ tầng: cập nhật hướng dẫn setup, cấu hình, lệnh chạy và cách kiểm tra.
- Thay đổi dữ liệu: cập nhật tài liệu dữ liệu của module, migration và ảnh hưởng tới dữ liệu hiện có.
- Đổi kiến trúc, quy ước hoặc hành vi chung: cập nhật trang handbook tương ứng và liên kết liên quan.
- Ghi rõ **đã triển khai**, **dự kiến** và **chưa quyết định**; không mô tả thiết kế dự kiến như code đang chạy.
- `docs/business/` giữ phân tích nghiệp vụ toàn hệ thống; `docs/handbook/` giữ hướng dẫn workspace và quy ước chung.
  `docs/services/<ten_service>/handbook/` giữ kiến trúc, setup, dữ liệu, module và từng luồng API của service, theo cách viết hiện tại.
  `docs/reports/` dành cho báo cáo theo yêu cầu, không bắt buộc tạo báo cáo cho mỗi thay đổi.
- Khi soạn báo cáo cuối kỳ, đọc [quy ước báo cáo](docs/reports/2026-12-15-ghi-chu-bao-cao-cuoi.md).
  Dùng `docs/reports/final_reports/contents/*.md` làm nguồn nội dung duy nhất. Sau mỗi chương hoặc mỗi lần sửa, xóa
  nội dung báo cáo, xuất lại và kiểm tra `docs/reports/final_reports/INT1405-20261-02_BaoCaoBTL_CacHeThongPhanTan_NAPAS.pdf`.

## Quy ước viết mã và kiểm tra

Python mặc định của môi trường là 3.12; dùng `uv` từ gốc repository. Thêm dependency chạy bằng `uv add --package napas-gateway`, công cụ chung bằng `uv add --dev` để cập nhật cả cấu hình và lockfile.
Ruff giới hạn 150 ký tự mỗi dòng Python. Không viết module docstring hoặc function docstring trừ khi người dùng yêu cầu.
Giữ type hints và tên định danh rõ nghĩa. Comment và Markdown viết tiếng Việt có dấu, lưu UTF-8; không ghi secret thật vào mã hoặc tài liệu.
Trong hàm điều phối luồng xử lý, viết comment pipeline đánh số theo các bước nghiệp vụ, ví dụ
`# 1. Kiểm tra định dạng`, `# 2. Ghi hồ sơ tiếp nhận`. Hàm con có thể dùng số bước con `1.1`, `1.2`.
Comment đặt ngay trước phần code tương ứng, giữ khớp với tài liệu luồng; chỉ ghi các bước đã có code, không tạo placeholder cho bước chưa triển khai.

Trước khi hoàn thành, kiểm tra liên kết nội bộ, UTF-8, `git diff --check` và các lệnh phù hợp:

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m compileall -q database services
```

Khi thêm thư mục mã Python khác, mở rộng phạm vi biên dịch. Chạy kiểm thử phù hợp khi thay đổi hành vi; không thêm kiểm thử chỉ để kiểm tra lại nội dung cấu hình.
Không tự commit hoặc push khi chưa được yêu cầu. Khi có yêu cầu commit, dùng Conventional Commits: `<type>(<scope>): <description>`.
Giữ type/scope theo định danh kỹ thuật, viết description và nội dung commit bằng tiếng Việt có dấu.
Ví dụ: `feat(participants): bổ sung phê duyệt hồ sơ thành viên`.

Ở cấp service, `main.py`, `core/`, `modules/` nằm ngay trong `services/gateway/`; migration toàn cục nằm trong `database/`.
Việc bỏ package `gateway/` lồng nhau không thay đổi quy tắc phân lớp bên trong từng module nghiệp vụ.
Chạy từ gốc bằng `uv run --locked --directory services/gateway python main.py`.
Participants chạy tương tự tại `services/participants`, mặc định cổng 8001; gateway vẫn cổng 8000.
Chạy kiểm thử từng service trong tiến trình riêng để tránh trùng tên module phẳng `main/core/common/modules`.
Không thêm lại lớp package `gateway/` hoặc `src/` khi chưa có yêu cầu.

## Ngân hàng participant demo

Hai hệ thống mô phỏng nằm trong `demo/`. `demo/src_NHNN/` dành cho NHNN mô phỏng, hiện chỉ có tài liệu phạm vi.
Nghiệp vụ quyết toán hiện tại vẫn chạy trong `services/settlement/`.

`demo/src_bank/` là project uv `napas-bank-demo` do người dùng yêu cầu, không phải service participants của trung tâm.
Đọc `demo/src_bank/README.md` trước khi sửa. Kho PostgreSQL của từng ngân hàng chỉ dành cho dữ liệu giả, tách khỏi database toàn cục NAPAS;
`--seed` chạy migration riêng tại `demo/src_bank/database/` và không reset dữ liệu cũ, không áp dụng Alembic trung tâm vào kho này.
Giữ đúng ngữ nghĩa gateway hiện có: `RECEIVED/PENDING` là tiếp nhận/chờ xử lý, không phải chuyển thành công.
Tiền nguyên VND được giữ chỗ trước khi gửi; UNKNOWN/SUBMITTING không tự giải phóng; reconciler chỉ gửi lại cùng bytes/Idempotency-Key, không tạo lệnh mới.
Mỗi tiến trình demo là một ngân hàng (`BANK_DEMO_BANK_CODE`), kho/khóa riêng; chỉ trừ sổ khi reconciler đọc status ký ACCEPTED.
Giao diện demo là React/Vite/shadcn tại `demo/src_bank/ui`, build vào `demo/src_bank/web` (không commit). Không import code gateway/participants vào demo. Mở rộng compileall thành `database services demo/src_bank ops` và chạy tests demo trong tiến trình riêng.
