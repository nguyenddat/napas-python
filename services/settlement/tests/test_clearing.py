import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

import cutoff_worker
import settlement_worker
from core.settings import Settings
from database.idempotency import IdempotencyBase
from database.session import create_database_engine
from database.testing import temporary_database
from main import app
from modules.clearing.models.clearing import ClearingBatch, ClearingItem
from modules.clearing.schemas.clearing import CutoffRequest
from modules.clearing.services import cutoff, feed
from modules.settlement.models.settlement import LedgerEntry, SettlementAttempt
from modules.settlement.schemas.settlement import FundingRequest
from modules.settlement.services import settlement
from services.settlement.common.base_model import Base
from services.settlement.common.transactions import transaction

FEED_KEY, GATEWAY_KEY, ADMIN_KEY, LOOKUP_KEY = "f" * 32, "g" * 32, "a" * 32, "l" * 32


class FakeSwitching:
    # Switching giả theo hợp đồng HTTP: feed ACCEPTED có con trỏ, xác minh phiên operator và tra cứu participants.
    def __init__(self) -> None:
        self.items: list[dict] = []
        self.unresolved = {"PROCESSING": {"count": 0, "amount": 0}, "UNKNOWN": {"count": 0, "amount": 0}}
        self.as_of = datetime(2026, 12, 13, 3, 0, tzinfo=UTC)
        self.error: Exception | None = None
        self.after_first_page = None
        self.feed_calls: list[dict] = []

    def add(self, source: str, destination: str, amount: int) -> dict:
        item = {
            "sequence": len(self.items) + 1,
            "payment_id": str(uuid4()),
            "receipt_id": str(uuid4()),
            "message_id": f"MSG{len(self.items) + 1}",
            "source_bank": source,
            "destination_bank": destination,
            "amount": amount,
            "currency": "VND",
            "accepted_at": self.as_of.isoformat(),
        }
        self.items.append(item)
        return item

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.error is not None:
            raise self.error
        if request.url.path == "/internal/clearing-feed":
            if request.headers.get("X-Settlement-Key") != FEED_KEY:
                return httpx.Response(401)
            params = request.url.params
            after, limit = int(params.get("after", 0)), int(params.get("limit", 500))
            watermark = max([item["sequence"] for item in self.items], default=0)
            if "until" in params:
                watermark = min(watermark, int(params["until"]))
            self.feed_calls.append(dict(params))
            selected = [item for item in self.items if after < item["sequence"] <= watermark][: limit + 1]
            body = {
                "as_of": self.as_of.isoformat(),
                "high_watermark": watermark,
                "unresolved": self.unresolved,
                "items": selected[:limit],
                "has_more": len(selected) > limit,
            }
            if len(self.feed_calls) == 1 and self.after_first_page:
                self.after_first_page()
            return httpx.Response(200, json=body)
        if request.url.path == "/v1/operator/me":
            if request.headers.get("cookie") == "napas_operator_session=good":
                return httpx.Response(200, json={"role": "LOCAL_OPERATOR", "username": "operator"})
            return httpx.Response(401)
        if request.url.path.startswith("/internal/v1/participants/"):
            assert request.headers["X-Settlement-Key"] == LOOKUP_KEY
            if request.url.path.endswith("/BANK_UNKNOWN"):
                return httpx.Response(404, json={"detail": {"code": "PARTICIPANT_NOT_FOUND"}})
            return httpx.Response(200, json={"status": "ACTIVE"})
        return httpx.Response(404)


class ClearingTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="napas-settlement-test-")
        self.addCleanup(temporary.cleanup)
        self.engine = create_database_engine(self.enterContext(temporary_database()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        IdempotencyBase.metadata.create_all(self.engine)
        self.settings = Settings(
            _env_file=None,
            local_demo_enabled=True,
            admin_key=ADMIN_KEY,
            switching_feed_key=FEED_KEY,
            gateway_key=GATEWAY_KEY,
            participants_lookup_key=LOOKUP_KEY,
            operator_origin="http://operator.test",
        )
        self.switching = FakeSwitching()
        client_type = httpx.Client
        for target, options in [
            ("services.settlement.common.transactions.get_engine", {"return_value": self.engine}),
            ("main.get_engine", {"return_value": self.engine}),
            ("core.idempotency.get_engine", {"return_value": self.engine}),
            ("modules.clearing.services.feed.get_settings", {"return_value": self.settings}),
            ("modules.settlement.services.participants.get_settings", {"return_value": self.settings}),
            ("core.security.get_settings", {"return_value": self.settings}),
            ("main.get_settings", {"return_value": self.settings}),
            ("httpx.Client", {"side_effect": lambda **kwargs: client_type(transport=httpx.MockTransport(self.switching.handle), **kwargs)}),
        ]:
            mocked = patch(target, **options)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.admin = {"X-Admin-Key": ADMIN_KEY}

    def cut(self, request_id: UUID | None = None, trigger: str = "MANUAL") -> dict:
        return cutoff.create_batch(CutoffRequest(request_id=request_id or uuid4()), trigger)

    def test_cutoff_assigns_business_date_cycle_obligations_and_carry_over(self) -> None:
        first = self.switching.add("BANK_A", "BANK_B", 100)
        self.switching.add("BANK_B", "BANK_A", 70)
        self.switching.add("BANK_A", "BANK_C", 20)
        self.switching.unresolved["UNKNOWN"] = {"count": 1, "amount": 9}
        request_id = uuid4()
        batch = self.cut(request_id)
        # 1. Ngày làm việc và số phiên do hệ thống gán tại điểm chốt; nghĩa vụ gộp/ròng cân bằng.
        self.assertEqual((batch["business_date"], batch["cycle_number"], batch["cutoff_trigger"]), ("2026-12-13", 1, "MANUAL"))
        self.assertEqual(batch["positions"], {"BANK_A": -50, "BANK_B": 30, "BANK_C": 20})
        self.assertEqual(batch["obligations"]["BANK_A"], {"payable": 120, "receivable": 70, "net": -50, "sent_count": 2, "received_count": 1})
        self.assertEqual((batch["transaction_count"], batch["gross_amount"], batch["feed_watermark"]), (3, 190, 3))
        self.assertEqual(
            batch["carry_over"],
            {"processing": {"count": 0, "amount": 0}, "unknown": {"count": 1, "amount": 9}, "accepted_remaining": {"count": 0, "amount": 0}},
        )
        self.assertIn(first["payment_id"], batch["payment_ids"])
        # 2. Retry cùng mã không kéo feed lại; phiên mới không có lệnh mới thì từ chối, không tạo kỳ rỗng.
        calls = len(self.switching.feed_calls)
        self.assertEqual(self.cut(request_id)["id"], batch["id"])
        self.assertEqual(len(self.switching.feed_calls), calls)
        with self.assertRaises(HTTPException) as caught:
            self.cut()
        self.assertEqual(caught.exception.detail["code"], "NO_ELIGIBLE_PAYMENTS")
        self.assertEqual(self.switching.feed_calls[-1]["after"], "3")
        # 3. Giao dịch ACCEPTED sau đó vào phiên 2 cùng ngày; sang 00:30 giờ Việt Nam là ngày làm việc mới, phiên 1.
        self.switching.add("BANK_B", "BANK_A", 5)
        self.assertEqual(self.cut()["cycle_number"], 2)
        self.switching.as_of = datetime(2026, 12, 13, 17, 30, tzinfo=UTC)
        self.switching.add("BANK_B", "BANK_A", 6)
        late = self.cut()
        self.assertEqual((late["business_date"], late["cycle_number"]), ("2026-12-14", 1))

    def test_snapshot_watermark_paging_and_batch_limit_carry_over(self) -> None:
        for _ in range(1005):
            self.switching.add("BANK_A", "BANK_B", 1)
        # Giao dịch ACCEPTED sau khi chụp trang đầu thuộc phiên sau, dù feed còn trang để kéo.
        self.switching.after_first_page = lambda: self.switching.add("BANK_B", "BANK_A", 50)
        batch = self.cut()
        self.assertEqual((batch["transaction_count"], batch["feed_watermark"]), (1000, 1005))
        self.assertEqual(batch["carry_over"]["accepted_remaining"], {"count": 5, "amount": 5})
        self.assertEqual([call.get("until") for call in self.switching.feed_calls], [None, "1005", "1005"])
        self.switching.after_first_page = None
        remaining = self.cut()
        self.assertEqual((remaining["transaction_count"], remaining["gross_amount"], remaining["feed_watermark"]), (6, 55, 1006))
        with patch.object(feed, "MAX_PAGES", 1):
            self.switching.add("BANK_A", "BANK_B", 1)
            self.assertEqual(self.cut()["transaction_count"], 1)

    def test_feed_failure_conflict_or_bad_order_creates_no_batch(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 100)
        # 1. Switching không phản hồi hoặc thiếu khóa feed: không chốt kỳ thiếu dữ liệu.
        self.switching.error = httpx.ConnectError("down")
        with self.assertRaises(HTTPException) as caught:
            self.cut()
        self.assertEqual((caught.exception.status_code, caught.exception.detail["code"]), (503, "SWITCHING_FEED_UNAVAILABLE"))
        self.switching.error = None
        self.settings.switching_feed_key = None
        with self.assertRaises(HTTPException) as caught:
            self.cut()
        self.assertEqual(caught.exception.detail["code"], "CLEARING_FEED_NOT_CONFIGURED")
        self.settings.switching_feed_key = SecretStr(FEED_KEY)
        # 2. Sequence không tăng dần là sai hợp đồng feed.
        self.switching.items.append({**self.switching.items[0], "payment_id": str(uuid4())})
        with self.assertRaises(HTTPException) as caught:
            self.cut()
        self.assertEqual(caught.exception.detail["code"], "SWITCHING_FEED_UNAVAILABLE")
        self.switching.items.pop()
        self.cut()
        # 3. Watermark switching lùi dưới dữ liệu đã nhận (ví dụ kho switching bị reset): dừng để đối soát.
        self.switching.items.clear()
        with self.assertRaises(HTTPException) as caught:
            self.cut()
        self.assertEqual(caught.exception.detail["code"], "CLEARING_FEED_CONFLICT")
        with transaction() as session:
            self.assertEqual(len(list(session.scalars(select(ClearingBatch)))), 1)

    def test_import_conflict_stops_cutoff(self) -> None:
        item = self.switching.add("BANK_A", "BANK_B", 100)
        stored = {
            **item,
            "amount": 99,
            "payment_id": UUID(item["payment_id"]),
            "receipt_id": UUID(item["receipt_id"]),
            "accepted_at": self.switching.as_of,
        }
        with transaction(write=True) as session:
            session.add(ClearingItem(**stored))
        # Kéo lại từ đầu (giả lập hai lần chốt song song) nhận bản ghi khác nội dung đã lưu.
        with patch("modules.clearing.repositories.clearing.ClearingRepository.last_sequence", return_value=0):
            with self.assertRaises(HTTPException) as caught:
                self.cut()
        self.assertEqual(caught.exception.detail["code"], "CLEARING_FEED_CONFLICT")
        with transaction() as session:
            self.assertEqual(list(session.scalars(select(ClearingBatch))), [])

    def test_concurrent_cutoffs_do_not_duplicate_batches_or_items(self) -> None:
        for amount in range(1, 21):
            self.switching.add("BANK_A", "BANK_B", amount)
        request_id = uuid4()
        with ThreadPoolExecutor(max_workers=5) as pool:
            same = list(pool.map(lambda _: self.cut(request_id), range(5)))
        self.assertEqual(len({batch["id"] for batch in same}), 1)
        for amount in range(1, 11):
            self.switching.add("BANK_B", "BANK_A", amount)

        def attempt(_: int) -> str | None:
            try:
                return self.cut()["id"]
            except HTTPException as error:
                return error.detail["code"]

        with ThreadPoolExecutor(max_workers=5) as pool:
            outcomes = list(pool.map(attempt, range(5)))
        self.assertEqual(sum(outcome != "NO_ELIGIBLE_PAYMENTS" for outcome in outcomes), 1)
        with transaction() as session:
            items = list(session.scalars(select(ClearingItem)))
            self.assertEqual(len(items), 30)
            self.assertTrue(all(item.batch_id for item in items))

    def test_member_report_and_payment_state_for_gateway(self) -> None:
        sent = self.switching.add("BANK_A", "BANK_B", 100)
        self.switching.add("BANK_B", "BANK_C", 40)
        batch = self.cut()
        waiting = self.switching.add("BANK_A", "BANK_B", 7)
        headers = {"X-Gateway-Key": GATEWAY_KEY}
        path = "/internal/members/BANK_A/clearing-batches"
        # 1. Chỉ gateway có khóa riêng mới đọc được; khóa admin/feed không thay thế.
        for wrong in [{}, {"X-Gateway-Key": ADMIN_KEY}, {"X-Admin-Key": ADMIN_KEY}]:
            self.assertEqual(self.client.get(path, headers=wrong).status_code, 401)
        listed = self.client.get(path, headers=headers).json()
        self.assertEqual([item["id"] for item in listed], [batch["id"]])
        self.assertEqual(listed[0]["obligation"], {"payable": 100, "receivable": 0, "net": -100, "sent_count": 1, "received_count": 0})
        self.assertNotIn("positions", listed[0])
        # 2. Chi tiết chỉ gồm giao dịch của chính thành viên; kỳ không liên quan trả như không tồn tại.
        detail = self.client.get(f"{path}/{batch['id']}", headers=headers).json()
        self.assertEqual(
            [(item["payment_id"], item["direction"], item["counterparty"]) for item in detail["transactions"]],
            [(sent["payment_id"], "SENT", "BANK_B")],
        )
        self.assertEqual(self.client.get(f"/internal/members/BANK_D/clearing-batches/{batch['id']}", headers=headers).status_code, 404)
        self.assertEqual(self.client.get("/internal/members/bad code/clearing-batches", headers=headers).status_code, 422)
        # 3. Trạng thái bù trừ của payment: chưa nhận feed 404, đã nhận chưa vào kỳ PENDING, rồi BATCHED/SETTLED_LOCAL.
        state = f"/internal/payments/{sent['payment_id']}/clearing"
        self.assertEqual(self.client.get(state, headers=headers).json()["settlement_state"], "BATCHED")
        self.assertEqual(self.client.get(f"/internal/payments/{waiting['payment_id']}/clearing", headers=headers).status_code, 404)
        self.switching.add("BANK_C", "BANK_A", 1000)
        with patch.object(cutoff, "BATCH_LIMIT", 1):
            self.cut()
        self.assertEqual(
            self.client.get(f"/internal/payments/{waiting['payment_id']}/clearing", headers=headers).json()["settlement_state"], "BATCHED"
        )
        self.settings.gateway_key = None
        self.assertEqual(self.client.get(path, headers=headers).status_code, 503)

    def test_operator_session_is_verified_by_switching_and_mutations_need_origin(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 100)
        self.assertEqual(self.client.get("/v1/clearing/batches").status_code, 401)
        self.assertEqual(self.client.get("/v1/clearing/batches", headers={"X-Admin-Key": "wrong" * 8}).status_code, 401)
        self.assertEqual(self.client.get("/v1/clearing/batches", headers=self.admin).status_code, 200)
        self.client.cookies.set("napas_operator_session", "good")
        self.assertEqual(self.client.get("/v1/clearing/batches").status_code, 200)
        key = str(uuid4())
        self.assertEqual(self.client.post("/v1/clearing/batches", headers={"Idempotency-Key": key}).status_code, 403)
        origin = {"Origin": "http://operator.test"}
        # Mã yêu cầu chốt kỳ chuyển sang header Idempotency-Key; thiếu khóa bị từ chối trước khi kéo feed.
        self.assertEqual(self.client.post("/v1/clearing/batches", headers=origin).status_code, 400)
        created = self.client.post("/v1/clearing/batches", headers={**origin, "Idempotency-Key": key})
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(created.json()["request_id"], key)
        replay = self.client.post("/v1/clearing/batches", headers={**origin, "Idempotency-Key": key})
        self.assertEqual((replay.json(), replay.headers["Idempotent-Replayed"]), (created.json(), "true"))
        self.assertEqual(self.client.get(f"/v1/clearing/batches/{created.json()['id']}").json()["transaction_count"], 1)
        self.client.cookies.set("napas_operator_session", "expired")
        self.assertEqual(self.client.get("/v1/clearing/batches").status_code, 401)
        self.client.cookies.set("napas_operator_session", "good")
        self.switching.error = httpx.ConnectError("down")
        self.assertEqual(self.client.get("/v1/clearing/batches").status_code, 503)
        self.switching.error = None
        self.settings.local_demo_enabled = False
        self.assertEqual(self.client.get("/v1/clearing/batches", headers=self.admin).status_code, 503)

    def fund(self, bank: str, amount: int) -> dict:
        return settlement.fund(FundingRequest(request_id=uuid4(), bank=bank, amount=amount), "operator:test")

    def rejection(self, identifier: UUID, trigger: str = "MANUAL") -> dict:
        with self.assertRaises(HTTPException) as caught:
            settlement.settle(identifier, "operator:test", trigger)
        self.assertEqual(caught.exception.status_code, 409)
        return caught.exception.detail

    def balances(self) -> dict[str, int]:
        return {account["bank"]: account["balance"] for account in settlement.accounts()}

    def test_local_settlement_funding_and_ledger_reconciliation(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 100)
        self.switching.add("BANK_B", "BANK_A", 70)
        batch = self.cut()
        identifier = UUID(batch["id"])
        # 1. Thiếu nguồn: trả thiếu hụt từng ngân hàng, kỳ vẫn CLEARED, không ghi sổ.
        detail = self.rejection(identifier)
        self.assertEqual(detail["code"], "SETTLEMENT_FUNDS_UNAVAILABLE")
        self.assertEqual(detail["shortfalls"], [{"bank": "BANK_A", "required": 30, "available": 0, "shortfall": 30}])
        self.assertEqual((cutoff.get_batch(identifier)["state"], settlement.ledger(100, 0), settlement.accounts()), ("CLEARED", [], []))
        funding = FundingRequest(request_id=uuid4(), bank="BANK_A", amount=100)
        self.assertEqual(settlement.fund(funding, "operator:test")["id"], settlement.fund(funding, "operator:test")["id"])
        # Lớp nghiệp vụ request_id vẫn chặn nạp trùng khi bản ghi idempotency đã hết hạn lưu giữ.
        with self.assertRaises(HTTPException):
            settlement.fund(funding.model_copy(update={"amount": 101}), "operator:test")
        # Ngân hàng chưa đăng ký tại participants (404) là 409 nghiệp vụ, không phải 503 hạ tầng.
        with self.assertRaises(HTTPException) as caught:
            self.fund("BANK_UNKNOWN", 1)
        self.assertEqual((caught.exception.status_code, caught.exception.detail["code"]), (409, "PARTICIPANT_NOT_ACTIVE"))
        # 2. Qua HTTP: cùng khóa phát lại, cùng khóa khác số tiền là 422, không nạp thêm.
        headers = {**self.admin, "Idempotency-Key": str(uuid4())}
        first = self.client.post("/v1/settlement/fundings", headers=headers, json={"bank": "BANK_B", "amount": 30})
        replay = self.client.post("/v1/settlement/fundings", headers=headers, json={"bank": "BANK_B", "amount": 30})
        reused = self.client.post("/v1/settlement/fundings", headers=headers, json={"bank": "BANK_B", "amount": 31})
        self.assertEqual((first.status_code, first.json()["request_id"]), (200, headers["Idempotency-Key"]))
        self.assertEqual((replay.json(), replay.headers["Idempotent-Replayed"]), (first.json(), "true"))
        self.assertEqual((reused.status_code, reused.json()["detail"]["code"]), (422, "IDEMPOTENCY_KEY_REUSED"))
        # 3. Đủ nguồn: quyết toán, phát lại cùng khóa, khóa mới hoặc gọi trực tiếp đều không ghi sổ lần hai.
        settle_headers = {**self.admin, "Idempotency-Key": str(uuid4())}
        settled = self.client.post(f"/v1/clearing/batches/{identifier}/settle-local", headers=settle_headers).json()
        self.assertEqual(self.client.post(f"/v1/clearing/batches/{identifier}/settle-local", headers=settle_headers).json(), settled)
        fresh = {**self.admin, "Idempotency-Key": str(uuid4())}
        self.assertEqual(self.client.post(f"/v1/clearing/batches/{identifier}/settle-local", headers=fresh).json()["state"], "SETTLED_LOCAL")
        self.assertEqual((settled["state"], settlement.settle(identifier, "operator:test")["state"]), ("SETTLED_LOCAL", "SETTLED_LOCAL"))
        self.assertEqual(self.balances(), {"BANK_A": 70, "BANK_B": 60})
        self.assertEqual(len(settlement.ledger(100, 0)), 6)
        history = settlement.attempts(identifier, 10, 0)
        self.assertEqual([(item["outcome"], item["actor"]) for item in history], [("SETTLED", "admin-key"), ("REJECTED", "operator:test")])
        self.assertTrue(settlement.reconcile_ledger()["balanced"])
        with transaction(write=True) as session:
            session.scalar(select(LedgerEntry)).amount += 1
        self.assertFalse(settlement.reconcile_ledger()["balanced"])

    def test_settlement_is_fifo_and_records_attempts_with_operator(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 100)
        first = UUID(self.cut()["id"])
        self.switching.add("BANK_B", "BANK_A", 40)
        second = UUID(self.cut()["id"])
        self.fund("BANK_B", 40)
        # 1. Kỳ sau không được vượt kỳ CLEARED cũ hơn; bị chặn không ghi lần thử.
        detail = self.rejection(second)
        self.assertEqual((detail["code"], detail["blocking_batch"]["id"]), ("SETTLEMENT_ORDER_BLOCKED", str(first)))
        self.assertEqual(settlement.attempts(second, 10, 0), [])
        # 2. Operator thử kỳ đầu khi thiếu nguồn: 409 kèm thiếu hụt, lần thử được lưu sau commit dù trả lỗi.
        self.client.cookies.set("napas_operator_session", "good")
        headers = {"Origin": "http://operator.test", "Idempotency-Key": str(uuid4())}
        path = f"/v1/clearing/batches/{first}/settle-local"
        rejected = self.client.post(path, headers=headers)
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(rejected.json()["detail"]["shortfalls"], [{"bank": "BANK_A", "required": 100, "available": 0, "shortfall": 100}])
        queue = self.client.get("/v1/settlement/queue").json()
        self.assertEqual([item["id"] for item in queue["batches"]], [str(first), str(second)])
        self.assertEqual((queue["size"], queue["head_last_attempt"]["actor"]), (2, "operator:operator"))
        # 3. Nạp chưa đủ rồi thử lại cùng khóa (lỗi không được lưu để phát lại): mỗi lần thử thủ công đều ghi lịch sử.
        self.fund("BANK_A", 60)
        self.assertEqual(self.client.post(path, headers=headers).json()["detail"]["shortfalls"][0]["shortfall"], 40)
        self.fund("BANK_A", 40)
        self.assertEqual(self.client.post(path, headers=headers).json()["state"], "SETTLED_LOCAL")
        later = self.client.post(f"/v1/clearing/batches/{second}/settle-local", headers={**headers, "Idempotency-Key": str(uuid4())})
        self.assertEqual(later.json()["state"], "SETTLED_LOCAL")
        attempts = self.client.get("/v1/settlement/attempts", params={"batch_id": str(first)}).json()
        self.assertEqual([item["outcome"] for item in attempts], ["SETTLED", "REJECTED", "REJECTED"])
        self.assertEqual({item["actor"] for item in attempts}, {"operator:operator"})
        self.assertEqual(self.balances(), {"BANK_A": 40, "BANK_B": 100})
        self.assertEqual(self.client.get("/v1/settlement/queue").json()["size"], 0)
        self.assertEqual(settlement.reconcile_ledger()["checked_attempts"], 4)
        self.assertTrue(settlement.reconcile_ledger()["balanced"])
        # 4. Đối chiếu phát hiện kỳ SETTLED_LOCAL mất lần thử SETTLED.
        with transaction(write=True) as session:
            session.delete(session.scalar(select(SettlementAttempt).where(SettlementAttempt.batch_id == second)))
        self.assertEqual(settlement.reconcile_ledger()["issues"], ["SETTLEMENT_ATTEMPT_MISMATCH:" + str(second)])

    def test_reconciliation_detects_settlement_out_of_fifo_order(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 10)
        first = UUID(self.cut()["id"])
        self.switching.add("BANK_A", "BANK_B", 20)
        second = UUID(self.cut()["id"])
        self.fund("BANK_A", 30)
        settlement.settle(first, "operator:test")
        settlement.settle(second, "operator:test")
        self.assertTrue(settlement.reconcile_ledger()["balanced"])
        # Giả lập dữ liệu sai: kỳ đầu bị đưa về CLEARED trong khi kỳ sau đã quyết toán.
        with transaction(write=True) as session:
            session.get(ClearingBatch, first).state = "CLEARED"
        issues = settlement.reconcile_ledger()["issues"]
        self.assertIn("SETTLEMENT_ORDER_VIOLATION:" + str(second), issues)
        self.assertIn("SETTLEMENT_ATTEMPT_MISMATCH:" + str(first), issues)

    def test_concurrent_settlement_writes_ledger_once(self) -> None:
        self.switching.add("BANK_A", "BANK_B", 100)
        self.switching.add("BANK_C", "BANK_A", 30)
        identifier = UUID(self.cut()["id"])
        self.fund("BANK_A", 70)
        self.fund("BANK_C", 30)
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: settlement.settle(identifier, "operator:test")["state"], range(6)))
        self.assertEqual(set(results), {"SETTLED_LOCAL"})
        self.assertEqual(self.balances(), {"BANK_A": 0, "BANK_B": 100, "BANK_C": 0})
        batch_entries = [entry for entry in settlement.ledger(100, 0) if entry["reference"] == "batch:" + str(identifier)]
        self.assertEqual(sorted(entry["amount"] for entry in batch_entries), [-70, -30, 100])
        self.assertEqual([item["outcome"] for item in settlement.attempts(identifier, 10, 0)], ["SETTLED"])

    def test_auto_settle_worker_drains_fifo_queue_and_waits_for_funding(self) -> None:
        self.assertEqual(settlement_worker.run_once(), [])
        for source, destination, amount in [("BANK_A", "BANK_B", 10), ("BANK_B", "BANK_A", 5), ("BANK_A", "BANK_B", 20)]:
            self.switching.add(source, destination, amount)
            self.cut()
        third = UUID(settlement.queue(5)["batches"][2]["id"])
        self.fund("BANK_A", 10)
        # 1. Xả lần lượt theo FIFO, dừng ở kỳ thiếu nguồn; kỳ sau đó (nếu có) không bị thử.
        expected = ["SETTLED", "SETTLED", "SETTLEMENT_FUNDS_UNAVAILABLE"]
        self.assertEqual(settlement_worker.run_once(), expected)
        self.assertEqual(self.balances(), {"BANK_A": 5, "BANK_B": 5})
        # 2. Thiếu hụt không đổi thì worker không ghi lặp lần thử; thiếu hụt đổi sau khi nạp thêm thì ghi mới.
        self.assertEqual(settlement_worker.run_once(), ["SETTLEMENT_FUNDS_UNAVAILABLE"])
        self.assertEqual(len(settlement.attempts(third, 10, 0)), 1)
        self.fund("BANK_A", 5)
        settlement_worker.run_once()
        rejected = settlement.attempts(third, 10, 0)
        self.assertEqual([item["shortfalls"][0]["shortfall"] for item in rejected], [10, 15])
        self.fund("BANK_A", 10)
        self.assertEqual((settlement_worker.run_once(), settlement_worker.run_once()), (["SETTLED"], []))
        settled = settlement.attempts(third, 1, 0)[0]
        self.assertEqual((settled["trigger"], settled["actor"]), ("AUTO", settlement_worker.ACTOR))
        self.assertTrue(settlement.reconcile_ledger()["balanced"])
        with patch("settlement_worker.get_settings", return_value=Settings(_env_file=None, local_demo_enabled=True)):
            with self.assertRaises(SystemExit):
                settlement_worker.main()

    def test_auto_cutoff_uses_one_deterministic_request_per_slot(self) -> None:
        now = datetime(2026, 12, 13, 3, 7, tzinfo=UTC)
        index = cutoff_worker.slot(now, 300)
        self.assertEqual(cutoff_worker.slot_request(index, 300), cutoff_worker.slot_request(index, 300))
        self.assertNotEqual(cutoff_worker.slot_request(index, 300), cutoff_worker.slot_request(index + 1, 300))
        self.assertEqual(cutoff_worker.run_once(index, 300), "EMPTY")
        self.switching.add("BANK_A", "BANK_B", 100)
        self.assertEqual(cutoff_worker.run_once(index, 300), "CLEARED")
        self.switching.add("BANK_A", "BANK_B", 1)
        self.assertEqual(cutoff_worker.run_once(index, 300), "CLEARED")
        batches = cutoff.list_batches(10, 0)
        self.assertEqual([(batch["cutoff_trigger"], batch["transaction_count"]) for batch in batches], [("AUTO", 1)])
        self.switching.error = httpx.ConnectError("down")
        with self.assertRaises(HTTPException):
            cutoff_worker.run_once(index + 1, 300)
        with patch("cutoff_worker.get_settings", return_value=Settings(_env_file=None, local_demo_enabled=True)):
            with self.assertRaises(SystemExit):
                cutoff_worker.main()

    def test_ready_checks_tables_and_dependencies_with_own_keys(self) -> None:
        self.assertEqual(self.client.get("/ready").status_code, 200)
        self.assertEqual(self.client.get("/ready/dependencies").status_code, 200)
        self.settings.participants_lookup_key = None
        # Readiness cho LB chỉ xét settlement; kiểm tra sâu mới phát hiện thiếu khóa tra cứu participants.
        self.assertEqual(self.client.get("/ready").status_code, 200)
        self.assertEqual(self.client.get("/ready/dependencies").status_code, 503)

    def test_distinct_credentials(self) -> None:
        with self.assertRaises(ValueError):
            Settings(_env_file=None, admin_key=ADMIN_KEY, gateway_key=ADMIN_KEY)


if __name__ == "__main__":
    unittest.main()
