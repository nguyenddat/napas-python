import base64
import secrets
import ssl
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import httpx
import test_member_access
import test_membership
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from idempotency_support import fresh_context
from sqlalchemy import event, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import migrate_key_escrow
from modules.membership.schemas.membership import Approval
from modules.membership.services import member_access, membership
from modules.membership.services.member_security import decrypt_key
from services.participants.modules.membership.models.membership import Participant


class KmsMembershipTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_member_access.MemberAccessTests.asyncSetUp
    submit = test_membership.MembershipTests.submit
    approve = test_membership.MembershipTests.approve
    create_account = test_member_access.MemberAccessTests.create_account
    sign_in = test_member_access.MemberAccessTests.sign_in

    def enable_kms(self):
        self.kms_settings = self.settings.model_copy(update={"openbao_url": "https://bao.test", "allow_admin_key_export": True})
        cipher = AESGCM(secrets.token_bytes(32))

        def request(settings, operation, value, member_id):
            if operation == "encrypt":
                nonce = secrets.token_bytes(12)
                data = nonce + cipher.encrypt(nonce, base64.b64decode(value), member_id.encode())
                return "vault:v1:" + base64.b64encode(data).decode()
            data = base64.b64decode(value.removeprefix("vault:v1:"))
            return base64.b64encode(cipher.decrypt(data[:12], data[12:], member_id.encode())).decode()

        for target in ["modules.membership.services.member_security.get_settings", "migrate_key_escrow.get_settings"]:
            mock = patch(target, return_value=self.kms_settings)
            mock.start()
            self.addCleanup(mock.stop)
        mock = patch("modules.membership.services.transit.request", side_effect=request)
        client = mock.start()
        self.addCleanup(mock.stop)
        return client

    def rows(self):
        with Session(self.engine) as session:
            return [dict(row._mapping) for row in session.execute(select(*Participant.__table__.columns).order_by(Participant.code))]

    async def test_kms_claim_binding_outage_and_commit_rollback(self):
        self.enable_kms()
        first = await self.create_account()
        second = await self.create_account("BANK-B", "REG-B")
        self.assertNotEqual(first["public_key"], second["public_key"])
        await self.sign_in()
        original = self.rows()
        self.assertTrue(all(row["key_envelope"].startswith("openbao:v1:") for row in original))
        with Session(self.engine) as session, session.begin():
            session.get(Participant, UUID(first["id"])).key_envelope = original[1]["key_envelope"]
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
        with Session(self.engine) as session, session.begin():
            session.get(Participant, UUID(first["id"])).key_envelope = original[0]["key_envelope"]
        original = self.rows()
        for error in [
            httpx.ReadTimeout("outage"),
            httpx.HTTPStatusError("denied", request=httpx.Request("POST", "https://bao.test"), response=httpx.Response(403)),
        ]:
            with patch("modules.membership.services.transit.request", side_effect=error):
                self.assertEqual((await self.member.get("/v1/member/me")).json()["key_status"], "UNAVAILABLE")
                self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
            self.assertEqual(self.rows(), original)

        def fail_commit(connection):
            raise SQLAlchemyError("test commit")

        event.listen(self.engine, "commit", fail_commit)
        try:
            self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 503)
        finally:
            event.remove(self.engine, "commit", fail_commit)
        self.assertEqual(self.rows(), original)
        token = self.member.cookies.get("napas_member_session", domain="", path="/")

        def claim(_):
            try:
                return member_access.claim_key(token, fresh_context())
            except Exception as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(claim, range(2)))
        keys = [result for result in results if isinstance(result, bytes)]
        self.assertEqual(len(keys), 1)
        self.assertEqual([result for result in results if not isinstance(result, bytes)], [409])
        private = serialization.load_pem_private_key(keys[0], password=None)
        serialization.load_pem_public_key(first["public_key"].encode()).verify(private.sign(b"test"), b"test")
        self.assertEqual((await self.member.post("/v1/member/private-key")).status_code, 409)

    async def test_kms_approval_failure_and_racing_review(self):
        self.enable_kms()
        identifier = await self.submit()
        with patch("modules.membership.services.transit.request", side_effect=httpx.ReadTimeout("test outage")):
            self.assertEqual((await self.approve(identifier)).status_code, 503)
        self.assertEqual(self.rows(), [])
        self.assertEqual((await self.client.get(f"/v1/membership-applications/{identifier}")).json()["status"], "PENDING")

        def approve(_):
            try:
                membership.approve_application(
                    UUID(identifier),
                    Approval(participant_code="BANK-A", reason="test"),
                    "participants.admin",
                    fresh_context().bind("t", "participants.admin"),
                )
                return 201
            except Exception as error:
                return error.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(approve, range(2))), [201, 409])
        self.assertEqual(len(self.rows()), 1)

    async def test_malformed_encrypt_response_rolls_back_approval(self):
        identifier = await self.submit()
        context = ssl.create_default_context()
        real_client = httpx.Client
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"data": {"ciphertext": "vault:v1:!!!"}}))
        with tempfile.TemporaryDirectory() as directory:
            token = Path(directory) / "token"
            token.write_text("test-only", encoding="ascii")
            settings = self.settings.model_copy(update={"openbao_url": "https://bao.test", "openbao_token_file": token, "openbao_ca_file": token})
            with (
                patch("modules.membership.services.member_security.get_settings", return_value=settings),
                patch("ssl.create_default_context", return_value=context),
                patch("httpx.Client", side_effect=lambda **options: real_client(transport=transport, **options)),
            ):
                response = await self.approve(identifier)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("PRIVATE KEY", response.text)
        self.assertEqual(self.rows(), [])
        self.assertEqual((await self.client.get(f"/v1/membership-applications/{identifier}")).json()["status"], "PENDING")

    async def test_default_missing_config_and_partial_kms_do_not_export(self):
        identifier = await self.submit()
        for changes in [
            {"key_delivery_secret": None},
            {"openbao_url": "", "allow_admin_key_export": True},
            {"openbao_token_file": "missing-file", "allow_admin_key_export": True},
        ]:
            with patch("modules.membership.services.member_security.get_settings", return_value=self.settings.model_copy(update=changes)):
                response = await self.approve(identifier)
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("PRIVATE KEY", response.text)
        self.assertEqual(self.rows(), [])

    async def test_migration_dry_run_rewrap_preserves_all_other_columns(self):
        await self.create_account()
        await self.create_account("BANK-B", "REG-B")
        with Session(self.engine) as session, session.begin():
            member = session.scalar(select(Participant).where(Participant.code == "BANK-A"))
            member.key_envelope = member.key_envelope.removeprefix("aesgcm:v1:")
        original = self.rows()
        expected = [decrypt_key(row["key_envelope"], str(row["id"])) for row in original]
        self.enable_kms()
        self.assertEqual(migrate_key_escrow.migrate(), 2)
        self.assertEqual(self.rows(), original)
        self.assertEqual(migrate_key_escrow.migrate(True), 2)
        for before, after, pem in zip(original, self.rows(), expected):
            self.assertTrue(after["key_envelope"].startswith("openbao:v1:"))
            self.assertEqual(decrypt_key(after["key_envelope"], str(after["id"])), pem)
            self.assertEqual(
                {key: value for key, value in before.items() if key != "key_envelope"},
                {key: value for key, value in after.items() if key != "key_envelope"},
            )
        self.assertEqual(migrate_key_escrow.migrate(True), 0)

    async def test_migration_failure_or_concurrent_change_rolls_back_batch(self):
        await self.create_account()
        await self.create_account("BANK-B", "REG-B")
        original = self.rows()
        self.enable_kms()
        encrypt = migrate_key_escrow.encrypt_key
        calls = 0

        def failing_encrypt(pem, identifier):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ValueError("test error after first update")
            return encrypt(pem, identifier)

        with patch("migrate_key_escrow.encrypt_key", side_effect=failing_encrypt), self.assertRaises(ValueError):
            migrate_key_escrow.migrate(True)
        self.assertEqual(self.rows(), original)

        def change_before_update(connection, cursor, statement, parameters, context, many):
            if statement.startswith("UPDATE participants SET key_envelope"):
                cursor.execute("UPDATE participants SET key_envelope=NULL")

        event.listen(self.engine, "before_cursor_execute", change_before_update)
        try:
            with self.assertRaises(ValueError):
                migrate_key_escrow.migrate(True)
        finally:
            event.remove(self.engine, "before_cursor_execute", change_before_update)
        self.assertEqual(self.rows(), original)
