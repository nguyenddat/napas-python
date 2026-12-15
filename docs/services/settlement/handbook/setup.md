# Setup settlement

**Đã triển khai, 13/12/2026.** Chạy từ gốc repository, tiến trình riêng:

```bash
cp services/settlement/.env.example services/settlement/.env   # điền khóa dev
uv run --locked --directory services/settlement python main.py
# Chốt phiên tự động (opt-in): cần NAPAS_SETTLEMENT_AUTO_CUTOFF_ENABLED=true
uv run --locked --directory services/settlement python cutoff_worker.py
# Quyết toán tự động (opt-in, từ 15/12/2026): cần NAPAS_SETTLEMENT_AUTO_SETTLE_ENABLED=true
uv run --locked --directory services/settlement python settlement_worker.py
```

Migration dùng chung `database/` (head `a10d00000016`, thêm `settlement_attempts`); service không tự tạo bảng.
Hai worker là tiến trình riêng, đều cần `NAPAS_SETTLEMENT_LOCAL_DEMO_ENABLED=true` và cờ bật riêng, thiếu thì thoát ngay.
Worker quyết toán xả hàng đợi FIFO mỗi chu kỳ, dừng ở kỳ đầu thiếu nguồn; chạy nhiều bản an toàn nhờ khóa ghi `settlement`
(xem [luồng API quyết toán](modules/settlement/api-quyet-toan.md)).

| Biến | Mặc định | Ghi chú |
| --- | --- | --- |
| `NAPAS_SETTLEMENT_HOST`, `NAPAS_SETTLEMENT_PORT` | `127.0.0.1`, `8003` | |
| `NAPAS_SETTLEMENT_LOCAL_DEMO_ENABLED` | `false` | Tắt thì API operator/gateway trả 503 |
| `NAPAS_SETTLEMENT_ADMIN_KEY` | trống | Khóa quản trị riêng cho script; operator thường dùng cookie phiên switching |
| `NAPAS_SETTLEMENT_OPERATOR_ORIGIN` | `http://127.0.0.1:3000` | Origin bắt buộc cho mutation bằng cookie |
| `NAPAS_SETTLEMENT_SWITCHING_URL` | `http://127.0.0.1:8002` | Feed và xác minh phiên operator |
| `NAPAS_SETTLEMENT_SWITCHING_FEED_KEY` | trống | Khớp `NAPAS_SWITCHING_SETTLEMENT_KEY` |
| `NAPAS_SETTLEMENT_GATEWAY_KEY` | trống | Khớp `NAPAS_SETTLEMENT_KEY` của gateway |
| `NAPAS_SETTLEMENT_PARTICIPANTS_URL`, `..._PARTICIPANTS_LOOKUP_KEY` | `http://127.0.0.1:8001`, trống | Khớp `NAPAS_PARTICIPANTS_SETTLEMENT_LOOKUP_KEY` |
| `NAPAS_SETTLEMENT_AUTO_CUTOFF_ENABLED` | `false` | Chỉ worker đọc; bật mới chạy |
| `NAPAS_SETTLEMENT_AUTO_CUTOFF_INTERVAL` | `300` | Giây, 30–86400; mỗi khoảng là một phiên |
| `NAPAS_SETTLEMENT_AUTO_SETTLE_ENABLED` | `false` | Chỉ `settlement_worker.py` đọc; bật mới chạy |
| `NAPAS_SETTLEMENT_AUTO_SETTLE_INTERVAL` | `60` | Giây, 5–86400; khoảng nghỉ giữa hai lượt xả hàng đợi |

Các khóa phải khác nhau (validator từ chối trùng). `/health` chỉ báo tiến trình sống; `/ready` chỉ kiểm tra mọi bảng
và cấu hình của settlement (dùng cho LB/Kubernetes); `/ready/dependencies` thêm feed switching và lookup participants bằng khóa riêng.

Kiểm tra (cần `NAPAS_TEST_DATABASE_URL` trỏ tới PostgreSQL dành riêng cho kiểm thử; test tạo database tạm):

```bash
cd services/settlement && uv run --locked python -m unittest discover -s tests
uv run --locked --directory services/switching python tests/integration_local.py --signed   # 6 tiến trình HTTP thật
```

Docker: container `settlement` trong deployment NAPAS; `auto-cutoff` chỉ chạy khi `NAPAS_AUTO_CLEARING=1 deploy/up.sh`,
`auto-settle` chỉ chạy khi `NAPAS_AUTO_SETTLEMENT=1 deploy/up.sh` (chu kỳ `NAPAS_AUTO_SETTLE_INTERVAL`, mặc định 30 giây trong compose)
(xem [Docker local](../../../handbook/docker-local.md)). Kubernetes: Deployment `settlement-autosettle` mặc định 0 bản
(xem [Kubernetes và nginx](../../../handbook/kubernetes-nginx.md#autoscale-và-chịu-lỗi)).
