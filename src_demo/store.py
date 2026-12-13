import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from config import get_settings
from security import hash_password


@contextmanager
def connect(*, write: bool = False) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(get_settings().database_path, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def seed() -> None:
    # 1. Tạo kho riêng của demo; không truy cập database toàn cục của NAPAS.
    with connect(write=True) as connection:
        for statement in [
            "CREATE TABLE IF NOT EXISTS switch_executions (payment_id TEXT PRIMARY KEY, message_id TEXT NOT NULL UNIQUE, "
            "fingerprint TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('ACCEPTED','REJECTED')), "
            "reference TEXT NOT NULL, reason TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, bank TEXT NOT NULL, username TEXT NOT NULL, "
            "name TEXT NOT NULL, password_hash TEXT NOT NULL, UNIQUE(bank, username))",
            "CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), "
            "bank TEXT NOT NULL, number TEXT NOT NULL, balance INTEGER NOT NULL CHECK(balance >= 0), UNIQUE(bank, number))",
            "CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), "
            "csrf TEXT NOT NULL, expires_at INTEGER NOT NULL)",
            "CREATE TABLE IF NOT EXISTS transfers (id TEXT PRIMARY KEY, request_id TEXT NOT NULL, "
            "user_id INTEGER NOT NULL REFERENCES users(id), account_id INTEGER NOT NULL REFERENCES accounts(id), "
            "destination_id INTEGER NOT NULL REFERENCES accounts(id), amount INTEGER NOT NULL CHECK(amount > 0), "
            "memo TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('SUBMITTING', 'RECEIVED', 'UNKNOWN', 'REJECTED')), "
            "receipt_id TEXT, message_id TEXT NOT NULL, created_at TEXT NOT NULL, detail TEXT NOT NULL, "
            "UNIQUE(user_id, request_id))",
        ]:
            connection.execute(statement)

        # 2. Seed lặp lại không ghi đè mật khẩu, số dư hoặc lịch sử đã có.
        for identifier, bank, username, name, number, balance in [
            (1, "BANK_A", "alice", "Nguyễn An", "100001", 10_000_000),
            (2, "BANK_B", "bob", "Trần Bình", "200001", 5_000_000),
            (3, "BANK_A", "carol", "Lê Chi", "100002", 3_000_000),
        ]:
            connection.execute("INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?, ?)", (identifier, bank, username, name, hash_password("Demo@12345")))
            connection.execute("INSERT OR IGNORE INTO accounts VALUES (?, ?, ?, ?, ?)", (identifier, identifier, bank, number, balance))
