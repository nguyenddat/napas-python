import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4
from xml.etree import ElementTree

import banking
import gateway
import httpx
from config import Settings
from fastapi import HTTPException
from fastapi.testclient import TestClient
from store import StoreMismatchError, connect, seed

from main import app


class DemoTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="napas-bank-demo-test-")
        self.addCleanup(directory.cleanup)
        settings = Settings(_env_file=None, database_path=Path(directory.name) / "demo.db")
        self.settings = settings
        for target in ["store.get_settings", "main.get_settings", "gateway.get_settings", "banking.get_settings"]:
            mocked = patch(target, return_value=settings)
            mocked.start()
            self.addCleanup(mocked.stop)
        seed()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.user = {"id": 1, "bank": "BANK_A"}

    def login(self, username: str = "alice") -> dict:
        response = self.client.post("/api/login", json={"username": username, "password": "Demo@12345"})
        self.assertEqual(response.status_code, 200, response.text)
        self.client.headers["X-CSRF-Token"] = response.json()["csrf"]
        return response.json()

    def payload(self, **changes) -> dict:
        return {
            "request_id": str(uuid4()),
            "account_id": 1,
            "destination_bank": "BANK_B",
            "destination_number": "200001",
            "recipient_name": "Trần Bình",
            "amount": 100000,
            "memo": "Kiểm thử <&>",
            **changes,
        }

    def test_login_bank_boundary_logout_and_session_expiry(self) -> None:
        self.assertEqual(self.client.get("/api/accounts").status_code, 401)
        for username, password in [("bob", "Demo@12345"), ("alice", "wrong")]:
            self.assertEqual(self.client.post("/api/login", json={"username": username, "password": password}).status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"bank": "BANK_B", "username": "alice", "password": "x"}).status_code, 422)
        self.assertEqual(self.client.get("/api/bank").json(), {"code": "BANK_A", "name": "Ngân hàng mô phỏng A", "counterparties": ["BANK_B"]})
        self.login()
        self.assertEqual([account["number"] for account in self.client.get("/api/accounts").json()], ["100001"])
        self.assertIn("HttpOnly", self.client.cookies.jar._cookies["testserver.local"]["/"]["bank_demo_session"]._rest)
        self.assertEqual(self.client.post("/api/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/accounts").status_code, 401)
        self.login()
        with connect(write=True) as connection:
            connection.execute("UPDATE sessions SET expires_at=0")
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def test_csrf_and_cross_origin(self) -> None:
        self.login()
        self.assertEqual(self.client.post("/api/transfers", json=self.payload(), headers={"X-CSRF-Token": "wrong"}).status_code, 403)
        self.assertEqual(self.client.post("/api/logout", headers={"Origin": "https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.post("/api/login", json={}, headers={"Origin": "https://evil.example"}).status_code, 403)

    def test_account_ownership_amount_and_recipient_validation(self) -> None:
        self.login()
        for changes, status in [
            ({"account_id": 2}, 404),
            ({"account_id": 3}, 404),
            ({"amount": 0}, 422),
            ({"amount": -1}, 422),
            ({"amount": 1.1}, 422),
            ({"amount": True}, 422),
            ({"amount": "10"}, 422),
            ({"amount": 10000001}, 409),
            ({"destination_bank": "BANK_A"}, 422),
            ({"destination_bank": "BANK_C"}, 422),
            ({"destination_bank": "bank b"}, 422),
            ({"recipient_name": ""}, 422),
            ({"status": "SUCCESS"}, 422),
        ]:
            self.assertEqual(self.client.post("/api/transfers", json=self.payload(**changes)).status_code, status, changes)
        self.assertEqual(self.client.get("/api/transfers").json(), [])

    def test_received_holds_funds_without_credit_and_retry_is_idempotent(self) -> None:
        self.login()
        data = self.payload()
        with patch("gateway.submit", return_value=("RECEIVED", str(uuid4()), "Chờ xử lý")) as submit:
            first = self.client.post("/api/transfers", json=data)
            second = self.client.post("/api/transfers", json=data)
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(first.json()["id"], second.json()["id"])
            self.assertEqual(submit.call_count, 1)
            self.assertEqual(self.client.post("/api/transfers", json={**data, "amount": 2}).status_code, 409)
        account = self.client.get("/api/accounts").json()[0]
        self.assertEqual((account["balance"], account["held"], account["available"]), (10000000, 100000, 9900000))
        self.login("carol")
        self.assertEqual(self.client.get("/api/transfers").json(), [])
        self.assertEqual(self.client.get("/api/accounts").json()[0]["balance"], 3000000)

    def test_rejected_releases_hold_unknown_and_crash_keep_hold(self) -> None:
        for status, held in [("REJECTED", 0), ("UNKNOWN", 100000)]:
            with patch("gateway.submit", return_value=(status, None, status)):
                banking.create_transfer(self.user, self.payload())
            self.assertEqual(banking.accounts(1)[0]["held"], held)
        with patch("gateway.submit", side_effect=RuntimeError("crash")):
            data = self.payload()
            with self.assertRaises(RuntimeError):
                banking.create_transfer(self.user, data)
        self.assertEqual(banking.accounts(1)[0]["held"], 200000)
        with patch("gateway.submit") as submit:
            self.assertEqual(banking.create_transfer(self.user, data)["status"], "SUBMITTING")
            submit.assert_not_called()

    def test_concurrent_distinct_requests_cannot_overspend(self) -> None:
        def send(_):
            try:
                return banking.create_transfer(self.user, self.payload(amount=7000000))["status"]
            except HTTPException as error:
                return error.status_code

        with patch("gateway.submit", return_value=("RECEIVED", str(uuid4()), "pending")), ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(send, range(4)))
        self.assertEqual(results.count("RECEIVED"), 1)
        self.assertEqual(results.count(409), 3)
        self.assertEqual(banking.accounts(1)[0]["available"], 3000000)

    def test_concurrent_same_request_calls_gateway_once(self) -> None:
        data = self.payload()
        with patch("gateway.submit", return_value=("RECEIVED", str(uuid4()), "pending")) as submit, ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: banking.create_transfer(self.user, data), range(5)))
        self.assertEqual(len({result["id"] for result in results}), 1)
        self.assertEqual(submit.call_count, 1)
        self.assertEqual(banking.accounts(1)[0]["held"], 100000)

    def test_seed_is_repeatable_and_password_is_hashed(self) -> None:
        with patch("gateway.submit", return_value=("UNKNOWN", None, "unknown")):
            banking.create_transfer(self.user, self.payload())
        seed()
        self.assertEqual(banking.accounts(1)[0]["held"], 100000)
        with connect() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0], 2)
            self.assertTrue(connection.execute("SELECT password_hash FROM users WHERE id=1").fetchone()[0].startswith("scrypt$"))

    def test_store_belongs_to_one_bank_and_rejects_legacy_layout(self) -> None:
        other = self.settings.model_copy(update={"bank_code": "BANK_B"})
        with patch("store.get_settings", return_value=other), self.assertRaises(StoreMismatchError):
            seed()
        legacy = self.settings.model_copy(update={"database_path": self.settings.database_path.with_name("legacy.db")})
        with closing(sqlite3.connect(legacy.database_path)) as connection:
            connection.execute("CREATE TABLE transfers (id TEXT PRIMARY KEY, destination_id INTEGER)")
        with patch("store.get_settings", return_value=legacy), self.assertRaises(StoreMismatchError):
            seed()

    def test_gateway_http_contract_timeout_error_and_xml_escaping(self) -> None:
        with patch("gateway.submit", return_value=("SUBMITTING", None, "test")):
            transfer = banking.create_transfer(self.user, self.payload())
        parsed = ElementTree.fromstring(gateway.build_message(transfer))
        self.assertEqual(parsed.find(".//{" + gateway.NAMESPACE + "}Ustrd").text, "Kiểm thử <&>")
        receipt = str(uuid4())
        response = httpx.Response(
            201,
            json={
                "receipt_id": receipt,
                "status": "RECEIVED",
                "verification_status": "PENDING",
                "message_type": "pacs.008.001.08",
                "message_id": transfer["message_id"],
            },
        )
        for expected, value in [
            ("RECEIVED", response),
            ("REJECTED", httpx.Response(422)),
            ("UNKNOWN", httpx.Response(503)),
            ("UNKNOWN", httpx.Response(201, json={})),
            ("UNKNOWN", httpx.Response(201, json={**response.json(), "receipt_id": 123})),
            ("UNKNOWN", httpx.Response(201, json={**response.json(), "receipt_id": []})),
            ("UNKNOWN", httpx.Response(201, json={**response.json(), "verification_status": "VERIFIED"})),
            ("UNKNOWN", httpx.Response(201, json={**response.json(), "message_id": "different"})),
            ("UNKNOWN", httpx.ReadTimeout("timeout")),
        ]:
            client = MagicMock()
            if isinstance(value, Exception):
                client.post.side_effect = value
            else:
                client.post.return_value = value
            with patch("gateway.httpx.Client") as factory:
                factory.return_value.__enter__.return_value = client
                self.assertEqual(gateway.submit(transfer)[0], expected)
                kwargs = client.post.call_args.kwargs
                self.assertEqual(kwargs["headers"]["X-Participant-ID"], "BANK_A")
                self.assertEqual(kwargs["headers"]["Content-Type"], "application/xml")
                self.assertIn("X-Timestamp", kwargs["headers"])
                self.assertIn("X-Nonce", kwargs["headers"])
                self.assertNotIn("X-Admin-Key", kwargs["headers"])


if __name__ == "__main__":
    unittest.main()
