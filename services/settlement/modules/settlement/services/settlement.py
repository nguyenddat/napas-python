from collections import Counter
from uuid import UUID

from modules.clearing.models.clearing import ClearingBatch
from modules.clearing.repositories.clearing import ClearingRepository
from modules.clearing.services.cutoff import BALANCE_LIMIT, batch_result, summarize
from services.settlement.common.http_errors import failure
from services.settlement.common.transactions import transaction

from ..models.settlement import Funding, LedgerEntry, SettlementAttempt
from ..repositories.settlement import SettlementRepository
from ..schemas.settlement import FundingRequest
from .participants import require_active

REJECTIONS = {
    "NETTING_INVARIANT_FAILED": "Vị thế kỳ không cân bằng; kỳ vẫn CLEARED.",
    "SETTLEMENT_FUNDS_UNAVAILABLE": "Nguồn quyết toán local không đủ; kỳ vẫn CLEARED, bổ sung nguồn rồi thử lại.",
    "SETTLEMENT_BALANCE_LIMIT_EXCEEDED": "Số dư sau quyết toán vượt giới hạn local; kỳ vẫn CLEARED.",
}


def queue_entry(batch: ClearingBatch) -> dict:
    return {
        "id": str(batch.id),
        "business_date": batch.business_date.isoformat(),
        "cycle_number": batch.cycle_number,
        "cutoff_at": batch.cutoff_at.isoformat(),
        "transaction_count": batch.transaction_count,
        "gross_amount": batch.gross_amount,
        "positions": batch.positions,
    }


def attempt_result(attempt: SettlementAttempt) -> dict:
    return {
        "id": str(attempt.id),
        "batch_id": str(attempt.batch_id),
        "trigger": attempt.trigger,
        "outcome": attempt.outcome,
        "reason": attempt.reason,
        "shortfalls": attempt.shortfalls or [],
        "actor": attempt.created_by,
        "attempted_at": attempt.created_at.isoformat(),
    }


def check_funds(positions: dict[str, int], balances: dict[str, int]) -> tuple[str | None, list[dict]]:
    # Thiếu hụt của từng thành viên phải trả ròng: số phải trả, số dư hiện có và phần còn thiếu.
    if sum(positions.values()) != 0:
        return "NETTING_INVARIANT_FAILED", []
    shortfalls = [
        {"bank": bank, "required": -position, "available": balances[bank], "shortfall": -(balances[bank] + position)}
        for bank, position in sorted(positions.items())
        if balances[bank] + position < 0
    ]
    if shortfalls:
        return "SETTLEMENT_FUNDS_UNAVAILABLE", shortfalls
    if any(balances[bank] + position > BALANCE_LIMIT for bank, position in positions.items()):
        return "SETTLEMENT_BALANCE_LIMIT_EXCEEDED", []
    return None, []


def settle(identifier: UUID, actor: str, trigger: str = "MANUAL") -> dict:
    # 1. Khóa ghi chung settlement; kỳ đã quyết toán trả lại kết quả cũ cho retry, khóa mới hoặc worker chạy song song.
    with transaction(write=True) as session:
        clearing = ClearingRepository(session)
        repository = SettlementRepository(session)
        batch = clearing.get_batch(identifier)
        if batch.state == "SETTLED_LOCAL":
            return batch_result(batch)

        # 2. FIFO: chỉ kỳ CLEARED cũ nhất được quyết toán; kỳ sau phải chờ và không ghi lần thử.
        head = clearing.settlement_queue(1)[0]
        if head.id != batch.id:
            raise failure(409, "SETTLEMENT_ORDER_BLOCKED", "Phải quyết toán kỳ CLEARED cũ hơn trước.", blocking_batch=queue_entry(head))

        # 3. Kiểm tra bất biến và nguồn của mọi thành viên trên số dư đang khóa ghi; chưa có tài khoản tính là số dư 0.
        reason, shortfalls = check_funds(batch.positions, repository.balances(list(batch.positions)))
        if reason is None:
            # 4. Ghi sổ cân bằng, lần thử SETTLED và xác nhận local cùng commit; retry không ghi sổ lần hai.
            reference = "batch:" + str(batch.id)
            for bank, position in batch.positions.items():
                account = repository.account(bank)
                account.balance += position
                account.updated_by = actor
                if position:
                    repository.add(LedgerEntry(reference=reference, bank=bank, amount=position, created_by=actor))
            repository.add(SettlementAttempt(batch_id=batch.id, trigger=trigger, outcome="SETTLED", created_by=actor))
            batch.state = "SETTLED_LOCAL"
            batch.settlement_reference = reference
            batch.updated_by = actor
            session.flush()
            return batch_result(batch)

        # 5. Ghi lần thử bị từ chối; worker không ghi lặp khi lý do và thiếu hụt không đổi so với lần thử trước.
        attempt = repository.latest_attempt(batch.id)
        if trigger != "AUTO" or attempt is None or (attempt.reason, attempt.shortfalls or []) != (reason, shortfalls):
            rejected = SettlementAttempt(batch_id=batch.id, trigger=trigger, outcome="REJECTED", reason=reason, shortfalls=shortfalls or None)
            rejected.created_by = actor
            attempt = repository.add(rejected)
        rejection = failure(409, reason, REJECTIONS[reason], batch_id=str(batch.id), attempt_id=str(attempt.id), shortfalls=shortfalls)

    # 6. Trả lỗi sau commit để lịch sử lần thử không bị rollback; kỳ vẫn CLEARED, số dư không đổi.
    raise rejection


def next_in_queue() -> UUID | None:
    with transaction() as session:
        head = ClearingRepository(session).settlement_queue(1)
        return head[0].id if head else None


def queue(limit: int) -> dict:
    # 1. Đọc một snapshot: các kỳ đang chờ theo FIFO và lần thử gần nhất của kỳ đứng đầu.
    with transaction() as session:
        clearing = ClearingRepository(session)
        batches = clearing.settlement_queue(limit)
        latest = SettlementRepository(session).latest_attempt(batches[0].id) if batches else None
        return {
            "size": clearing.settlement_queue_size(),
            "batches": [queue_entry(batch) for batch in batches],
            "head_last_attempt": attempt_result(latest) if latest else None,
            "mode": "LOCAL_DEMO",
        }


def attempts(batch_id: UUID | None, limit: int, offset: int) -> list[dict]:
    with transaction() as session:
        return [attempt_result(attempt) for attempt in SettlementRepository(session).attempts(batch_id, limit, offset)]


def fund(data: FundingRequest, actor: str) -> dict:
    # 1. Kiểm tra thành viên trước khi nạp tiền giả; retry đã có không phụ thuộc upstream.
    with transaction() as session:
        existing = SettlementRepository(session).find_funding(data.request_id)
        if existing:
            if (existing.bank, existing.amount) != (data.bank, data.amount):
                raise failure(409, "FUNDING_IDEMPOTENCY_CONFLICT", "Mã nạp tiền đã dùng với nội dung khác.")
            return funding_result(existing.id, data)
    require_active(data.bank)

    # 2. Khóa ghi, chống trùng, ghi tài khoản và đối ứng nguồn giả $FUNDING trong cùng transaction.
    with transaction(write=True) as session:
        repository = SettlementRepository(session)
        existing = repository.find_funding(data.request_id)
        if existing:
            if (existing.bank, existing.amount) != (data.bank, data.amount):
                raise failure(409, "FUNDING_IDEMPOTENCY_CONFLICT", "Mã nạp tiền đã dùng với nội dung khác.")
            return funding_result(existing.id, data)
        account = repository.account(data.bank)
        if account.balance + data.amount > BALANCE_LIMIT:
            raise failure(409, "BALANCE_LIMIT_EXCEEDED", "Vượt giới hạn số dư local.")
        funding = repository.add(Funding(request_id=data.request_id, bank=data.bank, amount=data.amount, created_by=actor))
        account.balance += data.amount
        account.updated_by = actor
        reference = "funding:" + str(funding.id)
        repository.add(LedgerEntry(reference=reference, bank=data.bank, amount=data.amount, created_by=actor))
        repository.add(LedgerEntry(reference=reference, bank="$FUNDING", amount=-data.amount, created_by=actor))
        return funding_result(funding.id, data)


def funding_result(identifier: UUID, data: FundingRequest) -> dict:
    return {"id": str(identifier), **data.model_dump(mode="json"), "mode": "LOCAL_DEMO"}


def accounts() -> list[dict]:
    with transaction() as session:
        return [
            {"bank": account.bank, "balance": account.balance, "currency": "VND", "mode": "LOCAL_DEMO"}
            for account in SettlementRepository(session).accounts()
        ]


def ledger(limit: int, offset: int) -> list[dict]:
    with transaction() as session:
        return [
            {"id": str(entry.id), "reference": entry.reference, "bank": entry.bank, "amount": entry.amount, "currency": "VND"}
            for entry in SettlementRepository(session).entries(limit, offset)
        ]


def reconcile_ledger() -> dict:
    # 1. Đọc một snapshot local; tái dựng bút toán từ nạp tiền và kỳ đã quyết toán, không tự sửa sai lệch.
    with transaction() as session:
        clearing = ClearingRepository(session)
        fundings, entries, accounts, attempts = SettlementRepository(session).reconciliation_data()
        batches = clearing.batches(1_000_000, 0)
        expected: dict[tuple[str, str], int] = {}
        issues = []
        for funding in fundings:
            reference = "funding:" + str(funding.id)
            expected[reference, funding.bank] = funding.amount
            expected[reference, "$FUNDING"] = -funding.amount
        for batch in batches:
            positions, obligations, gross = summarize(clearing.batch_items(batch.id))
            if positions != batch.positions or obligations != batch.obligations or gross != batch.gross_amount:
                issues.append("BATCH_POSITION_MISMATCH:" + str(batch.id))
            if batch.state == "SETTLED_LOCAL":
                reference = "batch:" + str(batch.id)
                for bank, amount in positions.items():
                    if amount:
                        expected[reference, bank] = amount
        actual = {(entry.reference, entry.bank): entry.amount for entry in entries}
        if actual != expected:
            issues.append("LEDGER_ENTRIES_MISMATCH")

        # 2. Đối chiếu sổ với số dư từng thành viên; đối ứng nguồn giả không phải tài khoản quyết toán thành viên.
        balances: dict[str, int] = {}
        for (_, bank), amount in actual.items():
            if bank != "$FUNDING":
                balances[bank] = balances.get(bank, 0) + amount
        recorded = {account.bank: account.balance for account in accounts}
        if any(recorded.get(bank, 0) != balances.get(bank, 0) for bank in recorded.keys() | balances.keys()):
            issues.append("ACCOUNT_BALANCE_MISMATCH")

        # 3. Mỗi kỳ SETTLED_LOCAL có đúng một lần thử SETTLED, kỳ CLEARED không có; kỳ quyết toán sau revision .16 không vượt kỳ CLEARED cũ hơn.
        settled = Counter(attempt.batch_id for attempt in attempts if attempt.outcome == "SETTLED")
        for batch in batches:
            if settled[batch.id] != (batch.state == "SETTLED_LOCAL"):
                issues.append("SETTLEMENT_ATTEMPT_MISMATCH:" + str(batch.id))
        order = {batch.id: (batch.business_date, batch.cycle_number) for batch in batches}
        oldest_cleared = min((order[batch.id] for batch in batches if batch.state == "CLEARED"), default=None)
        for attempt in attempts:
            if attempt.outcome == "SETTLED" and attempt.trigger != "LEGACY" and oldest_cleared and order[attempt.batch_id] > oldest_cleared:
                issues.append("SETTLEMENT_ORDER_VIOLATION:" + str(attempt.batch_id))
        return {
            "balanced": not issues,
            "issues": issues,
            "checked_entries": len(entries),
            "checked_accounts": len(accounts),
            "checked_attempts": len(attempts),
            "mode": "LOCAL_DEMO",
        }
