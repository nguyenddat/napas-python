# Báo cáo bài tập lớn — Hệ thống chuyển mạch, bù trừ và quyết toán liên ngân hàng mô phỏng NAPAS

> **Trạng thái:** outline, chưa viết nội dung chương. Mỗi chương là một file trong `contents/` (chưa tạo, sẽ chuyển thành liên kết khi viết);
> file này giữ dàn ý, thứ tự chương và nguồn bằng chứng cho từng phần.

| Mục | Nội dung |
| --- | --- |
| Môn học | [cần điền] |
| Giảng viên | [cần điền] |
| Nhóm / sinh viên | [cần điền] |
| Mã nguồn | Repository `napas-python`, commit chốt báo cáo [cần điền khi chốt] |
| Ngày nộp | [cần điền] |

## Nguyên tắc viết

- Người đọc là giảng viên chấm bài: trình bày bài toán → yêu cầu → thiết kế → hiện thực → kiểm chứng → hạn chế,
  mỗi khẳng định kỹ thuật dẫn tới code, sơ đồ hoặc kết quả kiểm thử cụ thể.
- Phân biệt **đã triển khai**, **dự kiến** và **ngoài phạm vi**. Hệ thống là mô phỏng `LOCAL_DEMO`:
  không kết nối NAPAS/NHNN thật, không có settlement finality pháp lý, dữ liệu là dữ liệu giả.
- Số liệu (số test, tải, failover) lấy từ [checklist bằng chứng](../2026-12-13-business-flow-checklist.md)
  và handbook; ghi rõ môi trường đo (một máy dev, k3s một node), không suy rộng thành năng lực production.
- Sơ đồ dùng lại PlantUML đã có trong `docs/`; chỉ vẽ mới khi chưa có (kiến trúc tổng thể, mô hình dữ liệu).

## Phần đầu

- Trang bìa (thông tin ở bảng trên).
- Tóm tắt (khoảng nửa trang): bài toán, cách tiếp cận theo 4 luồng nghiệp vụ, kết quả chính, giới hạn.
- Mục lục, danh mục hình, danh mục bảng.
- Bảng thuật ngữ và viết tắt: NAPAS, NHNN, TTLNH, ISO 20022, pacs.008, MsgId, UETR, DNS (bù trừ ròng hoãn lại), RTGS,
  idempotency, nonce, HPA, KEDA, CNPG, RPO, gate.

## Chương 1. Giới thiệu — `contents/01-gioi-thieu.md`

Khoảng 3 trang.

1.1. Bối cảnh: chuyển tiền liên ngân hàng tại Việt Nam, vai trò của trung tâm chuyển mạch và bù trừ.
1.2. Mục tiêu bài tập lớn: mô phỏng đủ bốn luồng xác thực thành viên → chuyển mạch → bù trừ → quyết toán,
     đảm bảo không mất/không trùng tiền khi có lỗi, có khả năng mở rộng và chịu lỗi ở mức môi trường dev.
1.3. Phạm vi và ngoài phạm vi (bảng): những gì mô phỏng, những gì không làm (RTGS thật, PKI/HSM, tra soát/hoàn trả, phí, AML).
1.4. Phương pháp làm việc: phân tích nghiệp vụ trước, hoàn thiện và duyệt **gate** từng luồng theo thứ tự,
     điều kiện hoàn thành của mỗi luồng (code, test thành công/lỗi, frontend, tài liệu, sequence diagram).
1.5. Cấu trúc báo cáo.

Nguồn: [phân tích toàn cục](../../business/global-interbank-payment-analysis.md), [AGENTS.md](../../../AGENTS.md) (thứ tự luồng).

## Chương 2. Phân tích nghiệp vụ — `contents/02-phan-tich-nghiep-vu.md`

Khoảng 6 trang.

2.1. Tác nhân và ranh giới hệ thống: người chuyển/nhận, ngân hàng gửi/nhận, trung tâm, phía quyết toán, vận hành.
2.2. Ba bước nghiệp vụ: chuyển mạch, bù trừ, quyết toán; phân biệt giao dịch khách hàng và nghĩa vụ liên ngân hàng.
2.3. Ví dụ xuyên suốt TX1/TX2 (An ↔ Bình, ròng 30): dùng lại ở chương 8 và chương 10.
2.4. Trạng thái theo các chiều độc lập (xử lý lệnh, tài khoản gửi/nhận, bù trừ, quyết toán).
2.5. Tình huống ngoại lệ bắt buộc: gửi lại, mất phản hồi, cùng mã khác nội dung, phản hồi muộn, thiếu nguồn, sự cố khi chốt kỳ.
2.6. Chuẩn thông điệp: ISO 20022 `pacs.008.001.08`, lý do chọn, phần nào được kiểm tra.
2.7. Quyết định mô hình: bù trừ ròng đa phương theo kỳ, quyết toán ròng theo hàng đợi FIFO.

Hình/bảng: bảng tác nhân, bảng ví dụ TX1/TX2, bảng ngoại lệ.
Nguồn: [ba bước](../../business/interbank-transfer-three-stages.md), [tác nhân](../../business/interbank-transfer-actors.md),
[core banking và chuẩn giao tiếp](../../business/core-banking-vietnam-and-integration-standards.md),
[schema pacs.008](../../services/gateway/handbook/modules/ingress/schema-pacs008.md).

## Chương 3. Yêu cầu hệ thống — `contents/03-yeu-cau.md`

Khoảng 5 trang.

3.1. Yêu cầu chức năng theo năng lực NV-01…NV-12, mỗi dòng ghi trạng thái: đã triển khai / một phần / ngoài phạm vi (kèm lý do).
3.2. Yêu cầu phi chức năng:
     - Bảo mật: xác thực ngân hàng bằng chữ ký Ed25519, chống replay, phân quyền admin/operator/thành viên, quản lý khóa.
     - Toàn vẹn: không ghi nợ/ghi có trùng, chống trùng hai lớp, không coi timeout là thất bại.
     - Sẵn sàng: nhiều bản sao, failover database không mất lệnh đã nhận.
     - Hiệu năng và mở rộng: autoscale theo tải và theo backlog.
     - Vận hành: kiểm tra sức khỏe, đối soát, dọn dữ liệu quá hạn.
     - Bảo trì: kiến trúc theo module, tài liệu và sơ đồ đi cùng code.
3.3. Ràng buộc và giả định: một database PostgreSQL dùng chung, môi trường một máy, dữ liệu giả, ngày làm việc UTC+7.

Bảng: yêu cầu → trạng thái → chương trình bày (để nối sang ma trận truy vết ở chương 10).
Nguồn: [phân tích toàn cục mục 4, 9–11](../../business/global-interbank-payment-analysis.md).

## Chương 4. Kiến trúc và thiết kế tổng thể — `contents/04-kien-truc.md`

Khoảng 7 trang.

4.1. Kiến trúc service: gateway (8000), participants (8001), switching (8002), settlement (8003), frontend Next.js,
     ngân hàng mô phỏng (mỗi ngân hàng một deployment riêng); nguyên tắc không import chéo, chỉ giao tiếp HTTP.
4.2. Phân lớp trong service: routes / services / repositories / models; transaction và khóa ghi.
4.3. Dữ liệu: một database toàn cục, một chuỗi Alembic (`a10d00000001` → `a10d00000016`), trách nhiệm bảng theo module.
4.4. Bảo mật xuyên suốt: profile `LOCAL_ED25519_V2`, khóa nội bộ riêng cho từng cặp service, phiên operator/thành viên,
     escrow khóa qua OpenBao Transit.
4.5. Chống trùng hai lớp: Idempotency-Key (HTTP, 7 ngày) và chống trùng nghiệp vụ (MsgId, UETR, receipt, payment);
     khóa suy ra theo chặng.
4.6. Lựa chọn công nghệ và lý do: FastAPI, SQLAlchemy/Alembic, PostgreSQL, Next.js, Kubernetes k3s, CloudNativePG, KEDA.

Hình: sơ đồ thành phần tổng thể (vẽ mới), sơ đồ mô hình dữ liệu rút gọn (vẽ mới), sơ đồ idempotency.
Nguồn: [kiến trúc](../../handbook/kien-truc.md), [dữ liệu và migration](../../handbook/du-lieu-va-migration.md),
[Idempotency-Key](../../handbook/idempotency.md), [tích hợp backend–frontend](../../handbook/backend-frontend-integration.md).

## Chương 5. Luồng 1 — Xác thực thành viên tại gateway — `contents/05-luong-1-xac-thuc.md`

Khoảng 5 trang.

5.1. Vòng đời thành viên: nộp hồ sơ → duyệt (INACTIVE) → nhận khóa một lần → chứng minh sở hữu khóa → kích hoạt ACTIVE.
5.2. Tiếp nhận lệnh ký: kiểm tra XML, chữ ký, nonce, trạng thái ACTIVE bên gửi/nhận, ghi receipt `RECEIVED/PENDING`.
5.3. Ba loại quyền tách biệt: cổng thành viên, ngân hàng gửi tại gateway, phiên operator.
5.4. Giao diện: cổng thành viên, ký challenge bằng WebCrypto.
5.5. Giới hạn: quyền đánh giá tại thời điểm tra cứu, chưa có xoay/thu hồi khóa có version, chưa PKI/mTLS/HSM.

Sơ đồ: [quản lý thành viên](../../services/participants/handbook/modules/membership/sequence-quan-ly-thanh-vien.puml),
[đăng ký khóa](../../services/participants/handbook/modules/membership/sequence-dang-ky-khoa.puml),
[tiếp nhận lệnh](../../services/gateway/handbook/modules/ingress/sequence-ingress-local.puml).
Nguồn: [handbook luồng 1](../../handbook/luong-1-xac-thuc-thanh-vien.md), [profile ký](../../services/gateway/handbook/modules/ingress/profile-local-ed25519.md).

## Chương 6. Luồng 2 — Chuyển mạch — `contents/06-luong-2-chuyen-mach.md`

Khoảng 5 trang.

6.1. Outbox bàn giao từ gateway sang switching: lease, retry, FAILED khác REJECTED.
6.2. Xử lý payment: định tuyến theo danh bạ ngân hàng, ghi có ngân hàng nhận, trạng thái ACCEPTED/REJECTED/UNKNOWN.
6.3. Phía ngân hàng gửi: giữ chỗ tiền trước khi gửi, reconciler chỉ gửi lại cùng bytes và khóa, trừ sổ khi nhận status ký ACCEPTED.
6.4. Xử lý mất phản hồi và gửi lại không tạo tác động tài chính lần hai.
6.5. Giao diện ngân hàng (OTP, tra cứu người nhận) và giao diện operator.
6.6. Giới hạn: ngân hàng nhận ghi có trước khi ngân hàng gửi trừ sổ, chưa có pacs.002/tra soát/hoàn trả.

Sơ đồ: [thanh toán](../../services/switching/handbook/modules/payments/sequence-thanh-toan.puml),
[outbox worker](../../services/gateway/handbook/modules/ingress/sequence-outbox-worker.puml),
[phục hồi worker](../../services/gateway/handbook/modules/ingress/sequence-phuc-hoi-worker.puml).
Nguồn: [bàn giao tự động](../../services/gateway/handbook/modules/ingress/api-ban-giao-tu-dong.md), [README ngân hàng demo](../../../src_demo/README.md).

## Chương 7. Luồng 3 — Bù trừ — `contents/07-luong-3-bu-tru.md`

Khoảng 4 trang.

7.1. Feed giao dịch ACCEPTED có sequence từ switching sang settlement.
7.2. Chốt phiên: hệ thống gán ngày làm việc UTC+7 và số phiên, watermark, tối đa 1.000 lệnh, PROCESSING/UNKNOWN chuyển kỳ sau.
7.3. Tính nghĩa vụ gộp/ròng và bất biến tổng vị thế bằng 0; chốt thủ công và chốt tự động.
7.4. Báo cáo bù trừ cho thành viên qua API ký ở gateway (chỉ thấy nghĩa vụ của mình).
7.5. Giới hạn: lịch chốt thật chưa xác nhận, chưa có báo cáo camt.

Sơ đồ: [chốt phiên](../../services/settlement/handbook/modules/clearing/sequence-chot-phien.puml),
[báo cáo bù trừ](../../services/gateway/handbook/modules/ingress/sequence-bao-cao-bu-tru.puml).
Nguồn: [API chốt phiên](../../services/settlement/handbook/modules/clearing/api-chot-phien-bu-tru.md).

## Chương 8. Luồng 4 — Quyết toán — `contents/08-luong-4-quyet-toan.md`

Khoảng 4 trang.

8.1. Tài khoản quyết toán mô phỏng, nạp nguồn, sổ cái bút toán kép.
8.2. Hàng đợi FIFO, kiểm tra nguồn, lịch sử lần thử kèm thiếu hụt và người thao tác.
8.3. Worker quyết toán tự động (opt-in) và an toàn khi chạy nhiều bản.
8.4. Đối soát sổ: bút toán, số dư, lịch sử lần thử, thứ tự FIFO.
8.5. Ví dụ TX1/TX2 đi hết bốn luồng (số liệu thật từ E2E).
8.6. Giới hạn: không phải RTGS, không finality, không rút số dư/tài sản bảo đảm/unwind thành viên.

Sơ đồ: [quyết toán](../../services/settlement/handbook/modules/settlement/sequence-quyet-toan.puml).
Nguồn: [API quyết toán](../../services/settlement/handbook/modules/settlement/api-quyet-toan.md).

## Chương 9. Triển khai, mở rộng và tính sẵn sàng — `contents/09-trien-khai.md`

Khoảng 5 trang.

9.1. Môi trường Docker dev: NAPAS và mỗi ngân hàng là deployment riêng, mạng riêng.
9.2. Kubernetes k3s: nginx L7, HPA cho service HTTP, KEDA cho worker theo backlog, PodDisruptionBudget, rolling update.
9.3. PostgreSQL HA với CloudNativePG: 1 primary + 2 standby, đồng bộ quorum `ANY 1`, failover.
9.4. Thiết kế phục vụ scale: khóa ghi hẹp, outbox `SKIP LOCKED`, readiness hai mức, pool kết nối.
9.5. Vận hành: CronJob dọn idempotency, worker opt-in, khôi phục dữ liệu giữa cụm.

Nguồn: [Docker local](../../handbook/docker-local.md), [Kubernetes/nginx](../../handbook/kubernetes-nginx.md),
[PostgreSQL HA](../../handbook/postgresql-ha.md).

## Chương 10. Kiểm thử và đánh giá — `contents/10-kiem-thu.md`

Khoảng 8 trang, là chương bằng chứng chính.

10.1. Chiến lược kiểm thử: unit test từng service trên PostgreSQL tạm, kiểm thử tích hợp, E2E qua giao diện ngân hàng và proxy,
      đo tải và chèn lỗi trên cụm.
10.2. Kết quả unit test theo service (gateway 43, participants 53, switching 21, settlement 15, ngân hàng demo 25, database 14).
10.3. Kịch bản E2E theo luồng (bảng: kịch bản → kết quả):
      luồng 1 (49 kiểm tra runtime), luồng 2, luồng 3, luồng 4 (xuyên bốn luồng), mất phản hồi ghi có, đồng thời cùng khóa.
10.4. Tải và tự co giãn: số request/giây, p50/p95, HPA/KEDA phản ứng, xả backlog.
10.5. Chịu lỗi: xóa pod primary database, dừng node, rolling update dưới tải; đối chiếu không mất lệnh.
10.6. Ma trận truy vết: yêu cầu (chương 3) → thành phần/code → test/kịch bản → kết quả.
10.7. Đánh giá so với mục tiêu và những gì chưa kiểm chứng (click giao diện bằng trình duyệt thật, tải lớn/DoS, mất node trên k3s).

Nguồn: [kịch bản E2E `ops/e2e/`](../../handbook/kiem-thu-e2e.md), [checklist bằng chứng](../2026-12-13-business-flow-checklist.md), [coverage sơ đồ](../2026-12-13-sequence-diagrams.md),
[số liệu Kubernetes](../../handbook/kubernetes-nginx.md#kiểm-chứng), [failover](../../handbook/postgresql-ha.md).

## Chương 11. Kết luận và hướng phát triển — `contents/11-ket-luan.md`

Khoảng 2 trang.

11.1. Kết quả đạt được so với mục tiêu.
11.2. Hạn chế (tổng hợp từ các chương).
11.3. Hướng phát triển: pacs.002/tra soát/hoàn trả, xoay khóa và PKI/mTLS/HSM, quan sát hệ thống (metrics/tracing/cảnh báo),
      sao lưu và PITR, hạn mức/thanh khoản, nhiều node thật.

## Phần cuối

- Tài liệu tham khảo: nguồn trong `docs/business/` (BIS/CPMI PFMI, ISO 20022, công bố của NAPAS), tài liệu công nghệ.
- Phụ lục A — Hướng dẫn chạy lại hệ thống và kiểm thử ([setup](../../handbook/setup.md), [kịch bản E2E](../../handbook/kiem-thu-e2e.md)).
- Phụ lục B — Danh mục API theo service.
- Phụ lục C — Danh mục migration `.01` → `.16`.
- Phụ lục D — Danh mục sơ đồ tuần tự.
