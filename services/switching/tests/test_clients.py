import base64
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi import HTTPException

from core.settings import Settings
from modules.payments.services import clients

EXAMPLE = (Path(__file__).resolve().parents[3] / "docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml").read_bytes()
PAYLOAD = EXAMPLE.replace(b"SIMULATOR", b"BANK_DEMO")


class ClientTests(unittest.TestCase):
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

    def test_bank_timeout_and_invalid_result_remain_unknown(self) -> None:
        identifier = uuid4()
        for result in [
            {"payment_id": str(identifier), "message_id": "demo", "status": "ACCEPTED", "reference": None, "reason": "ok"},
            {"payment_id": str(uuid4()), "message_id": "demo", "status": "ACCEPTED", "reference": "proof", "reason": "ok"},
        ]:
            response = httpx.Response(200, json=result, request=httpx.Request("POST", "http://bank.test"))
            with patch("modules.payments.services.clients.request", return_value=response):
                self.assertEqual(clients.execute_bank(identifier, {"message_id": "demo"})["status"], "UNKNOWN")
        with patch("modules.payments.services.clients.request", side_effect=httpx.ReadTimeout("timeout")):
            self.assertEqual(clients.execute_bank(identifier, {"message_id": "demo"})["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
