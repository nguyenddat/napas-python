from datetime import datetime

from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from services.switching.common.base_model import BaseModel
from services.switching.common.type_formatters import UTCDateTime


class OperatorLoginState(BaseModel):
    __tablename__ = "switch_operator_login_states"
    __table_args__ = (CheckConstraint("failures >= 0 AND failures < 5", name="ck_switch_operator_failures"),)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())


class OperatorSession(BaseModel):
    __tablename__ = "switch_operator_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    credential_version: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
