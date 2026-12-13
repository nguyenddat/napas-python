from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from common.type_formatters import TrimmedString

type ParticipantCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z0-9][A-Z0-9_-]{0,63}$")]
type ApplicationStatus = Literal["PENDING", "APPROVED", "REJECTED"]
type ParticipantStatus = Literal["INACTIVE", "ACTIVE", "SUSPENDED", "TERMINATED"]


class ParticipantLookupResult(BaseModel):
    status: ParticipantStatus | Literal["UNKNOWN"]
    public_key: str | None


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: TrimmedString = Field(max_length=255)
    registration_number: TrimmedString = Field(max_length=64)
    representative_name: TrimmedString = Field(max_length=150)
    technical_contact_name: TrimmedString = Field(max_length=150)
    technical_contact_email: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")] = Field(max_length=254)
    document_refs: list[Annotated[TrimmedString, Field(max_length=512)]] = Field(min_length=1, max_length=20)


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: TrimmedString = Field(max_length=2000)


class Approval(ReviewDecision):
    participant_code: ParticipantCode


class StatusChange(ReviewDecision):
    status: ParticipantStatus


class ApplicationResult(ApplicationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: ApplicationStatus
    created_at: datetime
    reviewed_at: datetime | None
    reviewed_by: str | None
    review_reason: str | None


class ParticipantResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    code: str
    legal_name: str
    registration_number: str
    status: ParticipantStatus
    created_at: datetime
    updated_at: datetime
    public_key: str | None
    key_registered_at: datetime | None
    key_registration_required: bool


class ApprovalResult(ParticipantResult):
    private_key: str | None = Field(default=None, repr=False)


class StatusEventResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    previous_status: str | None
    status: str
    reason: str
    created_at: datetime
    created_by: str | None
