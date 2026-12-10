from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, LargeBinary, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from services.gateway.common.base_model import BaseModel
from services.gateway.common.type_formatters import UTCDateTime


class IngressReceipt(BaseModel):
    __tablename__ = "ingress_receipts"
    __table_args__ = (
        CheckConstraint("sent_at_ms > 0", name="ck_ingress_receipts_sent_at_positive"),
        CheckConstraint("length(payload_sha256) = 64", name="ck_ingress_receipts_hash_length"),
        CheckConstraint("verification_status = 'PENDING'", name="ck_ingress_receipts_verification_status"),
    )

    message_id: Mapped[str] = mapped_column(String(35))
    message_type: Mapped[str] = mapped_column(String(35), default="pacs.008.001.08", server_default="pacs.008.001.08")
    claimed_participant_id: Mapped[str] = mapped_column(String(64))
    nonce: Mapped[str] = mapped_column(String(128))
    sent_at_ms: Mapped[int] = mapped_column(BigInteger)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime())
    provided_signature: Mapped[str | None] = mapped_column(Text)
    # shortcut: XML lưu nguyên bytes trong DB bài tập lớn; mã hóa khi dùng dữ liệu thật.
    payload: Mapped[bytes] = mapped_column(LargeBinary)
    payload_sha256: Mapped[str] = mapped_column(String(64))
    verification_status: Mapped[str] = mapped_column(String(16), default="PENDING", server_default=text("'PENDING'"))
