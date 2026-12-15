from uuid import uuid4

import httpx

from core.idempotency import IdempotencyContext


async def add_idempotency_key(request: httpx.Request) -> None:
    # Bên gọi mẫu gửi khóa mới cho mỗi thao tác ghi; kiểm thử thiếu/trùng khóa đặt header tường minh.
    if request.method in {"POST", "PATCH"} and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())


def keyed_client(**kwargs) -> httpx.AsyncClient:
    return httpx.AsyncClient(event_hooks={"request": [add_idempotency_key]}, **kwargs)


def fresh_context() -> IdempotencyContext:
    return IdempotencyContext(str(uuid4()), "0" * 64)
