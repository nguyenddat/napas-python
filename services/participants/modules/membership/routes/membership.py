from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from core.idempotency import Idempotency, respond
from core.security import require_admin

from ..schemas.membership import (
    ApplicationCreate,
    ApplicationResult,
    ApplicationStatus,
    Approval,
    ApprovalResult,
    ParticipantCode,
    ParticipantResult,
    ParticipantStatus,
    ReviewDecision,
    StatusChange,
    StatusEventResult,
)
from ..services import membership

router = APIRouter(prefix="/v1", tags=["membership"], dependencies=[Depends(require_admin)])
type Admin = Annotated[str, Depends(require_admin)]
type Limit = Annotated[int, Query(ge=1, le=100)]
type Offset = Annotated[int, Query(ge=0)]


@router.post("/membership-applications", response_model=ApplicationResult, status_code=201)
def submit_application(data: ApplicationCreate, actor: Admin, response: Response, idempotency: Idempotency) -> ApplicationResult:
    # 1. Tiếp nhận hồ sơ hợp lệ từ quản trị viên đã xác thực, kèm Idempotency-Key bắt buộc.
    # 2. Ghi hồ sơ chờ duyệt và trả kết quả sau commit; gửi lại cùng khóa nhận lại đúng hồ sơ đó.
    return respond(response, membership.submit_application(data, actor, idempotency.bind("participants:application-submit", actor)))


@router.get("/membership-applications", response_model=list[ApplicationResult])
def list_applications(status: ApplicationStatus | None = None, limit: Limit = 50, offset: Offset = 0) -> list[ApplicationResult]:
    return membership.list_applications(status, limit, offset)


@router.get("/membership-applications/{identifier}", response_model=ApplicationResult)
def get_application(identifier: UUID) -> ApplicationResult:
    return membership.get_application(identifier)


@router.post("/membership-applications/{identifier}/approve", response_model=ApprovalResult, status_code=201)
def approve_application(identifier: UUID, data: Approval, actor: Admin, response: Response, idempotency: Idempotency) -> ApprovalResult:
    result = respond(response, membership.approve_application(identifier, data, actor, idempotency.bind("participants:application-approve", actor)))
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/membership-applications/{identifier}/reject", response_model=ApplicationResult)
def reject_application(identifier: UUID, data: ReviewDecision, actor: Admin, response: Response, idempotency: Idempotency) -> ApplicationResult:
    return respond(response, membership.reject_application(identifier, data, actor, idempotency.bind("participants:application-reject", actor)))


@router.get("/participants", response_model=list[ParticipantResult])
def list_participants(status: ParticipantStatus | None = None, limit: Limit = 50, offset: Offset = 0) -> list[ParticipantResult]:
    return membership.list_participants(status, limit, offset)


@router.get("/participants/{code}", response_model=ParticipantResult)
def get_participant(code: ParticipantCode) -> ParticipantResult:
    return membership.get_participant(code)


@router.patch("/participants/{code}/status", response_model=ParticipantResult)
def change_status(code: ParticipantCode, data: StatusChange, actor: Admin, response: Response, idempotency: Idempotency) -> ParticipantResult:
    return respond(response, membership.change_status(code, data, actor, idempotency.bind("participants:status-change", actor)))


@router.get("/participants/{code}/history", response_model=list[StatusEventResult])
def get_history(code: ParticipantCode, limit: Limit = 50, offset: Offset = 0) -> list[StatusEventResult]:
    return membership.get_history(code, limit, offset)
