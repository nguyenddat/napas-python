from uuid import UUID

from fastapi import APIRouter, Depends, Response

from core.idempotency import Idempotency, respond
from core.security import require_internal

from ..schemas.handoffs import HandoffResult
from ..services import handoffs

# Khóa nội bộ X-Internal-Key chỉ cấp cho worker switching nên bên gọi đã xác thực là một định danh thành phần.
PRINCIPAL = "switching.worker"
router = APIRouter(prefix="/v1/gateway/handoffs", tags=["internal-handoff"], dependencies=[Depends(require_internal)])


@router.post("/claim")
def claim(response: Response, idempotency: Idempotency) -> dict | None:
    return respond(response, handoffs.claim(idempotency.bind("gateway:handoff-claim", PRINCIPAL)))


@router.get("/{receipt_id}")
def get(receipt_id: UUID) -> dict:
    return handoffs.get(receipt_id)


@router.post("/{receipt_id}/result")
def finish(receipt_id: UUID, data: HandoffResult, response: Response, idempotency: Idempotency) -> dict:
    return respond(response, handoffs.finish(receipt_id, data, idempotency.bind("gateway:handoff-result", PRINCIPAL)))


@router.post("/{receipt_id}/retry")
def retry(receipt_id: UUID, response: Response, idempotency: Idempotency) -> dict:
    return respond(response, handoffs.retry(receipt_id, idempotency.bind("gateway:handoff-retry", PRINCIPAL)))
