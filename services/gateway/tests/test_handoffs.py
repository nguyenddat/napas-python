import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_local_auth import PAYLOAD

from core.settings import Settings
from database.idempotency import IdempotencyBase, IdempotencyError, IdempotentRequest
from database.session import create_database_engine
from database.testing import temporary_database
from main import app
from modules.ingress.schemas.handoffs import HandoffResult
from modules.ingress.schemas.messages import IngressHeaders
from modules.ingress.services import handoffs
from modules.ingress.services.receipts import create_receipt
from services.gateway.common.base_model import Base
from services.gateway.common.type_formatters import utc_now
from services.gateway.modules.ingress.models.local_auth import ReceiptHandoff


def request(scope: str, key: str | None = None, body: bytes = b"") -> IdempotentRequest:
    return IdempotentRequest(scope, "switching.worker", key or str(uuid4()), sha256(body).hexdigest())


def claim() -> dict | None:
    return handoffs.claim(request("gateway:handoff-claim"))[0]


def finish(receipt_id: UUID, data: HandoffResult) -> dict:
    return handoffs.finish(receipt_id, data, request("gateway:handoff-result"))[0]


def retry(receipt_id: UUID) -> dict:
    return handoffs.retry(receipt_id, request("gateway:handoff-retry"))[0]


class HandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-handoff-")
        self.addCleanup(temporary.cleanup)
        engine = self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        IdempotencyBase.metadata.create_all(engine)
        for target, value in [
            ("modules.ingress.services.receipts.get_engine", engine),
            ("modules.ingress.services.handoffs.get_engine", engine),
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
            "test-fingerprint",
            None,
            request("gateway:message"),
        )[0]

    def test_concurrent_claim_fencing_expiry_and_ack_replay(self) -> None:
        with ThreadPoolExecutor(max_workers=5) as pool:
            claims = [claim for claim in pool.map(lambda _: claim(), range(5)) if claim]
        self.assertEqual(len(claims), 1)
        first = claims[0]
        with patch("modules.ingress.services.handoffs.utc_now", return_value=self.now + timedelta(seconds=121)):
            second = claim()
            self.assertNotEqual(first["lease_token"], second["lease_token"])
            data = HandoffResult(lease_token=UUID(first["lease_token"]), delivery_state="DELIVERED", payment_id=uuid4(), processing_state="ACCEPTED")
            with self.assertRaises(HTTPException) as caught:
                finish(self.receipt.receipt_id, data)
            self.assertEqual(caught.exception.detail["code"], "HANDOFF_LEASE_LOST")
            data.lease_token = UUID(second["lease_token"])
            result = finish(self.receipt.receipt_id, data)
            self.assertEqual(result["state"], "DELIVERED")
            self.assertEqual(finish(self.receipt.receipt_id, data), result)
            self.assertIsNone(claim())
        with self.assertRaises(HTTPException):
            handoffs.owned(self.receipt.receipt_id, "OTHER_BANK")

    def test_parallel_workers_skip_rows_locked_by_another_claim(self) -> None:
        second = create_receipt(
            PAYLOAD.replace(b"DEMO-MSG-001", b"DEMO-MSG-002"),
            IngressHeaders(x_participant_id="DEMO-BANK-B", x_nonce=uuid4().hex, x_timestamp=int(self.now.timestamp() * 1000)),
            self.now,
            "DEMO-MSG-002",
            "test-fingerprint-2",
            None,
            request("gateway:message"),
        )[0]
        # Worker khác đang giữ khóa dòng của việc đầu (chưa commit): claim không chờ mà lấy việc kế tiếp, rồi trả rỗng khi hết.
        with Session(self.engine) as holder, holder.begin():
            holder.execute(select(ReceiptHandoff).where(ReceiptHandoff.receipt_id == self.receipt.receipt_id).with_for_update()).scalar_one()
            with ThreadPoolExecutor(max_workers=1) as pool:
                claimed = pool.submit(claim).result(timeout=5)
                self.assertEqual(claimed["receipt_id"], str(second.receipt_id))
                self.assertIsNone(pool.submit(claim).result(timeout=5))
        self.assertEqual(claim()["receipt_id"], str(self.receipt.receipt_id))

    def test_retry_backoff_exhaustion_and_explicit_requeue_keep_same_receipt(self) -> None:
        payment = uuid4()
        for attempt in range(1, 9):
            now = self.now + timedelta(hours=attempt)
            with patch("modules.ingress.services.handoffs.utc_now", return_value=now):
                leased = claim()
                self.assertEqual(leased["attempts"], attempt)
                result = finish(
                    self.receipt.receipt_id,
                    HandoffResult(
                        lease_token=UUID(leased["lease_token"]),
                        delivery_state="RETRY",
                        payment_id=payment,
                        processing_state="UNKNOWN",
                        reason="BANK_RESULT_UNKNOWN",
                    ),
                )
                self.assertIsNone(claim())
                self.assertEqual(result["state"], "FAILED" if attempt == 8 else "PENDING")
        self.assertEqual(handoffs.get(self.receipt.receipt_id)["payment_id"], payment)
        retry(self.receipt.receipt_id)
        leased = claim()
        self.assertEqual((leased["receipt_id"], leased["attempts"], leased["payment_id"]), (str(self.receipt.receipt_id), 1, str(payment)))
        with self.assertRaises(HTTPException) as caught:
            finish(
                self.receipt.receipt_id,
                HandoffResult(lease_token=UUID(leased["lease_token"]), delivery_state="RETRY", payment_id=uuid4(), processing_state="UNKNOWN"),
            )
        self.assertEqual(caught.exception.detail["code"], "HANDOFF_PAYMENT_CONFLICT")

    def test_same_key_replays_claim_and_ack_without_new_lease(self) -> None:
        # Worker mất phản hồi claim gửi lại cùng khóa: nhận đúng lease đã cấp, không tăng lượt và không giữ việc khác.
        same = request("gateway:handoff-claim")
        first, replayed = handoffs.claim(same)
        self.assertFalse(replayed)
        again, replayed = handoffs.claim(same)
        self.assertTrue(replayed)
        self.assertEqual((again["lease_token"], again["attempts"]), (first["lease_token"], 1))
        data = HandoffResult(lease_token=UUID(first["lease_token"]), delivery_state="DELIVERED", payment_id=uuid4(), processing_state="ACCEPTED")
        ack = request("gateway:handoff-result", body=data.model_dump_json().encode())
        result, replayed = handoffs.finish(self.receipt.receipt_id, data, ack)
        self.assertFalse(replayed)
        self.assertEqual(handoffs.finish(self.receipt.receipt_id, data, ack), (result, True))
        # Cùng khóa ack nhưng nội dung khác: 422, không đổi bằng chứng đã ghi.
        with self.assertRaises(IdempotencyError) as caught:
            handoffs.finish(self.receipt.receipt_id, data, IdempotentRequest(ack.scope, ack.principal, ack.key, "0" * 64))
        self.assertEqual(caught.exception.code, "IDEMPOTENCY_KEY_REUSED")
        self.assertEqual(handoffs.get(self.receipt.receipt_id)["state"], "DELIVERED")

    def test_internal_endpoints_require_key_and_final_ack_evidence(self) -> None:
        with patch("core.security.get_settings", return_value=Settings(_env_file=None, internal_key="x" * 32)), TestClient(app) as client:
            self.assertEqual(client.post("/v1/gateway/handoffs/claim").status_code, 401)
            missing = client.post("/v1/gateway/handoffs/claim", headers={"X-Internal-Key": "x" * 32})
            self.assertEqual((missing.status_code, missing.json()["detail"]["code"]), (400, "IDEMPOTENCY_KEY_REQUIRED"))
            headers = {"X-Internal-Key": "x" * 32, "Idempotency-Key": str(uuid4())}
            response = client.post("/v1/gateway/handoffs/claim", headers=headers)
            self.assertEqual(response.status_code, 200)
            replay = client.post("/v1/gateway/handoffs/claim", headers=headers)
            self.assertEqual((replay.json(), replay.headers["Idempotent-Replayed"]), (response.json(), "true"))
            identifier = str(self.receipt.receipt_id)
            self.assertEqual(
                client.post(
                    f"/v1/gateway/handoffs/{identifier}/result",
                    headers={"X-Internal-Key": "x" * 32, "Idempotency-Key": str(uuid4())},
                    json={"lease_token": response.json()["lease_token"], "delivery_state": "DELIVERED"},
                ).status_code,
                422,
            )


if __name__ == "__main__":
    unittest.main()
