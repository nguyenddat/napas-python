import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config


def main():
    # 1. Stack local riêng dùng volume giả; không đọc hoặc sửa database bên ngoài.
    os.environ["NAPAS_PARTICIPANTS_ADMIN_KEY"] = Path("/private/app/admin").read_text(encoding="ascii").strip()
    command.upgrade(Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini")), "head")
    from core.settings import get_settings
    from main import app

    settings = get_settings()
    # 2. Không ghi body/header nhạy cảm vào access log.
    uvicorn.run(app, host=settings.host, port=settings.port, access_log=False)


if __name__ == "__main__":
    main()
