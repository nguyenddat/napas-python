import sys

from sqlalchemy.orm import Session

from database.idempotency import purge_expired
from database.session import get_engine


def main() -> None:
    # Dọn bản ghi Idempotency-Key quá hạn lưu giữ 7 ngày theo lô; chạy lại không đổi kết quả.
    total = 0
    while True:
        with Session(get_engine()) as session, session.begin():
            deleted = purge_expired(session)
        total += deleted
        if deleted == 0:
            break
    print(f"Đã xóa {total} bản ghi idempotency quá hạn.", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
