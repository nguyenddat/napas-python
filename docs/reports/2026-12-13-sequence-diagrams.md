# Coverage PlantUML — 13/12/2026

Phạm vi được sửa theo chỉ đạo mới: **chỉ luồng nghiệp vụ 1 — xác thực ngân hàng tại gateway**,
gồm các tiền đề đăng ký/khóa và phân biệt portal session. Luồng 2–4 chưa được duyệt trong lượt này.
Nguồn `.puml` là canonical, SVG chỉ bản xem nhanh; không upload source lên public renderer.

## Đã đối chiếu code, kiểm tra cú pháp và render local

| Phần luồng 1 | Source và preview cạnh API docs | Trang giải thích | Code đối chiếu |
| --- | --- | --- | --- |
| Onboarding/approval/key escrow/status | [PUML](../services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.puml), [SVG](../services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.svg) | [API quản lý](../services/participants/handbook/modules/membership/api-quan-ly-thanh-vien.md) | participants membership service/routes, member_security, repository |
| Member credentials/login/me/logout | [PUML](../services/participants/handbook/modules/membership/sequence-phien-thanh-vien.puml), [SVG](../services/participants/handbook/modules/membership/sequence-phien-thanh-vien.svg) | [API portal](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md) | member_access routes/services/repository; exact Origin và token digest |
| Claim key một lần | [PUML](../services/participants/handbook/modules/membership/sequence-ban-giao-khoa.puml), [SVG](../services/participants/handbook/modules/membership/sequence-ban-giao-khoa.svg) | [API portal dùng chung](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md) | claim_key, conditional UPDATE, decrypt_key, transaction commit trước PEM response |
| Gateway authenticate/replay/idempotency/atomic receipt | [PUML](../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml), [SVG](../services/gateway/handbook/modules/ingress/sequence-ingress-local.svg) | [Profile](../services/gateway/handbook/modules/ingress/profile-local-ed25519.md), [API ingress](../services/gateway/handbook/modules/ingress/api-nhan-message.md) | messages route, local_auth.authenticate/validate_profile, receipts.create_receipt, receipt repository |

Diagrams có caller/lifeline/HTTP response, lỗi quan trọng, commit/rollback và giới hạn;
receipt/outbox commit là ranh giới cuối luồng 1, không vẽ worker thực thi như một phần response gateway.
Phần frontend không copy: [member session](../../frontend/docs/member-session.puml),
[key delivery](../../frontend/docs/member-key.puml), liên kết [README frontend](../../frontend/README.md).
Frontend SVG đã được worker frontend kiểm tra riêng.

## Cập nhật sau rà soát lại luồng 1 (13/12/2026, Linux)

Sau khi hợp nhất `870b15a` vào HEAD, đã sửa/thêm và render lại bằng cùng image digest, `--network none`:

| Sơ đồ | Thay đổi |
| --- | --- |
| [sequence-ingress-local.puml](../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml) | Service `accept_message`, tra cứu `/internal/v1/participants` bằng `X-Gateway-Key`, kiểm tra bên nhận, mã lỗi lookup |
| [sequence-quan-ly-thanh-vien.puml](../services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.puml) | Kích hoạt ACTIVE kiểm tra bằng chứng sở hữu khóa |
| [sequence-dang-ky-khoa.puml](../services/participants/handbook/modules/membership/sequence-dang-ky-khoa.puml) (mới) | Challenge, ký phía thành viên, conditional UPDATE, gate kích hoạt |
| [member-key-proof.puml](../../frontend/docs/member-key-proof.puml) (mới) | Proxy `key-challenge`/`key-registration`, ký WebCrypto trong trình duyệt |

`-checkonly -failfast2` và `-tsvg -nometadata` exit 0; bốn SVG parse XML hợp lệ, có nhãn tiếng Việt, không trang lỗi.
Lệnh Linux (từ root, thay danh sách file):
`docker run --rm --network none --user $(id -u):$(id -g) --mount type=bind,source=$PWD,target=/work --workdir /work plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507 -charset UTF-8 -tsvg -nometadata <files>`.

## Luồng 3 — bù trừ (đang chờ duyệt gate, 13/12/2026)

Đối chiếu code service `settlement` mới, feed switching và báo cáo ký tại gateway; `-checkonly` và `-tsvg` exit 0 cùng image digest, `--network none`:

| Sơ đồ | Nội dung | Code đối chiếu |
| --- | --- | --- |
| [sequence-chot-phien.puml](../services/settlement/handbook/modules/clearing/sequence-chot-phien.puml), [SVG](../services/settlement/handbook/modules/clearing/sequence-chot-phien.svg) | Operator/worker tự động → settlement, snapshot feed theo watermark, transaction nhập item, chốt kỳ, idempotency `request_id`, 409/503 | `modules/clearing/services/feed.py`, `cutoff.py`, `cutoff_worker.py`, switching `clearing_feed.py` |
| [sequence-bao-cao-bu-tru.puml](../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.puml), [SVG](../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.svg) | Ngân hàng ký yêu cầu, gateway xác thực (không tiêu thụ nonce), gọi settlement bằng `X-Gateway-Key`, chỉ trả nghĩa vụ của mình | gateway `routes/clearing_report.py`, settlement `services/reports.py` |
| [sequence-thanh-toan.puml](../services/switching/handbook/modules/payments/sequence-thanh-toan.puml), [SVG](../services/switching/handbook/modules/payments/sequence-thanh-toan.svg) | Cập nhật: gán `clearing_sequence`/`accepted_at` cùng commit ACCEPTED, bỏ bù trừ trong switching | switching `services/payments.py` |

## Luồng 4 — quyết toán (15/12/2026, chờ duyệt gate)

| Sơ đồ | Nội dung | Code đối chiếu |
| --- | --- | --- |
| [sequence-quyet-toan.puml](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml), [SVG](../services/settlement/handbook/modules/settlement/sequence-quyet-toan.svg) | Operator qua proxy hoặc worker tự động → settlement: xác minh phiên với switching, Idempotency-Key, khóa ghi, FIFO, kiểm tra nguồn, SETTLED/REJECTED (commit lần thử rồi 409)/ORDER_BLOCKED | settlement `modules/settlement/services/settlement.py`, `routes/settlement.py`, `settlement_worker.py`, `core/security.py` |

## Công cụ và lệnh

Host không có Java/PlantUML CLI; có Docker. Chỉ pull image công cụ, không mount source lúc pull.
Đã dùng PlantUML **1.2026.10**, image digest:
`plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507`.
Render tắt mạng, không có public renderer hoặc dependency ứng dụng mới.

Từ root PowerShell, thay danh sách cuối bằng bốn source trong bảng (đường dẫn dưới mount `/work`):

```powershell
docker run --rm --network none --mount type=bind,source=D:/Code/RIPT/NAPAS/napas-python/docs,target=/work --workdir /work plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507 -charset UTF-8 -checkonly -failfast2 /work/services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.puml /work/services/participants/handbook/modules/membership/sequence-phien-thanh-vien.puml /work/services/participants/handbook/modules/membership/sequence-ban-giao-khoa.puml /work/services/gateway/handbook/modules/ingress/sequence-ingress-local.puml
```

Dùng cùng command, đổi `-checkonly` thành `-tsvg -nometadata` để render SVG cạnh source.
Cả hai lệnh exit0, không PlantUML syntax error; SVG XML được parse riêng và kiểm tra label tiếng Việt.
Đã xem PNG preview local của ingress và claim key; bản preview tạm không thay thế source/SVG canonical.
Các image/source đều không có secret hoặc dữ liệu thật.

Kiểm tra cuối: bốn SVG parse XML hợp lệ, không có trang lỗi PlantUML và mới hơn source;
ingress 999×1939, claim key 1475×1443, member session 1128×1998, membership 1232×2357 px.
Ruff check đạt, 182 tệp Python đúng format, compileall database/services/demo/src_bank đạt,
git diff check đạt; 131 Python/Markdown backend dirty/untracked đọc UTF-8 nghiêm ngặt, không link nội bộ hỏng.
Không rerun các business flow 2–4. Code fix default luồng 1 và bằng chứng 21+2 test/HTTP riêng được ghi tại checklist.

## Đang giữ nhưng chưa nghiệm thu / chưa mở rộng

Các nháp đã viết trước khi chỉ đạo thu hẹp được giữ nguyên, **không liên kết như luồng đã được nghiệm thu, không render trong lượt này**:

- `services/switching/handbook/modules/operator/sequence-phien-operator.puml` dưới docs.
- `services/switching/handbook/modules/payments/sequence-thanh-toan.puml` dưới docs.
- `services/gateway/handbook/modules/ingress/sequence-outbox-worker.puml` dưới docs.
- `services/gateway/handbook/modules/ingress/sequence-phuc-hoi-worker.puml` dưới docs.

Funding/settlement/reconciliation (luồng 4) chưa vẽ lại sau khi tách service settlement; chờ gate luồng 3.
Health probes đơn giản không vẽ riêng; biểu đồ không thay kiểm thử runtime hoặc quyết định nghiệp vụ.
Xem [checklist 4 luồng](2026-12-13-business-flow-checklist.md) về bằng chứng mới, default fix, compatibility và gap local/production.
