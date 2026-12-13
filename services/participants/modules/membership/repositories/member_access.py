from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from services.participants.modules.membership.models.membership import MemberSession, Participant


class MemberAccessRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def account(self, code: str) -> Participant | None:
        # SQLite bỏ qua FOR UPDATE; phép ghi giữ khóa trước khi xác thực hoặc cấp lại mật khẩu.
        self.session.execute(
            update(Participant).where(Participant.code == code).values(login_failures=Participant.login_failures, updated_at=Participant.updated_at)
        )
        return self.session.scalar(select(Participant).where(Participant.code == code).with_for_update())

    def find_session(self, digest: str, now: datetime) -> Participant | None:
        return self.session.scalar(
            select(Participant)
            .join(MemberSession, MemberSession.participant_id == Participant.id)
            .where(MemberSession.token_hash == digest, MemberSession.expires_at > now, Participant.status != "TERMINATED")
        )

    def revoke(self, participant_id: UUID | None = None, digest: str | None = None) -> None:
        query = delete(MemberSession)
        if participant_id is not None:
            query = query.where(MemberSession.participant_id == participant_id)
        if digest is not None:
            query = query.where(MemberSession.token_hash == digest)
        self.session.execute(query)

    def add_session(self, participant_id: UUID, digest: str, expires_at: datetime) -> None:
        self.session.add(MemberSession(participant_id=participant_id, token_hash=digest, expires_at=expires_at))

    def key_session(self, digest: str, now: datetime) -> MemberSession | None:
        return self.session.scalar(select(MemberSession).where(MemberSession.token_hash == digest, MemberSession.expires_at > now))

    def register_key(self, participant: Participant, digest: str, challenge: str, now: datetime, allow_admin_export: bool = False) -> UUID | None:
        return self.session.scalar(
            update(Participant)
            .where(
                Participant.id == participant.id,
                Participant.public_key == participant.public_key,
                or_(Participant.key_claimed_at.is_not(None), Participant.key_envelope.is_(None) if allow_admin_export else False),
                Participant.key_registered_at.is_(None),
                Participant.status != "TERMINATED",
                select(MemberSession.id)
                .where(
                    MemberSession.participant_id == Participant.id,
                    MemberSession.token_hash == digest,
                    MemberSession.expires_at > now,
                    MemberSession.key_challenge == challenge,
                    MemberSession.key_challenge_expires_at > now,
                )
                .exists(),
            )
            .values(key_registered_at=now, key_registration_public_key=participant.public_key, updated_by=f"member:{participant.id}")
            .returning(Participant.id)
        )

    def set_challenge(self, digest: str, challenge: str | None, expires_at: datetime | None) -> None:
        self.session.execute(
            update(MemberSession).where(MemberSession.token_hash == digest).values(key_challenge=challenge, key_challenge_expires_at=expires_at)
        )

    def claim(self, participant: Participant, digest: str, now: datetime) -> UUID | None:
        return self.session.scalar(
            update(Participant)
            .where(
                Participant.id == participant.id,
                Participant.key_envelope == participant.key_envelope,
                Participant.key_claimed_at.is_(None),
                Participant.status != "TERMINATED",
                select(MemberSession.id)
                .where(
                    MemberSession.participant_id == Participant.id,
                    MemberSession.token_hash == digest,
                    MemberSession.expires_at > now,
                )
                .exists(),
            )
            .values(key_envelope=None, key_claimed_at=now, updated_by=f"member:{participant.id}")
            .returning(Participant.id)
        )
