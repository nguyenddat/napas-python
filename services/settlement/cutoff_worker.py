import logging
import signal
import threading
from datetime import datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import HTTPException

from core.settings import get_settings
from modules.clearing.schemas.clearing import CutoffRequest
from modules.clearing.services.cutoff import create_batch
from services.settlement.common.type_formatters import utc_now


def slot(now: datetime, interval: int) -> int:
    return int(now.timestamp()) // interval


def slot_request(index: int, interval: int) -> UUID:
    # Mã yêu cầu xác định theo phiên: nhiều worker hoặc restart trong cùng phiên chỉ tạo tối đa một kỳ.
    return uuid5(NAMESPACE_URL, f"napas-settlement:auto-cutoff:{interval}:{index}")


def run_once(index: int, interval: int) -> str:
    try:
        create_batch(CutoffRequest(request_id=slot_request(index, interval)), trigger="AUTO")
        return "CLEARED"
    except HTTPException as error:
        if error.status_code == 409 and isinstance(error.detail, dict) and error.detail.get("code") == "NO_ELIGIBLE_PAYMENTS":
            return "EMPTY"
        raise


def main() -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.auto_cutoff_enabled:
        raise SystemExit("Chốt tự động yêu cầu opt-in local_demo_enabled và auto_cutoff_enabled.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    interval = settings.auto_cutoff_interval
    # 1. Phiên đang chạy khi khởi động không bị chốt ngay; chốt tại ranh giới phiên kế tiếp.
    done = slot(utc_now(), interval)
    while not stop.is_set():
        # 2. Qua ranh giới thì chốt phiên vừa kết thúc; lỗi kết nối giữ nguyên phiên để thử lại, không bỏ qua.
        current = slot(utc_now(), interval)
        if current > done:
            try:
                outcome = run_once(current - 1, interval)
                logging.warning("Chốt tự động phiên %s: %s", current - 1, outcome)
                done = current
            except Exception:
                logging.warning("Chốt tự động chưa thành công; thử lại cùng mã yêu cầu của phiên.")
        stop.wait(1)


if __name__ == "__main__":
    main()
