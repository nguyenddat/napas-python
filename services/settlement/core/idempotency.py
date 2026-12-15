import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from database.idempotency import REPLAYED_HEADER, IdempotencyError, IdempotentRequest, canonical_json, fingerprint, lookup, parse_key, remember
from database.session import get_engine


@dataclass(frozen=True)
class IdempotencyContext:
    key: str
    request_sha256: str

    def bind(self, scope: str, principal: str) -> IdempotentRequest:
        return IdempotentRequest(scope, principal, self.key, self.request_sha256)


async def idempotency_context(request: Request, idempotency_key: Annotated[str | None, Header(max_length=80)] = None) -> IdempotencyContext:
    # Bắt buộc Idempotency-Key cho API ghi; dấu vân tay gồm method, path và body JSON chuẩn hóa (giữ nguyên bytes nếu không phải JSON).
    try:
        key = parse_key(idempotency_key)
    except IdempotencyError as error:
        raise HTTPException(error.status_code, detail={"code": error.code, "message": error.message}) from error
    body = await request.body()
    try:
        body = canonical_json(json.loads(body)) if body else b""
    except ValueError:
        pass
    return IdempotencyContext(key, fingerprint(request.method, request.url.path, body))


type Idempotency = Annotated[IdempotencyContext, Depends(idempotency_context)]


def respond[T](response: Response, outcome: tuple[T, bool]) -> T:
    body, replayed = outcome
    if replayed:
        response.headers[REPLAYED_HEADER] = "true"
    return body


async def idempotency_error(request: Request, error: IdempotencyError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": {"code": error.code, "message": error.message}})


def run_staged(request: IdempotentRequest, operation: Callable[[], object], status_code: int = 200) -> tuple[object, bool]:
    # Dùng cho thao tác nhiều transaction/HTTP (kéo feed switching, kiểm tra thành viên): lớp nghiệp vụ tự chống trùng tác động,
    # bản ghi idempotency lưu sau khi thao tác xong; bên ghi trước thắng nên mọi lần gửi lại nhận cùng một kết quả.
    # 1. Đã có kết quả thì phát lại ngay, khác nội dung thì 422, không chạy lại thao tác.
    with Session(get_engine()) as session, session.begin():
        stored = lookup(session, request)
    if stored:
        return stored.body, True
    # 2. Chạy thao tác; lỗi không được lưu để bên gọi thử lại cùng khóa.
    body = jsonable_encoder(operation())
    # 3. Lưu kết quả; nếu yêu cầu đồng thời cùng khóa đã lưu trước thì trả kết quả đã lưu đó.
    with Session(get_engine()) as session, session.begin():
        stored = remember(session, request, status_code, body)
    return stored.body, stored.replayed
