import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
from harness import BANK_A, BANK_B, FRONTEND, bank_compose, check, login, operator, scale, send, unique_amount, wait_final

# Luồng 3 trên k3s: chốt phiên thủ công/tự động, lệnh chưa có kết quả cuối chuyển kỳ sau,
# bất biến bù trừ đa phương và báo cáo bù trừ cho ngân hàng qua API ký tại gateway.
MEMO = "E2E luồng 3"


def payment_id(op: httpx.Client, amount: int) -> str:
    return next(p["id"] for p in op.get("/api/operator/payments").json() if p["amount"] == amount)


def invariants(batch: dict) -> bool:
    obligations = batch["obligations"].values()
    return (
        sum(o["net"] for o in obligations) == 0
        and sum(o["payable"] for o in obligations) == sum(o["receivable"] for o in obligations) == batch["gross_amount"]
    )


AMOUNT_AB, AMOUNT_BA, AMOUNT_LATE = unique_amount(70000), unique_amount(30000), unique_amount(50000)
op = operator()
before = op.get("/api/operator/clearing/batches").json()
print("Kỳ hiện có:", [(b["business_date"], b["cycle_number"], b["cutoff_trigger"], b["transaction_count"]) for b in before])
check("Kỳ cũ (nếu có) giữ bất biến", all(invariants(b) for b in before), len(before))

# 1. Tạm dừng worker chốt tự động để kiểm tra chốt thủ công không bị tranh kỳ; kiểm tra quyền và hợp đồng.
scale("settlement-cutoff", 0)
anonymous = httpx.Client(base_url=FRONTEND, headers={"Origin": FRONTEND}, timeout=15, trust_env=False)
check(
    "Chốt phiên không có phiên operator -> 401",
    anonymous.post("/api/operator/clearing/batches", headers={"Idempotency-Key": str(uuid4())}).status_code == 401,
)
no_origin = httpx.Client(base_url=FRONTEND, cookies=op.cookies, timeout=15, trust_env=False)
check(
    "Chốt phiên thiếu Origin -> 403",
    no_origin.post("/api/operator/clearing/batches", headers={"Idempotency-Key": str(uuid4())}).status_code == 403,
)
check("Chốt phiên thiếu Idempotency-Key -> 400", op.post("/api/operator/clearing/batches").status_code == 400)

# 2. Hai lệnh ACCEPTED hai chiều.
alice, bob = login(BANK_A, "0967231469"), login(BANK_B, "0867226364")
t1 = wait_final(alice, send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", AMOUNT_AB, MEMO)["id"])
t2 = wait_final(bob, send(bob, "BANK_A", "0967231469", "NGUYEN DINH DAT", AMOUNT_BA, MEMO)["id"])
check("A->B và B->A ACCEPTED", t1["payment_status"] == t2["payment_status"] == "ACCEPTED", (t1["payment_status"], t2["payment_status"]))
id_ab, id_ba = payment_id(op, AMOUNT_AB), payment_id(op, AMOUNT_BA)
state = op.get(f"/api/operator/clearing/payments/{id_ab}")
check(
    "Payment ACCEPTED chưa nhập feed -> 404 (UI hiển thị PENDING)",
    state.status_code == 404 and "CLEARING_ITEM_NOT_FOUND" in state.text,
    state.text[:200],
)

# 3. Ngân hàng B sập: lệnh thứ ba chưa có kết quả cuối tại thời điểm chốt.
bank_compose("b", "stop", "bank")
t3 = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", AMOUNT_LATE, MEMO)
time.sleep(6)
id_late = payment_id(op, AMOUNT_LATE)

# 4. Chốt thủ công: hệ thống gán ngày làm việc/số phiên, lệnh chưa có kết quả cuối chỉ ghi nhận chuyển kỳ sau.
request_id = str(uuid4())
r = op.post("/api/operator/clearing/batches", headers={"Idempotency-Key": request_id})
check("Chốt phiên thủ công thành công", r.status_code in (200, 201), r.text[:300])
batch = r.json()
today = datetime.now(timezone(timedelta(hours=7))).date().isoformat()
print("Kỳ:", batch["business_date"], batch["cycle_number"], batch["transaction_count"], batch["gross_amount"], batch["carry_over"])
check(
    "Trigger MANUAL, ngày làm việc UTC+7",
    batch["cutoff_trigger"] == "MANUAL" and batch["business_date"] == today,
    (batch["cutoff_trigger"], batch["business_date"]),
)
check(
    "Kỳ chứa hai lệnh ACCEPTED, không chứa lệnh chưa kết quả",
    id_ab in batch["payment_ids"] and id_ba in batch["payment_ids"] and id_late not in batch["payment_ids"],
)
pending = batch["carry_over"]["processing"]["count"] + batch["carry_over"]["unknown"]["count"]
pending_amount = batch["carry_over"]["processing"]["amount"] + batch["carry_over"]["unknown"]["amount"]
check("carry_over ghi nhận lệnh PROCESSING/UNKNOWN", pending >= 1 and pending_amount >= AMOUNT_LATE, batch["carry_over"])
check("Bất biến bù trừ đa phương", invariants(batch), batch["obligations"])
check("request_id của kỳ = Idempotency-Key", batch["request_id"] == request_id, batch["request_id"])
retry = op.post("/api/operator/clearing/batches", headers={"Idempotency-Key": request_id})
check(
    "Gửi lại cùng Idempotency-Key trả cùng kỳ, có Idempotent-Replayed",
    retry.json()["id"] == batch["id"] and retry.headers.get("idempotent-replayed") == "true",
    retry.headers.get("idempotent-replayed"),
)
r = op.post("/api/operator/clearing/batches", headers={"Idempotency-Key": str(uuid4())})
check("Không còn lệnh đủ điều kiện -> 409", r.status_code == 409, r.text[:200])
check("Payment đã chốt -> BATCHED", op.get(f"/api/operator/clearing/payments/{id_ab}").json()["settlement_state"] == "BATCHED")

# 5. Báo cáo bù trừ cho vận hành ngân hàng qua API ký tại gateway.
check("Khách hàng không xem được báo cáo bù trừ", alice.get("/api/clearing").status_code == 403)
ops_a = login(BANK_A, "ops")
report = ops_a.get("/api/clearing").json()
listed = next((b for b in report["batches"] if b["id"] == batch["id"]), None)
check(
    "Ops BANK_A thấy kỳ, đúng nghĩa vụ của mình",
    report["participant_id"] == "BANK_A" and listed and listed["obligation"] == batch["obligations"]["BANK_A"],
    listed,
)
check("Báo cáo không lộ vị thế ngân hàng khác", "obligations" not in listed and "positions" not in listed)
detail = ops_a.get("/api/clearing", params={"batch_id": batch["id"]}).json()["batch"]
rows = {t["payment_id"]: t for t in detail["transactions"]}
check(
    "Chi tiết A: lệnh gửi có message_id, lệnh nhận ẩn message_id",
    rows[id_ab]["direction"] == "SENT" and rows[id_ab]["message_id"] and rows[id_ba]["direction"] == "RECEIVED" and rows[id_ba]["message_id"] is None,
)
check("Kỳ không tồn tại -> 404", ops_a.get("/api/clearing", params={"batch_id": str(uuid4())}).status_code == 404)

# 6. B lên lại, lệnh hoàn tất; worker tự động chốt kỳ kế tiếp có lệnh đó.
bank_compose("b", "start", "bank")
t3 = wait_final(alice, t3["id"])
check("Lệnh chuyển kỳ hoàn tất ACCEPTED", t3["payment_status"] == "ACCEPTED", t3["payment_status"])
detail_b = login(BANK_B, "ops").get("/api/clearing", params={"batch_id": batch["id"]}).json()["batch"]
check("Ops BANK_B thấy nghĩa vụ của B", detail_b["obligation"] == batch["obligations"]["BANK_B"])
scale("settlement-cutoff", 2)
deadline, auto = time.monotonic() + 200, None
while time.monotonic() < deadline and auto is None:
    time.sleep(5)
    for b in op.get("/api/operator/clearing/batches").json():
        if b["cutoff_trigger"] == "AUTO" and id_late in op.get(f"/api/operator/clearing/batches/{b['id']}").json().get("payment_ids", []):
            auto = b
check("Worker tự động chốt kỳ chứa lệnh chuyển kỳ", auto is not None, auto and (auto["business_date"], auto["cycle_number"]))
check("Số phiên tăng trong ngày", auto["business_date"] != batch["business_date"] or auto["cycle_number"] > batch["cycle_number"])
check("Kỳ tự động giữ bất biến", invariants(auto))
print("E2E_CLEARING=PASS")
