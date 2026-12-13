from fastapi import APIRouter, Depends, Response

from core.security import require_gateway_lookup

from ..schemas.membership import ParticipantCode, ParticipantLookupResult
from ..services.membership import lookup_participant

router = APIRouter(prefix="/internal/v1/participants", tags=["internal-lookup"], dependencies=[Depends(require_gateway_lookup)])


@router.get("/{code}", response_model=ParticipantLookupResult)
def get_participant_lookup(code: ParticipantCode, response: Response) -> ParticipantLookupResult:
    response.headers["Cache-Control"] = "no-store"
    return lookup_participant(code)
