from uuid import UUID

from ..exceptions import failure
from ..models.payments import ClearingBatch, Funding, LedgerEntry
from ..repositories.payments import transaction
from ..repositories.settlement import SettlementRepository
from ..schemas.payments import BatchCreate, FundingCreate
from .clients import require_active

BALANCE_LIMIT = 9_000_000_000_000_000


def batch_result(repository: SettlementRepository, batch: ClearingBatch) -> dict:
    payments = repository.batch_payments(batch.id)
    return {
        "id": str(batch.id),
        "request_id": str(batch.request_id),
        "business_date": batch.business_date.isoformat(),
        "currency": "VND",
        "state": batch.state,
        "positions": batch.positions,
        "payment_ids": [str(payment.id) for payment in payments],
        "transaction_count": len(payments),
        "gross_amount": sum(payment.amount for payment in payments),
        "settlement_reference": batch.settlement_reference,
        "mode": "LOCAL_DEMO",
    }


def create_batch(data: BatchCreate) -> dict:
    # 1. Khóa tập giao dịch đủ điều kiện; một nghĩa vụ chỉ vào một kỳ, tối đa 1000 lệnh mỗi lần chốt local.
    with transaction(write=True) as session:
        repository = SettlementRepository(session)
        existing = repository.find_batch(data.request_id)
        if existing:
            if existing.business_date != data.business_date:
                raise failure(409, "BATCH_IDEMPOTENCY_CONFLICT", "Mã yêu cầu kỳ đã có với ngày nghiệp vụ khác.")
            return batch_result(repository, existing)
        payments = repository.eligible()
        if not payments:
            raise failure(409, "NO_ELIGIBLE_PAYMENTS", "Không có giao dịch đủ điều kiện bù trừ.")

        # 2. Tính vị thế nguyên VND và kiểm tra tổng bằng không trước khi gắn giao dịch vào kỳ.
        positions: dict[str, int] = {}
        for payment in payments:
            positions[payment.source_bank] = positions.get(payment.source_bank, 0) - payment.amount
            positions[payment.destination_bank] = positions.get(payment.destination_bank, 0) + payment.amount
        if sum(positions.values()) != 0 or any(abs(value) > BALANCE_LIMIT for value in positions.values()):
            raise failure(409, "NETTING_INVARIANT_FAILED", "Vị thế không cân bằng hoặc vượt giới hạn local.")
        batch = repository.add(ClearingBatch(request_id=data.request_id, business_date=data.business_date, positions=positions))
        for payment in payments:
            payment.batch_id = batch.id
        session.flush()
        return batch_result(repository, batch)


def get_batch(identifier: UUID) -> dict:
    with transaction() as session:
        repository = SettlementRepository(session)
        return batch_result(repository, repository.get_batch(identifier))


def list_batches(limit: int, offset: int) -> list[dict]:
    with transaction() as session:
        repository = SettlementRepository(session)
        return [batch_result(repository, batch) for batch in repository.batches(limit, offset)]


def settle(identifier: UUID) -> dict:
    # 1. Kiểm tra nghĩa vụ và nguồn tiền trong cùng khóa ghi; đây là sổ quyết toán giả lập, không gửi RTGS.
    with transaction(write=True) as session:
        repository = SettlementRepository(session)
        batch = repository.get_batch(identifier)
        if batch.state == "SETTLED_LOCAL":
            return batch_result(repository, batch)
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
        return batch_result(repository, batch)


def fund(data: FundingCreate) -> dict:
    # 1. Kiểm tra thành viên trước khi nạp tiền giả; retry đã có không phụ thuộc upstream.
    with transaction() as session:
        existing = SettlementRepository(session).find_funding(data.request_id)
        if existing:
            if (existing.bank, existing.amount) != (data.bank, data.amount):
                raise failure(409, "FUNDING_IDEMPOTENCY_CONFLICT", "Mã nạp tiền đã dùng với nội dung khác.")
            return {"id": str(existing.id), **data.model_dump(mode="json"), "mode": "LOCAL_DEMO"}
    require_active(data.bank)

    # 2. Khóa ghi, chống trùng, ghi tài khoản và đối ứng nguồn giả $FUNDING trong cùng transaction.
    with transaction(write=True) as session:
        repository = SettlementRepository(session)
        existing = repository.find_funding(data.request_id)
        if existing:
            if (existing.bank, existing.amount) != (data.bank, data.amount):
                raise failure(409, "FUNDING_IDEMPOTENCY_CONFLICT", "Mã nạp tiền đã dùng với nội dung khác.")
            return {"id": str(existing.id), **data.model_dump(mode="json"), "mode": "LOCAL_DEMO"}
        account = repository.account(data.bank)
        if account.balance + data.amount > BALANCE_LIMIT:
            raise failure(409, "BALANCE_LIMIT_EXCEEDED", "Vượt giới hạn số dư local.")
        funding = repository.add(Funding(request_id=data.request_id, bank=data.bank, amount=data.amount))
        account.balance += data.amount
        reference = "funding:" + str(funding.id)
        repository.add(LedgerEntry(reference=reference, bank=data.bank, amount=data.amount))
        repository.add(LedgerEntry(reference=reference, bank="$FUNDING", amount=-data.amount))
        return {"id": str(funding.id), **data.model_dump(mode="json"), "mode": "LOCAL_DEMO"}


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
        repository = SettlementRepository(session)
        fundings, batches, entries, accounts = repository.reconciliation_data()
        expected: dict[tuple[str, str], int] = {}
        issues = []
        for funding in fundings:
            reference = "funding:" + str(funding.id)
            expected[reference, funding.bank] = funding.amount
            expected[reference, "$FUNDING"] = -funding.amount
        for batch in batches:
            positions: dict[str, int] = {}
            for payment in repository.batch_payments(batch.id):
                positions[payment.source_bank] = positions.get(payment.source_bank, 0) - payment.amount
                positions[payment.destination_bank] = positions.get(payment.destination_bank, 0) + payment.amount
            if positions != batch.positions:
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
