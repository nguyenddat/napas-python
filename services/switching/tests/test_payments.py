import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from core.settings import Settings
from database.idempotency import IdempotencyBase
from database.session import create_database_engine
from database.testing import temporary_database
from main import app
from modules.payments.models.payments import Payment
from modules.payments.schemas.payments import Instruction, ProcessReceipt
from modules.payments.services import clearing_feed, clients, payments
from modules.payments.services.handoff_worker import run_once
from services.switching.common.base_model import Base
from services.switching.common.type_formatters import utc_now


class PaymentTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-switch-test-")
        self.addCleanup(temporary.cleanup)
        self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        IdempotencyBase.metadata.create_all(self.engine)
        for target, value in [
            ("modules.payments.repositories.payments.get_engine", self.engine),
            ("core.idempotency.get_engine", self.engine),
            ("core.security.get_settings", Settings(_env_file=None, local_demo_enabled=True, admin_key="x" * 32, settlement_key="s" * 32)),
        ]:
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.status = patch("modules.payments.services.clients.participant_status", return_value="ACTIVE")
        self.status.start()
        self.addCleanup(self.status.stop)
        self.directory = Settings(
            _env_file=None,
            bank_endpoints={"BANK_A": "http://bank-a.test", "BANK_B": "http://bank-b.test"},
            bank_keys={"BANK_A": "a" * 32, "BANK_B": "b" * 32},
        )
        bank_directory = patch("modules.payments.services.payments.get_settings", return_value=self.directory)
        bank_directory.start()
        self.addCleanup(bank_directory.stop)
        self.instruction = Instruction(
            message_id="DEMO001",
            source_bank="BANK_A",
            source_number="100001",
            destination_bank="BANK_B",
            destination_number="200001",
            amount=100,
            currency="VND",
            memo="Kiểm thử",
        )
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.headers = {"X-Admin-Key": "x" * 32}

    def accepted(self, **changes):
        instruction = self.instruction.model_copy(update=changes)
        receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(instruction, str(instruction.amount))),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "bank-proof", "reason": "POSTED_LOCAL"},
            ),
        ):
            return payments.process(receipt), receipt

    def test_auth_disabled_validation_and_not_found(self) -> None:
        self.assertEqual(self.client.get("/v1/payments").status_code, 401)
        with patch("core.security.get_settings", return_value=Settings(_env_file=None)):
            self.assertEqual(self.client.get("/v1/payments", headers=self.headers).status_code, 503)
        self.assertEqual(self.client.post("/v1/payments", headers=self.headers, json={"receipt_id": "bad"}).status_code, 400)
        keyed = {**self.headers, "Idempotency-Key": str(uuid4())}
        self.assertEqual(self.client.post("/v1/payments", headers=keyed, json={"receipt_id": "bad"}).status_code, 422)
        self.assertEqual(self.client.get(f"/v1/payments/{uuid4()}", headers=self.headers).status_code, 404)
        # Bù trừ/quyết toán đã tách sang service settlement; switching không còn route này.
        for path in ["/v1/clearing/batches", "/v1/settlement/fundings"]:
            self.assertEqual(self.client.post(path, headers=keyed, json={}).status_code, 404)

    def test_operator_retry_with_same_key_replays_first_result_without_second_bank_call(self) -> None:
        receipt = {"receipt_id": str(uuid4()), "local_demo_authorized": True}
        headers = {**self.headers, "Idempotency-Key": str(uuid4())}
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "bank-proof", "reason": "POSTED_LOCAL"},
            ) as bank,
        ):
            first = self.client.post("/v1/payments", headers=headers, json=receipt)
            replay = self.client.post("/v1/payments", headers=headers, json=receipt)
            # Cùng khóa nhưng receipt khác là lỗi bên gọi; khóa mới cho receipt cũ đi qua lớp chống trùng nghiệp vụ.
            reused = self.client.post("/v1/payments", headers=headers, json={**receipt, "receipt_id": str(uuid4())})
            fresh = self.client.post("/v1/payments", headers={**self.headers, "Idempotency-Key": str(uuid4())}, json=receipt)
        self.assertEqual((first.status_code, first.json()["processing_state"]), (200, "ACCEPTED"))
        self.assertNotIn("Idempotent-Replayed", first.headers)
        self.assertEqual((replay.json(), replay.headers["Idempotent-Replayed"]), (first.json(), "true"))
        self.assertEqual((reused.status_code, reused.json()["detail"]["code"]), (422, "IDEMPOTENCY_KEY_REUSED"))
        self.assertEqual((fresh.status_code, fresh.json()["id"]), (200, first.json()["id"]))
        self.assertEqual(bank.call_count, 1)

    def test_payment_retry_and_conflicting_business_identifier(self) -> None:
        payment, receipt = self.accepted()
        self.assertEqual((payment.processing_state, payment.clearing_sequence), ("ACCEPTED", 1))
        self.assertIsNotNone(payment.accepted_at)
        with patch("modules.payments.services.clients.credit_receiver") as bank:
            self.assertEqual(payments.process(receipt).id, payment.id)
            bank.assert_not_called()
        with patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "different")):
            with self.assertRaises(HTTPException) as caught:
                payments.process(ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True))
        self.assertEqual(caught.exception.detail["code"], "PAYMENT_IDEMPOTENCY_CONFLICT")

    def test_aml_amount_limit_boundary_disabled_and_final_rejection(self) -> None:
        self.directory.aml_max_amount = 100
        admitted, _ = self.accepted()
        denied, receipt = self.accepted(message_id="AML002", amount=101)
        self.assertEqual(admitted.processing_state, "ACCEPTED")
        self.assertEqual((denied.processing_state, denied.reason, denied.bank_reference), ("REJECTED", "AML_AMOUNT_LIMIT", None))
        with patch("modules.payments.services.clients.credit_receiver") as bank:
            self.assertEqual(payments.process(receipt).id, denied.id)
            self.assertEqual(payments.dispatch(denied.id).processing_state, "REJECTED")
            bank.assert_not_called()
        self.directory.aml_max_amount = 0
        disabled, _ = self.accepted(message_id="AML003", amount=101)
        self.assertEqual(disabled.processing_state, "ACCEPTED")
        self.assertEqual([item.payment_id for item in clearing_feed.feed(0, None, 10).items], [admitted.id, disabled.id])

    def test_aml_velocity_retries_scope_and_expiry(self) -> None:
        self.directory.aml_max_transactions = 2
        first, receipt = self.accepted()
        self.assertEqual(payments.process(receipt).id, first.id)
        duplicate, _ = self.accepted()
        self.assertEqual(duplicate.id, first.id)
        second, _ = self.accepted(message_id="AML002")
        denied, _ = self.accepted(message_id="AML003")
        other_account, _ = self.accepted(message_id="AML004", source_number="100002")
        other_bank, _ = self.accepted(message_id="AML005", source_bank="BANK_B", destination_bank="BANK_A")
        self.assertEqual(second.processing_state, "ACCEPTED")
        self.assertEqual((denied.processing_state, denied.reason), ("REJECTED", "AML_VELOCITY_LIMIT"))
        self.assertEqual((other_account.processing_state, other_bank.processing_state), ("ACCEPTED", "ACCEPTED"))
        with Session(self.engine) as session:
            session.execute(update(Payment).where(Payment.id.in_([first.id, second.id])).values(created_at=utc_now() - timedelta(seconds=61)))
            session.commit()
        expired, _ = self.accepted(message_id="AML006")
        self.assertEqual(expired.processing_state, "ACCEPTED")

    def test_aml_velocity_counts_unknown_and_bank_rejection_but_not_local_denial(self) -> None:
        self.directory.aml_max_transactions = 1
        self.directory.aml_max_amount = 100
        self.accepted(message_id="AMLBIG", amount=101)
        for index, state in enumerate(["UNKNOWN", "REJECTED"]):
            number = f"10000{index + 1}"
            instruction = self.instruction.model_copy(update={"message_id": f"AML{index}", "source_number": number})
            receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
            with (
                patch("modules.payments.services.clients.load_instruction", return_value=(instruction, "same")),
                patch(
                    "modules.payments.services.clients.credit_receiver",
                    return_value={"status": state, "reference": "proof" if state == "REJECTED" else None, "reason": "BANK_RESULT"},
                ),
            ):
                self.assertEqual(payments.process(receipt).processing_state, state)
            denied, _ = self.accepted(message_id=f"AMLNEXT{index}", source_number=number)
            self.assertEqual(denied.reason, "AML_VELOCITY_LIMIT")

    def test_aml_velocity_concurrent_distinct_receipts_admit_only_limit(self) -> None:
        self.directory.aml_max_transactions = 1
        receipts = {uuid4(): self.instruction.model_copy(update={"message_id": f"AML{index}"}) for index in range(8)}
        with (
            patch("modules.payments.services.clients.load_instruction", side_effect=lambda receipt_id: (receipts[receipt_id], str(receipt_id))),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
            ) as bank,
            ThreadPoolExecutor(max_workers=8) as pool,
        ):
            results = list(pool.map(lambda receipt_id: payments.process(ProcessReceipt(receipt_id=receipt_id, local_demo_authorized=True)), receipts))
        self.assertEqual(sum(item.processing_state == "ACCEPTED" for item in results), 1)
        self.assertEqual(sum(item.reason == "AML_VELOCITY_LIMIT" for item in results), 7)
        self.assertEqual(bank.call_count, 1)
        self.assertEqual(len(payments.list_payments(10, 0)), 8)

    def test_aml_applies_to_operator_and_automatic_worker(self) -> None:
        self.directory.aml_max_amount = 99
        instruction = self.instruction
        with (
            patch("modules.payments.services.clients.load_instruction", side_effect=lambda _: (instruction, instruction.message_id)),
            patch("modules.payments.services.clients.credit_receiver") as bank,
        ):
            response = self.client.post(
                "/v1/payments",
                headers={**self.headers, "Idempotency-Key": str(uuid4())},
                json={"receipt_id": str(uuid4()), "local_demo_authorized": True},
            )
            self.assertEqual((response.status_code, response.json()["reason"]), (200, "AML_AMOUNT_LIMIT"))
            instruction = instruction.model_copy(update={"message_id": "AMLWORKER"})
            claim = {"receipt_id": str(uuid4()), "lease_token": str(uuid4())}
            replies = [httpx.Response(200, json=data, request=httpx.Request("POST", "http://gateway.test")) for data in [claim, {}]]
            settings = Settings(_env_file=None, local_demo_enabled=True, require_signed_ingress=True, handoff_worker_enabled=True)
            with (
                patch("modules.payments.services.handoff_worker.get_settings", return_value=settings),
                patch("modules.payments.services.clients.request", side_effect=replies) as requests,
            ):
                self.assertTrue(run_once())
            outcome = requests.call_args.kwargs["json"]
            self.assertEqual((outcome["delivery_state"], outcome["processing_state"]), ("DELIVERED", "REJECTED"))
            self.assertEqual({item.reason for item in payments.list_payments(10, 0)}, {"AML_AMOUNT_LIMIT"})
            bank.assert_not_called()

    def test_default_unsigned_receipt_cannot_create_intent_or_call_bank(self) -> None:
        receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
        response = httpx.Response(
            200, json={"receipt_id": str(receipt.receipt_id), "local_security_profile": None}, request=httpx.Request("GET", "http://gateway.test")
        )
        with (
            patch("modules.payments.services.clients.get_settings", return_value=Settings(_env_file=None)),
            patch("modules.payments.services.clients.request", return_value=response),
            patch("modules.payments.services.clients.credit_receiver") as bank,
        ):
            with self.assertRaises(HTTPException) as caught:
                payments.process(receipt)
            self.assertEqual(caught.exception.detail["code"], "INGRESS_NOT_AUTHENTICATED")
            bank.assert_not_called()
        self.assertEqual(payments.list_payments(10, 0), [])

    def test_concurrent_payment_only_keeps_one_intent_and_bank_call(self) -> None:
        receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
            ) as bank,
            ThreadPoolExecutor(max_workers=5) as pool,
        ):
            results = list(pool.map(lambda _: payments.process(receipt), range(5)))
        self.assertEqual(len({result.id for result in results}), 1)
        self.assertEqual(len(payments.list_payments(10, 0)), 1)
        self.assertEqual(bank.call_count, 1)

    def test_crash_after_intent_and_unknown_can_be_reconciled(self) -> None:
        receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch("modules.payments.services.clients.credit_receiver", side_effect=RuntimeError("crash")),
        ):
            with self.assertRaises(RuntimeError):
                payments.process(receipt)
        item = payments.list_payments(10, 0)[0]
        self.assertEqual(item.processing_state, "PROCESSING")
        with patch("modules.payments.services.clients.credit_receiver", return_value={"status": "UNKNOWN", "reference": None, "reason": "TIMEOUT"}):
            self.assertEqual(payments.dispatch(item.id).processing_state, "UNKNOWN")
        self.assertEqual(clearing_feed.feed(0, None, 10).items, [])
        self.assertEqual(clearing_feed.feed(0, None, 10).unresolved["UNKNOWN"].model_dump(), {"count": 1, "amount": 100})
        with patch(
            "modules.payments.services.clients.credit_receiver", return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"}
        ):
            self.assertEqual(payments.dispatch(item.id).processing_state, "ACCEPTED")

    def test_inactive_or_unconnected_member_becomes_final_rejection_without_bank_call(self) -> None:
        cases = [
            ({"BANK_A": "ACTIVE", "BANK_B": "SUSPENDED"}, "DEMO101", "RECEIVER_NOT_ACTIVE"),
            ({"BANK_A": "TERMINATED", "BANK_B": "ACTIVE"}, "DEMO102", "SOURCE_NOT_ACTIVE"),
            ({"BANK_A": "ACTIVE", "BANK_C": "ACTIVE"}, "DEMO103", "RECEIVER_NOT_CONNECTED"),
        ]
        for statuses, message_id, reason in cases:
            instruction = self.instruction.model_copy(update={"message_id": message_id, "destination_bank": next(reversed(statuses))})
            receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
            with (
                patch("modules.payments.services.clients.load_instruction", return_value=(instruction, message_id)),
                patch("modules.payments.services.clients.participant_status", side_effect=lambda bank, statuses=statuses: statuses[bank]),
                patch("modules.payments.services.clients.credit_receiver") as bank,
            ):
                payment = payments.process(receipt)
                self.assertEqual((payment.processing_state, payment.reason, payment.clearing_sequence), ("REJECTED", reason, None))
                self.assertEqual(payments.process(receipt).id, payment.id)
                self.assertEqual(payments.dispatch(payment.id).processing_state, "REJECTED")
                bank.assert_not_called()
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.participant_status", side_effect=HTTPException(503, detail={"code": "PARTICIPANTS_UNAVAILABLE"})
            ),
        ):
            with self.assertRaises(HTTPException) as caught:
                payments.process(ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True))
        self.assertEqual(caught.exception.status_code, 503)
        self.assertEqual(len(payments.list_payments(10, 0)), 3)

    def test_worker_delivers_final_rejection_for_suspended_receiver(self) -> None:
        settings = Settings(_env_file=None, local_demo_enabled=True, require_signed_ingress=True, handoff_worker_enabled=True)
        claim = {"receipt_id": str(uuid4()), "lease_token": str(uuid4())}
        replies = [httpx.Response(200, json=data, request=httpx.Request("POST", "http://gateway.test")) for data in [claim, {}]]
        with (
            patch("modules.payments.services.handoff_worker.get_settings", return_value=settings),
            patch("modules.payments.services.clients.request", side_effect=replies) as requests,
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch("modules.payments.services.clients.participant_status", side_effect=lambda bank: "SUSPENDED" if bank == "BANK_B" else "ACTIVE"),
            patch("modules.payments.services.clients.credit_receiver") as bank,
        ):
            self.assertTrue(run_once())
        outcome = requests.call_args.kwargs["json"]
        self.assertEqual((outcome["delivery_state"], outcome["processing_state"]), ("DELIVERED", "REJECTED"))
        # Claim gửi khóa ngẫu nhiên; ack dùng khóa suy ra từ lease để gửi lại ack cùng nội dung được phát lại.
        claim_key, ack_key = (call.args[4] for call in requests.call_args_list)
        self.assertNotEqual(claim_key, ack_key)
        self.assertEqual(ack_key, clients.derived_key("handoff-result", claim["lease_token"]))
        bank.assert_not_called()

    def test_clearing_feed_orders_accepted_payments_and_reports_unresolved(self) -> None:
        first, _ = self.accepted(amount=100)
        second, _ = self.accepted(message_id="DEMO002", source_bank="BANK_B", destination_bank="BANK_A", amount=70)
        with (
            patch(
                "modules.payments.services.clients.load_instruction", return_value=(self.instruction.model_copy(update={"message_id": "X3"}), "x3")
            ),
            patch("modules.payments.services.clients.credit_receiver", return_value={"status": "UNKNOWN", "reference": None, "reason": "TIMEOUT"}),
        ):
            payments.process(ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True))
        self.accepted(message_id="DEMO004", amount=5)
        # 1. Khóa riêng của settlement; thiếu hoặc sai khóa không đọc được feed.
        self.assertEqual(self.client.get("/internal/clearing-feed").status_code, 401)
        self.assertEqual(self.client.get("/internal/clearing-feed", headers={"X-Settlement-Key": "x" * 32}).status_code, 401)
        self.assertEqual(self.client.get("/internal/clearing-feed", headers={"X-Internal-Key": "s" * 32}).status_code, 401)
        headers = {"X-Settlement-Key": "s" * 32}
        # 2. Con trỏ tăng dần, has_more đúng, until cố định điểm chốt; UNKNOWN chỉ được đếm, không trả về item.
        page = self.client.get("/internal/clearing-feed", params={"limit": 2}, headers=headers).json()
        self.assertEqual([item["payment_id"] for item in page["items"]], [str(first.id), str(second.id)])
        self.assertEqual((page["high_watermark"], page["has_more"]), (3, True))
        self.assertEqual(page["unresolved"], {"PROCESSING": {"count": 0, "amount": 0}, "UNKNOWN": {"count": 1, "amount": 100}})
        rest = self.client.get("/internal/clearing-feed", params={"after": 2, "until": 2}, headers=headers).json()
        self.assertEqual((rest["items"], rest["high_watermark"], rest["has_more"]), ([], 2, False))
        rest = self.client.get("/internal/clearing-feed", params={"after": 2}, headers=headers).json()
        self.assertEqual([(item["sequence"], item["amount"]) for item in rest["items"]], [(3, 5)])
        self.assertEqual(self.client.get("/internal/clearing-feed", params={"limit": 501}, headers=headers).status_code, 422)
        with patch("core.security.get_settings", return_value=Settings(_env_file=None, local_demo_enabled=True)):
            self.assertEqual(self.client.get("/internal/clearing-feed", headers=headers).status_code, 503)

    def test_ready_checks_all_tables_configuration_and_authenticated_dependencies(self) -> None:
        settings = Settings(_env_file=None, local_demo_enabled=True, admin_key="x" * 32)
        with patch("main.get_settings", return_value=settings), patch("main.get_engine", return_value=self.engine):
            with patch("main.upstream_request", side_effect=[httpx.Response(404), httpx.Response(200)]) as upstream:
                self.assertEqual(self.client.get("/ready/dependencies").status_code, 200)
            # Readiness không phụ thuộc từng ngân hàng thành viên; participants dùng credential tra cứu riêng, không dùng admin key.
            self.assertEqual(upstream.call_count, 2)
            self.assertEqual(upstream.call_args_list[1].args[2], "X-Switching-Key")
            self.assertIn("/internal/v1/participants/", upstream.call_args_list[1].args[1])
            with patch("main.upstream_request", return_value=httpx.Response(401)) as upstream:
                self.assertEqual(self.client.get("/ready/dependencies").status_code, 503)
                # Readiness cho LB chỉ xét switching: upstream lỗi không kéo switching ra khỏi LB và không bị gọi.
                calls = upstream.call_count
                self.assertEqual(self.client.get("/ready").status_code, 200)
                self.assertEqual(upstream.call_count, calls)
            settings.local_demo_enabled = False
            self.assertEqual(self.client.get("/ready").status_code, 503)
            self.assertEqual(self.client.get("/ready/dependencies").status_code, 503)

    def test_worker_ack_loss_restart_reuses_committed_payment(self) -> None:
        receipt_id = uuid4()
        settings = Settings(_env_file=None, local_demo_enabled=True, require_signed_ingress=True, handoff_worker_enabled=True)

        def claim():
            return httpx.Response(
                200, json={"receipt_id": str(receipt_id), "lease_token": str(uuid4())}, request=httpx.Request("POST", "http://gateway.test")
            )

        responses = [
            claim(),
            httpx.ReadTimeout("ack response lost"),
            claim(),
            httpx.Response(200, request=httpx.Request("POST", "http://gateway.test")),
        ]
        with (
            patch("modules.payments.services.handoff_worker.get_settings", return_value=settings),
            patch("modules.payments.services.clients.request", side_effect=responses) as requests,
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
            ) as bank,
        ):
            with self.assertRaises(httpx.ReadTimeout):
                run_once()
            payment = payments.list_payments(10, 0)[0]
            self.assertEqual(payment.processing_state, "ACCEPTED")
            self.assertTrue(run_once())
            self.assertEqual(bank.call_count, 1)
            self.assertEqual(requests.call_args.kwargs["json"]["payment_id"], str(payment.id))
            self.assertEqual(requests.call_args.kwargs["json"]["delivery_state"], "DELIVERED")

    def test_worker_unknown_is_retried_with_same_payment_identifier(self) -> None:
        receipt_id = uuid4()
        settings = Settings(_env_file=None, local_demo_enabled=True, require_signed_ingress=True, handoff_worker_enabled=True)
        claim = {"receipt_id": str(receipt_id), "lease_token": str(uuid4())}

        def response(data=None):
            return httpx.Response(200, json=data, request=httpx.Request("POST", "http://gateway.test"))

        with (
            patch("modules.payments.services.handoff_worker.get_settings", return_value=settings),
            patch(
                "modules.payments.services.clients.request", side_effect=[response(claim), response({}), response(claim), response({})]
            ) as requests,
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.credit_receiver",
                side_effect=[
                    {"status": "UNKNOWN", "reference": None, "reason": "BANK_RESULT_UNKNOWN"},
                    {"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
                ],
            ) as bank,
        ):
            run_once()
            self.assertEqual(requests.call_args.kwargs["json"]["delivery_state"], "RETRY")
            original = payments.list_payments(10, 0)[0]
            run_once()
            self.assertEqual([call.args[0] for call in bank.call_args_list], [original.id, original.id])
            self.assertEqual(payments.list_payments(10, 0)[0].processing_state, "ACCEPTED")

    def test_concurrent_payment_keeps_one_clearing_sequence(self) -> None:
        receipt = ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True)
        with (
            patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "same")),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
            ) as bank,
            ThreadPoolExecutor(max_workers=5) as pool,
        ):
            results = list(pool.map(lambda _: payments.process(receipt), range(5)))
        self.assertEqual(len({result.id for result in results}), 1)
        self.assertEqual(bank.call_count, 1)
        self.assertEqual(payments.list_payments(10, 0)[0].clearing_sequence, 1)

    def test_parallel_distinct_payments_get_gapless_unique_clearing_sequences(self) -> None:
        # Khóa hẹp theo lệnh cho phép xử lý song song; khóa sequence riêng vẫn cấp 1..N không trùng, không hở.
        receipts = {uuid4(): self.instruction.model_copy(update={"message_id": f"PAR{index:03}"}) for index in range(8)}
        with (
            patch("modules.payments.services.clients.load_instruction", side_effect=lambda receipt_id: (receipts[receipt_id], str(receipt_id))),
            patch(
                "modules.payments.services.clients.credit_receiver",
                return_value={"status": "ACCEPTED", "reference": "proof", "reason": "POSTED_LOCAL"},
            ) as bank,
            ThreadPoolExecutor(max_workers=8) as pool,
        ):
            results = list(pool.map(lambda receipt_id: payments.process(ProcessReceipt(receipt_id=receipt_id, local_demo_authorized=True)), receipts))
        self.assertEqual(bank.call_count, 8)
        self.assertEqual(sorted(result.clearing_sequence for result in results), list(range(1, 9)))


if __name__ == "__main__":
    unittest.main()
