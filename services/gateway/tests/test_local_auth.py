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
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import Settings
from database.idempotency import IdempotencyBase, IdempotencyError, IdempotencyRecord
from database.session import create_database_engine
from database.testing import temporary_database
from main import app
from modules.health.routes import ready, ready_dependencies
from modules.ingress.exceptions import ReceiptStorageError
from modules.ingress.routes.account_inquiry import inquire
from modules.ingress.routes.clearing_report import report
from modules.ingress.routes.status import lookup
from modules.ingress.schemas.messages import IngressHeaders
from modules.ingress.services.directory import PATH, directory
from modules.ingress.services.local_auth import authenticate, signed_bytes, validate_profile
from modules.ingress.services.messages import accept_message
from modules.ingress.services.validation import validate_message
from services.gateway.common.app_exceptions import AppException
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
        self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        IdempotencyBase.metadata.create_all(self.engine)
        self.settings = Settings(
            _env_file=None,
            local_signed_ingress=True,
            participants_url="http://127.0.0.1:8001",
            participants_lookup_key="l" * 32,
            internal_key="i" * 32,
            settlement_key="t" * 32,
        )
        self.key = Ed25519PrivateKey.generate()
        self.pem = self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        # Participants giả theo hợp đồng tra cứu nội bộ; switching giả chỉ dùng cho tra cứu trạng thái có ký.
        self.participants = {}
        self.participant_error = None
        self.switch_response = None
        self.settlement_responses = {}
        self.requests = []

        def upstream(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            if request.url.path.startswith("/internal/v1/participants/"):
                if self.participant_error is not None:
                    raise self.participant_error
                code = request.url.path.rsplit("/", 1)[-1]
                return httpx.Response(200, json=self.participants.get(code, {"status": "ACTIVE", "public_key": self.pem}))
            if request.url.port == 8003:
                assert request.headers["X-Gateway-Key"] == "t" * 32
                return self.settlement_responses.get(request.url.path, httpx.Response(404))
            return self.switch_response

        client_type = httpx.Client
        for target, options in [
            ("modules.ingress.services.receipts.get_engine", {"return_value": self.engine}),
            ("modules.ingress.services.messages.get_settings", {"return_value": self.settings}),
            ("modules.ingress.services.participants.get_settings", {"return_value": self.settings}),
            ("httpx.Client", {"side_effect": lambda **kwargs: client_type(transport=httpx.MockTransport(upstream), **kwargs)}),
        ]:
            mocked = patch(target, **options)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.now = utc_now()
        self.headers = self.sign()

    def sign(self, payload: bytes = PAYLOAD, **changes) -> IngressHeaders:
        headers = IngressHeaders(
            x_participant_id="DEMO-BANK-A", x_nonce=uuid4().hex, x_timestamp=int(self.now.timestamp() * 1000), idempotency_key=str(uuid4())
        )
        headers = headers.model_copy(update=changes)
        headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers))).decode()
        return headers

    def sign_for(self, payload: bytes, path: str) -> IngressHeaders:
        headers = self.sign(payload)
        headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers, path))).decode()
        return headers

    def assert_failure(self, status: int, payload: bytes = PAYLOAD, headers: IngressHeaders | None = None) -> None:
        with self.assertRaises((HTTPException, AppException)) as caught:
            authenticate(payload, headers or self.headers, self.now)
        self.assertEqual(caught.exception.status_code, status)

    def count(self, model) -> int:
        with Session(self.engine) as session:
            return session.scalar(select(func.count()).select_from(model))

    def test_signature_exact_bytes_identity_freshness_and_profile(self) -> None:
        self.assertEqual(validate_message(PAYLOAD, "DEMO-BANK-A"), ("DEMO-MSG-001", ["DEMO-BANK-A", "DEMO-BANK-B"]))
        self.assertTrue(authenticate(PAYLOAD, self.headers, self.now))
        for request in self.requests:
            self.assertEqual(request.url.path, "/internal/v1/participants/DEMO-BANK-A")
            self.assertEqual(request.headers["X-Gateway-Key"], "l" * 32)
            self.assertNotIn("X-Admin-Key", request.headers)
        for payload, headers in [
            (PAYLOAD + b"\n", self.headers),
            (PAYLOAD, self.headers.model_copy(update={"x_signature": None})),
            (PAYLOAD, self.sign(x_timestamp=self.headers.x_timestamp - 300001)),
            (PAYLOAD, self.sign(x_timestamp=self.headers.x_timestamp + 300001)),
            (PAYLOAD, self.headers.model_copy(update={"x_participant_id": "OTHER"})),
            (PAYLOAD, self.headers.model_copy(update={"x_nonce": "bad\nnonce"})),
        ]:
            self.assert_failure(401, payload, headers)
        # Danh tính không ACTIVE hoặc không tồn tại bị từ chối dù chữ ký đúng.
        for status in ["INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"]:
            self.participants["DEMO-BANK-A"] = {"status": status, "public_key": self.pem if status != "UNKNOWN" else None}
            self.assert_failure(401)
        # Khóa khác trong registry làm chữ ký cũ không còn hợp lệ.
        other = Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        self.participants["DEMO-BANK-A"] = {"status": "ACTIVE", "public_key": other.decode()}
        self.assert_failure(401)
        for key in [None, "not-a-public-key"]:
            self.participants["DEMO-BANK-A"] = {"status": "ACTIVE", "public_key": key}
            self.assert_failure(503)
        self.participants.clear()
        self.participant_error = httpx.ConnectError("offline")
        self.assert_failure(503)
        self.participant_error = None
        self.assertEqual(str(validate_profile(PAYLOAD, "DEMO-BANK-A", "DEMO-MSG-001")), "3f2b8c1e-5d4a-4e6f-9a7b-1c2d3e4f5a6b")
        # Envelope V2 ký cả Idempotency-Key: đổi khóa sau khi ký làm hỏng chữ ký.
        self.assert_failure(401, PAYLOAD, self.headers.model_copy(update={"idempotency_key": str(uuid4())}))
        for invalid in [
            PAYLOAD.replace(b"<UETR>3f2b8c1e-5d4a-4e6f-9a7b-1c2d3e4f5a6b</UETR>", b""),
            PAYLOAD.replace(b"3f2b8c1e-5d4a-4e6f", b"3f2b8c1e-5d4a-1e6f"),
            PAYLOAD.replace(b"500000", b"0.1"),
            PAYLOAD.replace(b"VND", b"USD"),
            PAYLOAD.replace(b"DEMO-BANK-A", b"OTHER"),
            PAYLOAD.replace(b"BANK_DEMO", b"OTHER"),
        ]:
            with self.assertRaises(HTTPException) as caught:
                validate_profile(invalid, "DEMO-BANK-A", "DEMO-MSG-001")
            self.assertEqual(caught.exception.status_code, 422)

    def test_signed_mode_checks_receiver_after_sender_and_stores_nothing_on_rejection(self) -> None:
        for status in ["INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"]:
            self.requests.clear()
            self.participants["DEMO-BANK-B"] = {"status": status, "public_key": None}
            with self.assertRaises(AppException) as caught:
                accept_message(PAYLOAD, self.sign(), self.now)
            self.assertEqual((caught.exception.status_code, caught.exception.code), (422, "PARTICIPANT_UNACCEPTABLE"))
            self.assertEqual([request.url.path.rsplit("/", 1)[-1] for request in self.requests], ["DEMO-BANK-A", "DEMO-BANK-B"])
        # Chữ ký sai bị từ chối trước khi tra cứu bên nhận.
        self.requests.clear()
        with self.assertRaises(HTTPException) as caught:
            accept_message(PAYLOAD, self.headers.model_copy(update={"x_signature": base64.b64encode(b"x" * 64).decode()}), self.now)
        self.assertEqual(caught.exception.status_code, 401)
        self.assertEqual(len(self.requests), 1)
        for model in [IngressReceipt, LocalNonce, LocalAuthorization, ReceiptHandoff]:
            self.assertEqual(self.count(model), 0)

    def capture(self, payload: bytes, headers: IngressHeaders) -> HTTPException:
        with self.assertRaises(HTTPException) as caught:
            accept_message(payload, headers, self.now)
        return caught.exception

    def test_idempotency_key_nonce_replay_and_business_duplicates(self) -> None:
        # 1. Năm lần gửi đồng thời cùng Idempotency-Key, mỗi lần ký lại với nonce mới: một receipt, bốn lần phát lại.
        key = str(uuid4())
        signed = [self.sign(idempotency_key=key) for _ in range(5)]
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda headers: accept_message(PAYLOAD, headers, self.now), signed))
        identifier = results[0][0].receipt_id
        self.assertEqual({result.receipt_id for result, _ in results}, {identifier})
        self.assertEqual(sorted(replayed for _, replayed in results), [False, True, True, True, True])
        # 2. Nonce đã dùng bị từ chối, kể cả request ký giống hệt (cùng khóa, cùng bytes) — nonce chỉ chống replay.
        self.assertEqual(self.capture(PAYLOAD, signed[0]).detail["code"], "INGRESS_NONCE_REPLAYED")
        # 3. Cùng khóa nhưng bytes khác là lỗi bên gọi, không tạo receipt.
        with self.assertRaises(IdempotencyError) as caught:
            accept_message(PAYLOAD + b"\n", self.sign(PAYLOAD + b"\n", idempotency_key=key), self.now)
        self.assertEqual((caught.exception.status_code, caught.exception.code), (422, "IDEMPOTENCY_KEY_REUSED"))
        # 4. Khóa mới cho MsgId đã nhận là trùng lệnh nghiệp vụ; gửi đồng thời vẫn không tạo receipt thứ hai.
        with ThreadPoolExecutor(max_workers=5) as pool:
            errors = list(pool.map(lambda headers: self.capture(PAYLOAD, headers), [self.sign() for _ in range(5)]))
        self.assertEqual(
            {(error.status_code, error.detail["code"], error.detail["receipt_id"]) for error in errors},
            {(409, "INGRESS_DUPLICATE_MESSAGE", str(identifier))},
        )
        # 5. UETR đã dùng cho MsgId khác là trùng nghiệp vụ toàn hệ thống; không trả receipt của lệnh kia.
        other = PAYLOAD.replace(b"DEMO-MSG-001", b"DEMO-MSG-002")
        error = self.capture(other, self.sign(other))
        self.assertEqual((error.status_code, error.detail["code"]), (409, "INGRESS_DUPLICATE_UETR"))
        self.assertNotIn("receipt_id", error.detail)
        self.assertEqual(self.count(IngressReceipt), 1)
        self.assertEqual(self.count(LocalAuthorization), 1)
        self.assertEqual(self.count(LocalNonce), 5)  # nonce gốc và 4 nonce của các lần phát lại hợp lệ
        self.assertEqual(self.count(ReceiptHandoff), 1)
        self.assertEqual(self.count(IdempotencyRecord), 1)
        with Session(self.engine) as session:
            self.assertEqual(session.get(IngressReceipt, identifier).verification_status, "PENDING")
            self.assertEqual(str(session.scalar(select(LocalAuthorization.uetr))), "3f2b8c1e-5d4a-4e6f-9a7b-1c2d3e4f5a6b")

    def test_commit_failure_rolls_back_receipt_nonce_and_authorization(self) -> None:
        def fail_commit(session):
            raise SQLAlchemyError("isolated commit failure")

        event.listen(Session, "before_commit", fail_commit)
        try:
            with self.assertRaises(ReceiptStorageError):
                accept_message(PAYLOAD, self.headers, self.now)
        finally:
            event.remove(Session, "before_commit", fail_commit)
        for model in [IngressReceipt, LocalNonce, LocalAuthorization, ReceiptHandoff, IdempotencyRecord]:
            self.assertEqual(self.count(model), 0)

    def test_readiness_checks_schema_and_signed_participants_dependency(self) -> None:
        with (
            patch("modules.health.routes.get_engine", return_value=self.engine),
            patch("modules.health.routes.get_settings", return_value=self.settings),
        ):
            self.assertEqual(ready_dependencies().status_code, 200)
            self.assertEqual(self.requests[-1].url.path, "/internal/v1/participants/READINESS-PROBE")
            # Readiness cho LB chỉ xét gateway: không gọi participants, participants offline vẫn giữ gateway trong LB.
            calls = len(self.requests)
            self.participant_error = httpx.ConnectError("offline")
            self.assertEqual(ready().status_code, 200)
            self.assertEqual(len(self.requests), calls)
            self.assertEqual(ready_dependencies().status_code, 503)
            self.participant_error = None
            lookup_key = self.settings.participants_lookup_key
            self.settings.participants_lookup_key = None
            self.assertEqual(ready_dependencies().status_code, 503)
            self.settings.participants_lookup_key = lookup_key
            self.settings.internal_key = None
            self.assertEqual(ready().status_code, 503)
            self.assertEqual(ready_dependencies().status_code, 503)

    def test_default_entrypoint_fails_closed_without_signature_or_auth_configuration(self) -> None:
        with patch.dict(os.environ):
            for name in ["NAPAS_LOCAL_SIGNED_INGRESS", "NAPAS_PARTICIPANTS_URL", "NAPAS_PARTICIPANTS_LOOKUP_KEY"]:
                os.environ.pop(name, None)
            settings = Settings(_env_file=None, internal_key=None)
        self.assertTrue(settings.local_signed_ingress)
        with (
            patch("modules.ingress.services.messages.get_settings", return_value=settings),
            patch("modules.ingress.services.participants.get_settings", return_value=settings),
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
                "Idempotency-Key": self.headers.idempotency_key,
                "Cookie": "napas_member_session=portal-cookie-is-not-bank-auth",
            }
            unsigned = client.post("/v1/gateway/message", content=PAYLOAD, headers=headers)
            self.assertEqual(unsigned.status_code, 401)
            self.assertEqual(unsigned.json()["detail"]["code"], "INGRESS_AUTHENTICATION_FAILED")
            signed = client.post("/v1/gateway/message", content=PAYLOAD, headers={**headers, "X-Signature": self.headers.x_signature})
            self.assertEqual(signed.status_code, 503)
            self.assertEqual(signed.json()["detail"]["code"], "PARTICIPANT_LOOKUP_NOT_CONFIGURED")
            storage.assert_not_called()
            self.assertEqual(client.get("/ready/dependencies").status_code, 503)
        self.assertEqual(self.requests, [])

    def test_http_entrypoint_signed_success_and_receiver_rejection(self) -> None:
        with TestClient(app) as client:
            headers = {
                "Content-Type": "application/xml",
                "X-Participant-ID": self.headers.x_participant_id,
                "X-Timestamp": str(self.headers.x_timestamp),
                "X-Nonce": self.headers.x_nonce,
                "X-Signature": self.headers.x_signature,
                "Idempotency-Key": self.headers.idempotency_key,
            }
            missing = client.post("/v1/gateway/message", content=PAYLOAD, headers={k: v for k, v in headers.items() if k != "Idempotency-Key"})
            self.assertEqual((missing.status_code, missing.json()["detail"]["code"]), (400, "IDEMPOTENCY_KEY_REQUIRED"))
            invalid = client.post("/v1/gateway/message", content=PAYLOAD, headers={**headers, "Idempotency-Key": "not-a-uuid"})
            self.assertEqual((invalid.status_code, invalid.json()["detail"]["code"]), (400, "IDEMPOTENCY_KEY_INVALID"))
            response = client.post("/v1/gateway/message", content=PAYLOAD, headers=headers)
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual((response.json()["status"], response.json()["verification_status"]), ("RECEIVED", "PENDING"))
            self.assertNotIn("Idempotent-Replayed", response.headers)
            # Thử lại cùng khóa (dạng sf-string có ngoặc kép), ký nonce mới: phát lại đúng kết quả, có header đánh dấu.
            retry = self.sign(idempotency_key=self.headers.idempotency_key)
            replay = client.post(
                "/v1/gateway/message",
                content=PAYLOAD,
                headers={**headers, "X-Nonce": retry.x_nonce, "X-Signature": retry.x_signature, "Idempotency-Key": f'"{retry.idempotency_key}"'},
            )
            self.assertEqual((replay.status_code, replay.json(), replay.headers["Idempotent-Replayed"]), (201, response.json(), "true"))
            self.participants["DEMO-BANK-B"] = {"status": "SUSPENDED", "public_key": None}
            other = self.sign(PAYLOAD.replace(b"DEMO-MSG-001", b"DEMO-MSG-002"))
            response = client.post(
                "/v1/gateway/message",
                content=PAYLOAD.replace(b"DEMO-MSG-001", b"DEMO-MSG-002"),
                headers={**headers, "X-Nonce": other.x_nonce, "X-Signature": other.x_signature, "Idempotency-Key": other.idempotency_key},
            )
            self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")
        self.assertEqual(self.count(IngressReceipt), 1)

    def test_signed_status_checks_path_ownership_and_live_processing_settlement(self) -> None:
        receipt, _ = accept_message(PAYLOAD, self.headers, self.now)
        payload = json.dumps({"receipt_id": str(receipt.receipt_id)}).encode()
        headers = self.sign(payload)
        with (
            patch("modules.ingress.routes.status.get_settings", return_value=self.settings),
            patch("modules.ingress.services.handoffs.get_engine", return_value=self.engine),
        ):
            with self.assertRaises(HTTPException) as caught:
                lookup(payload, headers, self.now)
            self.assertEqual(caught.exception.status_code, 401)
            headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers, "/v1/gateway/status"))).decode()
            payment_id = str(uuid4())
            payment = {"id": payment_id, "receipt_id": str(receipt.receipt_id), "source_bank": "DEMO-BANK-A", "processing_state": "ACCEPTED"}
            self.switch_response = httpx.Response(200, json=payment)
            # Trạng thái bù trừ lấy từ settlement: chưa nhận feed là PENDING, lỗi settlement không chặn kết quả xử lý.
            result = lookup(payload, self.sign_for(payload, "/v1/gateway/status"), self.now)
            self.assertEqual((result["processing_state"], result["settlement_state"]), ("ACCEPTED", "PENDING"))
            clearing = f"/internal/payments/{payment_id}/clearing"
            self.settlement_responses[clearing] = httpx.Response(200, json={"payment_id": payment_id, "settlement_state": "BATCHED"})
            self.assertEqual(lookup(payload, self.sign_for(payload, "/v1/gateway/status"), self.now)["settlement_state"], "BATCHED")
            self.settlement_responses[clearing] = httpx.Response(500)
            self.assertEqual(lookup(payload, self.sign_for(payload, "/v1/gateway/status"), self.now)["settlement_state"], "UNAVAILABLE")
            self.switch_response = httpx.Response(200, json={**payment, "processing_state": "UNKNOWN"})
            self.assertEqual(lookup(payload, self.sign_for(payload, "/v1/gateway/status"), self.now)["settlement_state"], "NOT_ELIGIBLE")
            headers = self.sign(payload)
            headers.x_participant_id = "OTHER"
            headers.x_signature = base64.b64encode(self.key.sign(signed_bytes(payload, headers, "/v1/gateway/status"))).decode()
            with self.assertRaises(HTTPException) as caught:
                lookup(payload, headers, self.now)
            self.assertEqual(caught.exception.status_code, 404)

    def test_signed_clearing_report_returns_only_own_obligations(self) -> None:
        batch_id = str(uuid4())
        summary = {"id": batch_id, "obligation": {"payable": 100, "receivable": 0, "net": -100, "sent_count": 1, "received_count": 0}}
        self.settlement_responses["/internal/members/DEMO-BANK-A/clearing-batches"] = httpx.Response(200, json=[summary])
        detail = {**summary, "transactions": [{"payment_id": str(uuid4()), "direction": "SENT"}]}
        self.settlement_responses[f"/internal/members/DEMO-BANK-A/clearing-batches/{batch_id}"] = httpx.Response(200, json=detail)
        path = "/v1/gateway/clearing-report"
        with patch("modules.ingress.routes.clearing_report.get_settings", return_value=self.settings):
            # 1. Chữ ký phải đúng path báo cáo; chữ ký của path khác hoặc body khác bị từ chối.
            payload = b"{}"
            with self.assertRaises(HTTPException) as caught:
                report(payload, self.sign(payload), self.now)
            self.assertEqual(caught.exception.status_code, 401)
            signed = self.sign_for(payload, path)
            result = report(payload, signed, self.now)
            self.assertEqual((result["participant_id"], result["batches"]), ("DEMO-BANK-A", [summary]))
            # 2. Chi tiết kỳ theo batch_id; kỳ không thuộc thành viên trả 404, settlement lỗi trả 503.
            for body, expected in [
                (json.dumps({"batch_id": batch_id}).encode(), 200),
                (json.dumps({"batch_id": str(uuid4())}).encode(), 404),
                (b'{"batch_id": "bad"}', 422),
                (b'{"bank": "DEMO-BANK-B"}', 422),
            ]:
                signed = self.sign_for(body, path)
                if expected == 200:
                    self.assertEqual(report(body, signed, self.now)["batch"]["transactions"], detail["transactions"])
                    continue
                with self.assertRaises(HTTPException) as caught:
                    report(body, signed, self.now)
                self.assertEqual(caught.exception.status_code, expected)
            self.settlement_responses["/internal/members/DEMO-BANK-A/clearing-batches"] = httpx.Response(500)
            signed = self.sign_for(payload, path)
            with self.assertRaises(HTTPException) as caught:
                report(payload, signed, self.now)
            self.assertEqual(caught.exception.detail["code"], "CLEARING_REPORT_UNAVAILABLE")

    def test_directory_binds_signature_to_path_and_excludes_caller(self) -> None:
        with patch("modules.ingress.services.directory.get_settings", return_value=self.settings):
            signed = self.sign(b"{}", idempotency_key=None)
            with self.assertRaises(HTTPException) as wrong_path:
                directory(b"{}", signed, self.now)
            self.assertEqual(wrong_path.exception.status_code, 401)
            signed.x_signature = base64.b64encode(self.key.sign(signed_bytes(b"{}", signed, PATH))).decode()
            self.switch_response = httpx.Response(200, json={"DEMO-BANK-A": "A", "BANK_B": "B"})
            result = directory(b"{}", signed, self.now)
            self.assertEqual(result["participants"], [{"code": "BANK_B", "name": "B", "status": "ACTIVE"}])
            self.assertEqual(self.requests[-1].url.path, "/internal/payments/participants")
            self.switch_response = httpx.Response(200, json={"BANK_B": {"secret": "invalid"}})
            with self.assertRaises(HTTPException) as malformed:
                directory(b"{}", signed, self.now)
            self.assertEqual(malformed.exception.status_code, 503)

    def test_signed_account_inquiry_routes_through_switching_with_signed_identity(self) -> None:
        path = "/v1/gateway/account-inquiry"
        body = {"destination_bank": "DEMO-BANK-B", "account_number": "200001"}
        payload = json.dumps(body).encode()
        found = {"inquiry_id": str(uuid4()), "source_bank": "DEMO-BANK-A", **body, "status": "FOUND", "account_name": "TRAN BINH"}
        with patch("modules.ingress.routes.account_inquiry.get_settings", return_value=self.settings):
            # 1. Chữ ký của path khác bị từ chối; chữ ký đúng path thì ngân hàng gửi lấy từ chữ ký, không từ body.
            with self.assertRaises(HTTPException) as caught:
                inquire(payload, self.sign(payload), self.now)
            self.assertEqual(caught.exception.status_code, 401)
            self.switch_response = httpx.Response(200, json=found)
            result = inquire(payload, self.sign_for(payload, path), self.now)
            self.assertEqual((result["participant_id"], result["status"], result["account_name"]), ("DEMO-BANK-A", "FOUND", "TRAN BINH"))
            forwarded = self.requests[-1]
            self.assertEqual(forwarded.url.path, "/internal/payments/account-inquiries")
            self.assertEqual(forwarded.headers["X-Internal-Key"], "i" * 32)
            self.assertEqual(json.loads(forwarded.content), {"source_bank": "DEMO-BANK-A", **body})
            # 2. Body sai hoặc có trường lạ (kể cả tự khai ngân hàng gửi) bị từ chối trước khi gọi switching.
            for invalid in [{**body, "source_bank": "DEMO-BANK-C"}, {**body, "account_number": "12 34"}, {"destination_bank": "bad bank"}]:
                data = json.dumps(invalid).encode()
                with self.assertRaises(HTTPException) as caught:
                    inquire(data, self.sign_for(data, path), self.now)
                self.assertEqual(caught.exception.status_code, 422)
            # 3. Từ chối của switching giữ mã; phản hồi lệch hợp đồng hoặc lỗi khác trả 503.
            for reply, expected in [
                (httpx.Response(200, json={**found, "status": "NOT_FOUND", "account_name": None}), 200),
                (httpx.Response(404, json={}), 404),
                (httpx.Response(409, json={}), 409),
                (httpx.Response(200, json={**found, "source_bank": "DEMO-BANK-C"}), 503),
                (httpx.Response(200, json={**found, "account_number": "200002"}), 503),
                (httpx.Response(200, json={**found, "account_name": None}), 503),
                (httpx.Response(500, json={}), 503),
            ]:
                self.switch_response = reply
                signed = self.sign_for(payload, path)
                if expected == 200:
                    self.assertEqual(inquire(payload, signed, self.now)["status"], "NOT_FOUND")
                    continue
                with self.assertRaises(HTTPException) as caught:
                    inquire(payload, signed, self.now)
                self.assertEqual(caught.exception.status_code, expected)


if __name__ == "__main__":
    unittest.main()
