import asyncio
import json

import httpx

from core.settings import get_settings

from ..exceptions import ParticipantLookupUnavailableError, ParticipantUnacceptableError

STATUSES = {"ACTIVE", "INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"}


async def require_active_participants(codes: list[str]) -> None:
    settings = get_settings()
    if settings.participants_url is None or settings.participants_lookup_key is None:
        raise ParticipantLookupUnavailableError
    try:
        # 2. Giới hạn tổng thời gian toàn bộ lượt tra cứu, không retry/redirect/proxy môi trường.
        async with asyncio.timeout(settings.participants_timeout_seconds):
            async with httpx.AsyncClient(timeout=settings.participants_timeout_seconds, follow_redirects=False, trust_env=False) as client:
                for code in codes:
                    async with client.stream(
                        "GET",
                        str(settings.participants_url).rstrip("/") + f"/internal/v1/participants/{code}/status",
                        headers={"X-Gateway-Key": settings.participants_lookup_key.get_secret_value()},
                    ) as response:
                        if response.status_code != 200:
                            raise ParticipantLookupUnavailableError
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            if len(body) + len(chunk) > 1024:
                                raise ParticipantLookupUnavailableError
                            body.extend(chunk)
                        result = json.loads(body)
                    if not isinstance(result, dict) or set(result) != {"status"}:
                        raise ParticipantLookupUnavailableError
                    status = result["status"]
                    if not isinstance(status, str) or status not in STATUSES:
                        raise ParticipantLookupUnavailableError
                    if status != "ACTIVE":
                        raise ParticipantUnacceptableError
    except (TimeoutError, httpx.HTTPError, ValueError):
        raise ParticipantLookupUnavailableError from None
