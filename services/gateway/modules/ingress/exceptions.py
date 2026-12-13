from services.gateway.common.app_exceptions import NotFoundException, StorageException, ValidationException


class MessageValidationError(ValidationException):
    code = "INVALID_MESSAGE"
    default_message = "Thông điệp XML không hợp lệ."


class ReceiptStorageError(StorageException):
    code = "RECEIPT_STORAGE_UNAVAILABLE"
    default_message = "Chưa thể lưu hồ sơ tiếp nhận."


class ReceiptNotFoundException(NotFoundException):
    code = "RECEIPT_NOT_FOUND"
    default_message = "Không tìm thấy hồ sơ tiếp nhận."


class ParticipantUnacceptableError(ValidationException):
    code = "PARTICIPANT_UNACCEPTABLE"
    default_message = "Thông tin thành viên không được chấp nhận."


class ParticipantLookupUnavailableError(StorageException):
    code = "PARTICIPANT_LOOKUP_UNAVAILABLE"
    default_message = "Chưa thể kiểm tra điều kiện thành viên."


class ParticipantLookupNotConfiguredError(StorageException):
    code = "PARTICIPANT_LOOKUP_NOT_CONFIGURED"
    default_message = "Chưa cấu hình tra cứu thành viên."
