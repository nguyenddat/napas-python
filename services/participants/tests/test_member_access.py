import base64
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import httpx
import test_membership
from cryptography.hazmat.primitives import serialization
from idempotency_support import fresh_context, keyed_client
from pydantic import SecretStr
from sqlalchemy import delete, event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from common.type_formatters import utc_now
from core.settings import Settings
from database.idempotency import IdempotencyRecord
from main import app
from modules.membership.services import member_access
from services.participants.modules.membership.models.membership import MemberSession, Participant

ADMIN_KEY = test_membership.ADMIN_KEY


class MemberAccessTests(unittest.IsolatedAsyncioTestCase):
    submit = test_membership.MembershipTests.submit
    approve = test_membership.MembershipTests.approve

    async def asyncSetUp(self) -> None:
        await test_membership.MembershipTests.asyncSetUp(self)
        self.password = secrets.token_urlsafe(20)
        settings = Settings(
            _env_file=None,
            admin_key=SecretStr(ADMIN_KEY),
            key_delivery_secret=SecretStr(base64.b64encode(secrets.token_bytes(32)).decode()),
            member_origin="http://portal.test",
            secure_cookies=False,
        )
        self.settings = settings
        for target in [
            "modules.membership.services.member_security.get_settings",
            "modules.membership.services.member_access.get_settings",
            "modules.membership.routes.member_access.get_settings",
        ]:
            mock = patch(target, return_value=settings)
            mock.start()
            self.addCleanup(mock.stop)
        self.member = keyed_client(
            transport=httpx.ASGITransport(app=app), base_url="http://participants.test", headers={"Origin": "http://portal.test"}
        )
        self.addAsyncCleanup(self.member.aclose)

    async def create_account(self, code="BANK-A", registration="DEMO-REG-001"):
        approved = await self.approve(await self.submit(registration_number=registration), code)
        self.assertEqual(approved.status_code, 201)
        self.assertIsNone(approved.json()["private_key"])
        response = await self.client.put(f"/v1/member/credentials/{code}", json={"password": self.password})
        self.assertEqual(response.status_code, 200)
        return approved.json()

    async def sign_in(self, code="BANK-A", password=None):
        response = await self.member.post("/v1/member/login", json={"code": code, "password": password or self.password})
        if response.status_code == 200:
            self.member.cookies.set("napas_member_session", response.cookies["napas_member_session"], path="/")
        return response

    async def test_delivery_login_logout_and_ownership(self):
        approved = await self.create_account()
        await self.create_account("BANK-B", "REG-B")
        self.assertEqual((await self.sign_in(password="wrong")).status_code, 401)
        login = await self.sign_in()
        self.assertEqual(login.status_code, 200)
        cookie = login.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=strict", cookie)
        me = await self.member.get("/v1/member/me")
        self.assertEqual(me.json()["code"], "BANK-A")
        self.assertEqual(me.json()["key_status"], "AVAILABLE")
        self.assertEqual(me.json()["approval_status"], "APPROVED")
        self.assertEqual(
            set(me.json()),
            {
                "id",
                "application_id",
                "code",
                "legal_name",
                "registration_number",
                "status",
                "created_at",
                "updated_at",
                "public_key",
                "approval_status",
                "key_status",
                "key_registered_at",
                "key_registration_required",
            },
        )
        self.assertNotIn("password", me.text)
        self.assertEqual((await self.member.post("/v1/member/private-key", json={"code": "BANK-B"})).status_code, 422)
        self.assertEqual((await self.member.post("/v1/member/private-key?code=BANK-B")).status_code, 422)
        claim_key = {"Idempotency-Key": str(uuid4())}
        download = await self.member.post("/v1/member/private-key", headers=claim_key)
        self.assertEqual(download.status_code, 200)
        # Gửi lại cùng khóa không phát lại PEM: khóa riêng chỉ giao một lần và không lưu trong bản ghi idempotency.
        again = await self.member.post("/v1/member/private-key", headers=claim_key)
        self.assertEqual((again.status_code, again.json()["detail"]["code"]), (409, "IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE"))
        with Session(self.engine) as session:
            record = session.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope == "participants:member-private-key"))
            self.assertEqual((record.principal, record.replayable, record.response_body), ("member:BANK-A", False, None))
        self.assertEqual(download.headers["content-type"], "application/octet-stream")
        self.assertEqual(download.headers["content-disposition"], 'attachment; filename="napas-private-key.pem"')
        self.assertEqual(download.headers["cache-control"], "no-store")
        with Session(self.engine) as session:
            a = session.scalar(select(Participant).where(Participant.code == "BANK-A"))
            b = session.scalar(select(Participant).where(Participant.code == "BANK-B"))
            self.assertIsNone(a.key_envelope)
            self.assertIsNotNone(b.key_envelope)
            self.assertNotIn(self.password, a.password_hash)
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 409)
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "CLAIMED")
        for method, url, body in [
            ("GET", "/v1/participants/BANK-B", None),
            ("PUT", "/v1/member/credentials/BANK-B", {"password": self.password}),
            ("POST", f"/v1/membership-applications/{approved['application_id']}/approve", {"participant_code": "BANK-C", "reason": "ok"}),
        ]:
            self.assertEqual((await self.member.request(method, url, json=body)).status_code, 401)
        self.assertEqual((await self.member.post("/v1/member/logout")).status_code, 200)
        self.assertEqual((await self.member.get("/v1/member/me")).status_code, 401)

    async def test_atomic_claim_and_crypto_binding(self):
        approved = await self.create_account()
        token = (await self.sign_in()).cookies["napas_member_session"]

        def claim():
            try:
                return member_access.claim_key(token, fresh_context())
            except Exception as error:
                return error

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: claim(), range(2)))
        keys = [result for result in results if isinstance(result, bytes)]
        self.assertEqual(len(keys), 1)
        self.assertEqual([result.status_code for result in results if not isinstance(result, bytes)], [409])
        private = serialization.load_pem_private_key(keys[0], password=None)
        public = serialization.load_pem_public_key(approved["public_key"].encode())
        public.verify(private.sign(b"test"), b"test")
        with Session(self.engine) as session:
            member = session.scalar(select(Participant))
            self.assertIsNone(member.key_envelope)
            self.assertIsNotNone(member.key_claimed_at)
            self.assertNotIn("PRIVATE KEY", repr(session.execute(select(MemberSession)).all()))

    async def test_origin_validation_lockout_and_redaction(self):
        await self.create_account()
        for origin in ["http://evil.test", "null", ""]:
            response = await self.member.post("/v1/member/login", json={"code": "BANK-A", "password": self.password}, headers={"Origin": origin})
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        response = await self.member.post("/v1/member/login", json={"code": "BANK-A", "password": self.password, "unexpected": self.password})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(self.password, response.text)
        for _ in range(5):
            self.assertEqual((await self.sign_in(password="wrong")).status_code, 401)
        self.assertEqual((await self.sign_in()).status_code, 401)

    async def test_unavailable_and_tamper_preserve_ciphertext(self):
        await self.create_account()
        await self.sign_in()
        with Session(self.engine) as session, session.begin():
            member = session.scalar(select(Participant))
            member.key_envelope = base64.b64encode(secrets.token_bytes(64)).decode()
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "UNAVAILABLE")
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
        with Session(self.engine) as session, session.begin():
            member = session.scalar(select(Participant))
            self.assertIsNotNone(member.key_envelope)
            member.key_envelope = None
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "UNAVAILABLE")
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 409)

    async def test_expiry_reprovision_and_termination_revoke_access(self):
        await self.create_account()
        await self.sign_in()
        with Session(self.engine) as session, session.begin():
            session.scalar(select(MemberSession)).expires_at = utc_now() - timedelta(seconds=1)
        self.assertEqual((await self.member.get("/v1/member/me")).status_code, 401)
        await self.sign_in()
        await self.client.put("/v1/member/credentials/BANK-A", json={"password": self.password})
        self.assertEqual((await self.member.get("/v1/member/me")).status_code, 401)
        await self.sign_in()
        await self.client.patch("/v1/participants/BANK-A/status", json={"status": "TERMINATED", "reason": "Kiểm tra thu hồi"})
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 401)
        self.assertEqual((await self.sign_in()).status_code, 401)

    async def test_claim_rechecks_authorization_and_envelope_after_decrypt(self):
        decrypt = member_access.decrypt_key
        for change in ["revoked", "terminated", "expired", "envelope"]:
            with self.subTest(change=change):
                code = "BANK-" + change.upper()
                await self.create_account(code, "REG-" + change)
                await self.sign_in(code)
                now = utc_now()
                with Session(self.engine) as session, session.begin():
                    member = session.scalar(select(Participant).where(Participant.code == code))
                    identifier, original = member.id, member.key_envelope
                    session.scalar(select(MemberSession).where(MemberSession.participant_id == identifier)).expires_at = now + timedelta(seconds=1)

                def changed_during_decrypt(envelope, member_id):
                    pem = decrypt(envelope, member_id)
                    if change == "expired":
                        clock.return_value = now + timedelta(seconds=2)
                    else:
                        with Session(self.engine) as session, session.begin():
                            if change == "revoked":
                                session.execute(delete(MemberSession).where(MemberSession.participant_id == identifier))
                            elif change == "terminated":
                                session.get(Participant, identifier).status = "TERMINATED"
                            else:
                                session.get(Participant, identifier).key_envelope = original + "changed"
                    return pem

                with (
                    patch("modules.membership.services.member_access.utc_now", return_value=now) as clock,
                    patch("modules.membership.services.member_access.decrypt_key", side_effect=changed_during_decrypt),
                ):
                    response = await self.member.post("/v1/member/private-key")
                self.assertEqual(response.status_code, 409 if change == "envelope" else 401)
                self.assertNotIn("PRIVATE KEY", response.text)
                with Session(self.engine) as session:
                    member = session.get(Participant, identifier)
                    self.assertEqual(member.key_envelope, original + "changed" if change == "envelope" else original)
                    self.assertIsNone(member.key_claimed_at)

    async def test_ciphertext_is_bound_to_member_and_commit_failure_keeps_key(self):
        await self.create_account()
        await self.create_account("BANK-B", "REG-B")
        await self.sign_in()
        with Session(self.engine) as session, session.begin():
            a = session.scalar(select(Participant).where(Participant.code == "BANK-A"))
            b = session.scalar(select(Participant).where(Participant.code == "BANK-B"))
            original = a.key_envelope
            a.key_envelope = b.key_envelope
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
        with Session(self.engine) as session, session.begin():
            session.scalar(select(Participant).where(Participant.code == "BANK-A")).key_envelope = original

        def fail_commit(connection):
            raise SQLAlchemyError("test commit failure")

        event.listen(self.engine, "commit", fail_commit)
        try:
            response = await self.member.post("/v1/member/private-key")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("PRIVATE KEY", response.text)
        finally:
            event.remove(self.engine, "commit", fail_commit)
        with Session(self.engine) as session:
            a = session.scalar(select(Participant).where(Participant.code == "BANK-A"))
            self.assertTrue(a.key_envelope == original)
            self.assertIsNone(a.key_claimed_at)
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 200)

    async def test_missing_invalid_or_changed_delivery_secret_preserves_pending_key(self):
        await self.create_account()
        await self.sign_in()
        with Session(self.engine) as session:
            original = session.scalar(select(Participant)).key_envelope
        for secret in [None, SecretStr("invalid"), SecretStr(base64.b64encode(secrets.token_bytes(32)).decode())]:
            with self.subTest(secret_state="missing" if secret is None else "invalid_or_changed"):
                settings = self.settings.model_copy(update={"key_delivery_secret": secret})
                with patch("modules.membership.services.member_security.get_settings", return_value=settings):
                    self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "UNAVAILABLE")
                    self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
                with Session(self.engine) as session:
                    member = session.scalar(select(Participant))
                    self.assertTrue(member.key_envelope == original)
                    self.assertIsNone(member.key_claimed_at)
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "AVAILABLE")
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 200)

    async def test_all_cookie_mutations_require_origin_and_reject_cross_site(self):
        await self.create_account()
        await self.sign_in()
        for path in ["login", "logout", "private-key", "key-registration/challenge", "key-registration"]:
            for headers in [{"Origin": ""}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}]:
                response = await self.member.post(
                    f"/v1/member/{path}", headers=headers, **({"json": {"code": "BANK-A", "password": self.password}} if path == "login" else {})
                )
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["detail"]["code"], "ORIGIN_REJECTED")
        self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "AVAILABLE")
        async with keyed_client(transport=httpx.ASGITransport(app=app), base_url="http://participants.test") as anonymous:
            self.assertEqual((await anonymous.get("/v1/member/me")).status_code, 401)
            response = await anonymous.post("/v1/member/private-key", headers={"Origin": "http://portal.test"})
            self.assertEqual(response.status_code, 401)

    async def test_encryption_failure_rolls_back_approval(self):
        identifier = await self.submit()
        with patch("modules.membership.services.membership.encrypt_key", side_effect=ValueError("test encryption failure")):
            response = await self.approve(identifier)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE KEY", response.text)
        self.assertEqual((await self.client.get(f"/v1/membership-applications/{identifier}")).json()["status"], "PENDING")
        with Session(self.engine) as session:
            self.assertIsNone(session.scalar(select(Participant)))
        self.assertEqual((await self.approve(identifier)).status_code, 201)

    async def test_parallel_failures_lock_account_and_secure_cookie(self):
        await self.create_account()

        def wrong_login(_):
            try:
                member_access.login("BANK-A", "wrong")
            except Exception as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(list(pool.map(wrong_login, range(5))), [401] * 5)
        self.assertEqual((await self.sign_in()).status_code, 401)
        with Session(self.engine) as session, session.begin():
            session.scalar(select(Participant)).locked_until = utc_now() - timedelta(seconds=1)
        with patch("modules.membership.routes.member_access.get_settings", return_value=self.settings.model_copy(update={"secure_cookies": True})):
            response = await self.sign_in()
            self.assertEqual(response.status_code, 200)
            self.assertIn("Secure", response.headers["set-cookie"])
