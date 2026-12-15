import httpx

from core.settings import get_settings
from services.settlement.common.http_client import tls_context
from services.settlement.common.http_errors import failure


def require_active(bank: str) -> None:
    # Tra cứu chỉ đọc bằng credential riêng của settlement; không giữ admin key participants.
    settings = get_settings()
    if settings.participants_lookup_key is None:
        raise failure(503, "PARTICIPANTS_UNAVAILABLE", "Không kiểm tra được tư cách thành viên.")
    try:
        with httpx.Client(verify=tls_context(), timeout=settings.timeout, follow_redirects=False, trust_env=False) as client:
            response = client.get(
                settings.participants_url.rstrip("/") + f"/internal/v1/participants/{bank}",
                headers={"X-Settlement-Key": settings.participants_lookup_key.get_secret_value()},
            )
        # Participants trả 404 khi chưa đăng ký: là kết luận nghiệp vụ "không phải thành viên ACTIVE", không phải lỗi hạ tầng.
        if response.status_code == 404:
            status = None
        else:
            response.raise_for_status()
            status = response.json()["status"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise failure(503, "PARTICIPANTS_UNAVAILABLE", "Không kiểm tra được tư cách thành viên.") from error
    if status != "ACTIVE":
        raise failure(409, "PARTICIPANT_NOT_ACTIVE", "Thành viên chưa đăng ký hoặc chưa hoạt động.")
