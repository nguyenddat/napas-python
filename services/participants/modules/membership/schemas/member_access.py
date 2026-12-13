from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .membership import ParticipantCode, ParticipantResult


class MemberLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: ParticipantCode
    password: SecretStr = Field(min_length=1, max_length=128)


class MemberCredential(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: SecretStr = Field(min_length=12, max_length=128)


class MemberProfile(ParticipantResult):
    approval_status: str = "APPROVED"
    key_status: str


class KeyChallenge(BaseModel):
    challenge: str
    expires_at: datetime


class KeyProof(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge: str = Field(min_length=1, max_length=512)
    signature: str = Field(min_length=88, max_length=88)
