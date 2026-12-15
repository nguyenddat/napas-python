import json
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from harness import BANK_A, BANK_B, account, bank_compose, check, login, operator, send, sql, wait_bank

# Kịch bản chịu lỗi trên k3s, bổ sung cho bốn luồng:
# A. Ngân hàng B đã ghi có nhưng phản hồi về NAPAS bị mất (B trả lời chậm hơn timeout 5 giây của switching).
# B. Nhiều request đồng thời cùng Idempotency-Key tại gateway, switching và settlement.
DELAY = 8
MEMO = "E2E chịu lỗi"


stamp = int(time.time()) % 900
op = operator()

# A. Mất phản hồi sau khi B đã ghi có.
# 1. B khởi động lại với độ trễ phản hồi 8 giây (timeout switching 5 giây); ghi có vẫn commit trước khi trả lời.
bank_compose("b", "up", "-d", "bank", env={"BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY": str(DELAY)})
wait_bank(BANK_B)
alice, bob = login(BANK_A, "0967231469"), login(BANK_B, "0867226364")
a0, b0 = account(alice)[0], account(bob)[0]
amount = 6000 + stamp
transfer = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", amount, MEMO)
seen_unknown, credited_while_unknown, final = False, False, None
deadline = time.monotonic() + 180
while time.monotonic() < deadline:
    payment = next((p for p in op.get("/api/operator/payments").json() if p["amount"] == amount), None)
    if payment and payment["processing_state"] == "UNKNOWN":
        seen_unknown = True
        credited_while_unknown = credited_while_unknown or account(bob)[0] == b0 + amount
    row = next(x for x in alice.get("/api/transfers").json() if x["id"] == transfer["id"])
    if row["payment_status"]:
        final = row
        break
    time.sleep(0.5)
check("Switching hết thời gian chờ -> payment UNKNOWN (không tự coi là thất bại)", seen_unknown)
check("Lúc NAPAS còn UNKNOWN, B đã ghi có", credited_while_unknown)
check(
    "Worker gửi lại cùng khóa -> B phát lại kết quả, payment ACCEPTED",
    final and final["payment_status"] == "ACCEPTED",
    final and final["payment_status"],
)
check("A trừ sổ đúng một lần, hết giữ chỗ", account(alice) == (a0 - amount, 0), account(alice))
check("B ghi có đúng một lần", account(bob)[0] == b0 + amount, account(bob))
credits = [x for x in bob.get("/api/incoming").json() if x["amount"] == amount]
check("B có đúng một bản ghi tiền đến cho lệnh", len(credits) == 1, len(credits))
payment_id = next(p["id"] for p in op.get("/api/operator/payments").json() if p["amount"] == amount)
attempts = sql(f"SELECT h.attempts, h.state FROM ingress_handoffs h WHERE h.payment_id = '{payment_id}'")
check("Gateway giao lại lệnh ít nhất 2 lượt, cuối cùng DELIVERED", attempts and int(attempts[0][0]) >= 2 and attempts[0][1] == "DELIVERED", attempts)
check(
    "NAPAS có đúng một payment cho lệnh", sql(f"SELECT count(*) FROM switch_payments WHERE amount = {amount} AND source_bank = 'BANK_A'") == [["1"]]
)

# 2. Trả B về cấu hình mặc định.
bank_compose("b", "up", "-d", "bank", env={"BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY": "0"})
wait_bank(BANK_B)

# B. Đồng thời cùng Idempotency-Key.
# 1. Gateway: chạy trong container ngân hàng A (khóa ký chỉ nằm trong volume của A). Tài khoản nhận không tồn tại để B từ chối, không có tiền đi.
SCRIPT = r"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4
import httpx
from config import get_settings
from gateway import build_message, signed_headers

URL = get_settings().gateway_url.rstrip("/") + "/v1/gateway/message"

def transfer():
    return {"message_id": "C" + uuid4().hex[:30], "created_at": datetime.now(UTC).isoformat(timespec="seconds"), "uetr": str(uuid4()),
            "amount": 1000, "sender_name": "NGUYEN DINH DAT", "source_number": "0967231469", "source_bank": "BANK_A",
            "destination_bank": "BANK_B", "recipient_name": "Không tồn tại", "destination_number": "999999", "memo": "concurrency"}

def post(payload, key):
    # Mỗi lần gửi ký lại với nonce mới, như client thử lại đúng quy ước.
    with httpx.Client(timeout=30, trust_env=False) as client:
        r = client.post(URL, content=payload, headers=signed_headers("/v1/gateway/message", payload, "application/xml", key))
    body = r.json()
    detail = body.get("detail") if isinstance(body.get("detail"), dict) else {}
    return {"status": r.status_code, "receipt": body.get("receipt_id") or detail.get("receipt_id"), "code": detail.get("code"),
            "replayed": r.headers.get("idempotent-replayed")}

def run(jobs):
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda job: post(*job), jobs))

same = transfer(); payload = build_message(same); key = str(uuid4())
out = {"same_key": run([(payload, key)] * 12), "same_message": same["message_id"]}
key2 = str(uuid4()); others = [transfer() for _ in range(8)]
out["key_reused"] = run([(build_message(t), key2) for t in others]); out["key_reused_messages"] = [t["message_id"] for t in others]
dup = transfer(); dup_payload = build_message(dup)
out["same_msgid"] = run([(dup_payload, str(uuid4())) for _ in range(8)]); out["same_msgid_message"] = dup["message_id"]
print(json.dumps(out))
"""
raw = bank_compose("a", "exec", "-T", "bank", "python", "-", input=SCRIPT, text=True).stdout
result = json.loads(raw.strip().splitlines()[-1])
same = result["same_key"]
check(
    "Gateway: 12 request song song cùng khóa+nội dung -> tất cả 201 cùng receipt",
    {r["status"] for r in same} == {201} and len({r["receipt"] for r in same}) == 1,
    same[:2],
)
check("Gateway: đúng 1 lần xử lý gốc, 11 lần phát lại", sum(r["replayed"] == "true" for r in same) == 11, [r["replayed"] for r in same])
check(
    "Gateway: 1 receipt trong DB cho MsgId",
    sql(f"SELECT count(*) FROM ingress_receipts WHERE message_id = '{result['same_message']}' AND claimed_participant_id = 'BANK_A'") == [["1"]],
)
reused = result["key_reused"]
check(
    "Gateway: 8 nội dung khác cùng khóa -> 1 201, 7 422 IDEMPOTENCY_KEY_REUSED",
    sorted(r["status"] for r in reused) == [201] + [422] * 7 and all(r["code"] == "IDEMPOTENCY_KEY_REUSED" for r in reused if r["status"] == 422),
    [(r["status"], r["code"]) for r in reused],
)
names = "','".join(result["key_reused_messages"])
check("Gateway: chỉ 1 receipt cho 8 nội dung", sql(f"SELECT count(*) FROM ingress_receipts WHERE message_id IN ('{names}')") == [["1"]])
dup = result["same_msgid"]
winner = [r for r in dup if r["status"] == 201]
check(
    "Gateway: 8 khóa khác cùng MsgId+UETR -> 1 201, 7 409 trỏ cùng receipt",
    len(winner) == 1
    and all(
        r["status"] == 409 and r["code"] == "INGRESS_DUPLICATE_MESSAGE" and r["receipt"] == winner[0]["receipt"] for r in dup if r["status"] != 201
    ),
    [(r["status"], r["code"]) for r in dup],
)
# 2. Switching: lệnh từ (1) được xử lý; operator gửi song song cùng khóa cho cùng receipt.
receipt = same[0]["receipt"]
deadline = time.monotonic() + 60
while time.monotonic() < deadline and sql(f"SELECT count(*) FROM switch_payments WHERE receipt_id = '{receipt}'") != [["1"]]:
    time.sleep(1)
key = str(uuid4())
with ThreadPoolExecutor(max_workers=8) as pool:
    responses = list(
        pool.map(
            lambda _: op.post(
                "/api/operator/payments", headers={"Idempotency-Key": key}, json={"receipt_id": receipt, "local_demo_authorized": True}
            ),
            range(8),
        )
    )
check(
    "Switching: 8 request song song cùng khóa -> 200 cùng payment",
    {r.status_code for r in responses} == {200} and len({r.json()["id"] for r in responses}) == 1,
    [r.status_code for r in responses],
)
check("Switching: lệnh tới tài khoản không tồn tại bị B từ chối (REJECTED)", responses[0].json()["processing_state"] == "REJECTED")
check("Switching: 1 payment cho receipt", sql(f"SELECT count(*) FROM switch_payments WHERE receipt_id = '{receipt}'") == [["1"]])
check(
    "Switching: 1 bản ghi idempotency cho khóa",
    sql(f"SELECT count(*) FROM idempotency_records WHERE scope = 'switching:payment-process' AND request_key = '{key}'") == [["1"]],
)
# 3. Settlement: nạp tiền song song cùng khóa chỉ cộng một lần.
before = {a["bank"]: a["balance"] for a in op.get("/api/operator/settlement/accounts").json()}.get("BANK_B", 0)
key = str(uuid4())
with ThreadPoolExecutor(max_workers=8) as pool:
    responses = list(
        pool.map(
            lambda _: op.post("/api/operator/settlement/fundings", headers={"Idempotency-Key": key}, json={"bank": "BANK_B", "amount": 777}), range(8)
        )
    )
check(
    "Settlement: 8 lần nạp song song cùng khóa -> 200 cùng mã nạp",
    {r.status_code for r in responses} == {200} and len({r.json()["id"] for r in responses}) == 1,
    [r.status_code for r in responses],
)
after = {a["bank"]: a["balance"] for a in op.get("/api/operator/settlement/accounts").json()}["BANK_B"]
check("Settlement: số dư chỉ tăng 777 một lần", after == before + 777, (before, after))
check("Settlement: 1 bản ghi nạp tiền", sql(f"SELECT count(*) FROM settlement_fundings WHERE request_id = '{key}'") == [["1"]])
check("Đối soát sổ cân bằng", op.get("/api/operator/settlement/reconciliation").json()["balanced"])
print("E2E_RESILIENCE=PASS")
