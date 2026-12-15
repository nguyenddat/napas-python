import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import httpx

from core.settings import get_settings
from services.gateway.common.http_client import tls_context

from ..exceptions import ParticipantLookupNotConfiguredError, ParticipantLookupUnavailableError, ParticipantUnacceptableError

STATUSES = {"ACTIVE", "INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"}
MAX_RESPONSE_BYTES = 2048
# Ba lượt kết nối: mỗi lượt ClusterIP chọn lại backend ngẫu nhiên; mất 1/3 pod thì xác suất trượt cả ba ~4%.
# 3 x hạn kết nối 0,5 giây vẫn nằm trong deadline tổng 3 giây.
LOOKUP_CONNECT_ATTEMPTS = 3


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
    connect_timeout = settings.participants_connect_timeout_seconds
    deadline = time.monotonic() + timeout
    base_url = str(settings.participants_url).rstrip("/")
    headers = {"X-Gateway-Key": settings.participants_lookup_key.get_secret_value()}
    client = httpx.Client(verify=tls_context(), timeout=timeout, follow_redirects=False, trust_env=False)

    def fetch(code: str) -> bytes:
        # 1.1. Mỗi lượt gửi dùng phần còn lại của deadline; kết nối có hạn riêng ngắn hơn để phát hiện pod/node chết sớm.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ParticipantLookupUnavailableError
        attempt_timeout = httpx.Timeout(remaining, connect=min(connect_timeout, remaining))
        with client.stream("GET", f"{base_url}/internal/v1/participants/{code}", headers=headers, timeout=attempt_timeout) as response:
            if response.status_code != 200:
                raise ParticipantLookupUnavailableError
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise ParticipantLookupUnavailableError
                body.extend(chunk)
        return bytes(body)

    def lookup(code: str) -> ParticipantRecord:
        # 1. Mọi lượt tra cứu dùng chung một deadline tổng; không redirect hoặc proxy môi trường.
        # Chỉ thử lại khi chưa kết nối được (request chưa tới participants, GET chỉ đọc), không thử lại khi đã có phản hồi/timeout đọc.
        for attempt in range(LOOKUP_CONNECT_ATTEMPTS):
            try:
                result = json.loads(fetch(code))
                break
            except (httpx.ConnectError, httpx.ConnectTimeout):
                if attempt + 1 == LOOKUP_CONNECT_ATTEMPTS:
                    raise ParticipantLookupUnavailableError from None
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
