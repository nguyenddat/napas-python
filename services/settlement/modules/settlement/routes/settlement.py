from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from core.idempotency import Idempotency, respond, run_staged
from core.security import Operator, require_operator

from ..schemas.settlement import FundingCreate, FundingRequest
from ..services import settlement

# X-Admin-Key và phiên operator (do switching xác minh) cùng là vai trò vận hành local duy nhất;
# phạm vi Idempotency-Key dùng chung vai trò, còn người thao tác cụ thể ghi vào cột audit.
OPERATOR = "settlement.operator"
router = APIRouter(prefix="/v1", dependencies=[Depends(require_operator)], tags=["local-settlement"])
type Limit = Annotated[int, Query(ge=1, le=100)]
type Offset = Annotated[int, Query(ge=0)]


@router.post("/clearing/batches/{identifier}/settle-local")
def settle_batch(identifier: UUID, response: Response, idempotency: Idempotency, actor: Operator) -> dict:
    return respond(response, run_staged(idempotency.bind("settlement:settle-local", OPERATOR), lambda: settlement.settle(identifier, actor)))


@router.post("/settlement/fundings")
def fund_account(data: FundingCreate, response: Response, idempotency: Idempotency, actor: Operator) -> dict:
    # Idempotency-Key đồng thời là mã nạp tiền bền vững: hết hạn lưu giữ 7 ngày vẫn không nạp trùng.
    request = FundingRequest(request_id=UUID(idempotency.key), **data.model_dump())
    return respond(response, run_staged(idempotency.bind("settlement:funding", OPERATOR), lambda: settlement.fund(request, actor)))


@router.get("/settlement/queue")
def settlement_queue(limit: Limit = 20) -> dict:
    return settlement.queue(limit)


@router.get("/settlement/attempts")
def list_attempts(batch_id: UUID | None = None, limit: Limit = 50, offset: Offset = 0) -> list[dict]:
    return settlement.attempts(batch_id, limit, offset)


@router.get("/settlement/accounts")
def list_accounts() -> list[dict]:
    return settlement.accounts()


@router.get("/settlement/entries")
def list_entries(limit: Limit = 50, offset: Offset = 0) -> list[dict]:
    return settlement.ledger(limit, offset)


@router.get("/settlement/reconciliation")
def reconcile_ledger() -> dict:
    return settlement.reconcile_ledger()
