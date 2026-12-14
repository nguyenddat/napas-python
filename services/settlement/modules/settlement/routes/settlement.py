from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from core.security import require_operator

from ..schemas.settlement import FundingCreate
from ..services import settlement

router = APIRouter(prefix="/v1", dependencies=[Depends(require_operator)], tags=["local-settlement"])
type Limit = Annotated[int, Query(ge=1, le=100)]
type Offset = Annotated[int, Query(ge=0)]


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
