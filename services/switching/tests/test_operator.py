import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from core.settings import Settings
from database.session import create_database_engine
from database.testing import temporary_database
from main import app
from modules.operator.models.access import OperatorSession
from modules.operator.services.access import hash_password
from modules.payments.repositories.payments import transaction
from services.switching.common.base_model import Base
from services.switching.common.type_formatters import utc_now


class OperatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.password_hash = hash_password("isolated-operator-test-password")

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-operator-test-")
        self.addCleanup(temporary.cleanup)
        engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.settings = Settings(
            _env_file=None, local_demo_enabled=True, operator_username="operator", operator_password_hash=self.password_hash, secure_cookies=False
        )
        for target, value in [
            ("modules.payments.repositories.payments.get_engine", engine),
            ("modules.operator.services.access.get_settings", self.settings),
            ("modules.operator.routes.access.get_settings", self.settings),
            ("core.security.get_settings", self.settings),
        ]:
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.origin = {"Origin": self.settings.operator_origin}

    def login(self, **changes):
        return self.client.post(
            "/v1/operator/login", headers=self.origin, json={"username": "operator", "password": "isolated-operator-test-password", **changes}
        )

    def test_session_auth_origin_rotation_expiry_logout_and_credential_change(self) -> None:
        response = self.login()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertIn("Max-Age=3600", response.headers["set-cookie"])
        token = self.client.cookies.get("napas_operator_session")
        self.assertNotIn(token, response.text)
        self.assertEqual(self.client.get("/v1/operator/me").json()["role"], "LOCAL_OPERATOR")
        self.assertEqual(self.client.get("/v1/payments").status_code, 200)
        self.assertEqual(self.client.post("/v1/payments", json={}).status_code, 403)
        self.assertEqual(self.client.post("/v1/payments", headers=self.origin, json={}).status_code, 400)
        self.assertEqual(self.client.post("/v1/payments", headers={**self.origin, "Idempotency-Key": str(uuid4())}, json={}).status_code, 422)
        self.assertEqual(self.client.post("/v1/operator/logout").status_code, 403)
        self.assertEqual(self.client.post("/v1/operator/logout", headers={"Origin": "https://other.test"}).status_code, 403)
        self.assertEqual(self.client.get("/v1/payments", headers={"X-Admin-Key": "wrong"}).status_code, 401)
        with transaction() as session:
            stored = session.scalar(select(OperatorSession))
            self.assertNotEqual(stored.token_hash, token)
        self.assertEqual(self.login().status_code, 200)
        with TestClient(app) as old:
            old.cookies.set("napas_operator_session", token)
            self.assertEqual(old.get("/v1/operator/me").status_code, 401)
        saved = self.client.cookies.get("napas_operator_session")
        self.assertEqual(self.client.post("/v1/operator/logout", headers=self.origin).status_code, 200)
        self.assertEqual(self.client.get("/v1/payments").status_code, 401)
        with TestClient(app) as replay:
            replay.cookies.set("napas_operator_session", saved)
            self.assertEqual(replay.get("/v1/operator/me").status_code, 401)
            self.assertEqual(replay.get("/v1/payments").status_code, 401)
        self.login()
        with transaction(write=True) as session:
            session.scalar(select(OperatorSession)).expires_at = utc_now() - timedelta(seconds=1)
        self.assertEqual(self.client.get("/v1/operator/me").status_code, 401)
        self.login()
        self.settings.operator_username = "new-operator"
        self.assertEqual(self.client.get("/v1/operator/me").status_code, 401)

    def test_fail_closed_member_isolation_lockout_and_csrf(self) -> None:
        self.client.cookies.set("napas_member_session", "member-is-never-operator")
        self.assertEqual(self.client.get("/v1/payments").status_code, 401)
        self.assertEqual(self.client.post("/v1/operator/login", json={"username": "operator", "password": "bad"}).status_code, 403)
        response = self.client.post(
            "/v1/operator/login", headers={**self.origin, "Sec-Fetch-Site": "cross-site"}, json={"username": "operator", "password": "bad"}
        )
        self.assertEqual(response.status_code, 403)
        for _ in range(5):
            self.assertEqual(self.login(password="wrong").status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.settings.operator_password_hash = None
        self.assertEqual(self.login().status_code, 503)


if __name__ == "__main__":
    unittest.main()
