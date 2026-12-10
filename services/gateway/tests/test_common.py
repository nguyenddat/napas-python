import unittest
from datetime import UTC, datetime, timedelta, timezone

from pydantic import TypeAdapter, ValidationError

from services.gateway.common.app_exceptions import AuthException, NotFoundException, StorageException, ValidationException
from services.gateway.common.type_formatters import TrimmedString, format_datetime, to_utc, utc_now
from services.gateway.modules.ingress.exceptions import ReceiptNotFoundException


class CommonTests(unittest.TestCase):
    def test_datetime_formatters_use_utc_and_reject_naive_values(self) -> None:
        value = datetime(2026, 12, 10, 10, tzinfo=timezone(timedelta(hours=7)))
        self.assertEqual(to_utc(value), datetime(2026, 12, 10, 3, tzinfo=UTC))
        self.assertEqual(format_datetime(value), "2026-12-10T03:00:00+00:00")
        self.assertEqual(utc_now().tzinfo, UTC)
        with self.assertRaises(ValueError):
            format_datetime(datetime(2026, 12, 10))

    def test_trimmed_string_keeps_existing_header_rules(self) -> None:
        adapter = TypeAdapter(TrimmedString)
        self.assertEqual(adapter.validate_python("  DEMO-BANK-A  "), "DEMO-BANK-A")
        with self.assertRaises(ValidationError):
            adapter.validate_python("   ")

    def test_module_exception_inherits_category_and_customizes_message(self) -> None:
        error = ReceiptNotFoundException()
        self.assertIsInstance(error, NotFoundException)
        self.assertEqual(error.status_code, 404)
        self.assertEqual(error.code, "RECEIPT_NOT_FOUND")
        self.assertEqual(str(error), "Không tìm thấy hồ sơ tiếp nhận.")
        custom = ValidationException("Thông điệp không hợp lệ.", code="INVALID_XML")
        self.assertEqual(custom.code, "INVALID_XML")
        self.assertEqual(custom.message, str(custom))
        self.assertEqual(
            [kind.status_code for kind in [AuthException, NotFoundException, ValidationException, StorageException]], [401, 404, 422, 503]
        )
