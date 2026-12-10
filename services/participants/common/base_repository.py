from uuid import UUID

from sqlalchemy.orm import Session

from .base_model import BaseModel


class BaseRepository[ModelT: BaseModel]:
    def __init__(self, session: Session, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    def add(self, instance: ModelT) -> ModelT:
        self.session.add(instance)
        self.session.flush()
        return instance

    def get_by_id(self, identifier: UUID) -> ModelT | None:
        return self.session.get(self.model, identifier)
