import logging
import signal
import threading

from core.settings import get_settings
from modules.payments.services.handoff_worker import run_once


def loop(stop: threading.Event) -> None:
    idle_seconds = get_settings().handoff_worker_idle_seconds
    # Mỗi vòng tối đa một receipt; còn việc thì claim tiếp ngay, chỉ chờ khi outbox rỗng hoặc lỗi.
    # Lỗi HTTP không lộ URL/key; lease/ý định vẫn bền vững để worker khác hoặc vòng sau xử lý.
    while not stop.is_set():
        try:
            if run_once():
                continue
        except Exception:
            logging.warning("Worker local chưa xử lý được vòng hiện tại; lease/ý định vẫn bền vững.")
        stop.wait(idle_seconds)


def main() -> None:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.require_signed_ingress or not settings.handoff_worker_enabled:
        raise SystemExit("Worker yêu cầu opt-in local, signed ingress và handoff_worker_enabled.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    # 1. Luồng phụ claim song song; gateway dùng SKIP LOCKED nên hai luồng không nhận cùng receipt.
    helpers = [threading.Thread(target=loop, args=(stop,), name=f"handoff-{index}") for index in range(1, settings.handoff_worker_concurrency)]
    for helper in helpers:
        helper.start()
    # 2. Luồng chính cũng xử lý và nhận tín hiệu dừng; SIGTERM chỉ ngừng claim mới, việc đang chạy được ack trước khi thoát.
    loop(stop)
    for helper in helpers:
        helper.join()


if __name__ == "__main__":
    main()
