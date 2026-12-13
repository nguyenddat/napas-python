import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import banking
import gateway
import switching
from config import Settings
from fastapi import HTTPException
from fastapi.testclient import TestClient
from store import connect, seed

from main import app


class ExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-bank-execution-")
        self.addCleanup(temporary.cleanup)
        settings = Settings(_env_file=None, database_path=Path(temporary.name) / "bank.db", switch_key="x" * 32)
        for target in ["store.get_settings", "switching.get_settings"]:
            mocked = patch(target, return_value=settings)
            mocked.start()
            self.addCleanup(mocked.stop)
        seed()
        with patch("gateway.submit", return_value=("RECEIVED", str(uuid4()), "Tiếp nhận")):
            self.transfer = banking.create_transfer(
                {"id": 1, "bank": "BANK_A"},
                {
                    "request_id": str(uuid4()),
                    "account_id": 1,
                    "destination_bank": "BANK_B",
                    "destination_number": "200001",
                    "amount": 100000,
                    "memo": "Kiểm thử execution",
                },
            )
        self.execution = switching.Execution(
            payment_id=uuid4(),
            message_id=self.transfer["message_id"],
            source_bank="BANK_A",
            source_number="100001",
            destination_bank="BANK_B",
            destination_number="200001",
            amount=100000,
            currency="VND",
            memo="Kiểm thử execution",
        )

    def test_auth_content_validation_and_exactly_once_concurrent_money(self) -> None:
        with TestClient(app) as client:
            self.assertEqual(client.post("/internal/switch/executions", json=self.execution.model_dump(mode="json")).status_code, 401)
        with self.assertRaises(HTTPException):
            switching.execute(self.execution.model_copy(update={"amount": 1}))
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda _: switching.execute(self.execution), range(5)))
        self.assertTrue(all(result["status"] == "ACCEPTED" for result in results))
        with self.assertRaises(HTTPException):
            switching.execute(self.execution.model_copy(update={"payment_id": uuid4()}))
        with connect() as connection:
            self.assertEqual(connection.execute("SELECT balance FROM accounts WHERE id=1").fetchone()[0], 9900000)
            self.assertEqual(connection.execute("SELECT balance FROM accounts WHERE id=2").fetchone()[0], 5100000)
            self.assertEqual(connection.execute("SELECT SUM(balance) FROM accounts").fetchone()[0], 18000000)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM switch_executions").fetchone()[0], 1)
        self.assertEqual(banking.accounts(1)[0]["held"], 0)

    def test_rejection_keeps_balances_and_releases_only_determined_hold(self) -> None:
        with connect(write=True) as connection:
            connection.execute("UPDATE accounts SET balance=9000000000000000 WHERE id=2")
        self.assertEqual(switching.execute(self.execution)["status"], "REJECTED")
        self.assertEqual(switching.execute(self.execution)["status"], "REJECTED")
        self.assertEqual(banking.accounts(1)[0]["held"], 0)
        with connect() as connection:
            self.assertEqual(connection.execute("SELECT balance FROM accounts WHERE id=1").fetchone()[0], 10000000)
            self.assertEqual(connection.execute("SELECT balance FROM accounts WHERE id=2").fetchone()[0], 9000000000000000)

    def test_configured_signer_failure_does_not_send_unsigned(self) -> None:
        settings = Settings(_env_file=None, signing_key_files={"BANK_A": Path("missing-isolated-signer.pem")})
        with patch("gateway.get_settings", return_value=settings), patch("httpx.Client.post") as send:
            self.assertEqual(gateway.submit(self.transfer)[0], "UNKNOWN")
            send.assert_not_called()
        self.assertEqual(banking.accounts(1)[0]["held"], 100000)


if __name__ == "__main__":
    unittest.main()
