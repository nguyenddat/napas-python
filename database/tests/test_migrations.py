import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text

from database.session import create_database_engine
from database.testing import temporary_database


class MigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-migration-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.database = self.directory / "database"
        shutil.copytree(Path(__file__).resolve().parents[1], self.database, ignore=shutil.ignore_patterns("__pycache__", ".env", "tests"))
        shutil.copytree(
            Path(__file__).resolve().parents[2] / "services/gateway/modules/ingress/models",
            self.directory / "services/gateway/modules/ingress/models",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        shutil.copytree(
            Path(__file__).resolve().parents[2] / "services/gateway/common",
            self.directory / "services/gateway/common",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        for directory in ["common", "modules/membership/models"]:
            shutil.copytree(
                Path(__file__).resolve().parents[2] / "services/participants" / directory,
                self.directory / "services/participants" / directory,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        for directory in ["common", "modules/payments/models", "modules/operator/models"]:
            shutil.copytree(
                Path(__file__).resolve().parents[2] / "services/switching" / directory,
                self.directory / "services/switching" / directory,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        for directory in ["common", "modules/clearing/models", "modules/settlement/models"]:
            shutil.copytree(
                Path(__file__).resolve().parents[2] / "services/settlement" / directory,
                self.directory / "services/settlement" / directory,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        # Mỗi test chạy trên một database PostgreSQL trống riêng, xóa khi kết thúc.
        self.url = self.enterContext(temporary_database())
        self.engine = create_database_engine(self.url)
        self.addCleanup(self.engine.dispose)
        self.environment = {**os.environ, "NAPAS_DATABASE_URL": self.url.render_as_string(hide_password=False), "PYTHONIOENCODING": "utf-8"}

    def sql(self, statement: str, **parameters) -> list[tuple]:
        with self.engine.begin() as connection:
            result = connection.execute(text(statement), parameters)
            return [tuple(row) for row in result] if result.returns_rows else []

    def table_exists(self, name: str) -> bool:
        return self.sql("SELECT to_regclass(:name) IS NOT NULL", name=name)[0][0]

    def alembic(self, *arguments: str, expected: int | None = 0) -> str:
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(self.database / "alembic.ini"), *arguments],
            cwd=self.directory,
            env=self.environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        if expected is None:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_baseline_round_trip_and_offline_sql(self) -> None:
        database_url = self.environment["NAPAS_DATABASE_URL"]
        self.environment["NAPAS_DATABASE_URL"] = ""
        self.assertIn("a10d00000016 (head)", self.alembic("heads"))
        self.environment["NAPAS_DATABASE_URL"] = database_url
        self.alembic("upgrade", "head")
        self.assertIn("a10d00000016", self.alembic("current"))
        self.alembic("check")
        self.assertIn("alembic_version", self.alembic("upgrade", "head", "--sql"))
        self.alembic("downgrade", "base")
        self.assertEqual(self.sql("SELECT version_num FROM alembic_version"), [])

    def test_revisions_across_services_and_modules_share_one_head(self) -> None:
        previous = "a10d00000016"
        for index, (service, module) in enumerate([("gateway", "security"), ("switching", "transfers")], start=1):
            directory = self.database / "migrations/versions" / service / module
            directory.mkdir(parents=True, exist_ok=True)
            config = self.database / "alembic.ini"
            config.write_text(config.read_text(encoding="utf-8") + f"    %(here)s/migrations/versions/{service}/{module}\n", encoding="utf-8")
            revision = f"smoketest{index:03}"
            self.alembic("revision", "--rev-id", revision, "--head", "head", "--version-path", str(directory), "-m", "kiem_tra_migration")
            path = next(directory.glob("*.py"))
            content = path.read_text(encoding="utf-8")
            self.assertIn(f"down_revision: str | Sequence[str] | None = '{previous}'", content)
            self.assertNotIn('"""', content)
            content = "from alembic import op\n" + content
            content = content.replace("    pass", f'    op.execute("CREATE TABLE migration_probe_{index} (id INTEGER PRIMARY KEY)")', 1)
            content = content.replace("    pass", f'    op.execute("DROP TABLE migration_probe_{index}")', 1)
            path.write_text(content, encoding="utf-8")
            previous = revision

        heads = self.alembic("heads")
        self.assertEqual(heads.count("(head)"), 1)
        self.assertIn(previous, heads)
        self.alembic("upgrade", "head")
        self.assertEqual(self.sql("SELECT version_num FROM alembic_version"), [(previous,)])
        self.assertTrue(self.table_exists("migration_probe_1") and self.table_exists("migration_probe_2"))
        self.alembic("downgrade", "base")
        self.assertFalse(self.table_exists("migration_probe_1") or self.table_exists("migration_probe_2"))

    def test_membership_migration_preserves_ingress_data(self) -> None:
        self.alembic("upgrade", "a10d00000002")
        self.sql(
            "INSERT INTO ingress_receipts (id, message_id, claimed_participant_id, nonce, sent_at_ms, received_at, payload, payload_sha256) "
            "VALUES (:id, 'DEMO-001', 'BANK-A', 'nonce', 1, '2026-12-10 00:00:00+00', :payload, :sha)",
            id="0" * 32,
            payload=b"demo",
            sha="a" * 64,
        )
        self.alembic("upgrade", "head")
        self.alembic("check")
        self.assertEqual(self.sql("SELECT payload FROM ingress_receipts"), [(b"demo",)])
        for table in ["membership_applications", "participants", "participant_status_events"]:
            self.assertTrue(self.table_exists(table), table)
        self.alembic("downgrade", "a10d00000002")
        self.assertEqual(self.sql("SELECT payload FROM ingress_receipts"), [(b"demo",)])
        self.assertFalse(self.table_exists("participants"))

    def insert_member(self, identifier: str, code: str, status: str | None = None, public_key: str | None = None) -> None:
        self.sql(
            "INSERT INTO membership_applications "
            "(id, legal_name, registration_number, representative_name, technical_contact_name, technical_contact_email, document_refs) "
            "VALUES (:id, :code, :code, 'Demo', 'Demo', 'demo@example.test', '[\"demo\"]')",
            id=identifier,
            code=code,
        )
        columns, values = "id, application_id, code, legal_name, registration_number", ":id, :id, :code, :code, :code"
        parameters = {"id": identifier, "code": code}
        if status:
            columns, values, parameters = (
                columns + ", status, public_key",
                values + ", :status, :key",
                {**parameters, "status": status, "key": public_key},
            )
        self.sql(f"INSERT INTO participants ({columns}) VALUES ({values})", **parameters)

    def test_public_key_migration_preserves_existing_members(self) -> None:
        self.alembic("upgrade", "a10d00000003")
        self.insert_member("2" * 32, "LEGACY")
        before = self.sql("SELECT * FROM participants")
        self.alembic("upgrade", "a10d00000004")
        public_key = "PUBLIC-KEY-PLACEHOLDER-FOR-MIGRATION-PRESERVATION"
        self.sql("UPDATE participants SET public_key = :key", key=public_key)
        self.alembic("upgrade", "head")
        self.alembic("check")
        after = self.sql("SELECT * FROM participants")
        self.assertEqual([row[: len(before[0])] for row in after], before)
        self.assertEqual(self.sql("SELECT public_key FROM participants"), [(public_key,)])
        self.assertEqual(self.sql("SELECT key_envelope, password_hash, login_failures FROM participants"), [(None, None, 0)])
        self.alembic("downgrade", "a10d00000003")
        self.assertEqual(self.sql("SELECT * FROM participants"), before)

    def test_missing_blank_and_non_postgresql_url_fail_without_migrating(self) -> None:
        for value in [None, "", "   ", f"sqlite:///{(self.directory / 'test.db').as_posix()}"]:
            with self.subTest(value=value):
                self.environment.pop("NAPAS_DATABASE_URL", None)
                if value is not None:
                    self.environment["NAPAS_DATABASE_URL"] = value
                self.assertIn("NAPAS_DATABASE_URL", self.alembic("upgrade", "head", expected=None))
                self.assertFalse((self.directory / "test.db").exists())
        self.assertFalse(self.table_exists("alembic_version"))

    def test_key_registration_migration_preserves_legacy_access_without_proof(self) -> None:
        self.alembic("upgrade", "a10d00000009")
        for index, status in enumerate(["INACTIVE", "ACTIVE", "SUSPENDED", "TERMINATED"], start=1):
            self.insert_member(str(index) * 32, status, status, "public-key-" + status)
        before = self.sql("SELECT * FROM participants ORDER BY code")
        self.alembic("upgrade", "head")
        self.alembic("check")
        after = self.sql("SELECT * FROM participants ORDER BY code")
        self.assertEqual([row[: len(before[0])] for row in after], before)
        self.assertEqual(
            self.sql("SELECT status, key_registration_required, key_registered_at, key_registration_public_key FROM participants ORDER BY code"),
            [("ACTIVE", False, None, None), ("INACTIVE", True, None, None), ("SUSPENDED", False, None, None), ("TERMINATED", True, None, None)],
        )
        self.alembic("downgrade", "a10d00000009")
        self.assertEqual(self.sql("SELECT * FROM participants ORDER BY code"), before)

    def test_settlement_split_moves_legacy_clearing_and_ledger_data(self) -> None:
        self.alembic("upgrade", "a10d00000010")
        batch, first, second, pending = "b" * 32, "1" * 32, "2" * 32, "3" * 32
        self.sql(
            "INSERT INTO switch_clearing_batches (id, created_at, updated_at, request_id, business_date, state, positions, settlement_reference) "
            "VALUES (:id, '2026-12-12 01:00:00+00', '2026-12-12 01:00:00+00', :request, '2026-12-12', 'SETTLED_LOCAL', :positions, 'batch:legacy')",
            id=batch,
            request="c" * 32,
            positions='{"BANK_A": -30, "BANK_B": 30}',
        )
        for identifier, source, destination, amount, state, batch_id, created in [
            (first, "BANK_A", "BANK_B", 100, "ACCEPTED", batch, "2026-12-12 00:00:01+00"),
            (second, "BANK_B", "BANK_A", 70, "ACCEPTED", batch, "2026-12-12 00:00:02+00"),
            (pending, "BANK_A", "BANK_B", 5, "ACCEPTED", None, "2026-12-12 00:00:03+00"),
            ("4" * 32, "BANK_A", "BANK_B", 9, "UNKNOWN", None, "2026-12-12 00:00:04+00"),
        ]:
            self.sql(
                "INSERT INTO switch_payments (id, created_at, updated_at, receipt_id, message_id, source_bank, destination_bank, amount, "
                "currency, fingerprint, instruction, processing_state, batch_id) "
                "VALUES (:id, :created, :created, :id, :message, :source, :destination, :amount, 'VND', 'f', '{}', :state, :batch)",
                id=identifier,
                created=created,
                message="M" + identifier[:4],
                source=source,
                destination=destination,
                amount=amount,
                state=state,
                batch=batch_id,
            )
        self.sql("INSERT INTO switch_settlement_accounts (id, bank, balance) VALUES (:id, 'BANK_A', 70)", id="a" * 32)
        self.sql("INSERT INTO switch_ledger_entries (id, reference, bank, amount) VALUES (:id, 'batch:legacy', 'BANK_A', -30)", id="e" * 32)
        self.alembic("upgrade", "head")
        self.alembic("check")
        row = self.sql(
            "SELECT cycle_number, cutoff_trigger, feed_watermark, state, transaction_count, gross_amount, obligations, carry_over "
            "FROM settlement_clearing_batches"
        )[0]
        self.assertEqual(row[:6], (1, "LEGACY", 2, "SETTLED_LOCAL", 2, 170))
        obligations = row[6] if isinstance(row[6], dict) else json.loads(row[6])
        self.assertEqual(
            obligations,
            {
                "BANK_A": {"payable": 100, "receivable": 70, "net": -30, "sent_count": 1, "received_count": 1},
                "BANK_B": {"payable": 70, "receivable": 100, "net": 30, "sent_count": 1, "received_count": 1},
            },
        )
        self.assertIsNone(row[7])
        items = self.sql("SELECT sequence, amount, batch_id IS NOT NULL FROM settlement_clearing_items ORDER BY sequence")
        self.assertEqual(items, [(1, 100, True), (2, 70, True), (3, 5, False)])
        self.assertEqual(self.sql("SELECT bank, balance FROM settlement_accounts"), [("BANK_A", 70)])
        self.assertEqual(self.sql("SELECT amount FROM settlement_ledger_entries"), [(-30,)])
        # Revision .16 bù một lần thử LEGACY cho kỳ đã quyết toán trước khi có lịch sử lần thử.
        self.assertEqual(self.sql("SELECT trigger, outcome, reason FROM settlement_attempts"), [("LEGACY", "SETTLED", None)])
        columns = {name for (name,) in self.sql("SELECT column_name FROM information_schema.columns WHERE table_name = 'switch_payments'")}
        self.assertNotIn("batch_id", columns)
        self.assertFalse(self.table_exists("switch_clearing_batches"))
        self.alembic("downgrade", "a10d00000010")
        self.assertEqual(self.sql("SELECT amount FROM switch_payments WHERE batch_id IS NOT NULL ORDER BY amount"), [(70,), (100,)])
        self.assertEqual(self.sql("SELECT balance FROM switch_settlement_accounts"), [(70,)])

    def test_database_dotenv_and_environment_override(self) -> None:
        dotenv_url = self.enterContext(temporary_database())
        dotenv_engine = create_database_engine(dotenv_url)
        self.addCleanup(dotenv_engine.dispose)
        (self.database / ".env").write_text(f"NAPAS_DATABASE_URL={dotenv_url.render_as_string(hide_password=False)}\n", encoding="utf-8")
        environment_url = self.environment.pop("NAPAS_DATABASE_URL")
        self.alembic("upgrade", "head")
        with dotenv_engine.connect() as connection:
            self.assertIsNotNone(connection.execute(text("SELECT to_regclass('alembic_version')")).scalar())
        self.assertFalse(self.table_exists("alembic_version"))

        self.environment["NAPAS_DATABASE_URL"] = environment_url
        self.alembic("upgrade", "head")
        self.assertTrue(self.table_exists("alembic_version"))

    def test_outbox_backfills_only_signed_receipts_and_preserves_them_on_downgrade(self) -> None:
        self.alembic("upgrade", "a10d00000008")
        for index in [1, 2]:
            self.sql(
                "INSERT INTO ingress_receipts (id, message_id, claimed_participant_id, nonce, sent_at_ms, received_at, payload, payload_sha256) "
                "VALUES (:id, :message, 'BANK_A', :nonce, 1, '2026-12-13 00:00:00+00', :payload, :sha)",
                id=str(index) * 32,
                message=f"MSG{index}",
                nonce=f"nonce{index}",
                payload=b"test",
                sha="a" * 64,
            )
        self.sql(
            "INSERT INTO ingress_local_authorizations (id, receipt_id, participant, message_id, key_fingerprint) "
            "VALUES (:id, :receipt, 'BANK_A', 'MSG1', :fingerprint)",
            id="3" * 32,
            receipt="1" * 32,
            fingerprint="b" * 64,
        )
        self.alembic("upgrade", "head")
        self.alembic("check")
        handoffs = self.sql("SELECT receipt_id::text, state, attempts FROM ingress_handoffs")
        self.assertEqual(handoffs, [("11111111-1111-1111-1111-111111111111", "PENDING", 0)])
        self.alembic("downgrade", "a10d00000008")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ingress_receipts"), [(2,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ingress_local_authorizations"), [(1,)])


if __name__ == "__main__":
    unittest.main()
