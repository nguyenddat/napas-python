import argparse
import json
import math
import random
import sys
import threading
import time
from collections import Counter
from pathlib import Path

from customer_load import (
    BANKS,
    HOT_BANK,
    HOT_NUMBER,
    Customer,
    HpaSampler,
    Recorder,
    accounts_snapshot,
    latency_summary,
    ledger_checks,
    nginx_log,
    now_iso,
    prepare_customers,
    regular_number,
    run_customers,
    status_counts,
    wait_cleared,
    wait_settled,
)

# Thực nghiệm S1 (giờ cao điểm): khách hàng giả của năm ngân hàng chuyển tiền qua NAPAS, số người hoạt động tăng dần theo bậc,
# đầu pha giữ tải mọi khách hàng gửi gần cùng lúc (một nhóm cùng chuyển vào một tài khoản quỹ), một khách hàng bấm gửi
# liên tiếp khi số dư chỉ đủ vài lệnh. Lấy mẫu HPA/KEDA suốt quá trình, sau đó đối soát sổ ngân hàng, NAPAS và kỳ bù trừ.
parser = argparse.ArgumentParser()
parser.add_argument("--per-bank", type=int, default=100, help="Số khách hàng giả mỗi ngân hàng")
parser.add_argument("--stages", type=int, default=5, help="Số bậc tăng tải")
parser.add_argument("--stage-seconds", type=int, default=60)
parser.add_argument("--hold-seconds", type=int, default=180, help="Thời gian giữ tải tối đa sau đợt gửi đồng loạt")
parser.add_argument("--hot", type=int, default=50, help="Số khách hàng cùng chuyển vào tài khoản quỹ")
parser.add_argument("--burst", type=int, default=20, help="Số lệnh gửi liên tiếp của khách hàng có số dư hạn chế")
parser.add_argument("--think", type=float, nargs=2, default=(0.5, 1.5), help="Thời gian nghỉ giữa hai lệnh của một khách hàng (giây)")
parser.add_argument("--cooldown", type=int, default=900, help="Chờ tối đa để HPA thu hẹp về mức tối thiểu (giây)")
parser.add_argument("--out", default="/tmp/napas-e2e")
args = parser.parse_args()

RUN = time.strftime("%m%d%H%M")
TAG = f"TN-S1-{RUN}"
BURST_NUMBER, BURST_BALANCE, BURST_AMOUNT = f"TNX{RUN}", 350_000, 100_000
HOT_AMOUNT = 100_000
out = Path(args.out) / TAG
out.mkdir(parents=True, exist_ok=True)
print(f"{now_iso()} bắt đầu {TAG}, nhật ký tại {out}", flush=True)

# 1. Chuẩn bị khách hàng giả bằng chức năng thêm khách hàng của ngân hàng demo; chụp số dư trước khi chạy.
numbers = prepare_customers(args.per_bank, burst=("BANK_A", BURST_NUMBER, BURST_BALANCE))
before = accounts_snapshot()
since = now_iso()

# 2. Lấy mẫu HPA/KEDA mỗi 10 giây, có 30 giây nền trước khi tải.
sampler = HpaSampler(out / "hpa.csv")
sampler.start()
time.sleep(30)

# 3. Lịch tải: khách hàng xen kẽ năm ngân hàng, mỗi bậc kích hoạt thêm một phần; hết bậc cuối là đợt gửi đồng loạt.
recorder = Recorder()
order = [(bank, numbers[bank][i]) for i in range(args.per_bank) for bank in BANKS]
customers = [Customer(bank, number, recorder) for bank, number in order]
per_stage = math.ceil(len(customers) / args.stages)
t0 = time.time() + 5
wave_at = t0 + args.stages * args.stage_seconds
fire_at = wave_at + 15
stop_at = fire_at + args.hold_seconds
senders = [bank for bank in BANKS if bank != HOT_BANK]
hot_users = set()
for i, (bank, number) in enumerate(order):
    if bank != HOT_BANK and len(hot_users) < args.hot and sum(1 for b, _ in hot_users if b == bank) < math.ceil(args.hot / len(senders)):
        hot_users.add((bank, number))
waved: set[tuple[str, str]] = set()
marks = {"t0": t0, "wave_at": wave_at, "fire_at": fire_at, "stop_at": stop_at}


def random_target(customer: Customer, kind: str) -> tuple[str, str, int, str]:
    bank = random.choice([b for b in BANKS if b != customer.bank])
    return bank, regular_number(bank, random.randint(1, args.per_bank)), random.randint(10, 100) * 1000, kind


def plan(index: int):
    start = t0 + (index // per_stage) * args.stage_seconds + (index % per_stage) * 10 / per_stage

    def pick(customer: Customer):
        key = (customer.bank, customer.number)
        if key not in waved and time.time() >= wave_at:
            # 3.1. Đợt đồng loạt: mọi khách hàng chờ tới cùng thời điểm rồi gửi; nhóm quỹ cùng chuyển vào một tài khoản.
            time.sleep(max(0, fire_at - time.time()))
            waved.add(key)
            if key in hot_users:
                return HOT_BANK, HOT_NUMBER, HOT_AMOUNT, "quy"
            return random_target(customer, "dong-loat")
        return random_target(customer, "thuong")

    return start, pick


def burst() -> None:
    # 3.2. Khách hàng có số dư 350.000 VND gửi liên tiếp 20 lệnh 100.000 VND (OTP + xác nhận, không nghỉ).
    customer = Customer("BANK_A", BURST_NUMBER, recorder)
    time.sleep(max(0, fire_at - time.time()))
    if not customer.login():
        return
    target = regular_number("BANK_B", 1)
    name = customer.lookup("BANK_B", target)
    for _ in range(args.burst):
        customer.transfer("BANK_B", target, BURST_AMOUNT, f"{TAG} don-dap", name=name)


print(f"{now_iso()} tải: {len(customers)} khách hàng, {args.stages} bậc x {args.stage_seconds}s, đồng loạt lúc +{fire_at - t0:.0f}s", flush=True)
threads = run_customers(customers, plan, stop_at, tuple(args.think), TAG)
burst_thread = threading.Thread(target=burst, daemon=True)
burst_thread.start()
while any(t.is_alive() for t in threads):
    time.sleep(15)
    created = [e for e in recorder.events if e["kind"] == "created"]
    print(f"{now_iso()} +{time.time() - t0:.0f}s đã tạo {len(created)} lệnh; mẫu HPA: {sampler.rows[-1] if sampler.rows else '-'}", flush=True)
burst_thread.join()
load_end = time.time()
marks["load_end"] = load_end

# 4. Lấy access log nginx ngay sau tải (trước khi HPA thu hẹp pod nginx) và lưu nhật ký sự kiện phía khách hàng.
requests = nginx_log(int(load_end - t0) + 90)
(out / "nginx.jsonl").write_text("\n".join(json.dumps(r) for r in requests) + "\n", encoding="utf-8")
recorder.save(out / "events.jsonl")

# 5. Chờ mọi lệnh có kết quả cuối và các lệnh ACCEPTED được worker chốt phiên đưa vào kỳ bù trừ; chụp số dư sau.
left = wait_settled(TAG)
data = wait_cleared(TAG, since)
after = accounts_snapshot()
(out / "ledger.json").write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")

# 6. Kiểm tra bất biến sổ và các tình huống riêng.
checks = ledger_checks(data, before, after)
events = recorder.events
created = [e for e in events if e["kind"] == "created"]
sent = data["sent"]
hot_credits = [c for c in data["credits"] if c["destination_number"] == HOT_NUMBER and c["status"] == "ACCEPTED"]
hot_sent = [s for s in sent if s["destination_number"] == HOT_NUMBER]
burst_rows = [s for s in sent if s["source_number"] == BURST_NUMBER]
burst_events = [e for e in events if e["user"] == BURST_NUMBER and e["kind"] in ("otp", "confirm")]
burst_refused = [e for e in burst_events if e["status"] == 409]
burst_after = after[f"BANK_A:{BURST_NUMBER}"]
hot_key = f"{HOT_BANK}:{HOT_NUMBER}"
checks += [
    (
        "Tài khoản quỹ: mỗi lệnh ACCEPTED gửi tới được ghi có đúng một lần",
        len(hot_credits) == sum(1 for s in hot_sent if s["outcome"] == "ACCEPTED")
        and after[hot_key]["balance"] - before.get(hot_key, {"balance": 0})["balance"] == sum(c["amount"] for c in hot_credits),
        f"{len(hot_sent)} lệnh gửi, {len(hot_credits)} lần ghi có, {sum(c['amount'] for c in hot_credits):,} VND",
    ),
    (
        "Gửi dồn dập: chỉ lệnh đủ số dư khả dụng được giữ tiền",
        len(burst_rows) == BURST_BALANCE // BURST_AMOUNT,
        f"{len(burst_rows)} lệnh được tạo, {len(burst_refused)} lần bị từ chối 409",
    ),
    (
        "Gửi dồn dập: số dư cuối = số dư đầu − lệnh ACCEPTED, không âm",
        burst_after["balance"] == BURST_BALANCE - sum(s["amount"] for s in burst_rows if s["outcome"] == "ACCEPTED") and burst_after["balance"] >= 0,
        f"{burst_after['balance']:,} VND",
    ),
]

# 7. Số liệu: thông lượng, độ trễ, mã trạng thái, số bản sao tối đa.
window = [e for e in created if t0 <= e["t"] <= load_end]
per_second = Counter(int(e["t"]) for e in window)
peak60 = max((sum(per_second.get(s + k, 0) for k in range(60)) for s in per_second), default=0) / 60
messages = [r for r in requests if r["uri"] == "/v1/gateway/message"]
ingress = Counter(r["time"] for r in requests)
summary = {
    "tag": TAG,
    "started": since,
    "marks": {k: time.strftime("%H:%M:%S", time.localtime(v)) for k, v in marks.items()},
    "customers": len(customers) + 1,
    "created": len(created),
    "accepted": sum(1 for s in sent if s["outcome"] == "ACCEPTED"),
    "rejected": sum(1 for s in sent if s["outcome"] == "REJECTED" or s["status"] == "REJECTED"),
    "submit_status": dict(Counter(e["submit_status"] for e in created)),
    "throughput_avg_per_s": round(len(window) / (load_end - t0), 1),
    "throughput_peak60_per_s": round(peak60, 1),
    "napas_requests": len(requests),
    "napas_peak_req_per_s": max(ingress.values(), default=0),
    "napas_message_status": dict(Counter(r["status"] for r in messages)),
    "napas_status_all": dict(Counter(r["status"] for r in requests)),
    "bank_status": {k: status_counts(events, k) for k in ("login", "lookup", "otp", "confirm")},
    "confirm_p50_ms": None,
    "unfinished_after_wait": left,
    "batches": [(b["business_date"], b["cycle_number"], b["cutoff_trigger"], b["transaction_count"]) for b in data["batches"]],
    **latency_summary(data),
}
confirm_ms = sorted(e["ms"] for e in events if e["kind"] == "confirm" and e["status"] == 200)
if confirm_ms:
    summary["confirm_p50_ms"] = confirm_ms[len(confirm_ms) // 2]
    summary["confirm_p95_ms"] = confirm_ms[int(len(confirm_ms) * 0.95)]
for label, ok, detail in checks:
    print(("PASS " if ok else "FAIL ") + label, detail, flush=True)

# 8. Tiếp tục lấy mẫu tới khi HPA thu hẹp về mức tối thiểu (ổn định 300 giây, giảm tối đa 50%/phút).
deadline = time.monotonic() + args.cooldown
while time.monotonic() < deadline and not sampler.at_minimum():
    time.sleep(20)
time.sleep(20)
sampler.stop.set()
sampler.join()
summary["max_replicas"] = sampler.max_replicas()
summary["nodes"] = sorted({r["nodes"] for r in sampler.rows})
summary["checks"] = [{"check": label, "pass": ok, "detail": detail} for label, ok, detail in checks]
summary["finished"] = now_iso()
(out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in summary.items() if k != "checks"}, ensure_ascii=False, indent=2), flush=True)
passed = all(ok for _, ok, _ in checks)
print("E2E_PEAK_LOAD=" + ("PASS" if passed else "FAIL"), flush=True)
sys.exit(0 if passed else 1)
