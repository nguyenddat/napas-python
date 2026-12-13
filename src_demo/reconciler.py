import logging
import signal
import sys
import threading

import banking
import gateway
from config import get_settings
from store import connect

FINAL = {"ACCEPTED", "REJECTED"}


def reconcile_once(limit: int = 20) -> int:
    # 1. Lấy lệnh đã được NAPAS tiếp nhận nhưng chưa có kết quả cuối; SUBMITTING/UNKNOWN không có receipt thì giữ tiền chờ đối soát tay.
    with connect() as connection:
        pending = connection.execute(
            f"SELECT t.id, t.receipt_id FROM transfers t WHERE t.status='RECEIVED' AND t.receipt_id IS NOT NULL AND {banking.UNFINALIZED} "
            "ORDER BY t.created_at LIMIT ?",
            (limit,),
        ).fetchall()
    finalized = 0
    for transfer in pending:
        # 2. Tra cứu status ký qua gateway; chỉ trạng thái cuối mới chốt ghi nợ hoặc giải phóng giữ chỗ.
        status = gateway.query_status(transfer["receipt_id"])
        if not status or status.get("processing_state") not in FINAL or not isinstance(status.get("payment_id"), str):
            continue
        reason = "NAPAS_" + status["processing_state"]
        if banking.finalize(transfer["id"], status["payment_id"], status["processing_state"], reason):
            finalized += 1
    return finalized


def main() -> None:
    settings = get_settings()
    if settings.signing_key_file is None:
        raise SystemExit("Bộ đối soát cần BANK_DEMO_SIGNING_KEY_FILE để ký tra cứu trạng thái.")
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    while not stop.is_set():
        try:
            count = reconcile_once()
            if count:
                logging.warning("Đã chốt %s lệnh theo kết quả NAPAS.", count)
        except Exception:
            logging.warning("Vòng đối soát chưa hoàn tất; lệnh vẫn giữ tiền và sẽ thử lại.")
        stop.wait(settings.reconcile_interval)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
    main()
