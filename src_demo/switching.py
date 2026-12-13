import json
from hashlib import sha256
from secrets import compare_digest
from typing import Annotated, Literal
from uuid import UUID

import banking
from config import get_settings
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from store import connect

router = APIRouter(prefix="/internal/switch", tags=["local-demo"])


def require_switch(x_switch_key: Annotated[str | None, Header(max_length=512)] = None) -> None:
    key = get_settings().switch_key
    if key is None:
        raise HTTPException(503, "Chưa cấu hình khóa switching của demo.")
    if x_switch_key is None or not compare_digest(x_switch_key.encode(), key.get_secret_value().encode()):
        raise HTTPException(401, "Khóa switching không hợp lệ.")


class Execution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payment_id: UUID
    message_id: str = Field(min_length=1, max_length=35)
    source_bank: str = Field(min_length=1, max_length=64)
    source_number: str = Field(min_length=1, max_length=34)
    destination_bank: str = Field(min_length=1, max_length=64)
    destination_number: str = Field(min_length=1, max_length=34)
    amount: StrictInt = Field(gt=0, le=999_999_999_999)
    currency: Literal["VND"]
    memo: str = Field(max_length=140)


@router.get("/ready", dependencies=[Depends(require_switch)])
def ready() -> dict:
    with connect() as connection:
        connection.execute("SELECT payment_id FROM switch_executions LIMIT 0")
        connection.execute("SELECT id FROM accounts LIMIT 0")
        connection.execute("SELECT id FROM transfers LIMIT 0")
    return {"ready": True, "mode": "LOCAL_DEMO"}


@router.post("/executions", dependencies=[Depends(require_switch)])
def execute(data: Execution) -> dict:
    # 1. Khóa ghi và nhận diện cùng lệnh; chỉ thực hiện trên kho tiền giả của ngân hàng demo.
    fingerprint = sha256(json.dumps(data.model_dump(mode="json"), sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    with connect(write=True) as connection:
        existing = connection.execute(
            "SELECT * FROM switch_executions WHERE payment_id=? OR message_id=?", (str(data.payment_id), data.message_id)
        ).fetchone()
        if existing:
            if existing["fingerprint"] != fingerprint:
                raise HTTPException(409, "Lệnh đã có với nội dung hoặc payment_id khác.")
            return {key: existing[key] for key in ["payment_id", "message_id", "status", "reference", "reason"]}
        rows = connection.execute(banking.TRANSFER_QUERY + "WHERE t.message_id=?", (data.message_id,)).fetchall()
        if len(rows) != 1:
            raise HTTPException(409, "Không xác định duy nhất lệnh đã giữ tiền; cần đối soát.")
        transfer = rows[0]
        for field in ["source_bank", "source_number", "destination_bank", "destination_number", "amount", "memo"]:
            if transfer[field] != getattr(data, field):
                raise HTTPException(409, "Nội dung không khớp lệnh gốc của ngân hàng; cần đối soát.")
        if transfer["status"] not in {"RECEIVED", "UNKNOWN", "SUBMITTING"}:
            raise HTTPException(409, "Lệnh gốc không ở trạng thái cho phép xử lý.")

        # 2. Kiểm tra tiền và giữ chỗ của lệnh khác trước khi ghi nợ/ghi có nguyên tử.
        balance = connection.execute("SELECT balance FROM accounts WHERE id=?", (transfer["account_id"],)).fetchone()[0]
        held = connection.execute(
            f"SELECT COALESCE(SUM(t.amount),0) FROM transfers t WHERE t.account_id=? AND t.status IN ({banking.HELD}) "
            f"AND {banking.UNEXECUTED} AND t.id<>?",
            (transfer["account_id"], transfer["id"]),
        ).fetchone()[0]
        destination_balance = connection.execute("SELECT balance FROM accounts WHERE id=?", (transfer["destination_id"],)).fetchone()[0]
        accepted = balance - held >= data.amount and destination_balance + data.amount <= 9_000_000_000_000_000
        status, reason = ("ACCEPTED", "POSTED_LOCAL") if accepted else ("REJECTED", "INSUFFICIENT_FUNDS_OR_LIMIT")
        if accepted:
            connection.execute("UPDATE accounts SET balance=balance-? WHERE id=?", (data.amount, transfer["account_id"]))
            connection.execute("UPDATE accounts SET balance=balance+? WHERE id=?", (data.amount, transfer["destination_id"]))

        # 3. Lưu bằng chứng cùng transaction; retry không tạo thêm tác động tài chính.
        connection.execute(
            "INSERT INTO switch_executions VALUES (?, ?, ?, ?, ?, ?)",
            (str(data.payment_id), data.message_id, fingerprint, status, transfer["id"], reason),
        )
        return {"payment_id": str(data.payment_id), "message_id": data.message_id, "status": status, "reference": transfer["id"], "reason": reason}
