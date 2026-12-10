from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from common.type_formatters import utc_now
from database.session import get_engine
from database.settings import DatabaseNotConfiguredError
from services.participants.modules.membership.models.membership import MembershipApplication, Participant

from ..exceptions import MembershipConflictException, MembershipNotFoundException, MembershipStorageException
from ..repositories.membership import ApplicationRepository, ParticipantRepository
from ..schemas.membership import ApplicationCreate, ApplicationResult, Approval, ParticipantResult, ReviewDecision, StatusChange, StatusEventResult

TRANSITIONS = {
    "INACTIVE": {"ACTIVE", "TERMINATED"},
    "ACTIVE": {"SUSPENDED", "TERMINATED"},
    "SUSPENDED": {"ACTIVE", "TERMINATED"},
    "TERMINATED": set(),
}


@contextmanager
def transaction() -> Iterator[Session]:
    try:
        with Session(get_engine()) as session, session.begin():
            yield session
    except IntegrityError as error:
        raise MembershipConflictException("Mã thành viên hoặc số đăng ký đã được sử dụng.") from error
    except (SQLAlchemyError, DatabaseNotConfiguredError) as error:
        raise MembershipStorageException from error


def submit_application(data: ApplicationCreate, actor: str) -> ApplicationResult:
    # 1. Ghi hồ sơ đã được kiểm tra định dạng; chưa tạo thành viên.
    with transaction() as session:
        application = ApplicationRepository(session).add(MembershipApplication(**data.model_dump(), created_by=actor, updated_by=actor))
        result = ApplicationResult.model_validate(application)
    return result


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


def approve_application(identifier: UUID, data: Approval, actor: str) -> ParticipantResult:
    with transaction() as session:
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
        participants.add_event(participant, None, data.reason, actor)
        result = ParticipantResult.model_validate(participant)
    return result


def reject_application(identifier: UUID, data: ReviewDecision, actor: str) -> ApplicationResult:
    with transaction() as session:
        # 1. Kiểm tra hồ sơ và chỉ từ chối hồ sơ còn chờ duyệt.
        applications = ApplicationRepository(session)
        application = applications.get_by_id(identifier)
        if application is None:
            raise MembershipNotFoundException
        if not applications.review(identifier, "REJECTED", data.reason, actor, utc_now()):
            raise MembershipConflictException("Hồ sơ đã được xử lý bởi một yêu cầu khác.")
        # 2. Lưu quyết định, lý do và thông tin audit trong cùng transaction.
        result = ApplicationResult.model_validate(application)
    return result


def list_participants(status: str | None, limit: int, offset: int) -> list[ParticipantResult]:
    with transaction() as session:
        result = [ParticipantResult.model_validate(item) for item in ParticipantRepository(session).list_page(status, limit, offset)]
    return result


def get_participant(code: str) -> ParticipantResult:
    with transaction() as session:
        participant = ParticipantRepository(session).get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        result = ParticipantResult.model_validate(participant)
    return result


def change_status(code: str, data: StatusChange, actor: str) -> ParticipantResult:
    with transaction() as session:
        # 1. Kiểm tra thành viên và chuyển trạng thái được phép.
        participants = ParticipantRepository(session)
        participant = participants.get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        previous_status = participant.status
        # shortcut: điều kiện khóa/kết nối trước kích hoạt do quản trị viên xác nhận; tự động kiểm tra khi tích hợp HSM.
        if data.status not in TRANSITIONS[previous_status]:
            raise MembershipConflictException("Chuyển trạng thái thành viên không hợp lệ.")

        # 2. Cập nhật có điều kiện để phát hiện thay đổi đồng thời.
        if not participants.change_status(participant.id, previous_status, data.status, actor):
            raise MembershipConflictException("Thành viên đã được cập nhật bởi một yêu cầu khác.")

        # 3. Ghi lịch sử cùng transaction; chỉ trả thành công sau commit.
        participants.add_event(participant, previous_status, data.reason, actor)
        result = ParticipantResult.model_validate(participant)
    return result


def get_history(code: str, limit: int, offset: int) -> list[StatusEventResult]:
    with transaction() as session:
        participants = ParticipantRepository(session)
        participant = participants.get_by_code(code)
        if participant is None:
            raise MembershipNotFoundException
        result = [StatusEventResult.model_validate(event) for event in participants.history(participant.id, limit, offset)]
    return result
