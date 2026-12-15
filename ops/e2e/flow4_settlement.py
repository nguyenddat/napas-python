import time
from uuid import uuid4

import httpx
from harness import BANK_A, BANK_B, FRONTEND, account, check, login, operator, scale, send, wait_final

# Luồng 4 trên k3s, xuyên 4 luồng theo ví dụ TX1/TX2 trong docs/business/interbank-transfer-three-stages.md:
# An (BANK_A) chuyển Bình (BANK_B), Bình chuyển An, chốt kỳ ra nghĩa vụ ròng, quyết toán FIFO trên sổ mô phỏng.
MEMO = "E2E luồng 4"


def payment_id(amount):
    return next(p["id"] for p in op.get("/api/operator/payments").json() if p["amount"] == amount)


def cutoff():
    return op.post("/api/operator/clearing/batches", headers={"Idempotency-Key": str(uuid4())})


def settle(batch_id, key=None):
    return op.post(f"/api/operator/clearing/batches/{batch_id}/settle-local", headers={"Idempotency-Key": key or str(uuid4())})


def fund(bank, amount):
    r = op.post("/api/operator/settlement/fundings", headers={"Idempotency-Key": str(uuid4())}, json={"bank": bank, "amount": amount})
    assert r.status_code == 200, r.text
    return r.json()


def balances():
    return {a["bank"]: a["balance"] for a in op.get("/api/operator/settlement/accounts").json()}


def queue():
    return op.get("/api/operator/settlement/queue").json()


def attempts(batch_id):
    return op.get("/api/operator/settlement/attempts", params={"batch_id": batch_id}).json()


def batch_entries(batch_id):
    return [e for e in op.get("/api/operator/settlement/entries", params={"limit": 100}).json() if e["reference"] == "batch:" + batch_id]


stamp = int(time.time()) % 900
op = operator()

# 0. Chuẩn bị: dừng chốt/quyết toán tự động; chốt lệnh còn sót và xả hàng đợi cũ theo FIFO (nạp đúng phần thiếu).
scale("settlement-cutoff", 0)
scale("settlement-autosettle", 0)
swept = cutoff()
check("Chốt lệnh còn sót (hoặc 409 không có lệnh)", swept.status_code in (200, 409), swept.text[:200])
drained = 0
while head := queue()["batches"]:
    r = settle(head[0]["id"])
    if r.status_code == 409 and r.json()["detail"]["code"] == "SETTLEMENT_FUNDS_UNAVAILABLE":
        for item in r.json()["detail"]["shortfalls"]:
            fund(item["bank"], item["shortfall"])
        r = settle(head[0]["id"])
    if r.status_code != 200:
        check(f"Xả tồn đọng kỳ {head[0]['business_date']} phiên {head[0]['cycle_number']}", False, r.text[:300])
    drained += 1
check("Hàng đợi quyết toán trống trước kịch bản", queue()["size"] == 0, f"đã xả {drained} kỳ tồn đọng")
check("Sổ cân bằng trước kịch bản", op.get("/api/operator/settlement/reconciliation").json()["balanced"])

# 1. Luồng 1–2: TX1 An → Bình, TX2 Bình → An; số dư khách hàng đổi theo từng giao dịch.
alice, bob = login(BANK_A, "0967231469"), login(BANK_B, "0867226364")
start = balances()
paid_a = start.get("BANK_A", 0)
TX1, TX2 = paid_a + 100000 + stamp, 70000 + stamp
NET = TX1 - TX2
a0, b0 = account(alice)[0], account(bob)[0]
check("An đủ tiền cho TX1", a0 >= TX1, (a0, TX1))
t1 = wait_final(alice, send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", TX1, MEMO)["id"])
t2 = wait_final(bob, send(bob, "BANK_A", "0967231469", "NGUYEN DINH DAT", TX2, MEMO)["id"])
check("TX1, TX2 ACCEPTED", t1["payment_status"] == t2["payment_status"] == "ACCEPTED", (t1["payment_status"], t2["payment_status"]))
a1, b1 = account(alice)[0], account(bob)[0]
check("Số dư khách hàng ghi nhận từng giao dịch", (a1, b1) == (a0 - TX1 + TX2, b0 + TX1 - TX2), ((a0, a1), (b0, b1)))
id1, id2 = payment_id(TX1), payment_id(TX2)

# 2. Luồng 3: chốt kỳ, nghĩa vụ ròng A phải trả B đúng TX1 - TX2.
r = cutoff()
check("Chốt kỳ thủ công", r.status_code == 200, r.text[:300])
batch = r.json()
check("Kỳ chứa đúng TX1, TX2", sorted(batch["payment_ids"]) == sorted([id1, id2]) and batch["transaction_count"] == 2, batch["payment_ids"])
check("Vị thế ròng A -NET, B +NET, tổng 0", batch["positions"] == {"BANK_A": -NET, "BANK_B": NET}, batch["positions"])
check("Payment ở trạng thái BATCHED", op.get(f"/api/operator/clearing/payments/{id1}").json()["settlement_state"] == "BATCHED")

# 3. Luồng 4 — quyền và hợp đồng: thiếu phiên 401, thiếu Origin 403, thiếu khóa 400, batch_id sai 400.
anonymous = httpx.Client(base_url=FRONTEND, headers={"Origin": FRONTEND}, timeout=15, trust_env=False)
path = f"/api/operator/clearing/batches/{batch['id']}/settle-local"
check("Quyết toán không có phiên operator -> 401", anonymous.post(path, headers={"Idempotency-Key": str(uuid4())}).status_code == 401)
no_origin = httpx.Client(base_url=FRONTEND, cookies=op.cookies, timeout=15, trust_env=False)
check("Quyết toán thiếu Origin -> 403", no_origin.post(path, headers={"Idempotency-Key": str(uuid4())}).status_code == 403)
check("Quyết toán thiếu Idempotency-Key -> 400", op.post(path).status_code == 400)
check("Lịch sử với batch_id sai định dạng -> 400", op.get("/api/operator/settlement/attempts", params={"batch_id": "x"}).status_code == 400)
check("Khách hàng không xem được báo cáo bù trừ", alice.get("/api/clearing").status_code == 403)

# 4. Thiếu nguồn: 409 kèm thiếu hụt của A, kỳ vẫn CLEARED, không ghi sổ, lần thử được lưu kèm người thao tác.
entries_before = len(op.get("/api/operator/settlement/entries", params={"limit": 100}).json())
key = str(uuid4())
r = settle(batch["id"], key)
detail = r.json()["detail"]
check("Thiếu nguồn -> 409 SETTLEMENT_FUNDS_UNAVAILABLE", r.status_code == 409 and detail["code"] == "SETTLEMENT_FUNDS_UNAVAILABLE", detail)
check(
    "Thiếu hụt đúng của BANK_A",
    detail["shortfalls"] == [{"bank": "BANK_A", "required": NET, "available": paid_a, "shortfall": NET - paid_a}],
    detail["shortfalls"],
)
check(
    "Kỳ vẫn CLEARED, sổ và số dư không đổi",
    op.get(f"/api/operator/clearing/batches/{batch['id']}").json()["state"] == "CLEARED"
    and balances() == start
    and len(op.get("/api/operator/settlement/entries", params={"limit": 100}).json()) == entries_before,
)
head = queue()
check(
    "Kỳ đứng đầu hàng đợi, lần thử gần nhất REJECTED bởi operator",
    head["batches"][0]["id"] == batch["id"]
    and head["head_last_attempt"]["outcome"] == "REJECTED"
    and head["head_last_attempt"]["actor"] == "operator:operator",
    head["head_last_attempt"],
)
ops_a = login(BANK_A, "ops")
report = ops_a.get("/api/clearing", params={"batch_id": batch["id"]}).json()["batch"]
check("Ngân hàng A thấy kỳ chưa quyết toán", report["state"] == "CLEARED" and report["settlement_reference"] is None, report["state"])

# 5. FIFO: kỳ sau không vượt kỳ đang thiếu nguồn.
TX3 = 5000 + stamp
t3 = wait_final(bob, send(bob, "BANK_A", "0967231469", "NGUYEN DINH DAT", TX3, MEMO)["id"])
check("TX3 Bình → An ACCEPTED", t3["payment_status"] == "ACCEPTED")
r = cutoff()
check("Chốt kỳ thứ hai", r.status_code == 200, r.text[:200])
second = r.json()
r = settle(second["id"])
check(
    "Kỳ sau bị chặn -> 409 SETTLEMENT_ORDER_BLOCKED, chỉ ra kỳ đầu",
    r.status_code == 409 and r.json()["detail"]["code"] == "SETTLEMENT_ORDER_BLOCKED" and r.json()["detail"]["blocking_batch"]["id"] == batch["id"],
    r.text[:300],
)
check("Bị chặn không ghi lần thử cho kỳ sau", attempts(second["id"]) == [])

# 6. Nạp chưa đủ rồi thử lại cùng khóa: lỗi không được lưu để phát lại nên chạy lại, thiếu hụt còn 1.
fund("BANK_A", NET - paid_a - 1)
r = settle(batch["id"], key)
check("Nạp thiếu 1 đồng -> vẫn 409, thiếu hụt 1", r.status_code == 409 and r.json()["detail"]["shortfalls"][0]["shortfall"] == 1, r.text[:300])
check("Hai lần thử REJECTED được lưu", [a["outcome"] for a in attempts(batch["id"])] == ["REJECTED", "REJECTED"])

# 7. Đủ nguồn: quyết toán; phát lại cùng khóa, khóa mới đều không ghi sổ lần hai.
fund("BANK_A", 1)
r = settle(batch["id"], key)
check("Đủ nguồn -> SETTLED_LOCAL", r.status_code == 200 and r.json()["state"] == "SETTLED_LOCAL", r.text[:300])
replay = settle(batch["id"], key)
check("Cùng khóa -> phát lại kèm Idempotent-Replayed", replay.json() == r.json() and replay.headers.get("idempotent-replayed") == "true")
check("Khóa mới -> vẫn SETTLED_LOCAL", settle(batch["id"]).json()["state"] == "SETTLED_LOCAL")
entries = batch_entries(batch["id"])
check("Sổ có đúng 2 bút toán A -NET, B +NET", sorted((e["bank"], e["amount"]) for e in entries) == [("BANK_A", -NET), ("BANK_B", NET)], entries)
after = balances()
check("Số dư quyết toán: A về 0, B tăng NET", after["BANK_A"] == 0 and after["BANK_B"] == start.get("BANK_B", 0) + NET, after)
check(
    "Lịch sử: 1 SETTLED + 2 REJECTED, cùng operator",
    [a["outcome"] for a in attempts(batch["id"])] == ["SETTLED", "REJECTED", "REJECTED"]
    and {a["actor"] for a in attempts(batch["id"])} == {"operator:operator"},
)
check("Payment TX1 -> SETTLED_LOCAL", op.get(f"/api/operator/clearing/payments/{id1}").json()["settlement_state"] == "SETTLED_LOCAL")
report = ops_a.get("/api/clearing", params={"batch_id": batch["id"]}).json()["batch"]
check(
    "Ngân hàng A thấy kỳ đã quyết toán kèm tham chiếu",
    report["state"] == "SETTLED_LOCAL" and report["settlement_reference"] == "batch:" + batch["id"],
    report["settlement_reference"],
)
check("Quyết toán không đổi số dư khách hàng", (account(alice)[0], account(bob)[0]) == (a1 + TX3, b1 - TX3))

# 8. Worker tự động (opt-in, 2 bản): quyết toán kỳ hai; kỳ ba thiếu nguồn chỉ ghi một lần thử dù nhiều chu kỳ.
TX4 = 200000 + stamp
t4 = wait_final(alice, send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", TX4, MEMO)["id"])
check("TX4 An → Bình ACCEPTED", t4["payment_status"] == "ACCEPTED")
r = cutoff()
check("Chốt kỳ thứ ba", r.status_code == 200, r.text[:200])
third = r.json()
scale("settlement-autosettle", 2)
deadline = time.monotonic() + 120
while time.monotonic() < deadline and not attempts(third["id"]):
    time.sleep(3)
second_attempts, third_attempts = attempts(second["id"]), attempts(third["id"])
check(
    "Worker quyết toán kỳ hai (AUTO)",
    [(a["outcome"], a["trigger"], a["actor"]) for a in second_attempts] == [("SETTLED", "AUTO", "settlement.auto-settle-worker")],
    second_attempts,
)
check("Worker dừng ở kỳ ba thiếu nguồn", third_attempts and third_attempts[0]["reason"] == "SETTLEMENT_FUNDS_UNAVAILABLE", third_attempts)
time.sleep(75)
check("Hai chu kỳ sau, 2 bản worker vẫn chỉ ghi 1 lần thử", len(attempts(third["id"])) == 1, len(attempts(third["id"])))
shortfall = attempts(third["id"])[0]["shortfalls"][0]["shortfall"]
fund("BANK_A", shortfall)
deadline = time.monotonic() + 90
while time.monotonic() < deadline and op.get(f"/api/operator/clearing/batches/{third['id']}").json()["state"] != "SETTLED_LOCAL":
    time.sleep(3)
check("Nạp đủ -> worker quyết toán kỳ ba", op.get(f"/api/operator/clearing/batches/{third['id']}").json()["state"] == "SETTLED_LOCAL")
check(
    "Kỳ ba: 1 SETTLED AUTO + 1 REJECTED", [(a["outcome"], a["trigger"]) for a in attempts(third["id"])] == [("SETTLED", "AUTO"), ("REJECTED", "AUTO")]
)
check("Hàng đợi trống", queue()["size"] == 0)
summary = op.get("/api/operator/settlement/reconciliation").json()
check("Đối soát sổ cân bằng sau toàn bộ kịch bản", summary["balanced"] and summary["checked_attempts"] >= 5, summary)

# 9. Trả cụm về cấu hình mặc định: worker quyết toán opt-in tắt, chốt tự động bật lại.
scale("settlement-autosettle", 0)
scale("settlement-cutoff", 2)
print("E2E_FLOW4=PASS")
