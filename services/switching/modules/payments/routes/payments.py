from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from core.security import require_admin, require_gateway

from ..schemas.payments import BatchCreate, FundingCreate, PaymentResult, ProcessReceipt
from ..services import payments, settlement

router = APIRouter(prefix="/v1", dependencies=[Depends(require_admin)], tags=["local-payments"])
internal_router = APIRouter(prefix="/internal/payments", dependencies=[Depends(require_gateway)], tags=["internal-payments"])
type Limit = Annotated[int, Query(ge=1, le=100)]
type Offset = Annotated[int, Query(ge=0)]


@internal_router.get("/receipts/{receipt_id}", response_model=PaymentResult)
def payment_by_receipt(receipt_id: UUID) -> PaymentResult:
    return payments.get_by_receipt(receipt_id)


@router.post("/payments", response_model=PaymentResult)
def process_receipt(data: ProcessReceipt) -> PaymentResult:
    return payments.process(data)


@router.get("/payments", response_model=list[PaymentResult])
def list_payments(limit: Limit = 50, offset: Offset = 0) -> list[PaymentResult]:
    return payments.list_payments(limit, offset)


@router.get("/payments/{identifier}", response_model=PaymentResult)
def get_payment(identifier: UUID) -> PaymentResult:
    return payments.get(identifier)


@router.post("/payments/{identifier}/reconcile", response_model=PaymentResult)
def reconcile_payment(identifier: UUID) -> PaymentResult:
    return payments.dispatch(identifier)


@router.post("/clearing/batches")
def create_batch(data: BatchCreate) -> dict:
    return settlement.create_batch(data)


@router.get("/clearing/batches")
def list_batches(limit: Limit = 50, offset: Offset = 0) -> list[dict]:
    return settlement.list_batches(limit, offset)


@router.get("/clearing/batches/{identifier}")
def get_batch(identifier: UUID) -> dict:
    return settlement.get_batch(identifier)


@router.post("/clearing/batches/{identifier}/settle-local")
def settle_batch(identifier: UUID) -> dict:
    return settlement.settle(identifier)


@router.post("/settlement/fundings")
def fund_account(data: FundingCreate) -> dict:
    return settlement.fund(data)


@router.get("/settlement/accounts")
def list_accounts() -> list[dict]:
    return settlement.accounts()


@router.get("/settlement/entries")
def list_entries(limit: Limit = 50, offset: Offset = 0) -> list[dict]:
    return settlement.ledger(limit, offset)


@router.get("/settlement/reconciliation")
def reconcile_ledger() -> dict:
    return settlement.reconcile_ledger()
