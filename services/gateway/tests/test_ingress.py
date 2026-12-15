import tempfile
import time
import unittest
from copy import deepcopy
from datetime import UTC, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from alembic import command
from alembic.config import Config
from lxml import etree
from sqlalchemy import event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import Settings, get_settings
from database.session import create_database_engine
from database.settings import DatabaseNotConfiguredError
from database.testing import temporary_database
from main import app
from modules.ingress.repositories.receipts import IngressReceiptRepository
from services.gateway.modules.ingress.models.receipt import IngressReceipt

EXAMPLE = (Path(__file__).resolve().parents[3] / "docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml").read_bytes()
HEADERS = {
    "Content-Type": "application/xml",
    "X-Participant-ID": "DEMO-BANK-A",
    "X-Nonce": "demo-nonce",
    "X-Timestamp": "1796860800000",
}
ENDPOINT = "/v1/gateway/message"


async def add_idempotency_key(request: httpx.Request) -> None:
    # Bên gọi mẫu luôn gửi khóa mới cho mỗi lệnh; kiểm thử thiếu/trùng khóa đặt header tường minh.
    if request.method == "POST" and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())


class IngressTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="napas-receipts-")
        self.addCleanup(directory.cleanup)
        self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(self.engine.dispose)
        config = Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        engine_patch = patch("modules.ingress.services.receipts.get_engine", return_value=self.engine)
        engine_patch.start()
        self.addCleanup(engine_patch.stop)
        legacy_patch = patch("modules.ingress.services.messages.get_settings", return_value=Settings(_env_file=None, local_signed_ingress=False))
        legacy_patch.start()
        self.addCleanup(legacy_patch.stop)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://gateway.test", event_hooks={"request": [add_idempotency_key]}
        )
        self.lookup_requests = []
        self.lookup_statuses = {}
        self.lookup_override = None
        self.lookup_delay = 0
        self.lookup_failures = []
        self.lookup_settings = Settings(
            _env_file=None, participants_url="http://127.0.0.1:8001", participants_lookup_key="test-only-gateway-key-with-at-least-32-chars"
        )

        def lookup(request):
            self.lookup_requests.append(request)
            time.sleep(self.lookup_delay)
            if self.lookup_failures:
                raise self.lookup_failures.pop(0)
            if isinstance(self.lookup_override, Exception):
                raise self.lookup_override
            if self.lookup_override is not None:
                return self.lookup_override
            code = request.url.path.split("/")[-1]
            return httpx.Response(200, json={"status": self.lookup_statuses.get(code, "ACTIVE"), "public_key": None})

        client_type = httpx.Client
        for target, options in [
            ("modules.ingress.services.participants.get_settings", {"return_value": self.lookup_settings}),
            (
                "modules.ingress.services.participants.httpx.Client",
                {"side_effect": lambda **kwargs: client_type(transport=httpx.MockTransport(lookup), **kwargs)},
            ),
        ]:
            mock = patch(target, **options)
            mock.start()
            self.addCleanup(mock.stop)

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    async def test_valid_xml_and_optional_signature(self) -> None:
        for media_type in ["application/xml", "application/xml; charset=utf-8", "text/xml"]:
            with self.subTest(media_type=media_type):
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, "Content-Type": media_type})
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.json()["status"], "RECEIVED")
                self.assertEqual(response.json()["message_type"], "pacs.008.001.08")
                self.assertEqual(response.json()["verification_status"], "PENDING")
                identifier = UUID(response.json()["receipt_id"])
                with Session(self.engine) as session:
                    receipt = IngressReceiptRepository(session).get_by_id(identifier)
                    self.assertEqual(receipt.message_id, "DEMO-MSG-001")
                    self.assertEqual(receipt.payload, EXAMPLE)
                    self.assertEqual(receipt.payload_sha256, sha256(EXAMPLE).hexdigest())
                    self.assertEqual(receipt.claimed_participant_id, HEADERS["X-Participant-ID"])
                    self.assertEqual(receipt.created_by, "gateway.ingress")
                    self.assertEqual(receipt.created_at.tzinfo, UTC)
                    self.assertEqual(receipt.received_at.tzinfo, UTC)

        response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, "X-Signature": "not-verified-yet"})
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("not-verified-yet", response.text)

    async def test_invalid_headers(self) -> None:
        for name in ["X-Participant-ID", "X-Nonce", "X-Timestamp"]:
            with self.subTest(missing=name):
                headers = {key: value for key, value in HEADERS.items() if key != name}
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=headers)
                self.assertEqual(response.status_code, 422)

        for name, value in [
            ("X-Participant-ID", "   "),
            ("X-Participant-ID", "x" * 65),
            ("X-Nonce", ""),
            ("X-Nonce", "x" * 129),
            ("X-Timestamp", "not-a-timestamp"),
            ("X-Timestamp", "0"),
            ("X-Timestamp", "-1"),
            ("X-Timestamp", "9223372036854775808"),
            ("X-Signature", "   "),
        ]:
            with self.subTest(header=name, value=value):
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, name: value})
                self.assertEqual(response.status_code, 422)

    async def test_unsupported_content_type(self) -> None:
        for media_type in ["application/json", "text/plain", ""]:
            with self.subTest(media_type=media_type):
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, "Content-Type": media_type})
                self.assertEqual(response.status_code, 415)
                self.assertEqual(response.json()["detail"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    async def test_invalid_xml_and_schema(self) -> None:
        for body, code in [
            (b"", "INVALID_XML"),
            (b"<Document>", "INVALID_XML"),
            (EXAMPLE.replace(b"pacs.008.001.08", b"pacs.008.001.13"), "UNSUPPORTED_MESSAGE"),
            (EXAMPLE.replace(b"500000", b"-1"), "INVALID_MESSAGE_SCHEMA"),
            (EXAMPLE.replace(b"500000", b"1.123456"), "INVALID_MESSAGE_SCHEMA"),
            (EXAMPLE.replace(b"<EndToEndId>DEMO-PAYMENT-001</EndToEndId>", b""), "INVALID_MESSAGE_SCHEMA"),
        ]:
            with self.subTest(code=code, body_size=len(body)):
                response = await self.client.post(ENDPOINT, content=body, headers=HEADERS)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], code)
                self.assertNotIn("DEMO-DEBTOR-001", response.text)

    async def test_rejects_dtd_and_external_entities_in_utf8_and_utf16(self) -> None:
        message = EXAMPLE.decode("utf-8").split("?>", 1)[1]
        dtd = '<!DOCTYPE Document [<!ENTITY secret SYSTEM "file:///nonexistent-sensitive-file">]>'
        message = dtd + message.replace("DEMO-PAYMENT-001", "&secret;")
        for encoding in ["utf-8", "utf-16"]:
            with self.subTest(encoding=encoding):
                body = (f'<?xml version="1.0" encoding="{encoding}"?>' + message).encode(encoding)
                response = await self.client.post(ENDPOINT, content=body, headers=HEADERS)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "XML_DTD_FORBIDDEN")

    async def test_limits_chunked_body_without_content_length(self) -> None:
        async def chunks():
            yield b" " * get_settings().ingress_max_body_bytes
            yield b"x"

        request = self.client.build_request("POST", ENDPOINT, content=chunks(), headers=HEADERS)
        self.assertNotIn("content-length", request.headers)
        response = await self.client.send(request)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["detail"]["code"], "MESSAGE_TOO_LARGE")

    async def test_accepts_base_schema_multiple_transactions(self) -> None:
        document = etree.fromstring(EXAMPLE)
        transfer = document[0]
        transfer.append(deepcopy(transfer[1]))
        transfer[0].find("{*}NbOfTxs").text = "2"
        response = await self.client.post(ENDPOINT, content=etree.tostring(document), headers=HEADERS)
        self.assertEqual(response.status_code, 201)

    async def test_each_submission_has_its_own_receipt(self) -> None:
        first = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        second = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["receipt_id"], second.json()["receipt_id"])
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 2)

    async def test_rolls_back_after_flush_and_hides_database_error(self) -> None:
        add = IngressReceiptRepository.add

        def fail_after_flush(repository, receipt):
            add(repository, receipt)
            raise SQLAlchemyError("SENSITIVE-DATABASE-DETAIL")

        with patch.object(IngressReceiptRepository, "add", fail_after_flush):
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "RECEIPT_STORAGE_UNAVAILABLE")
        self.assertNotIn("SENSITIVE", response.text)
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 0)

    async def test_invalid_message_does_not_open_database(self) -> None:
        with patch("modules.ingress.services.receipts.get_engine", side_effect=DatabaseNotConfiguredError) as engine:
            response = await self.client.post(ENDPOINT, content=b"<broken>", headers=HEADERS)
            self.assertEqual(response.status_code, 422)
            engine.assert_not_called()
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
            self.assertEqual(response.status_code, 503)

    async def test_commit_failure_does_not_return_a_receipt(self) -> None:
        def fail_commit(connection):
            raise SQLAlchemyError("SENSITIVE-COMMIT-DETAIL")

        event.listen(self.engine, "commit", fail_commit)
        try:
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        finally:
            event.remove(self.engine, "commit", fail_commit)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("receipt_id", response.json())
        self.assertNotIn("SENSITIVE", response.text)
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 0)

    async def test_repository_does_not_commit_and_audit_updates(self) -> None:
        response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        identifier = UUID(response.json()["receipt_id"])
        # Mốc cũ giúp kiểm tra onupdate không phụ thuộc độ phân giải đồng hồ Windows.
        with Session(self.engine) as session, session.begin():
            receipt = IngressReceiptRepository(session).get_by_id(identifier)
            receipt.created_at -= timedelta(seconds=1)
            receipt.updated_at -= timedelta(seconds=1)
        with Session(self.engine) as session:
            receipt = IngressReceiptRepository(session).get_by_id(identifier)
            created_at = receipt.created_at
            updated_at = receipt.updated_at
            receipt.nonce = "rolled-back"
            session.flush()
            session.rollback()
        with Session(self.engine) as session, session.begin():
            receipt = IngressReceiptRepository(session).get_by_id(identifier)
            self.assertEqual(receipt.nonce, HEADERS["X-Nonce"])
            receipt.nonce = "updated"
            receipt.updated_by = "gateway.test"
        with Session(self.engine) as session:
            receipt = IngressReceiptRepository(session).get_by_id(identifier)
            self.assertEqual(receipt.created_at, created_at)
            self.assertGreater(receipt.updated_at, updated_at)
            self.assertEqual(receipt.updated_by, "gateway.test")

    async def test_openapi_documents_xml_and_headers(self) -> None:
        response = await self.client.get("/openapi.json")
        operation = response.json()["paths"][ENDPOINT]["post"]
        self.assertIn("application/xml", operation["requestBody"]["content"])
        required = {item["name"] for item in operation["parameters"] if item["required"]}
        self.assertEqual(required, {"x-participant-id", "x-nonce", "x-timestamp"})

    def assert_no_receipts(self) -> None:
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 0)

    async def test_both_parties_checked_with_dedicated_credential_and_trimmed_claim(self) -> None:
        response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, "X-Participant-ID": " DEMO-BANK-A "})
        self.assertEqual(response.status_code, 201)
        self.assertEqual([request.url.path.rsplit("/", 1)[-1] for request in self.lookup_requests], ["DEMO-BANK-A", "DEMO-BANK-B"])
        self.assertTrue(all(request.url.path.startswith("/internal/v1/participants/") for request in self.lookup_requests))
        for request in self.lookup_requests:
            self.assertEqual(request.headers["X-Gateway-Key"], self.lookup_settings.participants_lookup_key.get_secret_value())
            self.assertNotIn("X-Admin-Key", request.headers)
        self.assertEqual(response.json()["verification_status"], "PENDING")

    async def test_duplicate_participant_headers_rejected_before_lookup_or_receipt(self) -> None:
        for second in ["OTHER-BANK", HEADERS["X-Participant-ID"]]:
            for name in ["X-Participant-ID", "x-participant-id"]:
                headers = [*HEADERS.items(), (name, second)]
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=headers)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")
                self.assertNotIn(second, response.text)
                self.assertEqual(self.lookup_requests, [])
                self.assert_no_receipts()

    async def test_schema_valid_charge_agent_rejected_before_lookup_or_receipt(self) -> None:
        namespace = {"m": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"}
        schema = etree.XMLSchema(etree.parse(str(Path(__file__).resolve().parents[1] / "modules/ingress/schemas/pacs.008.001.08.xsd")))
        for code in ["NOT-ACTIVE", "DEMO-BANK-A"]:
            charge = (
                b'<ChrgsInf><Amt Ccy="VND">0</Amt><Agt><FinInstnId><Othr><Id>' + code.encode("ascii") + b"</Id></Othr></FinInstnId></Agt></ChrgsInf>"
            )
            body = EXAMPLE.replace(b"</ChrgBr>", b"</ChrgBr>" + charge)
            document = etree.fromstring(body)
            schema.assertValid(document)
            self.assertEqual(len(document.findall(".//m:ChrgsInf/m:Agt", namespace)), 1)
            self.lookup_statuses = {"NOT-ACTIVE": "INACTIVE"}
            response = await self.client.post(ENDPOINT, content=body, headers=HEADERS)
            self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")
            self.assertEqual(self.lookup_requests, [])
            self.assert_no_receipts()

    async def test_comments_and_processing_instructions_before_message_preserve_receipt(self) -> None:
        for prefix in [b"<!-- comment -->", b"<?example value?>", b"<!-- comment --><?example value?>"]:
            body = EXAMPLE.replace(b"<FIToFICstmrCdtTrf>", prefix + b"<FIToFICstmrCdtTrf>")
            response = await self.client.post(ENDPOINT, content=body, headers=HEADERS)
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(response.json()["message_id"], "DEMO-MSG-001")
            self.assertEqual(response.json()["verification_status"], "PENDING")
            with Session(self.engine) as session:
                receipt = IngressReceiptRepository(session).get_by_id(UUID(response.json()["receipt_id"]))
                self.assertEqual(receipt.payload, body)
                self.assertEqual(receipt.payload_sha256, sha256(body).hexdigest())

    async def test_bank_identity_requires_simple_text_before_lookup_or_receipt(self) -> None:
        for party in ["DbtrAgt", "CdtrAgt"]:
            for annotation in [etree.Comment("note"), etree.ProcessingInstruction("note", "example")]:
                document = etree.fromstring(EXAMPLE)
                identifier = document.find(f"{{*}}FIToFICstmrCdtTrf/{{*}}CdtTrfTxInf/{{*}}{party}/{{*}}FinInstnId/{{*}}Othr/{{*}}Id")
                annotation.tail = " "
                identifier.append(annotation)
                response = await self.client.post(ENDPOINT, content=etree.tostring(document), headers=HEADERS)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")
                self.assertEqual(self.lookup_requests, [])
                self.assert_no_receipts()

    async def test_either_party_unacceptable_has_same_error_and_no_receipt(self) -> None:
        bodies = []
        for code in ["DEMO-BANK-A", "DEMO-BANK-B"]:
            for status in ["INACTIVE", "SUSPENDED", "TERMINATED", "UNKNOWN"]:
                self.lookup_requests.clear()
                self.lookup_statuses = {code: status}
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
                self.assertEqual(response.status_code, 422)
                bodies.append(response.json())
                self.assertEqual(len(self.lookup_requests), 1 if code.endswith("A") else 2)
                self.assert_no_receipts()
        for claim in [None, "", "   ", "bank-a", "BANK/A", "x" * 65]:
            headers = {key: value for key, value in HEADERS.items() if key != "X-Participant-ID"}
            if claim is not None:
                headers["X-Participant-ID"] = claim
            self.lookup_requests.clear()
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=headers)
            self.assertEqual(response.status_code, 422)
            bodies.append(response.json())
            self.assertEqual(self.lookup_requests, [])
            self.assert_no_receipts()
        self.assertTrue(all(body == bodies[0] for body in bodies))
        self.assertEqual(bodies[0]["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")

    async def test_dependency_errors_invalid_responses_and_deadline_do_not_persist(self) -> None:
        for result in [
            httpx.ReadTimeout("sensitive internal detail"),
            httpx.ConnectError("sensitive internal detail"),
            httpx.Response(503, text="sensitive internal detail"),
            httpx.Response(401),
            httpx.Response(302, headers={"Location": "https://other.test"}),
            httpx.Response(404),
            httpx.Response(200, text="invalid JSON"),
            httpx.Response(200, json={"status": "BOGUS"}),
            httpx.Response(200, json={"status": []}),
            httpx.Response(200, json={"status": "ACTIVE"}),
            httpx.Response(200, json={"status": "ACTIVE", "public_key": 1}),
            httpx.Response(200, json={"status": "ACTIVE", "public_key": None, "secret": "sensitive"}),
            httpx.Response(200, json=[]),
            httpx.Response(200, content=b"x" * 2049),
        ]:
            self.lookup_override = result
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
            self.assertEqual(response.status_code, 503, response.text)
            self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_LOOKUP_UNAVAILABLE")
            self.assertNotIn("sensitive", response.text)
            self.assertNotIn("receipt_id", response.text)
            self.assert_no_receipts()
        self.lookup_override = None
        self.lookup_delay = 0.1
        self.lookup_settings.participants_timeout_seconds = 0.02
        response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        self.assertEqual(response.status_code, 503)
        self.assert_no_receipts()
        self.lookup_requests.clear()
        self.lookup_delay = 0.03
        self.lookup_settings.participants_timeout_seconds = 0.05
        response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_LOOKUP_UNAVAILABLE")
        self.assertNotIn("receipt_id", response.json())
        self.assert_no_receipts()

    async def test_lookup_retries_only_connection_failures_within_deadline(self) -> None:
        # Pod/node chết trước khi endpoint bị gỡ: lượt kết nối thứ hai sang backend khác vẫn nhận được lệnh.
        for failure in [httpx.ConnectError("refused"), httpx.ConnectTimeout("no SYN-ACK")]:
            self.lookup_requests.clear()
            self.lookup_failures = [failure]
            body = EXAMPLE.replace(b"DEMO-MSG-001", f"RETRY-{type(failure).__name__}".encode())
            response = await self.client.post(ENDPOINT, content=body, headers={**HEADERS, "X-Nonce": f"retry-{type(failure).__name__}"})
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(len(self.lookup_requests), 3)
        # Ba lần không kết nối được thì từ chối; lỗi sau khi đã gửi (timeout đọc) không thử lại để không nhân tải.
        failures = [httpx.ConnectError("a"), httpx.ConnectTimeout("b"), httpx.ConnectError("c")]
        for failures, attempts in [(failures, 3), ([httpx.ReadTimeout("slow")], 1)]:
            self.lookup_requests.clear()
            self.lookup_failures = failures
            response = await self.client.post(ENDPOINT, content=EXAMPLE, headers={**HEADERS, "X-Nonce": "retry-fail"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_LOOKUP_UNAVAILABLE")
            self.assertEqual(len(self.lookup_requests), attempts)
        with Session(self.engine) as session:
            self.assertEqual(session.scalar(select(func.count()).select_from(IngressReceipt)), 2)

    async def test_unconfigured_lookup_does_not_persist(self) -> None:
        for changes in [{"participants_url": None}, {"participants_lookup_key": None}]:
            settings = self.lookup_settings.model_copy(update=changes)
            with patch("modules.ingress.services.participants.get_settings", return_value=settings):
                response = await self.client.post(ENDPOINT, content=EXAMPLE, headers=HEADERS)
            self.assertEqual(response.status_code, 503)
            self.assert_no_receipts()

    def test_participants_http_outside_loopback_requires_explicit_opt_in(self) -> None:
        with self.assertRaises(ValueError):
            Settings(_env_file=None, participants_url="http://participants:8001")
        allowed = Settings(_env_file=None, participants_url="http://participants:8001", participants_allow_private_http=True)
        self.assertEqual(allowed.participants_url.host, "participants")
        self.assertEqual(Settings(_env_file=None, participants_url="https://participants:8001").participants_url.scheme, "https")
        with self.assertRaises(ValueError):
            Settings(_env_file=None, participants_url="http://participants:8001/path", participants_allow_private_http=True)

    async def test_restricted_profile_and_header_binding_before_lookup(self) -> None:
        for body in [
            EXAMPLE.replace(b"DEMO-BANK-A", b"OTHER-BANK"),
            EXAMPLE.replace(b"DEMO-BANK-B", b"bank-b"),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b""),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b"<BICFI>DEMOUS33</BICFI>"),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b"<ClrSysMmbId><MmbId>DEMO-BANK-B</MmbId></ClrSysMmbId>"),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b"<LEI>12345678901234567890</LEI>"),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b"<Othr><Id>DEMO-BANK-B</Id><Issr>OTHER</Issr></Othr>"),
            EXAMPLE.replace(b"</CdtrAgt>", b"<BrnchId><Id>OTHER</Id></BrnchId></CdtrAgt>"),
            EXAMPLE.replace(
                b"</SttlmInf>",
                b"<InstgRmbrsmntAgt><FinInstnId><Othr><Id>OTHER</Id></Othr></FinInstnId></InstgRmbrsmntAgt></SttlmInf>",
            ),
            EXAMPLE.replace(b"<Dbtr><Nm>", b"<InstgAgt><FinInstnId><Othr><Id>DEMO-BANK-A</Id></Othr></FinInstnId></InstgAgt><Dbtr><Nm>"),
            EXAMPLE.replace(b"<Othr><Id>DEMO-BANK-B</Id></Othr>", b"<BICFI>DEMOUS33</BICFI><Othr><Id>DEMO-BANK-B</Id></Othr>"),
            EXAMPLE.replace(b"</GrpHdr>", b"<InstgAgt><FinInstnId><Othr><Id>DEMO-BANK-A</Id></Othr></FinInstnId></InstgAgt></GrpHdr>"),
        ]:
            response = await self.client.post(ENDPOINT, content=body, headers=HEADERS)
            self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(response.json()["detail"]["code"], "PARTICIPANT_UNACCEPTABLE")
            self.assertEqual(self.lookup_requests, [])
            self.assert_no_receipts()

    async def test_all_transactions_checked_and_distinct_codes_looked_up_once(self) -> None:
        document = etree.fromstring(EXAMPLE)
        transfer = document[0]
        second = deepcopy(transfer[1])
        second.find("{*}CdtrAgt/{*}FinInstnId/{*}Othr/{*}Id").text = "DEMO-BANK-C"
        transfer.append(second)
        transfer[0].find("{*}NbOfTxs").text = "2"
        self.lookup_statuses = {"DEMO-BANK-C": "INACTIVE"}
        response = await self.client.post(ENDPOINT, content=etree.tostring(document), headers=HEADERS)
        self.assertEqual(response.status_code, 422)
        self.assert_no_receipts()
        self.assertEqual(len(self.lookup_requests), 3)
        self.lookup_requests.clear()
        self.lookup_statuses.clear()
        response = await self.client.post(ENDPOINT, content=etree.tostring(document), headers=HEADERS)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.lookup_requests), 3)
        self.lookup_requests.clear()
        second.find("{*}DbtrAgt/{*}FinInstnId/{*}Othr/{*}Id").text = "OTHER-BANK"
        with patch("modules.ingress.services.messages.create_receipt") as persist:
            response = await self.client.post(ENDPOINT, content=etree.tostring(document), headers=HEADERS)
            self.assertEqual(response.status_code, 422)
            persist.assert_not_called()
        self.assertEqual(self.lookup_requests, [])


if __name__ == "__main__":
    unittest.main()
