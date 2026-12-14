from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query

from core.security import require_gateway, require_operator

from ..schemas.clearing import CutoffRequest
from ..services import cutoff, reports

router = APIRouter(prefix="/v1/clearing", dependencies=[Depends(require_operator)], tags=["local-clearing"])
internal_router = APIRouter(prefix="/internal", dependencies=[Depends(require_gateway)], tags=["internal-clearing"])
type Limit = Annotated[int, Query(ge=1, le=100)]
type Offset = Annotated[int, Query(ge=0)]
type Bank = Annotated[str, Path(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]


@router.post("/batches")
def create_batch(data: CutoffRequest) -> dict:
    return cutoff.create_batch(data)


@router.get("/batches")
def list_batches(limit: Limit = 50, offset: Offset = 0) -> list[dict]:
    return cutoff.list_batches(limit, offset)


@router.get("/batches/{identifier}")
def get_batch(identifier: UUID) -> dict:
    return cutoff.get_batch(identifier)


@router.get("/payments/{payment_id}")
def payment_state(payment_id: UUID) -> dict:
    return cutoff.payment_state(payment_id)


@internal_router.get("/payments/{payment_id}/clearing")
def internal_payment_state(payment_id: UUID) -> dict:
    return cutoff.payment_state(payment_id)


@internal_router.get("/members/{bank}/clearing-batches")
def member_batches(bank: Bank, limit: Annotated[int, Query(ge=1, le=20)] = 20, offset: Offset = 0) -> list[dict]:
    return reports.member_batches(bank, limit, offset)


@internal_router.get("/members/{bank}/clearing-batches/{identifier}")
def member_batch(bank: Bank, identifier: UUID) -> dict:
    return reports.member_batch(bank, identifier)
