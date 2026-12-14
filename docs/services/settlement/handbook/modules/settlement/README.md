# Module settlement (luồng 4 — chờ rà soát)

**Đã có code, chuyển nguyên từ switching ngày 13/12/2026; chưa qua gate luồng 4.** Chỉ đổi nơi sở hữu (service settlement, bảng `settlement_*`),
không đổi hành vi. Rà soát đầy đủ sau khi luồng 3 được duyệt.

| Endpoint (quyền operator) | Hành vi hiện tại |
| --- | --- |
| `POST /v1/settlement/fundings` | `{request_id, bank, amount}`; kiểm tra thành viên ACTIVE qua participants (`X-Settlement-Key`), cộng tài khoản và ghi hai đối ứng ngân hàng/`$FUNDING`; cùng ID khác nội dung 409 |
| `POST /v1/clearing/batches/{id}/settle-local` | Khóa ghi, kiểm tra đủ nguồn mọi ngân hàng, cộng vị thế ròng, ghi sổ `batch:<id>`, kỳ thành `SETTLED_LOCAL`; thiếu nguồn 409 `SETTLEMENT_FUNDS_UNAVAILABLE`, rollback toàn bộ |
| `GET /v1/settlement/accounts`, `GET /v1/settlement/entries` | Số dư và sổ |
| `GET /v1/settlement/reconciliation` | Dựng lại bút toán mong đợi từ nạp tiền và kỳ đã quyết toán, so nghĩa vụ kỳ với item, so số dư; không tự sửa |

Bảng: `settlement_accounts` (bank unique, 0..9e15), `settlement_fundings` (request unique), `settlement_ledger_entries`
(`(reference, bank)` unique, khác 0). Không phải RTGS, không có finality pháp lý; chi tiết dữ liệu chuyển đổi ở [dữ liệu clearing](../clearing/du-lieu.md).
