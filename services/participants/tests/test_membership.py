import base64
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from alembic import command
from alembic.config import Config
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from idempotency_support import keyed_client
from pydantic import SecretStr, ValidationError
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import Settings
from database.session import create_database_engine
from database.settings import DatabaseNotConfiguredError
from database.testing import temporary_database
from main import app
from services.participants.modules.membership.models.membership import MembershipApplication, Participant, ParticipantStatusEvent

ADMIN_KEY = "test-only-admin-key-with-at-least-32-chars"
LOOKUP_KEY = "test-only-lookup-key-with-at-least-32-chars"
SWITCHING_KEY = "test-only-switching-lookup-key-with-32-chars"
SETTLEMENT_KEY = "test-only-settlement-lookup-key-with-32-chars"
APPLICATION = {
    "legal_name": "Ngân hàng thử nghiệm A",
    "registration_number": "DEMO-REG-001",
    "representative_name": "Đại diện thử nghiệm",
    "technical_contact_name": "Kỹ thuật thử nghiệm",
    "technical_contact_email": "technical@example.test",
    "document_refs": ["demo/registration.pdf"],
}
APPLICATIONS = "/v1/membership-applications"
KEY_GENERATOR = "modules.membership.services.membership.Ed25519PrivateKey.generate"


class MembershipTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="napas-membership-")
        self.addCleanup(directory.cleanup)
        self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(self.engine.dispose)
        config = Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        for target, value in [
            ("modules.membership.services.membership.get_engine", self.engine),
            ("modules.health.routes.get_engine", self.engine),
            (
                "core.security.get_settings",
                Settings(
                    _env_file=None,
                    admin_key=SecretStr(ADMIN_KEY),
                    gateway_lookup_key=LOOKUP_KEY,
                    switching_lookup_key=SWITCHING_KEY,
                    settlement_lookup_key=SETTLEMENT_KEY,
                ),
            ),
            ("modules.health.routes.get_settings", Settings(_env_file=None, admin_key=SecretStr(ADMIN_KEY))),
            ("modules.membership.services.member_security.get_settings", Settings(_env_file=None, allow_admin_key_export=True)),
        ]:
            mock = patch(target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.client = keyed_client(transport=httpx.ASGITransport(app=app), base_url="http://participants.test", headers={"X-Admin-Key": ADMIN_KEY})
        self.addAsyncCleanup(self.client.aclose)

    async def submit(self, **changes: str) -> str:
        response = await self.client.post(APPLICATIONS, json={**APPLICATION, **changes})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["status"], "PENDING")
        return response.json()["id"]

    async def approve(self, identifier: str, code: str = "BANK-A") -> httpx.Response:
        return await self.client.post(f"{APPLICATIONS}/{identifier}/approve", json={"participant_code": code, "reason": "Hồ sơ hợp lệ."})

    async def test_same_idempotency_key_replays_without_second_application_or_review(self) -> None:
        headers = {"Idempotency-Key": str(uuid4())}
        first = await self.client.post(APPLICATIONS, json=APPLICATION, headers=headers)
        replay = await self.client.post(APPLICATIONS, json=APPLICATION, headers=headers)
        self.assertEqual((first.status_code, replay.status_code, replay.json()), (201, 201, first.json()))
        self.assertEqual(replay.headers["Idempotent-Replayed"], "true")
        reused = await self.client.post(APPLICATIONS, json={**APPLICATION, "legal_name": "Khác"}, headers=headers)
        self.assertEqual((reused.status_code, reused.json()["detail"]["code"]), (422, "IDEMPOTENCY_KEY_REUSED"))
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(MembershipApplication)), 1)
        # Hồ sơ đăng ký không có khóa nghiệp vụ duy nhất: khóa mới là một lần nộp mới (chống trùng chỉ ở lớp Idempotency-Key).
        self.assertEqual((await self.client.post(APPLICATIONS, json=APPLICATION)).status_code, 201)
        # Duyệt có xuất khóa riêng (opt-in admin) không được phát lại; lần gửi lại cùng khóa nhận 409, không sinh khóa mới.
        approve = {"Idempotency-Key": str(uuid4())}
        body = {"participant_code": "BANK-A", "reason": "Hồ sơ hợp lệ."}
        approved = await self.client.post(f"{APPLICATIONS}/{first.json()['id']}/approve", json=body, headers=approve)
        self.assertEqual(approved.status_code, 201)
        self.assertIsNotNone(approved.json()["private_key"])
        again = await self.client.post(f"{APPLICATIONS}/{first.json()['id']}/approve", json=body, headers=approve)
        self.assertEqual((again.status_code, again.json()["detail"]["code"]), (409, "IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE"))
        # Đổi trạng thái gửi lại cùng khóa nhận đúng kết quả, không ghi lịch sử lần hai.
        status = {"Idempotency-Key": str(uuid4())}
        change = {"status": "TERMINATED", "reason": "Kiểm thử idempotency"}
        changed = await self.client.patch("/v1/participants/BANK-A/status", json=change, headers=status)
        self.assertEqual((await self.client.patch("/v1/participants/BANK-A/status", json=change, headers=status)).json(), changed.json())
        self.assertEqual(len((await self.client.get("/v1/participants/BANK-A/history")).json()), 2)

    async def test_lifecycle_and_audit(self) -> None:
        identifier = await self.submit()
        response = await self.approve(identifier)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["status"], "INACTIVE")
        private = serialization.load_pem_private_key(response.json()["private_key"].encode("ascii"), password=None)
        self.assertEqual(
            (await self.client.patch("/v1/participants/BANK-A/status", json={"status": "ACTIVE", "reason": "Chưa chứng minh"})).status_code,
            409,
        )
        settings = Settings(_env_file=None, allow_admin_key_export=True, secure_cookies=False)
        password = secrets.token_urlsafe(20)
        with (
            patch("modules.membership.services.member_access.get_settings", return_value=settings),
            patch("modules.membership.routes.member_access.get_settings", return_value=settings),
        ):
            self.assertEqual((await self.client.put("/v1/member/credentials/BANK-A", json={"password": password})).status_code, 200)
            async with keyed_client(
                transport=httpx.ASGITransport(app=app), base_url="http://participants.test", headers={"Origin": settings.member_origin}
            ) as member:
                login = await member.post("/v1/member/login", json={"code": "BANK-A", "password": password})
                self.assertEqual(login.status_code, 200)
                member.cookies.set("napas_member_session", login.cookies["napas_member_session"], path="/")
                challenge = await member.post("/v1/member/key-registration/challenge")
                self.assertEqual(challenge.status_code, 200, challenge.text)
                text = challenge.json()["challenge"]
                proof = {"challenge": text, "signature": base64.b64encode(private.sign(text.encode("ascii"))).decode("ascii")}
                self.assertEqual((await member.post("/v1/member/key-registration", json=proof)).status_code, 200)
        with Session(self.engine) as session:
            participant = session.scalar(select(Participant))
            self.assertTrue(participant.key_registration_required)
            self.assertIsNotNone(participant.key_registered_at)
            self.assertIsNone(participant.key_claimed_at)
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
        result = await self.approve(first)
        self.assertEqual(result.status_code, 201)
        with patch(KEY_GENERATOR) as generate:
            self.assertEqual((await self.approve(first)).status_code, 409)
            for registration, code in [("DEMO-REG-002", "BANK-A"), ("DEMO-REG-001", "BANK-B")]:
                identifier = await self.submit(registration_number=registration)
                response = await self.approve(identifier, code)
                self.assertEqual(response.status_code, 409, response.text)
                self.assertNotIn("private_key", response.json())
                self.assertEqual((await self.client.get(f"{APPLICATIONS}/{identifier}")).json()["status"], "PENDING")
            generate.assert_not_called()
        stored = (await self.client.get("/v1/participants/BANK-A")).json()
        self.assertTrue(stored["public_key"] == result.json()["public_key"])
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(Participant)), 1)
            self.assertEqual(session.scalar(select(func.count()).select_from(ParticipantStatusEvent)), 1)

    async def test_keys_correspond_and_private_key_is_returned_only_once(self) -> None:
        identifier = await self.submit()
        with self.assertLogs(level="INFO") as logs:
            response = await self.approve(identifier)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        result = response.json()
        private_pem = result["private_key"]
        public_pem = result["public_key"]
        self.assertTrue(all(private_pem not in line and "PRIVATE KEY" not in line for line in logs.output))
        private = serialization.load_pem_private_key(private_pem.encode("ascii"), password=None)
        public = serialization.load_pem_public_key(public_pem.encode("ascii"))
        self.assertIsInstance(private, Ed25519PrivateKey)
        self.assertIsInstance(public, Ed25519PublicKey)
        message = b"napas-registration-key-test"
        signature = private.sign(message)
        public.verify(signature, message)
        with self.assertRaises(InvalidSignature):
            public.verify(signature, b"changed")
        second = await self.submit(registration_number="DEMO-REG-002")
        second_result = (await self.approve(second, "BANK-B")).json()
        other_public = serialization.load_pem_public_key(second_result["public_key"].encode("ascii"))
        with self.assertRaises(InvalidSignature):
            other_public.verify(signature, message)
        for url in ["/v1/participants", "/v1/participants/BANK-A", APPLICATIONS, f"{APPLICATIONS}/{identifier}", "/v1/participants/BANK-A/history"]:
            read = await self.client.get(url)
            self.assertEqual(read.status_code, 200)
            self.assertTrue("private_key" not in read.text and "PRIVATE KEY" not in read.text)
        status = await self.client.patch("/v1/participants/BANK-A/status", json={"status": "ACTIVE", "reason": "Kiểm tra"})
        self.assertTrue("private_key" not in status.text and "PRIVATE KEY" not in status.text)
        with Session(self.engine) as session:
            participant = session.get(Participant, UUID(result["id"]))
            self.assertEqual(str(participant.application_id), identifier)
            self.assertTrue(participant.public_key == public_pem)
            for model in [MembershipApplication, Participant, ParticipantStatusEvent]:
                columns = list(model.__table__.columns)
                self.assertTrue(all("private" not in column.name for column in columns))
                rows = session.execute(select(*columns)).all()
                self.assertTrue(private_pem not in repr(rows) and "PRIVATE KEY" not in repr(rows))

    async def test_crypto_failure_rolls_back_registration(self) -> None:
        identifier = await self.submit()
        for stage in ["generate", "public_key", "private_bytes"]:
            with self.subTest(stage=stage), patch(KEY_GENERATOR) as generate:
                if stage == "generate":
                    generate.side_effect = UnsupportedAlgorithm("internal crypto detail")
                else:
                    getattr(generate.return_value, stage).side_effect = RuntimeError("internal crypto detail")
                response = await self.approve(identifier)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["detail"]["code"], "MEMBERSHIP_KEY_GENERATION_FAILED")
                self.assertTrue("private_key" not in response.text and "internal crypto detail" not in response.text)
            with Session(self.engine) as session:
                application = session.get(MembershipApplication, UUID(identifier))
                self.assertEqual(application.status, "PENDING")
                self.assertIsNone(application.reviewed_at)
                self.assertEqual(session.scalar(select(func.count()).select_from(Participant)), 0)
                self.assertEqual(session.scalar(select(func.count()).select_from(ParticipantStatusEvent)), 0)
        self.assertEqual((await self.approve(identifier)).status_code, 201)

    async def test_approval_auth_and_validation_do_not_generate_keys(self) -> None:
        identifier = await self.submit()
        with patch(KEY_GENERATOR) as generate:
            for headers, expected in [({"X-Admin-Key": ""}, 401), ({"X-Admin-Key": "wrong"}, 401)]:
                response = await self.client.post(
                    f"{APPLICATIONS}/{identifier}/approve", json={"participant_code": "BANK-A", "reason": "ok"}, headers=headers
                )
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("private_key", response.json())
            response = await self.client.post(f"{APPLICATIONS}/{identifier}/approve", json={"participant_code": "bad code", "reason": "ok"})
            self.assertEqual(response.status_code, 422)
            with patch("core.security.get_settings", return_value=Settings(_env_file=None)):
                self.assertEqual((await self.approve(identifier)).status_code, 503)
            self.assertEqual((await self.approve(str(uuid4()))).status_code, 404)
            await self.client.post(f"{APPLICATIONS}/{identifier}/reject", json={"reason": "Thiếu tài liệu"})
            self.assertEqual((await self.approve(identifier)).status_code, 409)
            generate.assert_not_called()
        self.assertEqual((await self.client.get("/v1/participants")).json(), [])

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
        async with keyed_client(transport=httpx.ASGITransport(app=app), base_url="http://participants.test") as client:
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

    async def test_internal_lookup_states_public_key_and_privilege_boundary(self) -> None:
        identifier = await self.submit()
        await self.approve(identifier)
        path = "/internal/v1/participants/BANK-A"
        headers = {"X-Gateway-Key": LOOKUP_KEY}
        with Session(self.engine) as session:
            public_key = session.scalar(select(Participant)).public_key
        self.assertTrue(public_key.startswith("-----BEGIN PUBLIC KEY-----"))
        response = await self.client.get(path, headers=headers)
        self.assertEqual(response.json(), {"status": "INACTIVE", "public_key": public_key})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        directory = "/internal/v1/participants"
        self.assertEqual((await self.client.get(directory)).status_code, 401)
        self.assertEqual((await self.client.get(directory, headers=headers)).status_code, 403)
        for state in ["ACTIVE", "SUSPENDED", "TERMINATED"]:
            # Dữ liệu giả cho từng trạng thái lookup; luồng kích hoạt có proof được kiểm tra riêng.
            with Session(self.engine) as session, session.begin():
                session.scalar(select(Participant)).status = state
            self.assertEqual((await self.client.get(path, headers=headers)).json(), {"status": state, "public_key": public_key})
            listing = await self.client.get(directory, headers={"X-Switching-Key": SWITCHING_KEY})
            self.assertEqual(listing.json(), {"BANK-A": APPLICATION["legal_name"]} if state == "ACTIVE" else {})
        unknown = await self.client.get("/internal/v1/participants/UNKNOWN", headers=headers)
        self.assertEqual(unknown.json(), {"status": "UNKNOWN", "public_key": None})
        self.assertEqual((await self.client.get(path)).status_code, 401)
        for secret in [ADMIN_KEY, "wrong", "x" * 513]:
            response = await self.client.get(path, headers={"X-Gateway-Key": secret})
            self.assertIn(response.status_code, [401, 422])
            self.assertNotIn(secret, response.text)
        with patch("core.security.get_settings", return_value=Settings(_env_file=None, admin_key=ADMIN_KEY)):
            self.assertEqual((await self.client.get(path, headers=headers)).status_code, 503)
        async with keyed_client(transport=httpx.ASGITransport(app=app), base_url="http://participants.test", headers=headers) as client:
            self.assertEqual((await client.get("/v1/participants/BANK-A")).status_code, 401)
            self.assertEqual((await client.patch("/v1/participants/BANK-A/status", json={"status": "ACTIVE", "reason": "x"})).status_code, 401)
            self.assertEqual((await client.post(APPLICATIONS, json=APPLICATION)).status_code, 401)
            self.assertEqual((await client.post(path)).status_code, 405)

    async def test_switching_lookup_uses_own_header_and_rejects_mixed_credentials(self) -> None:
        identifier = await self.submit()
        await self.approve(identifier)
        path = "/internal/v1/participants/BANK-A"
        async with keyed_client(transport=httpx.ASGITransport(app=app), base_url="http://participants.test") as client:
            self.assertEqual((await client.get(path, headers={"X-Switching-Key": SWITCHING_KEY})).json()["status"], "INACTIVE")
            self.assertEqual((await client.get(path, headers={"X-Settlement-Key": SETTLEMENT_KEY})).json()["status"], "INACTIVE")
            for headers in [
                {"X-Settlement-Key": SWITCHING_KEY},
                {"X-Switching-Key": SETTLEMENT_KEY, "X-Settlement-Key": SETTLEMENT_KEY},
                {"X-Switching-Key": LOOKUP_KEY},
                {"X-Gateway-Key": SWITCHING_KEY},
                {"X-Switching-Key": ADMIN_KEY},
                {"X-Gateway-Key": LOOKUP_KEY, "X-Switching-Key": SWITCHING_KEY},
            ]:
                self.assertEqual((await client.get(path, headers=headers)).status_code, 401)
            self.assertEqual((await client.get("/v1/participants/BANK-A", headers={"X-Switching-Key": SWITCHING_KEY})).status_code, 401)
            only_gateway = Settings(_env_file=None, admin_key=ADMIN_KEY, gateway_lookup_key=LOOKUP_KEY)
            with patch("core.security.get_settings", return_value=only_gateway):
                self.assertEqual((await client.get(path, headers={"X-Switching-Key": SWITCHING_KEY})).status_code, 401)
                self.assertEqual((await client.get(path, headers={"X-Gateway-Key": LOOKUP_KEY})).status_code, 200)

    async def test_lookup_is_read_only_and_storage_error_is_safe(self) -> None:
        identifier = await self.submit()
        await self.approve(identifier)
        queries = []

        def capture(connection, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(self.engine, "before_cursor_execute", capture)
        try:
            response = await self.client.get("/internal/v1/participants/BANK-A", headers={"X-Gateway-Key": LOOKUP_KEY})
        finally:
            event.remove(self.engine, "before_cursor_execute", capture)
        self.assertEqual(response.json()["status"], "INACTIVE")
        self.assertEqual(len(queries), 1)
        self.assertTrue(queries[0].lstrip().upper().startswith("SELECT"))
        self.assertNotIn("key_envelope", queries[0])
        self.assertNotIn("password_hash", queries[0])
        with patch("modules.membership.services.membership.get_engine", side_effect=DatabaseNotConfiguredError("secret-internal")):
            response = await self.client.get("/internal/v1/participants/BANK-A", headers={"X-Gateway-Key": LOOKUP_KEY})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret-internal", response.text)


class LookupSettingsTests(unittest.TestCase):
    def test_lookup_and_admin_credentials_cannot_be_equal(self) -> None:
        for secret in [ADMIN_KEY, SecretStr(ADMIN_KEY)]:
            with self.assertRaises(ValidationError) as failure:
                Settings(_env_file=None, admin_key=secret, gateway_lookup_key=secret)
            self.assertNotIn(ADMIN_KEY, str(failure.exception))
        for changes in [
            {"switching_lookup_key": ADMIN_KEY},
            {"switching_lookup_key": LOOKUP_KEY},
            {"settlement_lookup_key": ADMIN_KEY},
            {"switching_lookup_key": SWITCHING_KEY, "settlement_lookup_key": SWITCHING_KEY},
        ]:
            with self.assertRaises(ValidationError):
                Settings(_env_file=None, admin_key=ADMIN_KEY, gateway_lookup_key=LOOKUP_KEY, **changes)
        settings = Settings(_env_file=None, admin_key=ADMIN_KEY, gateway_lookup_key=LOOKUP_KEY)
        self.assertNotEqual(settings.admin_key.get_secret_value(), settings.gateway_lookup_key.get_secret_value())


if __name__ == "__main__":
    unittest.main()
