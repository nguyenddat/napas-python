from datetime import UTC, datetime
from uuid import uuid4

import gateway
from fastapi import HTTPException
from store import connect

HELD = "'SUBMITTING','RECEIVED','UNKNOWN'"
UNEXECUTED = "NOT EXISTS (SELECT 1 FROM switch_executions e WHERE e.message_id=t.message_id)"
TRANSFER_QUERY = (
    "SELECT t.*, a.bank source_bank, a.number source_number, u.name sender_name, "
    "d.bank destination_bank, d.number destination_number, r.name recipient_name, "
    "(SELECT e.status FROM switch_executions e WHERE e.message_id=t.message_id) payment_status FROM transfers t "
    "JOIN accounts a ON a.id=t.account_id JOIN users u ON u.id=t.user_id "
    "JOIN accounts d ON d.id=t.destination_id JOIN users r ON r.id=d.user_id "
)


def accounts(user_id: int) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT a.*, COALESCE((SELECT SUM(t.amount) FROM transfers t WHERE t.account_id=a.id "
            f"AND t.status IN ({HELD}) AND {UNEXECUTED}), 0) held FROM accounts a WHERE user_id=?",
            (user_id,),
        ).fetchall()
        return [{**dict(row), "available": row["balance"] - row["held"]} for row in rows]


def transfers(user_id: int) -> list[dict]:
    with connect() as connection:
        return [dict(row) for row in connection.execute(TRANSFER_QUERY + "WHERE t.user_id=? ORDER BY t.created_at DESC LIMIT 100", (user_id,))]


def create_transfer(user: dict, data: dict) -> dict:
    # 1. Khóa ghi SQLite để kiểm tra quyền, chống gửi lặp và giữ tiền nguyên tử.
    with connect(write=True) as connection:
        existing = connection.execute(TRANSFER_QUERY + "WHERE t.user_id=? AND t.request_id=?", (user["id"], data["request_id"])).fetchone()
        if existing:
            for field in ["account_id", "destination_bank", "destination_number", "amount", "memo"]:
                if existing[field] != data[field]:
                    raise HTTPException(409, "Mã yêu cầu đã được dùng với nội dung khác.")
            return dict(existing)
        source = connection.execute(
            "SELECT * FROM accounts WHERE id=? AND user_id=? AND bank=?", (data["account_id"], user["id"], user["bank"])
        ).fetchone()
        if source is None:
            raise HTTPException(404, "Không tìm thấy tài khoản của bạn.")
        if data["destination_bank"] == source["bank"]:
            raise HTTPException(422, "Demo này chỉ nhận chuyển liên ngân hàng.")
        destination = connection.execute(
            "SELECT id FROM accounts WHERE bank=? AND number=?", (data["destination_bank"], data["destination_number"])
        ).fetchone()
        if destination is None:
            raise HTTPException(422, "Không tìm thấy tài khoản nhận trong danh bạ demo.")
        held = connection.execute(
            f"SELECT COALESCE(SUM(t.amount),0) FROM transfers t WHERE t.account_id=? AND t.status IN ({HELD}) AND {UNEXECUTED}",
            (source["id"],),
        ).fetchone()[0]
        if data["amount"] > source["balance"] - held:
            raise HTTPException(409, "Số dư khả dụng không đủ.")

        # 2. Ghi lệnh SUBMITTING và giữ chỗ trước khi gọi gateway; không trừ sổ hoặc ghi có.
        identifier = uuid4().hex
        message_id = "D" + identifier
        connection.execute(
            "INSERT INTO transfers (id, request_id, user_id, account_id, destination_id, amount, memo, status, "
            "message_id, created_at, detail) VALUES (?, ?, ?, ?, ?, ?, ?, 'SUBMITTING', ?, ?, ?)",
            (
                identifier,
                data["request_id"],
                user["id"],
                source["id"],
                destination["id"],
                data["amount"],
                data["memo"],
                message_id,
                datetime.now(UTC).isoformat(),
                "Đang gửi đến NAPAS; tiền được giữ chỗ.",
            ),
        )
        transfer = dict(connection.execute(TRANSFER_QUERY + "WHERE t.id=?", (identifier,)).fetchone())

    # 3. Gửi HTTP phía server ngoài transaction DB, không tự retry khi chưa rõ kết quả.
    status, receipt_id, detail = gateway.submit(transfer)

    # 4. Lưu đúng kết quả tiếp nhận. Lỗi/crash để lại SUBMITTING vẫn giữ tiền an toàn.
    with connect(write=True) as connection:
        connection.execute(
            "UPDATE transfers SET status=?, receipt_id=?, detail=? WHERE id=? AND status='SUBMITTING'", (status, receipt_id, detail, identifier)
        )
        return dict(connection.execute(TRANSFER_QUERY + "WHERE t.id=?", (identifier,)).fetchone())
