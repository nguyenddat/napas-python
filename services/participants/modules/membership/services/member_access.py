import base64
import binascii
import hashlib
import secrets
from datetime import timedelta

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from common.app_exceptions import AuthException
from common.type_formatters import utc_now
from core.idempotency import IdempotencyContext
from core.settings import get_settings
from database.idempotency import lookup, remember
from services.participants.modules.membership.models.membership import Participant

from ..exceptions import MembershipConflictException, MembershipKeyGenerationException, MembershipNotFoundException
from ..repositories.member_access import MemberAccessRepository
from ..schemas.member_access import KeyChallenge, KeyProof, MemberProfile
from ..schemas.membership import ParticipantResult
from .member_security import decrypt_key, hash_password, token_digest, verify_password
from .membership import transaction

DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def provision(code: str, password: str) -> None:
    # 1. Cập nhật hash và thu hồi mọi phiên cũ trong cùng transaction.
    with transaction() as session:
        repository = MemberAccessRepository(session)
        member = repository.account(code)
        if member is None:
            raise MembershipNotFoundException
        member.password_hash = hash_password(password)
        member.login_failures = 0
        member.locked_until = None
        repository.revoke(participant_id=member.id)


def login(code: str, password: str) -> str:
    # 1. Xác thực bằng scrypt; lỗi không tiết lộ tài khoản có tồn tại.
    now = utc_now()
    token = None
    with transaction() as session:
        repository = MemberAccessRepository(session)
        member = repository.account(code)
        valid = verify_password(password, member.password_hash if member and member.password_hash else DUMMY_HASH)
        if member and member.password_hash and member.status != "TERMINATED":
            locked = member.locked_until is not None and member.locked_until > now
            if valid and not locked:
                member.login_failures = 0
                member.locked_until = None
                token = secrets.token_urlsafe(32)
                # 2. Phiên mới thay phiên cũ, chỉ lưu digest của token.
                repository.revoke(participant_id=member.id)
                repository.add_session(member.id, token_digest(token), now + timedelta(hours=1))
            elif not locked:
                member.login_failures += 1
                if member.login_failures >= 5:
                    member.locked_until = now + timedelta(minutes=15)
                    member.login_failures = 0
    if token is None:
        raise AuthException("Mã thành viên hoặc mật khẩu không hợp lệ; hãy thử lại sau nếu tài khoản đang tạm khóa.")
    return token


def profile(token: str) -> MemberProfile:
    with transaction() as session:
        member = MemberAccessRepository(session).find_session(token_digest(token), utc_now())
        if member is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        return MemberProfile.model_validate({**ParticipantResult.model_validate(member).model_dump(), "key_status": key_status(member)})


def key_status(member: Participant) -> str:
    if member.key_claimed_at is not None:
        return "CLAIMED"
    if not member.key_envelope:
        return "UNAVAILABLE"
    try:
        decrypt_key(member.key_envelope, str(member.id))
    except Exception:
        return "UNAVAILABLE"
    return "AVAILABLE"


def logout(token: str) -> None:
    with transaction() as session:
        MemberAccessRepository(session).revoke(digest=token_digest(token))


def claim_key(token: str, idempotency: IdempotencyContext) -> bytes:
    # 1. Thành viên được lấy từ phiên, không nhận mã thành viên từ phía gọi.
    with transaction() as session:
        repository = MemberAccessRepository(session)
        digest = token_digest(token)
        member = repository.find_session(digest, utc_now())
        if member is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        # 1.1. Khóa riêng chỉ giao một lần: gửi lại cùng Idempotency-Key nhận 409 không phát lại, không lưu PEM.
        request = idempotency.bind("participants:member-private-key", "member:" + member.code)
        lookup(session, request)
        if not member.key_envelope:
            raise MembershipConflictException("Khóa đã nhận hoặc không còn bản khóa có thể giao.")
        # 2. Xác minh AEAD trước khi xóa; lỗi cấu hình giữ nguyên bản mã.
        try:
            pem = decrypt_key(member.key_envelope, str(member.id))
        except Exception:
            raise MembershipKeyGenerationException from None
        # 3. Kiểm tra lại phiên/trạng thái/bản mã ngay trong UPDATE; chỉ trả khóa sau commit.
        if repository.claim(member, digest, utc_now()) is None:
            if repository.find_session(digest, utc_now()) is None:
                raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
            raise MembershipConflictException("Khóa đã được nhận bởi yêu cầu khác.")
        remember(session, request, 200, None, replayable=False)
    return pem


def request_key_challenge(token: str, idempotency: IdempotencyContext) -> tuple[KeyChallenge, bool]:
    # 1. Ràng buộc thành viên với phiên và điều kiện giao khóa; nhánh admin cần opt-in rõ ràng.
    with transaction() as session:
        repository = MemberAccessRepository(session)
        now = utc_now()
        digest = token_digest(token)
        member = repository.find_session(digest, now)
        if member is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        # 1.1. Cùng Idempotency-Key phát lại challenge đã cấp thay vì thay challenge mới.
        request = idempotency.bind("participants:member-key-challenge", "member:" + member.code)
        if stored := lookup(session, request):
            return KeyChallenge.model_validate(stored.body), True
        delivery_allowed = member.key_claimed_at is not None or (get_settings().allow_admin_key_export and member.key_envelope is None)
        if not delivery_allowed or not member.public_key or member.key_registered_at is not None:
            raise MembershipConflictException("Cần nhận khóa hoặc bật chế độ giao qua quản trị; chỉ đăng ký sở hữu một lần.")
        member_session = repository.key_session(digest, now)
        if member_session is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        # 2. Nonce 256 bit, phân miền và ràng buộc khóa/phiên; yêu cầu mới thay challenge cũ.
        fingerprint = hashlib.sha256(member.public_key.encode("ascii")).hexdigest()
        challenge = f"napas:member-key-registration:v1:{member.id}:{member_session.id}:{fingerprint}:{secrets.token_urlsafe(32)}"
        expires_at = min(now + timedelta(minutes=5), member_session.expires_at)
        repository.set_challenge(digest, challenge, expires_at)
        result = KeyChallenge(challenge=challenge, expires_at=expires_at)
        remember(session, request, 200, result.model_dump(mode="json"))
    return result, False


def prove_key(token: str, data: KeyProof, idempotency: IdempotencyContext) -> bool:
    # 1. Chỉ xác minh bằng public key lưu trong DB; không nhận khóa hoặc thành viên đích.
    with transaction() as session:
        repository = MemberAccessRepository(session)
        digest = token_digest(token)
        now = utc_now()
        member = repository.find_session(digest, now)
        if member is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
        # 1.1. Gửi lại cùng Idempotency-Key sau khi đã đăng ký thì phát lại thành công, không đánh giá lại challenge đã tiêu thụ.
        request = idempotency.bind("participants:member-key-registration", "member:" + member.code)
        if lookup(session, request):
            return True
        member_session = repository.key_session(digest, now)
        allow_admin_export = get_settings().allow_admin_key_export
        delivery_allowed = member.key_claimed_at is not None or (allow_admin_export and member.key_envelope is None)
        if (
            member_session is None
            or member_session.key_challenge != data.challenge
            or member_session.key_challenge_expires_at is None
            or member_session.key_challenge_expires_at <= now
            or not delivery_allowed
            or member.key_registered_at is not None
            or not member.public_key
        ):
            raise MembershipConflictException("Bằng chứng sở hữu khóa không hợp lệ hoặc đã hết hạn.")
        try:
            public_key = serialization.load_pem_public_key(member.public_key.encode("ascii"))
            fingerprint = hashlib.sha256(member.public_key.encode("ascii")).hexdigest()
            prefix = f"napas:member-key-registration:v1:{member.id}:{member_session.id}:{fingerprint}:"
            if not isinstance(public_key, Ed25519PublicKey) or not data.challenge.startswith(prefix):
                raise ValueError
            signature = base64.b64decode(data.signature, validate=True)
            if len(signature) != 64:
                raise ValueError
            public_key.verify(signature, data.challenge.encode("ascii"))
        except (ValueError, InvalidSignature, UnsupportedAlgorithm, UnicodeError, binascii.Error):
            raise MembershipConflictException("Bằng chứng sở hữu khóa không hợp lệ hoặc đã hết hạn.") from None
        # 2. Ghi một lần và tiêu thụ challenge cùng transaction; kiểm tra lại quyền/khóa/hạn ngay khi UPDATE.
        if repository.register_key(member, digest, data.challenge, utc_now(), allow_admin_export=allow_admin_export) is None:
            raise MembershipConflictException("Bằng chứng sở hữu khóa không hợp lệ hoặc đã hết hạn.")
        repository.set_challenge(digest, None, None)
        remember(session, request, 200, {"registered": True})
    return False
