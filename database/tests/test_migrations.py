import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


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
        self.environment = {
            **os.environ,
            "NAPAS_DATABASE_URL": f"sqlite:///{(self.directory / 'test.db').as_posix()}",
            "PYTHONIOENCODING": "utf-8",
        }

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
        self.environment["NAPAS_DATABASE_URL"] = ""
        self.assertIn("a10d00000010 (head)", self.alembic("heads"))
        self.environment["NAPAS_DATABASE_URL"] = f"sqlite:///{(self.directory / 'test.db').as_posix()}"
        self.alembic("upgrade", "head")
        self.assertIn("a10d00000010", self.alembic("current"))
        self.alembic("check")
        self.assertIn("alembic_version", self.alembic("upgrade", "head", "--sql"))
        self.alembic("downgrade", "base")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT version_num FROM alembic_version").fetchall(), [])

    def test_revisions_across_services_and_modules_share_one_head(self) -> None:
        previous = "a10d00000010"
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
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT version_num FROM alembic_version").fetchone()[0], previous)
            connection.execute("SELECT id FROM migration_probe_1")
            connection.execute("SELECT id FROM migration_probe_2")
        self.alembic("downgrade", "base")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT name FROM sqlite_master WHERE name LIKE 'migration_probe_%'").fetchall(), [])

    def test_membership_migration_preserves_ingress_data(self) -> None:
        self.alembic("upgrade", "a10d00000002")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            connection.execute(
                "INSERT INTO ingress_receipts "
                "(id, message_id, claimed_participant_id, nonce, sent_at_ms, received_at, payload, payload_sha256) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("0" * 32, "DEMO-001", "BANK-A", "nonce", 1, "2026-12-10 00:00:00", b"demo", "a" * 64),
            )
            connection.commit()
        self.alembic("upgrade", "head")
        self.alembic("check")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT payload FROM ingress_receipts").fetchone()[0], b"demo")
            for table in ["membership_applications", "participants", "participant_status_events"]:
                self.assertIsNotNone(connection.execute("SELECT name FROM sqlite_master WHERE name = ?", (table,)).fetchone())
        self.alembic("downgrade", "a10d00000002")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT payload FROM ingress_receipts").fetchone()[0], b"demo")
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name = 'participants'").fetchone())

    def test_public_key_migration_preserves_existing_members(self) -> None:
        self.alembic("upgrade", "a10d00000003")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            connection.execute(
                "INSERT INTO membership_applications "
                "(id, legal_name, registration_number, representative_name, technical_contact_name, technical_contact_email, document_refs) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("1" * 32, "Legacy bank", "LEGACY", "Demo", "Demo", "demo@example.test", '["demo"]'),
            )
            connection.execute(
                "INSERT INTO participants (id, application_id, code, legal_name, registration_number) VALUES (?, ?, ?, ?, ?)",
                ("2" * 32, "1" * 32, "LEGACY", "Legacy bank", "LEGACY"),
            )
            connection.commit()
            before = connection.execute("SELECT * FROM participants").fetchall()
        self.alembic("upgrade", "a10d00000004")
        public_key = "PUBLIC-KEY-PLACEHOLDER-FOR-MIGRATION-PRESERVATION"
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            connection.execute("UPDATE participants SET public_key = ?", (public_key,))
            connection.commit()
        self.alembic("upgrade", "head")
        self.alembic("check")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            after = connection.execute("SELECT * FROM participants").fetchall()
            self.assertEqual([row[: len(before[0])] for row in after], before)
            self.assertEqual(connection.execute("SELECT public_key FROM participants").fetchone()[0], public_key)
            self.assertEqual(connection.execute("SELECT key_envelope, password_hash, login_failures FROM participants").fetchone(), (None, None, 0))
        self.alembic("downgrade", "a10d00000003")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT * FROM participants").fetchall(), before)

    def test_missing_and_blank_url_fail_without_opening_database(self) -> None:
        for value in [None, "", "   "]:
            with self.subTest(value=value):
                self.environment.pop("NAPAS_DATABASE_URL", None)
                if value is not None:
                    self.environment["NAPAS_DATABASE_URL"] = value
                self.assertIn("NAPAS_DATABASE_URL", self.alembic("upgrade", "head", expected=None))
                self.assertFalse((self.directory / "test.db").exists())

    def test_key_registration_migration_preserves_legacy_access_without_proof(self) -> None:
        self.alembic("upgrade", "a10d00000009")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            for index, status in enumerate(["INACTIVE", "ACTIVE", "SUSPENDED", "TERMINATED"], start=1):
                identifier = str(index) * 32
                connection.execute(
                    "INSERT INTO membership_applications "
                    "(id, legal_name, registration_number, representative_name, technical_contact_name, technical_contact_email, document_refs) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (identifier, status, status, "Demo", "Demo", "demo@example.test", '["demo"]'),
                )
                connection.execute(
                    "INSERT INTO participants (id, application_id, code, legal_name, registration_number, status, public_key) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (identifier, identifier, status, status, status, status, "public-key-" + status),
                )
            connection.commit()
            before = connection.execute("SELECT * FROM participants ORDER BY code").fetchall()
        self.alembic("upgrade", "head")
        self.alembic("check")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            after = connection.execute("SELECT * FROM participants ORDER BY code").fetchall()
            self.assertEqual([row[: len(before[0])] for row in after], before)
            self.assertEqual(
                connection.execute(
                    "SELECT status, key_registration_required, key_registered_at, key_registration_public_key FROM participants ORDER BY code"
                ).fetchall(),
                [("ACTIVE", 0, None, None), ("INACTIVE", 1, None, None), ("SUSPENDED", 0, None, None), ("TERMINATED", 1, None, None)],
            )
        self.alembic("downgrade", "a10d00000009")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT * FROM participants ORDER BY code").fetchall(), before)

    def test_database_dotenv_and_environment_override(self) -> None:
        dotenv_database = self.directory / "dotenv.db"
        (self.database / ".env").write_text(f"NAPAS_DATABASE_URL=sqlite:///{dotenv_database.as_posix()}\n", encoding="utf-8")
        self.environment.pop("NAPAS_DATABASE_URL", None)
        self.alembic("upgrade", "head")
        self.assertTrue(dotenv_database.exists())

        self.environment["NAPAS_DATABASE_URL"] = f"sqlite:///{(self.directory / 'test.db').as_posix()}"
        self.alembic("upgrade", "head")
        self.assertTrue((self.directory / "test.db").exists())

    def test_outbox_backfills_only_signed_receipts_and_preserves_them_on_downgrade(self) -> None:
        self.alembic("upgrade", "a10d00000008")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            for index in [1, 2]:
                connection.execute(
                    "INSERT INTO ingress_receipts (id, message_id, claimed_participant_id, nonce, sent_at_ms, received_at, payload, payload_sha256) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (str(index) * 32, f"MSG{index}", "BANK_A", f"nonce{index}", 1, "2026-12-13 00:00:00", b"test", "a" * 64),
                )
            connection.execute(
                "INSERT INTO ingress_local_authorizations (id, receipt_id, participant, message_id, key_fingerprint) VALUES (?, ?, ?, ?, ?)",
                ("3" * 32, "1" * 32, "BANK_A", "MSG1", "b" * 64),
            )
            connection.commit()
        self.alembic("upgrade", "head")
        self.alembic("check")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT receipt_id, state, attempts FROM ingress_handoffs").fetchall(), [("1" * 32, "PENDING", 0)])
        self.alembic("downgrade", "a10d00000008")
        with closing(sqlite3.connect(self.directory / "test.db")) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM ingress_receipts").fetchone()[0], 2)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM ingress_local_authorizations").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
