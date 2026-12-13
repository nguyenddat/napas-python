import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select

from core.settings import Settings
from main import app
from modules.payments.models.payments import LedgerEntry, Payment
from modules.payments.repositories.payments import transaction
from modules.payments.schemas.payments import BatchCreate, FundingCreate, Instruction, ProcessReceipt
from modules.payments.services import payments, settlement
from modules.payments.services.handoff_worker import run_once
from services.switching.common.base_model import Base


class PaymentTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-switch-test-")
        self.addCleanup(temporary.cleanup)
        self.engine = create_engine(f"sqlite:///{Path(temporary.name).as_posix()}/test.db")
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        for target, value in [
            ("modules.payments.repositories.payments.get_engine", self.engine),
            ("core.security.get_settings", Settings(_env_file=None, local_demo_enabled=True, admin_key="x" * 32)),
        ]:
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.status = patch("modules.payments.services.clients.participant_status", return_value="ACTIVE")
        self.status.start()
        self.addCleanup(self.status.stop)
        directory = Settings(
            _env_file=None,
            bank_endpoints={"BANK_A": "http://bank-a.test", "BANK_B": "http://bank-b.test"},
            bank_keys={"BANK_A": "a" * 32, "BANK_B": "b" * 32},
        )
        bank_directory = patch("modules.payments.services.payments.get_settings", return_value=directory)
        bank_directory.start()
        self.addCleanup(bank_directory.stop)
        funding_active = patch("modules.payments.services.settlement.require_active")
        funding_active.start()
        self.addCleanup(funding_active.stop)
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
        self.assertEqual(self.client.post("/v1/payments", headers=self.headers, json={"receipt_id": "bad"}).status_code, 422)
        self.assertEqual(self.client.get(f"/v1/payments/{uuid4()}", headers=self.headers).status_code, 404)
        for amount in [True, "1", 1.5, 0, -1]:
            response = self.client.post(
                "/v1/settlement/fundings", headers=self.headers, json={"request_id": str(uuid4()), "bank": "BANK_A", "amount": amount}
            )
            self.assertEqual(response.status_code, 422)

    def test_payment_retry_and_conflicting_business_identifier(self) -> None:
        payment, receipt = self.accepted()
        self.assertEqual((payment.processing_state, payment.settlement_state), ("ACCEPTED", "PENDING"))
        with patch("modules.payments.services.clients.credit_receiver") as bank:
            self.assertEqual(payments.process(receipt).id, payment.id)
            bank.assert_not_called()
        with patch("modules.payments.services.clients.load_instruction", return_value=(self.instruction, "different")):
            with self.assertRaises(HTTPException) as caught:
                payments.process(ProcessReceipt(receipt_id=uuid4(), local_demo_authorized=True))
        self.assertEqual(caught.exception.detail["code"], "PAYMENT_IDEMPOTENCY_CONFLICT")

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
        with self.assertRaises(HTTPException):
            settlement.create_batch(BatchCreate(request_id=uuid4(), business_date=date.today()))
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
                self.assertEqual((payment.processing_state, payment.reason, payment.settlement_state), ("REJECTED", reason, "NOT_ELIGIBLE"))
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
        bank.assert_not_called()

    def test_rejected_never_enters_clearing(self) -> None:
        payment, _ = self.accepted()
        with transaction(write=True) as session:
            session.get(Payment, payment.id).processing_state = "REJECTED"
        with self.assertRaises(HTTPException) as caught:
            settlement.create_batch(BatchCreate(request_id=uuid4(), business_date=date.today()))
        self.assertEqual(caught.exception.detail["code"], "NO_ELIGIBLE_PAYMENTS")

    def test_netting_funding_and_settlement_money_invariants(self) -> None:
        first, _ = self.accepted(amount=100)
        second, _ = self.accepted(message_id="DEMO002", source_bank="BANK_B", destination_bank="BANK_A", amount=70)
        request = BatchCreate(request_id=uuid4(), business_date=date.today())
        batch = settlement.create_batch(request)
        identifier = UUID(batch["id"])
        self.assertEqual(batch["positions"], {"BANK_A": -30, "BANK_B": 30})
        self.assertEqual(set(batch["payment_ids"]), {str(first.id), str(second.id)})
        self.assertEqual(settlement.create_batch(request)["id"], batch["id"])
        self.assertEqual(payments.get(first.id).settlement_state, "BATCHED")
        with self.assertRaises(HTTPException) as caught:
            settlement.settle(identifier)
        self.assertEqual(caught.exception.detail["code"], "SETTLEMENT_FUNDS_UNAVAILABLE")
        self.assertEqual(settlement.get_batch(identifier)["state"], "CLEARED")
        self.assertEqual(settlement.accounts(), [])
        self.assertEqual(settlement.ledger(100, 0), [])
        funding = FundingCreate(request_id=uuid4(), bank="BANK_A", amount=100)
        self.assertEqual(settlement.fund(funding)["id"], settlement.fund(funding)["id"])
        with self.assertRaises(HTTPException):
            settlement.fund(funding.model_copy(update={"amount": 101}))
        settled = settlement.settle(identifier)
        self.assertEqual(settled["state"], "SETTLED_LOCAL")
        self.assertEqual(settlement.settle(identifier), settled)
        self.assertEqual({account["bank"]: account["balance"] for account in settlement.accounts()}, {"BANK_A": 70, "BANK_B": 30})
        self.assertEqual(payments.get(first.id).settlement_state, "SETTLED_LOCAL")
        entries = settlement.ledger(100, 0)
        self.assertEqual(len(entries), 4)
        self.assertEqual(sum(entry["amount"] for entry in entries), 0)
        self.assertEqual(sum(entry["amount"] for entry in entries if entry["reference"] == settled["settlement_reference"]), 0)
        self.assertTrue(settlement.reconcile_ledger()["balanced"])
        with transaction(write=True) as session:
            session.scalar(select(LedgerEntry)).amount += 1
        self.assertFalse(settlement.reconcile_ledger()["balanced"])

    def test_ready_checks_all_tables_configuration_and_authenticated_dependencies(self) -> None:
        settings = Settings(_env_file=None, local_demo_enabled=True, admin_key="x" * 32)
        with patch("main.get_settings", return_value=settings), patch("main.get_engine", return_value=self.engine):
            with patch("main.upstream_request", side_effect=[httpx.Response(404), httpx.Response(200)]) as upstream:
                self.assertEqual(self.client.get("/ready").status_code, 200)
            # Readiness không phụ thuộc từng ngân hàng thành viên; participants dùng credential tra cứu riêng, không dùng admin key.
            self.assertEqual(upstream.call_count, 2)
            self.assertEqual(upstream.call_args_list[1].args[2], "X-Switching-Key")
            self.assertIn("/internal/v1/participants/", upstream.call_args_list[1].args[1])
            with patch("main.upstream_request", return_value=httpx.Response(401)):
                self.assertEqual(self.client.get("/ready").status_code, 503)
            settings.local_demo_enabled = False
            self.assertEqual(self.client.get("/ready").status_code, 503)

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

    def test_concurrent_payment_batch_and_settlement_do_not_duplicate(self) -> None:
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
        request = BatchCreate(request_id=uuid4(), business_date=date.today())
        with ThreadPoolExecutor(max_workers=5) as pool:
            batches = list(pool.map(lambda _: settlement.create_batch(request), range(5)))
        self.assertEqual(len({batch["id"] for batch in batches}), 1)
        settlement.fund(FundingCreate(request_id=uuid4(), bank="BANK_A", amount=100))
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda _: settlement.settle(UUID(batches[0]["id"])), range(5)))
        with transaction() as session:
            self.assertEqual(len(list(session.scalars(select(LedgerEntry)))), 4)


if __name__ == "__main__":
    unittest.main()
