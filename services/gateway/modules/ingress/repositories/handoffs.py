from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from services.gateway.modules.ingress.models.local_auth import ReceiptHandoff


class HandoffRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, receipt_id: UUID, *, lock: bool = False) -> ReceiptHandoff | None:
        statement = select(ReceiptHandoff).where(ReceiptHandoff.receipt_id == receipt_id)
        # Khóa dòng tới hết transaction; READ COMMITTED nên đọc được bản đã commit mới nhất sau khi chờ khóa.
        return self.session.scalar(statement.with_for_update() if lock else statement)

    def available(self, now: datetime) -> ReceiptHandoff | None:
        return self.session.scalar(
            select(ReceiptHandoff)
            .where(
                or_(
                    and_(ReceiptHandoff.state == "PENDING", ReceiptHandoff.available_at <= now),
                    and_(ReceiptHandoff.state == "LEASED", ReceiptHandoff.lease_expires_at <= now),
                )
            )
            .order_by(ReceiptHandoff.available_at, ReceiptHandoff.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
