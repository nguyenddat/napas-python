from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class HandoffResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lease_token: UUID
    delivery_state: Literal["DELIVERED", "RETRY", "FAILED"]
    payment_id: UUID | None = None
    processing_state: Literal["ACCEPTED", "REJECTED", "UNKNOWN", "PROCESSING"] | None = None
    reason: str | None = Field(default=None, pattern=r"^[A-Z0-9_]{1,64}$")

    @model_validator(mode="after")
    def final_evidence(self):
        if self.delivery_state == "DELIVERED" and (self.payment_id is None or self.processing_state not in {"ACCEPTED", "REJECTED"}):
            raise ValueError("Bàn giao hoàn tất cần định danh payment và bằng chứng xử lý cuối.")
        return self
