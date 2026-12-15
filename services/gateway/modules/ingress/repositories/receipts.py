from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.gateway.common.base_repository import BaseRepository
from services.gateway.modules.ingress.models.local_auth import LocalAuthorization, LocalNonce, ReceiptHandoff
from services.gateway.modules.ingress.models.receipt import IngressReceipt


class IngressReceiptRepository(BaseRepository[IngressReceipt]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, IngressReceipt)

    def local_nonce(self, participant: str, nonce: str) -> LocalNonce | None:
        return self.session.scalar(select(LocalNonce).where(LocalNonce.participant == participant, LocalNonce.nonce == nonce))

    def local_message(self, participant: str, message_id: str) -> LocalAuthorization | None:
        return self.session.scalar(
            select(LocalAuthorization).where(LocalAuthorization.participant == participant, LocalAuthorization.message_id == message_id)
        )

    def by_uetr(self, uetr: UUID) -> LocalAuthorization | None:
        return self.session.scalar(select(LocalAuthorization).where(LocalAuthorization.uetr == uetr))

    def authorize(self, receipt: IngressReceipt, fingerprint: str, uetr: UUID | None) -> None:
        self.session.add(
            LocalAuthorization(
                receipt_id=receipt.id,
                participant=receipt.claimed_participant_id,
                message_id=receipt.message_id,
                key_fingerprint=fingerprint,
                uetr=uetr,
            )
        )
        self.session.add(ReceiptHandoff(receipt_id=receipt.id, created_by="gateway.ingress", updated_by="gateway.ingress"))

    def bind_nonce(self, receipt: IngressReceipt, nonce: str, sent_at_ms: int) -> None:
        self.session.add(
            LocalNonce(
                receipt_id=receipt.id,
                participant=receipt.claimed_participant_id,
                nonce=nonce,
                sent_at_ms=sent_at_ms,
                payload_sha256=receipt.payload_sha256,
            )
        )
