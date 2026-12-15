from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from common.base_repository import BaseRepository
from services.participants.modules.membership.models.membership import MembershipApplication, Participant, ParticipantStatusEvent


class ApplicationRepository(BaseRepository[MembershipApplication]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, MembershipApplication)

    def list_page(self, status: str | None, limit: int, offset: int) -> list[MembershipApplication]:
        query = select(self.model)
        if status is not None:
            query = query.where(self.model.status == status)
        return list(self.session.scalars(query.order_by(self.model.created_at, self.model.id).limit(limit).offset(offset)))

    def review(self, identifier: UUID, status: str, reason: str, actor: str, now: datetime) -> bool:
        result = self.session.execute(
            update(self.model)
            .where(self.model.id == identifier, self.model.status == "PENDING")
            .values(status=status, review_reason=reason, reviewed_at=now, reviewed_by=actor, updated_by=actor)
        )
        return result.rowcount == 1


class ParticipantRepository(BaseRepository[Participant]):
    def active_directory(self) -> dict[str, str]:
        query = select(Participant.code, Participant.legal_name).where(Participant.status == "ACTIVE").order_by(Participant.code)
        return dict(self.session.execute(query).tuples().all())

    def __init__(self, session: Session) -> None:
        super().__init__(session, Participant)

    def list_page(self, status: str | None, limit: int, offset: int) -> list[Participant]:
        query = select(self.model)
        if status is not None:
            query = query.where(self.model.status == status)
        return list(self.session.scalars(query.order_by(self.model.code).limit(limit).offset(offset)))

    def get_by_code(self, code: str) -> Participant | None:
        return self.session.scalar(select(self.model).where(self.model.code == code))

    def get_lookup_by_code(self, code: str) -> tuple[str, str | None] | None:
        row = self.session.execute(select(self.model.status, self.model.public_key).where(self.model.code == code)).first()
        return None if row is None else (row.status, row.public_key)

    def change_status(self, identifier: UUID, previous_status: str, status: str, actor: str) -> bool:
        proof = or_(
            self.model.key_registration_required.is_(False),
            and_(self.model.key_registered_at.is_not(None), self.model.key_registration_public_key == self.model.public_key),
        )
        result = self.session.execute(
            update(self.model)
            .where(self.model.id == identifier, self.model.status == previous_status, proof if status == "ACTIVE" else True)
            .values(status=status, updated_by=actor)
        )
        return result.rowcount == 1

    def add_event(self, participant: Participant, previous_status: str | None, reason: str, actor: str) -> None:
        self.session.add(
            ParticipantStatusEvent(
                participant_id=participant.id,
                previous_status=previous_status,
                status=participant.status,
                reason=reason,
                created_by=actor,
                updated_by=actor,
            )
        )

    def history(self, identifier: UUID, limit: int, offset: int) -> list[ParticipantStatusEvent]:
        return list(
            self.session.scalars(
                select(ParticipantStatusEvent)
                .where(ParticipantStatusEvent.participant_id == identifier)
                .order_by(ParticipantStatusEvent.created_at, ParticipantStatusEvent.id)
                .limit(limit)
                .offset(offset)
            )
        )
