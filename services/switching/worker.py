import logging
import signal
import threading

from core.settings import get_settings
from modules.payments.services.handoff_worker import run_once


def main() -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.require_signed_ingress or not settings.handoff_worker_enabled:
        raise SystemExit("Worker yêu cầu opt-in local, signed ingress và handoff_worker_enabled.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    # Mỗi vòng tối đa một receipt; lỗi HTTP không lộ URL/key và chờ trước khi poll lại.
    while not stop.is_set():
        try:
            run_once()
        except Exception:
            logging.warning("Worker local chưa xử lý được vòng hiện tại; lease/ý định vẫn bền vững.")
        stop.wait(1)


if __name__ == "__main__":
    main()
