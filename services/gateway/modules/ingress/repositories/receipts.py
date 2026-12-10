from sqlalchemy.orm import Session

from services.gateway.common.base_repository import BaseRepository
from services.gateway.modules.ingress.models.receipt import IngressReceipt


class IngressReceiptRepository(BaseRepository[IngressReceipt]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, IngressReceipt)
