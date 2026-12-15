import json
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from database.idempotency import REPLAYED_HEADER, IdempotencyError, IdempotentRequest, canonical_json, fingerprint, parse_key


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
