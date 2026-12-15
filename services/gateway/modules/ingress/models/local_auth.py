from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from services.gateway.common.base_model import BaseModel
from services.gateway.common.type_formatters import UTCDateTime, utc_now


class LocalAuthorization(BaseModel):
    __tablename__ = "ingress_local_authorizations"
    __table_args__ = (
        UniqueConstraint("participant", "message_id", name="uq_ingress_local_sender_message"),
        UniqueConstraint("uetr", name="uq_ingress_local_uetr"),
    )
    receipt_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ingress_receipts.id"), unique=True)
    participant: Mapped[str] = mapped_column(String(64))
    message_id: Mapped[str] = mapped_column(String(35))
    key_fingerprint: Mapped[str] = mapped_column(String(64))
    # Lệnh trước profile V2 không có UETR; lệnh mới bắt buộc UETR duy nhất toàn hệ thống.
    uetr: Mapped[UUID | None] = mapped_column(Uuid)


class LocalNonce(BaseModel):
    __tablename__ = "ingress_local_nonces"
    __table_args__ = (UniqueConstraint("participant", "nonce", name="uq_ingress_local_sender_nonce"),)
    receipt_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ingress_receipts.id"))
    participant: Mapped[str] = mapped_column(String(64))
    nonce: Mapped[str] = mapped_column(String(128))
    sent_at_ms: Mapped[int] = mapped_column(BigInteger)
    payload_sha256: Mapped[str] = mapped_column(String(64))


class ReceiptHandoff(BaseModel):
    __tablename__ = "ingress_handoffs"
    __table_args__ = (
        CheckConstraint("state IN ('PENDING','LEASED','DELIVERED','FAILED')", name="ck_ingress_handoff_state"),
        CheckConstraint("attempts >= 0 AND attempts <= 8", name="ck_ingress_handoff_attempts"),
        Index("ix_ingress_handoffs_pending_due", "available_at", "id", postgresql_where=text("state = 'PENDING'")),
        Index("ix_ingress_handoffs_leased_expiry", "lease_expires_at", postgresql_where=text("state = 'LEASED'")),
    )
    receipt_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("ingress_receipts.id"), unique=True)
    state: Mapped[str] = mapped_column(String(16), default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error: Mapped[str | None] = mapped_column(String(64))
    payment_id: Mapped[UUID | None] = mapped_column(Uuid)
    processing_state: Mapped[str | None] = mapped_column(String(16))
