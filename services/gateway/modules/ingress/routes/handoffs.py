from uuid import UUID

from fastapi import APIRouter, Depends

from core.security import require_internal

from ..schemas.handoffs import HandoffResult
from ..services import handoffs

router = APIRouter(prefix="/v1/gateway/handoffs", tags=["internal-handoff"], dependencies=[Depends(require_internal)])


@router.post("/claim")
def claim() -> dict | None:
    return handoffs.claim()


@router.get("/{receipt_id}")
def get(receipt_id: UUID) -> dict:
    return handoffs.get(receipt_id)


@router.post("/{receipt_id}/result")
def finish(receipt_id: UUID, data: HandoffResult) -> dict:
    return handoffs.finish(receipt_id, data)


@router.post("/{receipt_id}/retry")
def retry(receipt_id: UUID) -> dict:
    return handoffs.retry(receipt_id)
