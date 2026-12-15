from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from starlette.concurrency import run_in_threadpool

from services.gateway.common.type_formatters import utc_now

from ..schemas.messages import IngressHeaders
from ..services.directory import PATH, directory
from ..services.local_auth import failure

router = APIRouter(tags=["signed-directory"])


@router.post(PATH)
async def list_receivers(request: Request, response: Response, headers: Annotated[IngressHeaders, Header()]) -> dict:
    response.headers["Cache-Control"] = "no-store"
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > 4096:
            raise failure(413, "MESSAGE_TOO_LARGE", "Yêu cầu danh bạ vượt giới hạn.")
        payload.extend(chunk)
    return await run_in_threadpool(directory, bytes(payload), headers, utc_now())
