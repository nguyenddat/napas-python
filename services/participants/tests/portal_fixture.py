import base64
import json
import os
import secrets
import tempfile
from contextlib import ExitStack
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from pydantic import SecretStr

from database.testing import temporary_database


def main() -> None:
    # 1. Tạo database PostgreSQL mới (NAPAS_TEST_DATABASE_URL) cho fixture; không đọc URL database đang cấu hình.
    directory = Path(tempfile.mkdtemp(prefix="napas-portal-test-"))
    database = ExitStack()
    os.environ["NAPAS_DATABASE_URL"] = database.enter_context(temporary_database()).render_as_string(hide_password=False)
    os.environ["NAPAS_PARTICIPANTS_ADMIN_KEY"] = secrets.token_urlsafe(40)
    os.environ["NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET"] = base64.b64encode(secrets.token_bytes(32)).decode()
    origin = os.environ.get("NAPAS_TEST_ORIGIN", "http://localhost:3108")
    os.environ["NAPAS_PARTICIPANTS_MEMBER_ORIGIN"] = origin
    os.environ["NAPAS_PARTICIPANTS_SECURE_COOKIES"] = "false"
    root = Path(__file__).resolve().parents[3]
    command.upgrade(Config(str(root / "database/alembic.ini")), "head")

    from main import app
    from modules.membership.schemas.membership import ApplicationCreate, Approval
    from modules.membership.services.member_access import provision
    from modules.membership.services.membership import approve_application, submit_application, transaction
    from services.participants.modules.membership.models.membership import Participant

    # 2. Chỉ tạo tài khoản thử ngẫu nhiên; không in mật khẩu hoặc khóa.
    password = SecretStr(secrets.token_urlsafe(24))
    for code in ["TEST-A", "TEST-B", "TEST-LEGACY"]:
        application = submit_application(
            ApplicationCreate(
                legal_name=f"Tổ chức thử nghiệm {code}",
                registration_number=f"REG-{code}",
                representative_name="Đại diện thử nghiệm",
                technical_contact_name="Kỹ thuật thử nghiệm",
                technical_contact_email="demo@example.test",
                document_refs=["test/fixture"],
            ),
            "participants.admin",
        )
        approved = approve_application(application.id, Approval(participant_code=code, reason="Kiểm tra cục bộ"), "participants.admin")
        provision(code, password.get_secret_value())
        if code == "TEST-LEGACY":
            with transaction() as session:
                session.get(Participant, approved.id).key_envelope = None
    state = directory / "state.json"
    state.write_text(json.dumps({"password": password.get_secret_value(), "origin": origin}), encoding="utf-8")
    print(json.dumps({"state_file": str(state)}), flush=True)
    # 3. Chỉ lắng nghe loopback; tắt access log trong kiểm tra chứa khóa.
    try:
        uvicorn.run(app, host=os.environ.get("NAPAS_TEST_HOST", "127.0.0.1"), port=8108, access_log=False)
    finally:
        database.close()


if __name__ == "__main__":
    main()
