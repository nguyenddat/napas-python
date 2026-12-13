import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import httpx

from core.settings import get_settings

from ..exceptions import ParticipantLookupNotConfiguredError, ParticipantLookupUnavailableError, ParticipantUnacceptableError

STATUSES = {"ACTIVE", "INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"}
MAX_RESPONSE_BYTES = 2048


@dataclass(frozen=True)
class ParticipantRecord:
    status: str
    public_key: str | None


@contextmanager
def participant_lookup() -> Iterator[Callable[[str], ParticipantRecord]]:
    settings = get_settings()
    if settings.participants_url is None or settings.participants_lookup_key is None:
        raise ParticipantLookupNotConfiguredError
    timeout = settings.participants_timeout_seconds
    deadline = time.monotonic() + timeout
    base_url = str(settings.participants_url).rstrip("/")
    headers = {"X-Gateway-Key": settings.participants_lookup_key.get_secret_value()}
    client = httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False)

    def lookup(code: str) -> ParticipantRecord:
        # 1. Mọi lượt tra cứu dùng chung một deadline tổng; không retry, redirect hoặc proxy môi trường.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ParticipantLookupUnavailableError
        try:
            with client.stream("GET", f"{base_url}/internal/v1/participants/{code}", headers=headers, timeout=remaining) as response:
                if response.status_code != 200:
                    raise ParticipantLookupUnavailableError
                body = bytearray()
                for chunk in response.iter_bytes():
                    if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise ParticipantLookupUnavailableError
                    body.extend(chunk)
            result = json.loads(body)
        except (httpx.HTTPError, ValueError):
            raise ParticipantLookupUnavailableError from None
        if time.monotonic() > deadline:
            raise ParticipantLookupUnavailableError

        # 2. Chỉ chấp nhận đúng hợp đồng status/public_key; dữ liệu lạ coi như nguồn tra cứu lỗi.
        if not isinstance(result, dict) or set(result) != {"status", "public_key"}:
            raise ParticipantLookupUnavailableError
        status, public_key = result["status"], result["public_key"]
        if not isinstance(status, str) or status not in STATUSES or not isinstance(public_key, str | None):
            raise ParticipantLookupUnavailableError
        return ParticipantRecord(status=status, public_key=public_key)

    with client:
        yield lookup


def require_active_participants(codes: list[str]) -> None:
    # Dừng ở thành viên đầu tiên không ACTIVE; không tiết lộ bên nào bị từ chối.
    with participant_lookup() as lookup:
        for code in codes:
            if lookup(code).status != "ACTIVE":
                raise ParticipantUnacceptableError
