import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from config import get_settings
from security import hash_password

# Dữ liệu giả theo từng ngân hàng; mỗi kho chỉ seed người dùng của chính ngân hàng đó.
DEMO_USERS = {
    "BANK_A": [(1, "alice", "Nguyễn An", "100001", 10_000_000), (2, "carol", "Lê Chi", "100002", 3_000_000)],
    "BANK_B": [(1, "bob", "Trần Bình", "200001", 5_000_000), (2, "dave", "Phạm Dũng", "200002", 2_000_000)],
}
# Nhân viên vận hành của từng ngân hàng: xem báo cáo bù trừ NAPAS của chính ngân hàng, không có tài khoản khách hàng.
DEMO_STAFF = {"BANK_A": (9, "ops", "Vận hành BANK_A"), "BANK_B": (9, "ops", "Vận hành BANK_B")}
SCHEMA = [
    "CREATE TABLE IF NOT EXISTS bank_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, name TEXT NOT NULL, password_hash TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), "
    "number TEXT NOT NULL UNIQUE, balance INTEGER NOT NULL CHECK(balance >= 0))",
    "CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), "
    "csrf TEXT NOT NULL, expires_at INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS transfers (id TEXT PRIMARY KEY, request_id TEXT NOT NULL, "
    "user_id INTEGER NOT NULL REFERENCES users(id), account_id INTEGER NOT NULL REFERENCES accounts(id), "
    "destination_bank TEXT NOT NULL, destination_number TEXT NOT NULL, recipient_name TEXT NOT NULL, "
    "amount INTEGER NOT NULL CHECK(amount > 0), memo TEXT NOT NULL, "
    "status TEXT NOT NULL CHECK(status IN ('SUBMITTING', 'RECEIVED', 'UNKNOWN', 'REJECTED')), "
    "receipt_id TEXT, message_id TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, detail TEXT NOT NULL, "
    "uetr TEXT UNIQUE, idempotency_key TEXT UNIQUE, UNIQUE(user_id, request_id))",
    "CREATE TABLE IF NOT EXISTS staff (user_id INTEGER PRIMARY KEY REFERENCES users(id))",
    # Thử thách OTP xác nhận lệnh chuyển: chỉ lưu hash mã, gắn với dấu vân tay nội dung lệnh, dùng một lần.
    "CREATE TABLE IF NOT EXISTS otp_challenges (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), "
    "fingerprint TEXT NOT NULL, salt TEXT NOT NULL, code_hash TEXT NOT NULL, expires_at INTEGER NOT NULL, "
    "attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0), consumed_at INTEGER)",
    # Kết quả cuối do NAPAS xác nhận qua status ký; ACCEPTED trừ sổ, REJECTED chỉ giải phóng giữ chỗ.
    "CREATE TABLE IF NOT EXISTS transfer_outcomes (transfer_id TEXT PRIMARY KEY REFERENCES transfers(id), "
    "payment_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL CHECK(status IN ('ACCEPTED','REJECTED')), "
    "reason TEXT NOT NULL, finalized_at TEXT NOT NULL)",
    # Lệnh ghi có NAPAS gửi tới ngân hàng nhận; chống trùng theo payment_id và ngân hàng gửi/MsgId.
    "CREATE TABLE IF NOT EXISTS incoming_credits (payment_id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, "
    "source_bank TEXT NOT NULL, message_id TEXT NOT NULL, fingerprint TEXT NOT NULL, account_id INTEGER REFERENCES accounts(id), "
    "source_number TEXT NOT NULL, debtor_name TEXT NOT NULL, destination_number TEXT NOT NULL, "
    "amount INTEGER NOT NULL CHECK(amount > 0), memo TEXT NOT NULL, "
    "status TEXT NOT NULL CHECK(status IN ('ACCEPTED','REJECTED')), reason TEXT NOT NULL, created_at TEXT NOT NULL, "
    "idempotency_key TEXT UNIQUE, UNIQUE(source_bank, message_id))",
]
# Nâng cấp kho cũ không xóa dữ liệu: lệnh cũ không có UETR/Idempotency-Key vẫn đối soát tay như trước.
UPGRADES = {
    "transfers": [("uetr", "ux_transfers_uetr"), ("idempotency_key", "ux_transfers_idempotency_key")],
    "incoming_credits": [("idempotency_key", "ux_incoming_credits_idempotency_key")],
}


class StoreMismatchError(RuntimeError):
    pass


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
    bank_code = get_settings().bank_code
    if bank_code not in DEMO_USERS:
        raise StoreMismatchError(f"Chưa có dữ liệu demo cho {bank_code}.")
    with connect(write=True) as connection:
        # 1. Từ chối kho lược đồ cũ (một kho chung hai ngân hàng) hoặc kho của ngân hàng khác; không tự xóa dữ liệu.
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(transfers)")}
        if "destination_id" in columns:
            raise StoreMismatchError("Kho demo dùng lược đồ cũ dùng chung hai ngân hàng; đặt BANK_DEMO_DATABASE_PATH tới tệp mới rồi seed.")
        for statement in SCHEMA:
            connection.execute(statement)
        for table, columns in UPGRADES.items():
            existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            for column, index in columns:
                if column not in existing:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
                connection.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {index} ON {table}({column})")
        connection.execute("INSERT OR IGNORE INTO bank_meta VALUES ('bank_code', ?)", (bank_code,))
        owner = connection.execute("SELECT value FROM bank_meta WHERE key='bank_code'").fetchone()[0]
        if owner != bank_code:
            raise StoreMismatchError(f"Kho demo thuộc {owner}, không dùng cho {bank_code}.")

        # 2. Seed lặp lại không ghi đè mật khẩu, số dư hoặc lịch sử đã có.
        for identifier, username, name, number, balance in DEMO_USERS[bank_code]:
            connection.execute("INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?)", (identifier, username, name, hash_password("Demo@12345")))
            connection.execute("INSERT OR IGNORE INTO accounts VALUES (?, ?, ?, ?)", (identifier, identifier, number, balance))
        identifier, username, name = DEMO_STAFF[bank_code]
        connection.execute("INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?)", (identifier, username, name, hash_password("Demo@12345")))
        connection.execute("INSERT OR IGNORE INTO staff VALUES (?)", (identifier,))


ACCOUNT_NUMBER = re.compile(r"[A-Za-z0-9-]{4,34}")


def add_customer(username: str, name: str, number: str, balance: int, password: str) -> bool:
    bank_code = get_settings().bank_code
    if not username or len(username) > 64 or not name.strip() or not password or balance < 0 or not ACCOUNT_NUMBER.fullmatch(number):
        raise ValueError("Thông tin khách hàng không hợp lệ.")
    with connect(write=True) as connection:
        # 1. Chỉ thêm vào kho đã seed và thuộc đúng ngân hàng của tiến trình.
        try:
            owner = connection.execute("SELECT value FROM bank_meta WHERE key='bank_code'").fetchone()
        except sqlite3.OperationalError:
            owner = None
        if owner is None:
            raise StoreMismatchError("Kho demo chưa được seed; chạy --seed trước.")
        if owner[0] != bank_code:
            raise StoreMismatchError(f"Kho demo thuộc {owner[0]}, không dùng cho {bank_code}.")

        # 2. Chạy lặp lại không ghi đè mật khẩu, tên, số dư hoặc lịch sử đã có.
        user = connection.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        account = connection.execute("SELECT user_id FROM accounts WHERE number=?", (number,)).fetchone()
        if user is not None and account is not None and account["user_id"] == user["id"]:
            return False
        if user is not None or account is not None:
            raise StoreMismatchError("Tên đăng nhập hoặc số tài khoản đã thuộc người dùng khác.")

        # 3. Tạo người dùng và tài khoản thanh toán trong cùng transaction.
        password_hash = hash_password(password)
        cursor = connection.execute("INSERT INTO users (username, name, password_hash) VALUES (?, ?, ?)", (username, name.strip(), password_hash))
        connection.execute("INSERT INTO accounts (user_id, number, balance) VALUES (?, ?, ?)", (cursor.lastrowid, number, balance))
        return True
