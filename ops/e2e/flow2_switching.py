import time
from uuid import uuid4

from harness import (
    BANK_A,
    BANK_B,
    account,
    bank_compose,
    check,
    kube,
    login,
    operator,
    scale,
    send,
    set_participant_status,
    transfer,
    wait_final,
)

# Luồng 2 trên k3s: khách hàng gửi lệnh có OTP tại ngân hàng A/B, NAPAS chuyển mạch, ngân hàng nhận ghi có,
# ngân hàng gửi chỉ trừ sổ khi đọc status ký ACCEPTED. Gồm các nhánh từ chối, ngân hàng nhận sập và gateway ngừng.
MEMO = "E2E luồng 2"


def pause_switching_worker() -> None:
    # KEDA sẽ tự kéo worker lên khi có backlog; tạm khóa ở 0 bản để lệnh chờ trong outbox.
    kube("annotate", "scaledobject", "switching-worker", "autoscaling.keda.sh/paused-replicas=0", "--overwrite")
    scale("switching-worker", 0)


def resume_switching_worker() -> None:
    kube("annotate", "scaledobject", "switching-worker", "autoscaling.keda.sh/paused-replicas-")
    scale("switching-worker", 1)


alice, bob = login(BANK_A, "0967231469"), login(BANK_B, "0867226364")
a0, b0 = account(alice)[0], account(bob)[0]

# 1. Thành công A -> B: giữ chỗ trước kết quả, trừ sổ sau ACCEPTED, B ghi có.
t = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", 150000, MEMO)
check("A->B nhận tại gateway", t["status"] == "RECEIVED", t["status"])
check("A giữ chỗ trước kết quả", account(alice)[1] >= 150000, account(alice))
t = wait_final(alice, t["id"])
check(
    "A->B ACCEPTED, A trừ sổ, hết giữ chỗ",
    t["payment_status"] == "ACCEPTED" and account(alice) == (a0 - 150000, 0),
    (t["payment_status"], account(alice)),
)
check("B được ghi có trên sổ riêng", account(bob)[0] == b0 + 150000, account(bob))
incoming = bob.get("/api/incoming").json()[0]
check("B thấy tiền đến từ NGUYEN DINH DAT", incoming["debtor_name"] == "NGUYEN DINH DAT" and incoming["amount"] == 150000, incoming)

# 2. Thành công B -> A.
t = wait_final(bob, send(bob, "BANK_A", "0967231469", "NGUYEN DINH DAT", 40000, MEMO)["id"])
check(
    "B->A ACCEPTED",
    t["payment_status"] == "ACCEPTED" and account(alice)[0] == a0 - 110000 and account(bob) == (b0 + 110000, 0),
    (account(alice), account(bob)),
)

# 3. Tài khoản nhận không tồn tại: ngân hàng nhận từ chối, A giải phóng giữ chỗ.
t = wait_final(alice, send(alice, "BANK_B", "999999", "Không tồn tại", 1000, MEMO)["id"])
check(
    "Tài khoản nhận sai -> REJECTED, A không bị trừ",
    t["payment_status"] == "REJECTED" and account(alice) == (a0 - 110000, 0),
    (t["payment_status"], account(alice)),
)

# 4. B bị đình chỉ sau khi gateway đã nhận lệnh: REJECTED cuối, không gọi B.
pause_switching_worker()
t = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", 2000, MEMO)
set_participant_status("BANK_B", "SUSPENDED")
resume_switching_worker()
t = wait_final(alice, t["id"])
check(
    "Bên nhận SUSPENDED sau tiếp nhận -> REJECTED, A giải phóng",
    t["payment_status"] == "REJECTED" and account(alice) == (a0 - 110000, 0),
    (t["payment_status"], account(alice)),
)
check("B không bị ghi có", account(bob)[0] == b0 + 110000, account(bob))
set_participant_status("BANK_B", "ACTIVE")

# 5. Hệ thống B sập: switching UNKNOWN, worker retry cùng payment, B khởi động lại thì hoàn tất.
bank_compose("b", "stop", "bank")
t = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", 3000, MEMO)
time.sleep(6)
row = transfer(alice, t["id"])
check(
    "B sập: A vẫn giữ tiền, chưa có kết quả cuối",
    row["payment_status"] is None and account(alice)[1] == 3000,
    (row["payment_status"], account(alice)),
)
bank_compose("b", "start", "bank")
t = wait_final(alice, t["id"], timeout=90)
check(
    "B lên lại: retry cùng payment -> ACCEPTED",
    t["payment_status"] == "ACCEPTED" and account(alice) == (a0 - 113000, 0),
    (t["payment_status"], account(alice)),
)
check("B ghi có đúng một lần", account(bob)[0] == b0 + 113000, account(bob))

# 6. Vận hành NAPAS thấy các lệnh và lý do từ chối.
op = operator()
states = [(p["source_bank"], p["destination_bank"], p["amount"], p["processing_state"], p["reason"]) for p in op.get("/api/operator/payments").json()]
check("Lý do RECEIVER_NOT_ACTIVE ghi nhận tại NAPAS", any(s[4] == "RECEIVER_NOT_ACTIVE" for s in states))

# 7. Idempotency-Key qua proxy operator: cùng khóa phát lại đúng kết quả, khóa mới đi qua lớp chống trùng nghiệp vụ, thiếu khóa -> 400.
receipt = transfer(alice, t["id"])["receipt_id"]
body = {"receipt_id": receipt, "local_demo_authorized": True}
missing = op.post("/api/operator/payments", json=body)
check("Xử lý lệnh thiếu Idempotency-Key -> 400", missing.status_code == 400, missing.status_code)
key = {"Idempotency-Key": str(uuid4())}
first = op.post("/api/operator/payments", json=body, headers=key)
replay = op.post("/api/operator/payments", json=body, headers=key)
check(
    "Cùng khóa -> phát lại đúng kết quả + Idempotent-Replayed",
    first.status_code == 200 and replay.json() == first.json() and replay.headers.get("idempotent-replayed") == "true",
    (first.status_code, replay.headers.get("idempotent-replayed")),
)
other = op.post("/api/operator/payments", json=body, headers={"Idempotency-Key": str(uuid4())})
check("Khóa mới cùng receipt -> cùng payment (lớp nghiệp vụ)", other.json()["id"] == first.json()["id"])
reused = op.post("/api/operator/payments", json={**body, "receipt_id": str(uuid4())}, headers=key)
check(
    "Cùng khóa, receipt khác -> 422 IDEMPOTENCY_KEY_REUSED",
    reused.status_code == 422 and "IDEMPOTENCY_KEY_REUSED" in reused.text,
    reused.text[:200],
)
check("B không bị ghi có thêm", account(bob)[0] == b0 + 113000, account(bob))

# 8. Gateway không phản hồi khi A gửi: A giữ tiền UNKNOWN; bộ đối soát gửi lại cùng bytes/Idempotency-Key, NAPAS tiếp nhận đúng một lệnh.
scale("gateway", 0)
t = send(alice, "BANK_B", "0867226364", "NGUYEN DINH DAT", 4000, MEMO)
check(
    "Gateway ngừng: lệnh UNKNOWN, chưa có receipt, giữ tiền",
    t["status"] == "UNKNOWN" and t["receipt_id"] is None and account(alice)[1] == 4000,
    (t["status"], account(alice)),
)
scale("gateway", 3)
t = wait_final(alice, t["id"], timeout=120)
check(
    "Gửi lại cùng khóa -> RECEIVED rồi ACCEPTED, trừ sổ một lần",
    t["payment_status"] == "ACCEPTED" and account(alice) == (a0 - 117000, 0),
    (t["payment_status"], account(alice)),
)
check("B ghi có đúng một lần", account(bob)[0] == b0 + 117000, account(bob))
count = sum(1 for p in op.get("/api/operator/payments", params={"limit": 100}).json() if p["message_id"] == t["message_id"])
check("NAPAS chỉ có một payment cho MsgId này", count == 1, count)
print("E2E_FLOW2=PASS")
