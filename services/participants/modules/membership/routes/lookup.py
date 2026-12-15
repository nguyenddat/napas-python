from fastapi import APIRouter, Depends, HTTPException, Response

from core.security import require_internal_lookup

from ..schemas.membership import ParticipantCode, ParticipantLookupResult
from ..services.membership import active_directory, lookup_participant

router = APIRouter(prefix="/internal/v1/participants", tags=["internal-lookup"], dependencies=[Depends(require_internal_lookup)])


@router.get("")
def directory(response: Response, caller: str = Depends(require_internal_lookup)) -> dict[str, str]:
    if caller != "switching":
        raise HTTPException(403, "Chỉ switching được đọc danh bạ.")
    response.headers["Cache-Control"] = "no-store"
    return active_directory()


@router.get("/{code}", response_model=ParticipantLookupResult)
def get_participant_lookup(code: ParticipantCode, response: Response) -> ParticipantLookupResult:
    response.headers["Cache-Control"] = "no-store"
    return lookup_participant(code)
