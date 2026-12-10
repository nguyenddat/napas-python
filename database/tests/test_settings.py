import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.engine import make_url

from database.settings import DatabaseSettings, get_database_url


class DatabaseSettingsTests(unittest.TestCase):
    def test_relative_sqlite_url_is_anchored_to_workspace(self) -> None:
        settings = DatabaseSettings(_env_file=None, database_url="sqlite:///napas-local.db")
        with patch("database.settings.get_database_settings", return_value=settings):
            url = get_database_url()
        self.assertEqual(Path(url.database), Path(__file__).resolve().parents[2] / "napas-local.db")

    def test_in_memory_and_server_urls_are_not_rewritten(self) -> None:
        for value in ["sqlite:///:memory:", "postgresql://demo:fake-password@db.example/napas"]:
            with self.subTest(value=value):
                settings = DatabaseSettings(_env_file=None, database_url=value)
                with patch("database.settings.get_database_settings", return_value=settings):
                    self.assertEqual(get_database_url(), make_url(value))
