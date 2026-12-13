from datetime import datetime
from uuid import UUID

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, String, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from services.participants.common.base_model import BaseModel
from services.participants.common.type_formatters import UTCDateTime


class MembershipApplication(BaseModel):
    __tablename__ = "membership_applications"
    __table_args__ = (CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED')", name="ck_membership_applications_status"),)

    legal_name: Mapped[str] = mapped_column(String(255))
    registration_number: Mapped[str] = mapped_column(String(64))
    representative_name: Mapped[str] = mapped_column(String(150))
    technical_contact_name: Mapped[str] = mapped_column(String(150))
    technical_contact_email: Mapped[str] = mapped_column(String(254))
    document_refs: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="PENDING", server_default="PENDING")
    review_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    reviewed_by: Mapped[str | None] = mapped_column(String(64))


class Participant(BaseModel):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("application_id", name="uq_participants_application_id"),
        UniqueConstraint("code", name="uq_participants_code"),
        UniqueConstraint("registration_number", name="uq_participants_registration_number"),
        CheckConstraint("status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED', 'TERMINATED')", name="ck_participants_status"),
    )

    application_id: Mapped[UUID] = mapped_column(ForeignKey("membership_applications.id"))
    code: Mapped[str] = mapped_column(String(64))
    legal_name: Mapped[str] = mapped_column(String(255))
    registration_number: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="INACTIVE", server_default="INACTIVE")
    public_key: Mapped[str | None] = mapped_column(Text)
    key_envelope: Mapped[str | None] = mapped_column(Text)
    key_claimed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    key_registered_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    key_registration_public_key: Mapped[str | None] = mapped_column(Text)
    key_registration_required: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    password_hash: Mapped[str | None] = mapped_column(Text)
    login_failures: Mapped[int] = mapped_column(default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())


class MemberSession(BaseModel):
    __tablename__ = "member_sessions"

    participant_id: Mapped[UUID] = mapped_column(ForeignKey("participants.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    key_challenge: Mapped[str | None] = mapped_column(String(512))
    key_challenge_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ParticipantStatusEvent(BaseModel):
    __tablename__ = "participant_status_events"

    participant_id: Mapped[UUID] = mapped_column(ForeignKey("participants.id"), index=True)
    previous_status: Mapped[str | None] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(Text)
