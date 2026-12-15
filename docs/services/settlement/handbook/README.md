# Settlement — bù trừ và quyết toán local

**Đã triển khai, 13/12/2026:** service riêng `napas-settlement` (cổng 8003), tách khỏi switching theo quyết định của người dùng.
Sở hữu luồng 3 (bù trừ) và luồng 4 (quyết toán); không import code service khác, giao tiếp qua HTTP.

| Module | Trách nhiệm | Luồng |
| --- | --- | --- |
| [clearing](modules/clearing/README.md) | Kéo feed giao dịch ACCEPTED từ switching, chốt phiên, nghĩa vụ từng ngân hàng, chuyển kỳ, báo cáo thành viên | 3 |
| [settlement](modules/settlement/README.md) | Tài khoản quyết toán giả, nạp tiền giả, `settle-local` theo FIFO, lịch sử lần thử, worker tự động opt-in, sổ và đối soát | 4 (đã duyệt gate 15/12/2026) |

- [Setup, cấu hình và kiểm tra](setup.md).
- [Luồng API quyết toán](modules/settlement/api-quyet-toan.md) và [dữ liệu module settlement](modules/settlement/du-lieu.md)
  (cập nhật 15/12/2026: FIFO bắt buộc, bảng `settlement_attempts`, `settlement_worker.py`).
- Tham khảo cách chia service: repo `iamkanishka/payment-switch` có `go-settlement` riêng, nhận sự kiện sau khi giao dịch thành công
  và chốt theo lịch; dự án này dùng feed HTTP kéo theo con trỏ thay cho Kafka vì quy ước không tự thêm hạ tầng.

Kết nối:

- Switching → settlement: không gọi. Settlement kéo `GET /internal/clearing-feed` của switching bằng khóa riêng (`X-Settlement-Key`).
- Operator: frontend proxy `/api/operator/clearing/*` và `/api/operator/settlement/*` sang settlement; settlement xác minh cookie
  phiên operator bằng `GET /v1/operator/me` của switching (phiên vẫn do switching cấp, không đọc bảng phiên của switching).
- Gateway → settlement: trạng thái bù trừ của payment và báo cáo thành viên, khóa `X-Gateway-Key`.
- Settlement → participants: lookup chỉ đọc khi nạp tiền giả, khóa `X-Settlement-Key`.

Tiến trình nền opt-in: `cutoff_worker.py` (chốt phiên tự động) và `settlement_worker.py` (quyết toán tự động theo FIFO);
cả hai gọi service trong tiến trình, cùng database, không qua HTTP.

`CLEARED` chỉ là kết quả bù trừ; `SETTLED_LOCAL` chỉ xác nhận sổ giả local. Không có RTGS, finality pháp lý, lịch nghỉ hay hạn mức nghĩa vụ.
