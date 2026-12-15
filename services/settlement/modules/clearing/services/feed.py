import httpx
from pydantic import ValidationError

from core.settings import get_settings
from services.settlement.common.http_client import tls_context
from services.settlement.common.http_errors import failure

from ..schemas.clearing import FeedPage, FeedSnapshot

PAGE_SIZE = 500
MAX_PAGES = 40


def page(client: httpx.Client, after: int, until: int | None) -> FeedPage:
    settings = get_settings()
    params = {"after": after, "limit": PAGE_SIZE} | ({"until": until} if until is not None else {})
    response = client.get(
        settings.switching_url.rstrip("/") + "/internal/clearing-feed",
        params=params,
        headers={"X-Settlement-Key": settings.switching_feed_key.get_secret_value()},
    )
    response.raise_for_status()
    return FeedPage.model_validate_json(response.content)


def pull(after: int) -> FeedSnapshot:
    settings = get_settings()
    if settings.switching_feed_key is None:
        raise failure(503, "CLEARING_FEED_NOT_CONFIGURED", "Chưa cấu hình feed giao dịch từ switching.")
    try:
        with httpx.Client(verify=tls_context(), timeout=settings.timeout, follow_redirects=False, trust_env=False) as client:
            # 1. Trang đầu cố định điểm chốt: watermark và số giao dịch chưa có kết quả cuối tại thời điểm chụp.
            first = page(client, after, None)
            if first.high_watermark < after:
                raise failure(409, "CLEARING_FEED_CONFLICT", "Watermark switching thấp hơn dữ liệu đã nhận; dừng chốt để đối soát.")
            items, more, pages = list(first.items), first.has_more, 1
            watermark = first.high_watermark
            # 2. Kéo các trang tiếp theo trong (after, watermark]; giao dịch ACCEPTED sau điểm chụp thuộc phiên sau.
            while more:
                if not items:
                    raise ValueError
                cursor = items[-1].sequence
                if pages >= MAX_PAGES:
                    # Quá giới hạn một lần chốt: hạ watermark về phần đã kéo, phần còn lại sang phiên sau.
                    watermark = cursor
                    break
                next_page = page(client, cursor, watermark)
                items.extend(next_page.items)
                more, pages = next_page.has_more, pages + 1
        # 3. Kiểm tra thứ tự con trỏ trước khi ghi; sai hợp đồng thì không chốt.
        previous = after
        for item in items:
            if not previous < item.sequence <= first.high_watermark:
                raise ValueError
            previous = item.sequence
    except (httpx.HTTPError, ValidationError, ValueError) as error:
        raise failure(503, "SWITCHING_FEED_UNAVAILABLE", "Chưa kéo được feed giao dịch từ switching; phiên chưa được chốt.") from error
    return FeedSnapshot(as_of=first.as_of, high_watermark=watermark, unresolved=first.unresolved, items=items)
