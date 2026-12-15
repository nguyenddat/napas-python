import hashlib
import secrets
from datetime import timedelta

from core.settings import get_settings
from services.switching.common.type_formatters import utc_now

from ...payments.exceptions import failure
from ...payments.repositories.payments import transaction
from ..repositories.access import OperatorRepository


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024 * 1024)
    return salt.hex() + ":" + digest.hex()


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def credentials() -> tuple[str, str]:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.operator_username or settings.operator_password_hash is None:
        raise failure(503, "OPERATOR_ACCESS_NOT_CONFIGURED", "Chưa cấu hình tài khoản vận hành local.")
    return settings.operator_username, settings.operator_password_hash.get_secret_value()


def version(username: str, stored: str) -> str:
    return digest(username + ":" + stored)


def login(username: str, password: str) -> str:
    configured, stored = credentials()
    now = utc_now()
    token = None
    # 1. Khóa bộ đếm tài khoản cấu hình, kiểm tra scrypt; tên sai cũng dùng chung giới hạn đăng nhập.
    with transaction(write=True, lock="switching:operator") as session:
        repository = OperatorRepository(session)
        state = repository.login_state(configured)
        valid = secrets.compare_digest(hash_password(password, bytes.fromhex(stored.split(":")[0])), stored)
        valid = secrets.compare_digest(username.encode(), configured.encode()) and valid
        locked = state.locked_until is not None and state.locked_until > now
        if valid and not locked:
            state.failures = 0
            state.locked_until = None
            # 2. Phiên mới thu hồi phiên cũ; chỉ lưu hash token, phiên hết hạn sau một giờ.
            token = secrets.token_urlsafe(32)
            repository.revoke()
            repository.add(digest(token), version(configured, stored), now + timedelta(hours=1))
        elif not locked:
            state.failures += 1
            if state.failures >= 5:
                state.failures = 0
                state.locked_until = now + timedelta(minutes=15)
    if token is None:
        raise failure(401, "OPERATOR_AUTHENTICATION_FAILED", "Thông tin đăng nhập không hợp lệ hoặc tài khoản đang tạm khóa.")
    return token


def profile(token: str) -> dict:
    username, stored = credentials()
    with transaction() as session:
        current = OperatorRepository(session).find(digest(token), version(username, stored), utc_now())
        if current is None:
            raise failure(401, "OPERATOR_SESSION_INVALID", "Phiên vận hành không hợp lệ hoặc đã hết hạn.")
        return {"authenticated": True, "username": username, "role": "LOCAL_OPERATOR", "expires_at": current.expires_at, "mode": "LOCAL_DEMO"}


def logout(token: str) -> None:
    with transaction(write=True, lock="switching:operator") as session:
        OperatorRepository(session).revoke(digest(token))
