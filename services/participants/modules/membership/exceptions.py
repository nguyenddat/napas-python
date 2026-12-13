from common.app_exceptions import AppException, NotFoundException, StorageException


class MembershipNotFoundException(NotFoundException):
    code = "MEMBERSHIP_NOT_FOUND"
    default_message = "Không tìm thấy hồ sơ hoặc thành viên."


class MembershipConflictException(AppException):
    code = "MEMBERSHIP_CONFLICT"
    status_code = 409
    default_message = "Trạng thái hoặc mã định danh bị xung đột."


class MembershipStorageException(StorageException):
    code = "MEMBERSHIP_STORAGE_UNAVAILABLE"
    default_message = "Chưa thể truy cập dữ liệu thành viên."


class MembershipKeyGenerationException(AppException):
    code = "MEMBERSHIP_KEY_GENERATION_FAILED"
    status_code = 503
    default_message = "Chưa thể sinh cặp khóa thành viên."
