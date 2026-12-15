import logging
import signal
import threading

from fastapi import HTTPException

from core.settings import get_settings
from modules.settlement.services.settlement import next_in_queue, settle

ACTOR = "settlement.auto-settle-worker"
# Lý do dừng lượt: hàng đợi phải chờ operator bổ sung nguồn hoặc xử lý sai lệch, không thử tiếp kỳ sau theo FIFO.
BLOCKING = {"SETTLEMENT_FUNDS_UNAVAILABLE", "SETTLEMENT_BALANCE_LIMIT_EXCEEDED", "NETTING_INVARIANT_FAILED", "SETTLEMENT_ORDER_BLOCKED"}


def run_once(limit: int = 100) -> list[str]:
    # 1. Quyết toán lần lượt kỳ đứng đầu hàng đợi; dừng khi hết kỳ hoặc kỳ đầu bị từ chối.
    outcomes: list[str] = []
    for _ in range(limit):
        head = next_in_queue()
        if head is None:
            break
        try:
            settle(head, ACTOR, trigger="AUTO")
            outcomes.append("SETTLED")
        except HTTPException as error:
            code = error.detail.get("code") if isinstance(error.detail, dict) else None
            if error.status_code == 409 and code in BLOCKING:
                outcomes.append(code)
                break
            raise
    return outcomes


def main() -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.auto_settle_enabled:
        raise SystemExit("Quyết toán tự động yêu cầu opt-in local_demo_enabled và auto_settle_enabled.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    previous: list[str] = []
    while not stop.is_set():
        # 2. Mỗi chu kỳ thử xả hàng đợi; lỗi database/kết nối chỉ ghi log, chu kỳ sau thử lại vì kỳ vẫn CLEARED.
        try:
            outcomes = run_once()
            if outcomes and outcomes != previous:
                logging.warning("Quyết toán tự động: %s", ", ".join(outcomes))
            previous = outcomes
        except Exception:
            logging.warning("Quyết toán tự động chưa thành công; thử lại ở chu kỳ sau.")
        stop.wait(settings.auto_settle_interval)


if __name__ == "__main__":
    main()
