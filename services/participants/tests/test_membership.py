import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import Settings
from database.settings import DatabaseNotConfiguredError
from main import app
from services.participants.modules.membership.models.membership import MembershipApplication, Participant, ParticipantStatusEvent

ADMIN_KEY = "test-only-admin-key-with-at-least-32-chars"
APPLICATION = {
    "legal_name": "Ngân hàng thử nghiệm A",
    "registration_number": "DEMO-REG-001",
    "representative_name": "Đại diện thử nghiệm",
    "technical_contact_name": "Kỹ thuật thử nghiệm",
    "technical_contact_email": "technical@example.test",
    "document_refs": ["demo/registration.pdf"],
}
APPLICATIONS = "/v1/membership-applications"


class MembershipTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="napas-membership-")
        self.addCleanup(directory.cleanup)
        self.engine = create_engine(f"sqlite:///{(Path(directory.name) / 'test.db').as_posix()}")
        self.addCleanup(self.engine.dispose)
        config = Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        for target, value in [
            ("modules.membership.services.membership.get_engine", self.engine),
            ("modules.health.routes.get_engine", self.engine),
            ("core.security.get_settings", Settings(_env_file=None, admin_key=SecretStr(ADMIN_KEY))),
            ("modules.health.routes.get_settings", Settings(_env_file=None, admin_key=SecretStr(ADMIN_KEY))),
        ]:
            mock = patch(target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://participants.test", headers={"X-Admin-Key": ADMIN_KEY}
        )
        self.addAsyncCleanup(self.client.aclose)

    async def submit(self, **changes: str) -> str:
        response = await self.client.post(APPLICATIONS, json={**APPLICATION, **changes})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["status"], "PENDING")
        return response.json()["id"]

    async def approve(self, identifier: str, code: str = "BANK-A") -> httpx.Response:
        return await self.client.post(f"{APPLICATIONS}/{identifier}/approve", json={"participant_code": code, "reason": "Hồ sơ hợp lệ."})

    async def test_lifecycle_and_audit(self) -> None:
        identifier = await self.submit()
        response = await self.approve(identifier)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["status"], "INACTIVE")
        for state in ["ACTIVE", "SUSPENDED", "ACTIVE", "TERMINATED"]:
            response = await self.client.patch("/v1/participants/BANK-A/status", json={"status": state, "reason": "Quản trị xác nhận điều kiện."})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["status"], state)
        response = await self.client.get("/v1/participants/BANK-A/history")
        self.assertEqual([item["status"] for item in response.json()], ["INACTIVE", "ACTIVE", "SUSPENDED", "ACTIVE", "TERMINATED"])
        self.assertTrue(all(item["created_by"] == "participants.admin" for item in response.json()))
        application = (await self.client.get(f"{APPLICATIONS}/{identifier}")).json()
        self.assertEqual(application["status"], "APPROVED")
        self.assertEqual(application["reviewed_by"], "participants.admin")
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(Participant)), 1)
            self.assertEqual(session.scalar(select(func.count()).select_from(ParticipantStatusEvent)), 5)

    async def test_rejection_and_repeat_review(self) -> None:
        identifier = await self.submit()
        response = await self.client.post(f"{APPLICATIONS}/{identifier}/reject", json={"reason": "Thiếu tài liệu."})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "REJECTED")
        self.assertEqual(response.json()["review_reason"], "Thiếu tài liệu.")
        self.assertEqual((await self.approve(identifier)).status_code, 409)
        self.assertEqual((await self.client.post(f"{APPLICATIONS}/{identifier}/reject", json={"reason": "Lặp lại"})).status_code, 409)
        self.assertEqual((await self.client.get("/v1/participants")).json(), [])

    async def test_duplicate_code_and_registration_roll_back_review(self) -> None:
        first = await self.submit()
        self.assertEqual((await self.approve(first)).status_code, 201)
        self.assertEqual((await self.approve(first)).status_code, 409)
        for registration, code in [("DEMO-REG-002", "BANK-A"), ("DEMO-REG-001", "BANK-B")]:
            identifier = await self.submit(registration_number=registration)
            response = await self.approve(identifier, code)
            self.assertEqual(response.status_code, 409, response.text)
            self.assertEqual((await self.client.get(f"{APPLICATIONS}/{identifier}")).json()["status"], "PENDING")

    async def test_invalid_transitions_do_not_write_history(self) -> None:
        identifier = await self.submit()
        await self.approve(identifier)
        for state in ["INACTIVE", "SUSPENDED"]:
            response = await self.client.patch("/v1/participants/BANK-A/status", json={"status": state, "reason": "Kiểm tra"})
            self.assertEqual(response.status_code, 409)
        self.assertEqual(len((await self.client.get("/v1/participants/BANK-A/history")).json()), 1)
        await self.client.patch("/v1/participants/BANK-A/status", json={"status": "TERMINATED", "reason": "Ngừng tham gia"})
        self.assertEqual((await self.client.patch("/v1/participants/BANK-A/status", json={"status": "ACTIVE", "reason": "Mở lại"})).status_code, 409)

    async def test_read_filters_pagination_and_not_found(self) -> None:
        identifier = await self.submit()
        await self.approve(identifier)
        await self.submit(registration_number="DEMO-REG-002")
        self.assertEqual(len((await self.client.get(APPLICATIONS, params={"status": "PENDING"})).json()), 1)
        self.assertEqual(len((await self.client.get(APPLICATIONS, params={"limit": 1, "offset": 1})).json()), 1)
        self.assertEqual(len((await self.client.get("/v1/participants", params={"status": "INACTIVE"})).json()), 1)
        self.assertEqual((await self.client.get("/v1/participants", params={"status": "ACTIVE"})).json(), [])
        for url in [f"{APPLICATIONS}/{uuid4()}", "/v1/participants/UNKNOWN", "/v1/participants/UNKNOWN/history"]:
            self.assertEqual((await self.client.get(url)).status_code, 404)
        self.assertEqual((await self.approve(str(uuid4()))).status_code, 404)

    async def test_validation(self) -> None:
        for changes in [
            {"legal_name": "  "},
            {"technical_contact_email": "invalid"},
            {"document_refs": []},
            {"document_refs": ["  "]},
            {"document_refs": ["x"] * 21},
            {"unexpected": "value"},
        ]:
            response = await self.client.post(APPLICATIONS, json={**APPLICATION, **changes})
            self.assertEqual(response.status_code, 422, response.text)
        identifier = await self.submit()
        for body in [{"reason": " "}, {"reason": "ok", "participant_code": "bad code"}]:
            self.assertEqual((await self.client.post(f"{APPLICATIONS}/{identifier}/approve", json=body)).status_code, 422)
        for params in [{"limit": 101}, {"offset": -1}, {"status": "UNKNOWN"}]:
            self.assertEqual((await self.client.get(APPLICATIONS, params=params)).status_code, 422)

    async def test_all_business_routes_require_admin(self) -> None:
        requests = [
            ("POST", APPLICATIONS, APPLICATION),
            ("GET", APPLICATIONS, None),
            ("GET", f"{APPLICATIONS}/{uuid4()}", None),
            ("POST", f"{APPLICATIONS}/{uuid4()}/approve", {"participant_code": "BANK-A", "reason": "ok"}),
            ("POST", f"{APPLICATIONS}/{uuid4()}/reject", {"reason": "no"}),
            ("GET", "/v1/participants", None),
            ("GET", "/v1/participants/BANK-A", None),
            ("PATCH", "/v1/participants/BANK-A/status", {"status": "ACTIVE", "reason": "ok"}),
            ("GET", "/v1/participants/BANK-A/history", None),
        ]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://participants.test") as client:
            for method, url, body in requests:
                self.assertEqual((await client.request(method, url, json=body)).status_code, 401, url)
        response = await self.client.get(APPLICATIONS, headers={"X-Admin-Key": "wrong"})
        self.assertEqual(response.status_code, 401)
        with patch("core.security.get_settings", return_value=Settings(_env_file=None)):
            self.assertEqual((await self.client.get(APPLICATIONS)).status_code, 503)

    async def test_database_failure_and_commit_rollback(self) -> None:
        with patch("modules.membership.services.membership.get_engine", side_effect=DatabaseNotConfiguredError("missing")):
            response = await self.client.post(APPLICATIONS, json=APPLICATION)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("missing", response.text)
        identifier = await self.submit()

        def fail_commit(connection) -> None:
            raise SQLAlchemyError("internal secret database detail")

        event.listen(self.engine, "commit", fail_commit)
        try:
            response = await self.approve(identifier)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("secret", response.text)
        finally:
            event.remove(self.engine, "commit", fail_commit)
        with Session(self.engine) as session:
            self.assertEqual(session.get(MembershipApplication, UUID(identifier)).status, "PENDING")
            self.assertEqual(session.scalar(select(func.count()).select_from(Participant)), 0)
            self.assertEqual(session.scalar(select(func.count()).select_from(ParticipantStatusEvent)), 0)

    async def test_stale_review_is_rejected(self) -> None:
        identifier = await self.submit()
        with patch("modules.membership.repositories.membership.ApplicationRepository.review", return_value=False):
            self.assertEqual((await self.approve(identifier)).status_code, 409)
        self.assertEqual((await self.client.get(f"{APPLICATIONS}/{identifier}")).json()["status"], "PENDING")

    async def test_health_and_readiness(self) -> None:
        self.assertEqual((await self.client.get("/health")).status_code, 200)
        self.assertTrue((await self.client.get("/ready")).json()["ready"])
        with patch("modules.health.routes.get_engine", side_effect=DatabaseNotConfiguredError("missing")):
            self.assertEqual((await self.client.get("/ready")).status_code, 503)


if __name__ == "__main__":
    unittest.main()
