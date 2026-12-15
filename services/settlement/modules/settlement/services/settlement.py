from uuid import UUID

from modules.clearing.repositories.clearing import ClearingRepository
from modules.clearing.services.cutoff import BALANCE_LIMIT, batch_result, summarize
from services.settlement.common.http_errors import failure
from services.settlement.common.transactions import transaction

from ..models.settlement import Funding, LedgerEntry
from ..repositories.settlement import SettlementRepository
from ..schemas.settlement import FundingRequest
from .participants import require_active


def settle(identifier: UUID) -> dict:
    # 1. Kiểm tra nghĩa vụ và nguồn tiền trong cùng khóa ghi; đây là sổ quyết toán giả lập, không gửi RTGS.
    with transaction(write=True) as session:
        clearing = ClearingRepository(session)
        repository = SettlementRepository(session)
        batch = clearing.get_batch(identifier)
        if batch.state == "SETTLED_LOCAL":
            return batch_result(batch)
        if sum(batch.positions.values()) != 0:
            raise failure(409, "NETTING_INVARIANT_FAILED", "Vị thế kỳ không cân bằng.")
        accounts = {bank: repository.account(bank) for bank in batch.positions}
        if any(not 0 <= accounts[bank].balance + position <= BALANCE_LIMIT for bank, position in batch.positions.items()):
            raise failure(409, "SETTLEMENT_FUNDS_UNAVAILABLE", "Nguồn quyết toán local không đủ hoặc vượt giới hạn; kỳ vẫn CLEARED.")

        # 2. Ghi sổ cân bằng và xác nhận local cùng commit; retry không ghi sổ lần hai.
        reference = "batch:" + str(batch.id)
        for bank, position in batch.positions.items():
            accounts[bank].balance += position
            if position:
                repository.add(LedgerEntry(reference=reference, bank=bank, amount=position))
        batch.state = "SETTLED_LOCAL"
        batch.settlement_reference = reference
        session.flush()
        return batch_result(batch)


def fund(data: FundingRequest) -> dict:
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
        funding = repository.add(Funding(request_id=data.request_id, bank=data.bank, amount=data.amount))
        account.balance += data.amount
        reference = "funding:" + str(funding.id)
        repository.add(LedgerEntry(reference=reference, bank=data.bank, amount=data.amount))
        repository.add(LedgerEntry(reference=reference, bank="$FUNDING", amount=-data.amount))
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
        fundings, entries, accounts = SettlementRepository(session).reconciliation_data()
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
        return {"balanced": not issues, "issues": issues, "checked_entries": len(entries), "checked_accounts": len(accounts), "mode": "LOCAL_DEMO"}
