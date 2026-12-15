from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response

from core.idempotency import Idempotency, respond
from core.security import require_admin
from core.settings import get_settings

from ..schemas.member_access import KeyChallenge, KeyProof, MemberCredential, MemberLogin, MemberProfile
from ..schemas.membership import ParticipantCode
from ..services import member_access

COOKIE = "napas_member_session"
type Token = Annotated[str, Cookie(alias=COOKIE, max_length=128)]


def require_origin(request: Request) -> None:
    if request.headers.get("origin") != get_settings().member_origin:
        raise HTTPException(403, detail={"code": "ORIGIN_REJECTED", "message": "Nguồn yêu cầu không hợp lệ."})
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, detail={"code": "ORIGIN_REJECTED", "message": "Nguồn yêu cầu không hợp lệ."})


router = APIRouter(prefix="/v1/member", tags=["member"])


@router.post("/login", dependencies=[Depends(require_origin)])
def login(data: MemberLogin, response: Response) -> dict[str, bool]:
    token = member_access.login(data.code, data.password.get_secret_value())
    response.set_cookie(COOKIE, token, httponly=True, secure=get_settings().secure_cookies, samesite="strict", max_age=3600, path="/api/member")
    return {"authenticated": True}


@router.get("/me", response_model=MemberProfile)
def profile(token: Token = "") -> MemberProfile:
    return member_access.profile(token)


@router.post("/logout", dependencies=[Depends(require_origin)])
def logout(response: Response, token: Token = "") -> dict[str, bool]:
    member_access.logout(token)
    response.delete_cookie(COOKIE, path="/api/member", secure=get_settings().secure_cookies, httponly=True, samesite="strict")
    return {"authenticated": False}


@router.post("/private-key", dependencies=[Depends(require_origin)])
def claim_key(request: Request, idempotency: Idempotency, token: Token = "") -> Response:
    if request.query_params or request.headers.get("content-length", "0") != "0" or "transfer-encoding" in request.headers:
        raise HTTPException(422, detail={"code": "UNEXPECTED_TARGET", "message": "Yêu cầu nhận khóa không nhận dữ liệu hoặc mã thành viên đích."})
    return Response(
        member_access.claim_key(token, idempotency),
        media_type="application/octet-stream",
        headers={"Content-Disposition": 'attachment; filename="napas-private-key.pem"', "Cache-Control": "no-store"},
    )


# PUT đặt lại mật khẩu là idempotent theo ngữ nghĩa HTTP nên không dùng Idempotency-Key (body chứa mật khẩu, không băm vào bản ghi).
@router.put("/credentials/{code}", dependencies=[Depends(require_admin)])
def provision(code: ParticipantCode, data: MemberCredential) -> dict[str, bool]:
    member_access.provision(code, data.password.get_secret_value())
    return {"provisioned": True}


@router.post("/key-registration/challenge", response_model=KeyChallenge, dependencies=[Depends(require_origin)])
def key_challenge(request: Request, response: Response, idempotency: Idempotency, token: Token = "") -> KeyChallenge:
    if request.query_params or request.headers.get("content-length", "0") != "0" or "transfer-encoding" in request.headers:
        raise HTTPException(422, detail={"code": "UNEXPECTED_TARGET", "message": "Yêu cầu challenge không nhận dữ liệu đích."})
    return respond(response, member_access.request_key_challenge(token, idempotency))


@router.post("/key-registration", dependencies=[Depends(require_origin)])
def register_key(data: KeyProof, response: Response, idempotency: Idempotency, token: Token = "") -> dict[str, bool]:
    return respond(response, ({"registered": True}, member_access.prove_key(token, data, idempotency)))
