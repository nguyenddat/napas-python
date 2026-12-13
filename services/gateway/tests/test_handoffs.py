import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from test_local_auth import PAYLOAD

from core.settings import Settings
from main import app
from modules.ingress.schemas.handoffs import HandoffResult
from modules.ingress.schemas.messages import IngressHeaders
from modules.ingress.services import handoffs
from modules.ingress.services.receipts import create_receipt
from services.gateway.common.base_model import Base
from services.gateway.common.type_formatters import utc_now


class HandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-handoff-")
        self.addCleanup(temporary.cleanup)
        engine = create_engine(f"sqlite:///{Path(temporary.name).as_posix()}/test.db")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        for target, value in [
            ("modules.ingress.services.receipts.get_engine", engine),
            ("modules.ingress.services.handoffs.get_engine", engine),
            ("modules.ingress.services.receipts.get_settings", Settings(_env_file=None, local_signed_ingress=True)),
            ("modules.ingress.services.receipts.authenticate", "test-fingerprint"),
        ]:
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.now = utc_now()
        self.receipt = create_receipt(
            PAYLOAD,
            IngressHeaders(x_participant_id="DEMO-BANK-A", x_nonce=uuid4().hex, x_timestamp=int(self.now.timestamp() * 1000)),
            self.now,
            "DEMO-MSG-001",
        )

    def test_concurrent_claim_fencing_expiry_and_ack_replay(self) -> None:
        with ThreadPoolExecutor(max_workers=5) as pool:
            claims = [claim for claim in pool.map(lambda _: handoffs.claim(), range(5)) if claim]
        self.assertEqual(len(claims), 1)
        first = claims[0]
        with patch("modules.ingress.services.handoffs.utc_now", return_value=self.now + timedelta(seconds=121)):
            second = handoffs.claim()
            self.assertNotEqual(first["lease_token"], second["lease_token"])
            data = HandoffResult(lease_token=UUID(first["lease_token"]), delivery_state="DELIVERED", payment_id=uuid4(), processing_state="ACCEPTED")
            with self.assertRaises(HTTPException) as caught:
                handoffs.finish(self.receipt.receipt_id, data)
            self.assertEqual(caught.exception.detail["code"], "HANDOFF_LEASE_LOST")
            data.lease_token = UUID(second["lease_token"])
            result = handoffs.finish(self.receipt.receipt_id, data)
            self.assertEqual(result["state"], "DELIVERED")
            self.assertEqual(handoffs.finish(self.receipt.receipt_id, data), result)
            self.assertIsNone(handoffs.claim())
        with self.assertRaises(HTTPException):
            handoffs.owned(self.receipt.receipt_id, "OTHER_BANK")

    def test_retry_backoff_exhaustion_and_explicit_requeue_keep_same_receipt(self) -> None:
        payment = uuid4()
        for attempt in range(1, 9):
            now = self.now + timedelta(hours=attempt)
            with patch("modules.ingress.services.handoffs.utc_now", return_value=now):
                claim = handoffs.claim()
                self.assertEqual(claim["attempts"], attempt)
                result = handoffs.finish(
                    self.receipt.receipt_id,
                    HandoffResult(
                        lease_token=UUID(claim["lease_token"]),
                        delivery_state="RETRY",
                        payment_id=payment,
                        processing_state="UNKNOWN",
                        reason="BANK_RESULT_UNKNOWN",
                    ),
                )
                self.assertIsNone(handoffs.claim())
                self.assertEqual(result["state"], "FAILED" if attempt == 8 else "PENDING")
        self.assertEqual(handoffs.get(self.receipt.receipt_id)["payment_id"], payment)
        handoffs.retry(self.receipt.receipt_id)
        claim = handoffs.claim()
        self.assertEqual((claim["receipt_id"], claim["attempts"], claim["payment_id"]), (self.receipt.receipt_id, 1, payment))
        with self.assertRaises(HTTPException) as caught:
            handoffs.finish(
                self.receipt.receipt_id,
                HandoffResult(lease_token=UUID(claim["lease_token"]), delivery_state="RETRY", payment_id=uuid4(), processing_state="UNKNOWN"),
            )
        self.assertEqual(caught.exception.detail["code"], "HANDOFF_PAYMENT_CONFLICT")

    def test_internal_endpoints_require_key_and_final_ack_evidence(self) -> None:
        with patch("core.security.get_settings", return_value=Settings(_env_file=None, internal_key="x" * 32)), TestClient(app) as client:
            self.assertEqual(client.post("/v1/gateway/handoffs/claim").status_code, 401)
            response = client.post("/v1/gateway/handoffs/claim", headers={"X-Internal-Key": "x" * 32})
            self.assertEqual(response.status_code, 200)
            identifier = str(self.receipt.receipt_id)
            self.assertEqual(
                client.post(
                    f"/v1/gateway/handoffs/{identifier}/result",
                    headers={"X-Internal-Key": "x" * 32},
                    json={"lease_token": response.json()["lease_token"], "delivery_state": "DELIVERED"},
                ).status_code,
                422,
            )


if __name__ == "__main__":
    unittest.main()
