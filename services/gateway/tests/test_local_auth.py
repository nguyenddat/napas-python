import base64
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import Settings
from main import app
from modules.health.routes import ready
from modules.ingress.exceptions import ReceiptStorageError
from modules.ingress.routes.status import lookup
from modules.ingress.schemas.messages import IngressHeaders
from modules.ingress.services.local_auth import authenticate, signed_bytes, validate_profile
from modules.ingress.services.receipts import create_receipt
from modules.ingress.services.validation import validate_message
from services.gateway.common.base_model import Base
from services.gateway.common.type_formatters import utc_now
from services.gateway.modules.ingress.models.local_auth import LocalAuthorization, LocalNonce, ReceiptHandoff
from services.gateway.modules.ingress.models.receipt import IngressReceipt

EXAMPLE = (Path(__file__).resolve().parents[3] / "docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml").read_bytes()
PAYLOAD = EXAMPLE.replace(b"SIMULATOR", b"BANK_DEMO").replace(b"DEMO-PAYMENT-001", b"DEMO-MSG-001")


class LocalIngressTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-signed-ingress-")
        self.addCleanup(temporary.cleanup)
        self.engine = create_engine(f"sqlite:///{Path(temporary.name).as_posix()}/test.db")
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.settings = Settings(_env_file=None, local_signed_ingress=True, participants_key="x" * 32, internal_key="i" * 32)
        self.key = Ed25519PrivateKey.generate()
        self.pem = self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        for target, value in [
            ("modules.ingress.services.receipts.get_engine", self.engine),
            ("modules.ingress.services.receipts.get_settings", self.settings),
            ("modules.ingress.services.local_auth.get_settings", self.settings),
        ]:
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.now = utc_now()
        self.headers = self.sign()

    def sign(self, payload: bytes = PAYLOAD, **changes) -> IngressHeaders:
        headers = IngressHeaders(x_participant_id="DEMO-BANK-A", x_nonce=uuid4().hex, x_timestamp=int(self.now.timestamp() * 1000))
        headers = headers.model_copy(update=changes)
        headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers))).decode()
        return headers

    def upstream(self, **changes):
        return httpx.Response(
            200,
            json={"code": "DEMO-BANK-A", "status": "ACTIVE", "public_key": self.pem, **changes},
            request=httpx.Request("GET", "http://participants.test"),
        )

    def test_signature_exact_bytes_identity_freshness_and_profile(self) -> None:
        self.assertEqual(validate_message(PAYLOAD), "DEMO-MSG-001")
        with patch("httpx.Client.get", return_value=self.upstream()):
            self.assertTrue(authenticate(PAYLOAD, self.headers, self.now))
            for payload, headers in [
                (PAYLOAD + b"\n", self.headers),
                (PAYLOAD, self.headers.model_copy(update={"x_signature": None})),
                (PAYLOAD, self.sign(x_timestamp=self.headers.x_timestamp - 300001)),
                (PAYLOAD, self.sign(x_timestamp=self.headers.x_timestamp + 300001)),
                (PAYLOAD, self.headers.model_copy(update={"x_participant_id": "OTHER"})),
                (PAYLOAD, self.headers.model_copy(update={"x_nonce": "bad\nnonce"})),
            ]:
                with self.assertRaises(HTTPException) as caught:
                    authenticate(payload, headers, self.now)
                self.assertEqual(caught.exception.status_code, 401)
        with patch("httpx.Client.get", return_value=self.upstream(status="SUSPENDED")):
            with self.assertRaises(HTTPException) as caught:
                authenticate(PAYLOAD, self.headers, self.now)
            self.assertEqual(caught.exception.status_code, 401)
        with patch("httpx.Client.get", side_effect=httpx.ConnectError("offline")):
            with self.assertRaises(HTTPException) as caught:
                authenticate(PAYLOAD, self.headers, self.now)
            self.assertEqual(caught.exception.status_code, 503)
        for key in [None, "not-a-public-key"]:
            with patch("httpx.Client.get", return_value=self.upstream(public_key=key)):
                with self.assertRaises(HTTPException) as caught:
                    authenticate(PAYLOAD, self.headers, self.now)
                self.assertEqual(caught.exception.status_code, 503)
        validate_profile(PAYLOAD, "DEMO-BANK-A", "DEMO-MSG-001")
        for invalid in [
            PAYLOAD.replace(b"500000", b"0.1"),
            PAYLOAD.replace(b"VND", b"USD"),
            PAYLOAD.replace(b"DEMO-BANK-A", b"OTHER"),
            PAYLOAD.replace(b"BANK_DEMO", b"OTHER"),
        ]:
            with self.assertRaises(HTTPException) as caught:
                validate_profile(invalid, "DEMO-BANK-A", "DEMO-MSG-001")
            self.assertEqual(caught.exception.status_code, 422)

    def test_durable_nonce_and_message_idempotency_conflicts_and_concurrency(self) -> None:
        with patch("httpx.Client.get", return_value=self.upstream()), ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: create_receipt(PAYLOAD, self.headers, self.now, "DEMO-MSG-001"), range(5)))
            identifier = results[0].receipt_id
            self.assertEqual({result.receipt_id for result in results}, {identifier})
            fresh = self.sign()
            self.assertEqual(create_receipt(PAYLOAD, fresh, self.now, "DEMO-MSG-001").receipt_id, identifier)
            for headers, expected in [
                (self.sign(PAYLOAD + b"\n"), "INGRESS_MESSAGE_CONFLICT"),
                (self.sign(PAYLOAD + b"\n", x_nonce=self.headers.x_nonce), "INGRESS_NONCE_CONFLICT"),
            ]:
                with self.assertRaises(HTTPException) as caught:
                    create_receipt(PAYLOAD + b"\n", headers, self.now, "DEMO-MSG-001")
                self.assertEqual(caught.exception.detail["code"], expected)
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 1)
            self.assertEqual(session.scalar(select(func.count()).select_from(LocalAuthorization)), 1)
            self.assertEqual(session.scalar(select(func.count()).select_from(LocalNonce)), 2)
            self.assertEqual(session.get(IngressReceipt, identifier).verification_status, "PENDING")

    def test_commit_failure_rolls_back_receipt_nonce_and_authorization(self) -> None:
        def fail_commit(session):
            raise SQLAlchemyError("isolated commit failure")

        event.listen(Session, "before_commit", fail_commit)
        try:
            with patch("httpx.Client.get", return_value=self.upstream()), self.assertRaises(ReceiptStorageError):
                create_receipt(PAYLOAD, self.headers, self.now, "DEMO-MSG-001")
        finally:
            event.remove(Session, "before_commit", fail_commit)
        with Session(self.engine) as session:
            for model in [IngressReceipt, LocalNonce, LocalAuthorization, ReceiptHandoff]:
                self.assertEqual(session.scalar(select(func.count()).select_from(model)), 0)

    def test_readiness_checks_schema_and_signed_participants_dependency(self) -> None:
        with (
            patch("modules.health.routes.get_engine", return_value=self.engine),
            patch("modules.health.routes.get_settings", return_value=self.settings),
        ):
            with patch("httpx.Client.get", return_value=self.upstream()):
                self.assertEqual(ready().status_code, 200)
            with patch("httpx.Client.get", side_effect=httpx.ConnectError("offline")):
                self.assertEqual(ready().status_code, 503)
            self.settings.participants_key = None
            self.assertEqual(ready().status_code, 503)
            self.settings.participants_key = self.settings.internal_key
            self.settings.internal_key = None
            self.assertEqual(ready().status_code, 503)

    def test_default_entrypoint_fails_closed_without_signature_or_auth_configuration(self) -> None:
        with patch.dict(os.environ):
            os.environ.pop("NAPAS_LOCAL_SIGNED_INGRESS", None)
            settings = Settings(_env_file=None, participants_key=None, internal_key=None)
        with (
            patch("modules.ingress.services.receipts.get_settings", return_value=settings),
            patch("modules.ingress.services.local_auth.get_settings", return_value=settings),
            patch("modules.health.routes.get_settings", return_value=settings),
            patch("modules.health.routes.get_engine", return_value=self.engine),
            patch("modules.ingress.services.receipts.get_engine") as storage,
            TestClient(app) as client,
        ):
            headers = {
                "Content-Type": "application/xml",
                "X-Participant-ID": self.headers.x_participant_id,
                "X-Timestamp": str(self.headers.x_timestamp),
                "X-Nonce": self.headers.x_nonce,
                "Cookie": "napas_member_session=portal-cookie-is-not-bank-auth",
            }
            unsigned = client.post("/v1/gateway/message", content=PAYLOAD, headers=headers)
            self.assertEqual(unsigned.status_code, 401)
            self.assertEqual(unsigned.json()["detail"]["code"], "INGRESS_AUTHENTICATION_FAILED")
            signed = client.post("/v1/gateway/message", content=PAYLOAD, headers={**headers, "X-Signature": self.headers.x_signature})
            self.assertEqual(signed.status_code, 503)
            self.assertEqual(signed.json()["detail"]["code"], "INGRESS_AUTH_NOT_CONFIGURED")
            storage.assert_not_called()
            self.assertEqual(client.get("/ready").status_code, 503)

    def test_signed_status_checks_path_ownership_and_live_processing_settlement(self) -> None:
        from pydantic import SecretStr

        self.settings.internal_key = SecretStr("i" * 32)
        with patch("httpx.Client.get", return_value=self.upstream()):
            receipt = create_receipt(PAYLOAD, self.headers, self.now, "DEMO-MSG-001")
        payload = json.dumps({"receipt_id": str(receipt.receipt_id)}).encode()
        headers = self.sign(payload)
        with (
            patch("modules.ingress.routes.status.get_settings", return_value=self.settings),
            patch("modules.ingress.services.handoffs.get_engine", return_value=self.engine),
        ):
            with patch("httpx.Client.get", return_value=self.upstream()), self.assertRaises(HTTPException) as caught:
                lookup(payload, headers, self.now)
            self.assertEqual(caught.exception.status_code, 401)
            headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers, "/v1/gateway/status"))).decode()
            payment = {
                "id": str(uuid4()),
                "receipt_id": str(receipt.receipt_id),
                "source_bank": "DEMO-BANK-A",
                "processing_state": "ACCEPTED",
                "settlement_state": "PENDING",
            }
            response = httpx.Response(200, json=payment, request=httpx.Request("GET", "http://switch.test"))
            with patch("httpx.Client.get", side_effect=[self.upstream(), response]):
                result = lookup(payload, headers, self.now)
            self.assertEqual((result["processing_state"], result["settlement_state"]), ("ACCEPTED", "PENDING"))
            headers.x_participant_id = "OTHER"
            headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers, "/v1/gateway/status"))).decode()
            with patch("httpx.Client.get", return_value=self.upstream(code="OTHER")), self.assertRaises(HTTPException) as caught:
                lookup(payload, headers, self.now)
            self.assertEqual(caught.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
