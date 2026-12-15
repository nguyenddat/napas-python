# Kiểm thử đầu-cuối (E2E) theo bốn luồng nghiệp vụ

**Lưu ý khi chạy trên cụm demo.** Các kịch bản chuyển tiền dùng hai tài khoản NGUYEN DINH DAT của BANK_A và BANK_B. Số dư và lịch sử sẽ thay đổi sau khi chạy.

**Đã triển khai.** Các kịch bản E2E dùng làm bằng chứng nghiệm thu từng luồng nằm tại [`ops/e2e/`](../../ops/e2e/).
Chúng bổ sung cho unit test của từng service: unit test kiểm tra một service trên database PostgreSQL tạm,
còn E2E đi qua giao diện ngân hàng, proxy operator của frontend, nginx, các service NAPAS trên k3s và PostgreSQL HA thật.

## Danh sách kịch bản

| Script | Môi trường | Dấu hiệu đạt | Nội dung chính |
| --- | --- | --- | --- |
| `flow1_member_auth.py` | Hai tiến trình local (participants, gateway) trên database tạm | `TOTAL 49/49 PASS` | Duyệt thành viên `INACTIVE`, nhận khóa một lần, chứng minh sở hữu khóa, kích hoạt; ký sai/lệch thời gian/giả danh bị 401; nonce, Idempotency-Key, MsgId, UETR; trạng thái thành viên; tách admin key và lookup key; participants ngừng thì 503 nhưng `/ready` gateway vẫn đạt |
| `flow2_switching.py` | k3s + hai ngân hàng Docker | `E2E_FLOW2=PASS` | A→B, B→A; tài khoản nhận sai bị REJECTED; bên nhận bị đình chỉ sau tiếp nhận; ngân hàng B sập rồi lên lại (UNKNOWN → retry → ACCEPTED, ghi có một lần); Idempotency-Key qua proxy operator; gateway ngừng khi A gửi |
| `flow3_clearing.py` | k3s + hai ngân hàng Docker | `E2E_CLEARING=PASS` | Quyền và hợp đồng chốt phiên; lệnh chưa có kết quả cuối chuyển kỳ sau; bất biến bù trừ; phát lại cùng khóa; báo cáo bù trừ ký cho từng ngân hàng; worker chốt tự động |
| `flow4_settlement.py` | k3s + hai ngân hàng Docker | `E2E_FLOW4=PASS` | Ví dụ TX1/TX2 xuyên bốn luồng; thiếu nguồn kèm thiếu hụt; FIFO chặn kỳ sau; nạp thiếu rồi thử lại cùng khóa; quyết toán một lần; worker tự động hai bản không ghi trùng lần thử; đối soát sổ |
| `resilience.py` | k3s + hai ngân hàng Docker | `E2E_RESILIENCE=PASS` | B ghi có nhưng phản hồi về NAPAS bị mất; request đồng thời cùng Idempotency-Key tại gateway, switching và settlement |

`harness.py` chứa phần dùng chung của bốn kịch bản trên cụm: đăng nhập, gửi lệnh có OTP, chờ kết quả cuối, kubectl/compose, truy vấn primary.

## Điều kiện chạy

- `flow1_member_auth.py`: cần `NAPAS_TEST_DATABASE_URL` (biến môi trường hoặc `database/.env`) như unit test; script tự tạo và xóa database tạm,
  sinh ngẫu nhiên mọi khóa, không cần Docker/k3s.
- Bốn script còn lại cần cụm k3s đã triển khai theo [Kubernetes, nginx và autoscale](kubernetes-nginx.md) và hai ngân hàng
  theo [môi trường Docker dev](docker-local.md), BANK_A/BANK_B đã `ACTIVE`.

Biến môi trường tùy chọn (mặc định khớp `deploy/`):

| Biến | Mặc định |
| --- | --- |
| `NAPAS_E2E_BANK_A_URL`, `NAPAS_E2E_BANK_B_URL` | `http://localhost:38110`, `http://localhost:38120` |
| `NAPAS_E2E_FRONTEND_URL` | `http://localhost:38030` |
| `NAPAS_E2E_KUBECONFIG`, `NAPAS_E2E_NAMESPACE` | `~/.kube/k3s-napas.yaml`, `napas` |
| `NAPAS_E2E_CUSTOMER_PASSWORD`, `NAPAS_E2E_OPERATOR_PASSWORD` | Mật khẩu dữ liệu giả đã công bố trong [môi trường Docker dev](docker-local.md) |

## Chạy

Chạy từ gốc repository, theo thứ tự luồng; mỗi script dừng ở kiểm tra FAIL đầu tiên (riêng luồng 1 chạy hết rồi tổng hợp):

```bash
uv run --locked python ops/e2e/flow1_member_auth.py
uv run --locked python ops/e2e/flow2_switching.py
uv run --locked python ops/e2e/flow3_clearing.py
uv run --locked python ops/e2e/flow4_settlement.py
uv run --locked python ops/e2e/resilience.py
```

## Tác động lên môi trường

Các script trên cụm thao tác như vận hành thật, chỉ dùng cho môi trường dev:

- Tạo giao dịch, kỳ bù trừ và bút toán quyết toán thật trong database của cụm; số tiền có phần đuôi theo thời gian để phân biệt lần chạy.
- Tạm co `switching-worker`, `gateway`, `settlement-cutoff`, `settlement-autosettle` về 0, dừng/khởi động ngân hàng B,
  đổi trạng thái BANK_B sang `SUSPENDED` rồi trả về `ACTIVE`. Kết thúc bình thường, cụm trở về cấu hình mặc định
  (`settlement-autosettle` 0 bản, `settlement-cutoff` 2 bản). Nếu script dừng giữa chừng, kiểm tra lại các deployment này.
- `flow4_settlement.py` chốt các lệnh còn sót và xả các kỳ CLEARED tồn đọng theo FIFO, nạp đúng phần thiếu để bắt đầu từ hàng đợi trống.
- `resilience.py` khởi động lại ngân hàng B với `BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY=8` rồi trả về 0.
  Các kiểm tra gắn log trung tâm với biên nhận của lệnh và bản ghi tiền đến với mã thanh toán, kể cả khi nhiều lần chạy dùng cùng số tiền.

## Giới hạn

- Không bấm giao diện bằng trình duyệt: kịch bản gọi cùng API mà giao diện ngân hàng và giao diện operator sử dụng.
- Môi trường một máy, k3s một node; không thay cho kiểm thử tải hoặc mất node thật. Số liệu tải và failover xem
  [Kubernetes, nginx và autoscale](kubernetes-nginx.md#kiểm-chứng) và [PostgreSQL HA](postgresql-ha.md).
- Kết quả từng lần chạy được ghi tại [checklist nghiệp vụ](../reports/2026-12-13-business-flow-checklist.md).
