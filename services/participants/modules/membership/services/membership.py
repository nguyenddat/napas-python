from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from common.type_formatters import utc_now
from database.idempotency import IdempotentRequest, lookup, remember
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from database.transactions import begin_write
from services.participants.modules.membership.models.membership import MembershipApplication, Participant

from ..exceptions import MembershipConflictException, MembershipKeyGenerationException, MembershipNotFoundException, MembershipStorageException
from ..repositories.membership import ApplicationRepository, ParticipantRepository
from ..schemas.membership import (
    ApplicationCreate,
    ApplicationResult,
    Approval,
    ApprovalResult,
    ParticipantLookupResult,
    ParticipantResult,
    ReviewDecision,
    StatusChange,
    StatusEventResult,
)
from .member_security import encrypt_key

TRANSITIONS = {
    "INACTIVE": {"ACTIVE", "TERMINATED"},
    "ACTIVE": {"SUSPENDED", "TERMINATED"},
    "SUSPENDED": {"ACTIVE", "TERMINATED"},
    "TERMINATED": set(),
}


@contextmanager
def transaction(*, write: bool = True) -> Iterator[Session]:
    try:
        with Session(get_engine()) as session, session.begin():
            # Nghiệp vụ quản trị/đăng nhập có đọc-rồi-ghi (đếm lần sai, chuyển trạng thái); ghi tuần tự trong phạm vi participants.
            # Truy vấn chỉ đọc một câu lệnh (tra cứu cho gateway/switching) không lấy khóa ghi.
            if write:
                begin_write(session, "participants")
            yield session
    except IntegrityError as error:
        raise MembershipConflictException("Mã thành viên hoặc số đăng ký đã được sử dụng.") from error
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise MembershipStorageException from error


def submit_application(data: ApplicationCreate, actor: str, idempotency: IdempotentRequest) -> tuple[ApplicationResult, bool]:
    with transaction() as session:
        # 1. Cùng Idempotency-Key phát lại hồ sơ đã tạo, không tạo hồ sơ thứ hai.
        if stored := lookup(session, idempotency):
            return ApplicationResult.model_validate(stored.body), True
        # 2. Ghi hồ sơ đã được kiểm tra định dạng cùng bản ghi idempotency; chưa tạo thành viên.
        application = ApplicationRepository(session).add(MembershipApplication(**data.model_dump(), created_by=actor, updated_by=actor))
        result = ApplicationResult.model_validate(application)
        remember(session, idempotency, 201, result.model_dump(mode="json"))
    return result, False


def list_applications(status: str | None, limit: int, offset: int) -> list[ApplicationResult]:
    with transaction() as session:
        result = [ApplicationResult.model_validate(item) for item in ApplicationRepository(session).list_page(status, limit, offset)]
    return result


def get_application(identifier: UUID) -> ApplicationResult:
    with transaction() as session:
        application = ApplicationRepository(session).get_by_id(identifier)
        if application is None:
            raise MembershipNotFoundException
        result = ApplicationResult.model_validate(application)
    return result


def approve_application(identifier: UUID, data: Approval, actor: str, idempotency: IdempotentRequest) -> tuple[ApprovalResult, bool]:
    with transaction() as session:
        # 0. Cùng Idempotency-Key phát lại kết quả duyệt; kết quả có khóa riêng (opt-in admin) không được lưu để phát lại.
        if stored := lookup(session, idempotency):
            return ApprovalResult.model_validate(stored.body), True
        # 1. Kiểm tra hồ sơ tồn tại và còn chờ duyệt.
        applications = ApplicationRepository(session)
        application = applications.get_by_id(identifier)
        if application is None:
            raise MembershipNotFoundException
        if not applications.review(identifier, "APPROVED", data.reason, actor, utc_now()):
            raise MembershipConflictException("Hồ sơ đã được xử lý bởi một yêu cầu khác.")

        # 2. Tạo thành viên chờ kích hoạt; ràng buộc DB chống trùng mã và số đăng ký.
        participants = ParticipantRepository(session)
        participant = participants.add(
            Participant(
                application_id=application.id,
                code=data.participant_code,
                legal_name=application.legal_name,
                registration_number=application.registration_number,
                created_by=actor,
                updated_by=actor,
            )
        )
        # 3. Sinh khóa sau kiểm tra unique; mã hóa escrow, chỉ xuất cho admin khi opt-in riêng.
        try:
            private_key = Ed25519PrivateKey.generate()
            participant.public_key = (
                private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode("ascii")
            )
            private_key_pem = private_key.private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
            ).decode("ascii")
            participant.key_envelope = encrypt_key(private_key_pem, str(participant.id))
        except Exception:
            raise MembershipKeyGenerationException from None

        # 4. Ghi lịch sử và commit; chế độ giao thành viên không trả khóa riêng cho quản trị.
        participants.add_event(participant, None, data.reason, actor)
        session.flush()
        result = ApprovalResult(
            **ParticipantResult.model_validate(participant).model_dump(),
            private_key=None if participant.key_envelope else private_key_pem,
        )
        remember(session, idempotency, 201, result.model_dump(mode="json"), replayable=result.private_key is None)
    return result, False


def reject_application(identifier: UUID, data: ReviewDecision, actor: str, idempotency: IdempotentRequest) -> tuple[ApplicationResult, bool]:
    with transaction() as session:
        # 0. Cùng Idempotency-Key phát lại quyết định đã lưu.
        if stored := lookup(session, idempotency):
            return ApplicationResult.model_validate(stored.body), True
        # 1. Kiểm tra hồ sơ và chỉ từ chối hồ sơ còn chờ duyệt.
        applications = ApplicationRepository(session)
        application = applications.get_by_id(identifier)
        if application is None:
            raise MembershipNotFoundException
        if not applications.review(identifier, "REJECTED", data.reason, actor, utc_now()):
            raise MembershipConflictException("Hồ sơ đã được xử lý bởi một yêu cầu khác.")
        # 2. Lưu quyết định, lý do, thông tin audit và bản ghi idempotency trong cùng transaction.
        result = ApplicationResult.model_validate(application)
        remember(session, idempotency, 200, result.model_dump(mode="json"))
    return result, False


def list_participants(status: str | None, limit: int, offset: int) -> list[ParticipantResult]:
    with transaction() as session:
        result = [ParticipantResult.model_validate(item) for item in ParticipantRepository(session).list_page(status, limit, offset)]
    return result


def get_participant(code: str) -> ParticipantResult:
    with transaction(write=False) as session:
        participant = ParticipantRepository(session).get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        result = ParticipantResult.model_validate(participant)
    return result


def active_directory() -> dict[str, str]:
    with transaction(write=False) as session:
        return ParticipantRepository(session).active_directory()


def lookup_participant(code: str) -> ParticipantLookupResult:
    # 1. Chỉ đọc trạng thái và public key hiện hành; không đọc escrow, mật khẩu hoặc phiên.
    with transaction(write=False) as session:
        status, public_key = ParticipantRepository(session).get_lookup_by_code(code) or ("UNKNOWN", None)
        result = ParticipantLookupResult(status=status, public_key=public_key)
    return result


def change_status(code: str, data: StatusChange, actor: str, idempotency: IdempotentRequest) -> tuple[ParticipantResult, bool]:
    with transaction() as session:
        # 0. Cùng Idempotency-Key phát lại kết quả chuyển trạng thái đã commit.
        if stored := lookup(session, idempotency):
            return ParticipantResult.model_validate(stored.body), True
        # 1. Kiểm tra thành viên và chuyển trạng thái được phép.
        participants = ParticipantRepository(session)
        participant = participants.get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        previous_status = participant.status
        if data.status not in TRANSITIONS[previous_status]:
            raise MembershipConflictException("Chuyển trạng thái thành viên không hợp lệ.")
        if data.status == "ACTIVE" and participant.key_registration_required:
            if participant.key_registered_at is None or participant.key_registration_public_key != participant.public_key:
                raise MembershipConflictException("Thành viên chưa xác minh sở hữu khóa hiện tại.")

        # 2. Cập nhật có điều kiện để phát hiện thay đổi đồng thời.
        if not participants.change_status(participant.id, previous_status, data.status, actor):
            raise MembershipConflictException("Thành viên đã được cập nhật bởi một yêu cầu khác.")

        # 3. Ghi lịch sử cùng transaction; chỉ trả thành công sau commit.
        participants.add_event(participant, previous_status, data.reason, actor)
        result = ParticipantResult.model_validate(participant)
        remember(session, idempotency, 200, result.model_dump(mode="json"))
    return result, False


def get_history(code: str, limit: int, offset: int) -> list[StatusEventResult]:
    with transaction() as session:
        participants = ParticipantRepository(session)
        participant = participants.get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        result = [StatusEventResult.model_validate(event) for event in participants.history(participant.id, limit, offset)]
    return result
