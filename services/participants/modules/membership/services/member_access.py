import secrets
from datetime import timedelta

from common.app_exceptions import AuthException
from common.type_formatters import utc_now
from services.participants.modules.membership.models.membership import Participant

from ..exceptions import MembershipConflictException, MembershipKeyGenerationException, MembershipNotFoundException
from ..repositories.member_access import MemberAccessRepository
from ..schemas.member_access import MemberProfile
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


def claim_key(token: str) -> bytes:
    # 1. Thành viên được lấy từ phiên, không nhận mã thành viên từ phía gọi.
    with transaction() as session:
        repository = MemberAccessRepository(session)
        digest = token_digest(token)
        member = repository.find_session(digest, utc_now())
        if member is None:
            raise AuthException("Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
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
    return pem
