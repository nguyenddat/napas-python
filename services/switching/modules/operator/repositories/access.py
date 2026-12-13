from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models.access import OperatorLoginState, OperatorSession


class OperatorRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def login_state(self, username: str) -> OperatorLoginState:
        state = self.session.scalar(select(OperatorLoginState).where(OperatorLoginState.username == username))
        if state is None:
            state = OperatorLoginState(username=username, failures=0)
            self.session.add(state)
            self.session.flush()
        return state

    def revoke(self, digest: str | None = None) -> None:
        query = delete(OperatorSession)
        if digest is not None:
            query = query.where(OperatorSession.token_hash == digest)
        self.session.execute(query)

    def add(self, digest: str, version: str, expires_at: datetime) -> None:
        self.session.add(OperatorSession(token_hash=digest, credential_version=version, expires_at=expires_at))

    def find(self, digest: str, version: str, now: datetime) -> OperatorSession | None:
        return self.session.scalar(
            select(OperatorSession).where(
                OperatorSession.token_hash == digest, OperatorSession.credential_version == version, OperatorSession.expires_at > now
            )
        )
