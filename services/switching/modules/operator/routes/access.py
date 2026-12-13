from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from core.security import OPERATOR_COOKIE, require_origin
from core.settings import get_settings

from ..services import access

router = APIRouter(prefix="/v1/operator", tags=["local-operator"])


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


@router.post("/login", dependencies=[Depends(require_origin)])
def login(data: Login, response: Response) -> dict:
    token = access.login(data.username, data.password.get_secret_value())
    response.set_cookie(OPERATOR_COOKIE, token, httponly=True, secure=get_settings().secure_cookies, samesite="strict", max_age=3600, path="/")
    return {"authenticated": True, "role": "LOCAL_OPERATOR", "mode": "LOCAL_DEMO"}


@router.get("/me")
def me(request: Request) -> dict:
    return access.profile(request.cookies.get(OPERATOR_COOKIE, ""))


@router.post("/logout", dependencies=[Depends(require_origin)])
def logout(request: Request, response: Response) -> dict:
    access.logout(request.cookies.get(OPERATOR_COOKIE, ""))
    response.delete_cookie(OPERATOR_COOKIE, httponly=True, secure=get_settings().secure_cookies, samesite="strict", path="/")
    return {"authenticated": False}
