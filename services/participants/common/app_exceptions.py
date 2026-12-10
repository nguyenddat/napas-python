class AppException(Exception):
    code = "APP_ERROR"
    status_code = 500
    default_message = "Ứng dụng gặp lỗi xử lý."

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.code = code or type(self).code
        self.message = message or self.default_message
        super().__init__(self.message)


class AuthException(AppException):
    code = "AUTHENTICATION_FAILED"
    status_code = 401
    default_message = "Xác thực không thành công."


class NotFoundException(AppException):
    code = "NOT_FOUND"
    status_code = 404
    default_message = "Không tìm thấy dữ liệu."


class ValidationException(AppException):
    code = "VALIDATION_FAILED"
    status_code = 422
    default_message = "Dữ liệu không hợp lệ."


class StorageException(AppException):
    code = "STORAGE_UNAVAILABLE"
    status_code = 503
    default_message = "Chưa thể lưu dữ liệu."
