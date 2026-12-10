import tempfile
import unittest
from copy import deepcopy
from datetime import UTC
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import httpx
from alembic import command
from alembic.config import Config
from lxml import etree
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.settings import get_settings
from database.settings import DatabaseNotConfiguredError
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


class IngressTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="napas-receipts-")
        self.addCleanup(directory.cleanup)
        self.engine = create_engine(f"sqlite:///{(Path(directory.name) / 'test.db').as_posix()}")
        self.addCleanup(self.engine.dispose)
        config = Config(str(Path(__file__).resolve().parents[3] / "database/alembic.ini"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        engine_patch = patch("modules.ingress.services.receipts.get_engine", return_value=self.engine)
        engine_patch.start()
        self.addCleanup(engine_patch.stop)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://gateway.test")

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


if __name__ == "__main__":
    unittest.main()
