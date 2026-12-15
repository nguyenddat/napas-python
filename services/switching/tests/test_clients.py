import base64
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException

from core.settings import Settings
from modules.payments.schemas.payments import AccountInquiryRequest
from modules.payments.services import clients, inquiry

EXAMPLE = (Path(__file__).resolve().parents[3] / "docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml").read_bytes()
PAYLOAD = EXAMPLE.replace(b"SIMULATOR", b"BANK_DEMO")


class ClientTests(unittest.TestCase):
    def test_directory_only_includes_connected_active_banks(self) -> None:
        settings = Settings(_env_file=None, bank_endpoints={"A": "http://a", "B": "http://b"}, bank_keys={"A": "a" * 32, "B": "b" * 32})
        with patch.object(clients, "get_settings", return_value=settings), patch.object(clients, "request") as request:
            request.return_value = httpx.Response(200, json={"B": "Bank B", "C": "Bank C"}, request=httpx.Request("GET", "http://test"))
            self.assertEqual(clients.receiver_directory(), {"B": "Bank B"})
            self.assertEqual(request.call_args.args[2], "X-Switching-Key")
            request.side_effect = httpx.ReadTimeout("timeout")
            with self.assertRaises(HTTPException) as error:
                clients.receiver_directory()
            self.assertEqual(error.exception.status_code, 503)

    def test_receipt_hash_identity_profile_money_and_required_signature(self) -> None:
        identifier = uuid4()
        settings = Settings(_env_file=None)

        def receipt(payload=PAYLOAD, **changes):
            return httpx.Response(
                200,
                request=httpx.Request("GET", "http://gateway.test"),
                json={
                    "receipt_id": str(identifier),
                    "message_id": "DEMO-MSG-001",
                    "claimed_participant_id": "DEMO-BANK-A",
                    "payload_base64": base64.b64encode(payload).decode(),
                    "payload_sha256": sha256(payload).hexdigest(),
                    **changes,
                },
            )

        with patch("modules.payments.services.clients.get_settings", return_value=settings):
            with patch("modules.payments.services.clients.request", return_value=receipt()):
                with self.assertRaises(HTTPException) as caught:
                    clients.load_instruction(identifier)
                self.assertEqual(caught.exception.detail["code"], "INGRESS_NOT_AUTHENTICATED")
                settings.require_signed_ingress = False
                instruction, _ = clients.load_instruction(identifier)
                self.assertEqual(instruction.amount, 500000)
            settings.require_signed_ingress = True
            with patch("modules.payments.services.clients.request", return_value=receipt(local_security_profile="LOCAL_ED25519_V1")):
                self.assertEqual(clients.load_instruction(identifier)[0].amount, 500000)
            settings.require_signed_ingress = False
            for response in [
                receipt(payload_sha256="wrong"),
                receipt(claimed_participant_id="OTHER"),
                receipt(PAYLOAD.replace(b"500000", b"0.5")),
                receipt(PAYLOAD.replace(b"VND", b"USD")),
            ]:
                with patch("modules.payments.services.clients.request", return_value=response):
                    with self.assertRaises(HTTPException) as caught:
                        clients.load_instruction(identifier)
                    self.assertEqual(caught.exception.status_code, 422)

    def test_credit_goes_to_receiver_endpoint_and_invalid_result_remains_unknown(self) -> None:
        identifier = uuid4()
        settings = Settings(
            _env_file=None,
            bank_endpoints={"BANK_A": "http://bank-a.test", "BANK_B": "http://bank-b.test/"},
            bank_keys={"BANK_A": "a" * 32, "BANK_B": "b" * 32},
        )
        accepted = {"payment_id": str(identifier), "message_id": "demo", "status": "ACCEPTED", "reference": "proof", "reason": "POSTED"}
        with patch("modules.payments.services.clients.get_settings", return_value=settings):
            ok = httpx.Response(200, json=accepted, request=httpx.Request("POST", "http://bank-b.test"))
            with patch("modules.payments.services.clients.request", return_value=ok) as request:
                self.assertEqual(clients.credit_receiver(identifier, "BANK_B", {"message_id": "demo"})["status"], "ACCEPTED")
            method, url, header, key, idempotency_key = request.call_args.args
            self.assertEqual(
                (method, url, header, key.get_secret_value()), ("POST", "http://bank-b.test/internal/switch/credits", "X-Switch-Key", "b" * 32)
            )
            # Khóa idempotency chặng switching → ngân hàng nhận suy ra cố định từ payment_id: gửi lại cùng lệnh dùng cùng khóa.
            self.assertEqual(idempotency_key, str(UUID(idempotency_key)))
            self.assertEqual(idempotency_key, clients.derived_key("bank-credit", identifier))
            self.assertNotEqual(idempotency_key, clients.derived_key("bank-credit", uuid4()))
            for result in [{**accepted, "reference": None}, {**accepted, "payment_id": str(uuid4())}, {**accepted, "status": "DONE"}]:
                response = httpx.Response(200, json=result, request=httpx.Request("POST", "http://bank-b.test"))
                with patch("modules.payments.services.clients.request", return_value=response):
                    self.assertEqual(clients.credit_receiver(identifier, "BANK_B", {"message_id": "demo"})["status"], "UNKNOWN")
            with patch("modules.payments.services.clients.request", side_effect=httpx.ReadTimeout("timeout")):
                self.assertEqual(clients.credit_receiver(identifier, "BANK_B", {"message_id": "demo"})["status"], "UNKNOWN")
            with patch("modules.payments.services.clients.request") as request:
                self.assertEqual(clients.credit_receiver(identifier, "BANK_C", {"message_id": "demo"})["status"], "UNKNOWN")
                request.assert_not_called()

    def test_account_inquiry_goes_through_receiver_adapter_after_membership_checks(self) -> None:
        settings = Settings(
            _env_file=None,
            bank_endpoints={"BANK_A": "http://bank-a.test", "BANK_B": "http://bank-b.test/"},
            bank_keys={"BANK_A": "a" * 32, "BANK_B": "b" * 32},
        )
        data = AccountInquiryRequest(source_bank="BANK_A", destination_bank="BANK_B", account_number="200001")

        def reply(**changes):
            def answer(method, url, header, key, json):
                body = {"inquiry_id": json["inquiry_id"], "status": "FOUND", "account_name": "TRAN BINH", **changes}
                return httpx.Response(200, json=body, request=httpx.Request(method, url))

            return answer

        with (
            patch("modules.payments.services.inquiry.get_settings", return_value=settings),
            patch("modules.payments.services.inquiry.require_active") as active,
        ):
            # 1. Gọi đúng adapter ngân hàng nhận bằng khóa riêng của ngân hàng đó, sau khi kiểm tra hai bên ACTIVE.
            with patch("modules.payments.services.inquiry.request", side_effect=reply()) as request:
                result = inquiry.inquire(data)
            self.assertEqual((result.status, result.account_name, result.source_bank), ("FOUND", "TRAN BINH", "BANK_A"))
            method, url, header, key = request.call_args.args
            self.assertEqual(
                (method, url, header, key.get_secret_value()),
                ("POST", "http://bank-b.test/internal/switch/accounts/inquiry", "X-Switch-Key", "b" * 32),
            )
            self.assertEqual([call.args[0] for call in active.call_args_list], ["BANK_A", "BANK_B"])
            with patch("modules.payments.services.inquiry.request", side_effect=reply(status="NOT_FOUND", account_name=None)):
                self.assertEqual(inquiry.inquire(data).status, "NOT_FOUND")
            # 2. Phản hồi sai hợp đồng, sai inquiry_id hoặc lỗi mạng trả 503, không đoán tên.
            for side_effect in [
                reply(inquiry_id=str(uuid4())),
                reply(status="MAYBE"),
                reply(account_name=None),
                reply(status="NOT_FOUND"),
                httpx.ReadTimeout("timeout"),
            ]:
                with patch("modules.payments.services.inquiry.request", side_effect=side_effect):
                    with self.assertRaises(HTTPException) as caught:
                        inquiry.inquire(data)
                    self.assertEqual(caught.exception.detail["code"], "BANK_INQUIRY_UNAVAILABLE")
            # 3. Cùng ngân hàng hoặc ngân hàng chưa có trong danh bạ bị từ chối trước khi gọi ra ngoài.
            with patch("modules.payments.services.inquiry.request") as request:
                for changes, code in [({"destination_bank": "BANK_A"}, 422), ({"destination_bank": "BANK_C"}, 404)]:
                    with self.assertRaises(HTTPException) as caught:
                        inquiry.inquire(data.model_copy(update=changes))
                    self.assertEqual(caught.exception.status_code, code)
                request.assert_not_called()
        # 4. Thành viên chưa ACTIVE: lỗi 409 từ participants được giữ nguyên, không gọi ngân hàng nhận.
        with (
            patch("modules.payments.services.inquiry.get_settings", return_value=settings),
            patch("modules.payments.services.clients.participant_status", return_value="SUSPENDED"),
            patch("modules.payments.services.inquiry.request") as request,
        ):
            with self.assertRaises(HTTPException) as caught:
                inquiry.inquire(data)
            self.assertEqual(caught.exception.status_code, 409)
            request.assert_not_called()

    def test_participant_status_uses_switching_lookup_credential(self) -> None:
        settings = Settings(_env_file=None, participants_lookup_key="s" * 32)
        with patch("modules.payments.services.clients.get_settings", return_value=settings):
            reply = httpx.Response(200, json={"status": "SUSPENDED", "public_key": None}, request=httpx.Request("GET", "http://p.test"))
            with patch("modules.payments.services.clients.request", return_value=reply) as request:
                self.assertEqual(clients.participant_status("BANK_B"), "SUSPENDED")
                with self.assertRaises(HTTPException) as caught:
                    clients.require_active("BANK_B")
                self.assertEqual(caught.exception.status_code, 409)
            self.assertTrue(request.call_args.args[1].endswith("/internal/v1/participants/BANK_B"))
            self.assertEqual(request.call_args.args[2], "X-Switching-Key")
            for response in [
                httpx.Response(401, request=httpx.Request("GET", "http://p.test")),
                httpx.Response(200, json={"status": "WEIRD"}, request=httpx.Request("GET", "http://p.test")),
            ]:
                with patch("modules.payments.services.clients.request", return_value=response):
                    with self.assertRaises(HTTPException) as caught:
                        clients.participant_status("BANK_B")
                    self.assertEqual(caught.exception.status_code, 503)

    def test_bank_directory_requires_own_key_per_bank(self) -> None:
        for changes in [
            {"bank_endpoints": {"BANK_A": "http://a.test"}},
            {"bank_endpoints": {"BANK_A": "http://a.test"}, "bank_keys": {"BANK_A": "short"}},
            {"bank_endpoints": {"bank a": "http://a.test"}, "bank_keys": {"bank a": "a" * 32}},
            {"bank_endpoints": {"BANK_A": "ftp://a.test"}, "bank_keys": {"BANK_A": "a" * 32}},
        ]:
            with self.assertRaises(ValueError):
                Settings(_env_file=None, **changes)


if __name__ == "__main__":
    unittest.main()
