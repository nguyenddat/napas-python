import argparse
import json
import random
import subprocess
import sys
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from customer_load import (
    BANKS,
    Customer,
    Recorder,
    accounts_snapshot,
    latency_summary,
    ledger_checks,
    napas_query,
    nginx_log,
    now_iso,
    prepare_customers,
    regular_number,
    run_customers,
    status_counts,
    wait_cleared,
    wait_settled,
)
from harness import KUBECTL

# Thực nghiệm S2: đang có khách hàng chuyển tiền thì dừng đột ngột pod PostgreSQL đang là primary của NAPAS.
# Ghi lại pod primary trước/sau, thời gian không ghi được, mã lỗi trả về ngân hàng; sau đó đối soát sổ như S1
# và xác nhận cụm CloudNativePG trở lại đủ 3 instance.
parser = argparse.ArgumentParser()
parser.add_argument("--per-bank", type=int, default=30, help="Số khách hàng hoạt động mỗi ngân hàng")
parser.add_argument("--before", type=int, default=60, help="Số giây chạy tải trước khi dừng primary")
parser.add_argument("--after", type=int, default=150, help="Số giây chạy tải sau khi dừng primary")
parser.add_argument("--think", type=float, nargs=2, default=(0.5, 1.5))
parser.add_argument("--out", default="/tmp/napas-e2e")
args = parser.parse_args()

TAG = "TN-S2-" + time.strftime("%m%d%H%M")
out = Path(args.out) / TAG
out.mkdir(parents=True, exist_ok=True)
console = (out / "terminal.txt").open("w", encoding="utf-8")


def shell(*command: str) -> str:
    # Chạy và ghi nguyên văn lệnh kubectl cùng kết quả để làm bằng chứng.
    shown = "kubectl -n napas " + " ".join(command)
    result = subprocess.run(KUBECTL + list(command), text=True, capture_output=True)
    text = f"$ {shown}   # {time.strftime('%H:%M:%S')}\n{result.stdout}{result.stderr}"
    console.write(text + "\n")
    console.flush()
    print(text, flush=True)
    return result.stdout


def cluster() -> dict:
    data = json.loads(subprocess.check_output(KUBECTL + ["get", "cluster", "napas-db", "-o", "json"], text=True))
    return data["status"]


def roles() -> dict[str, tuple[str, bool]]:
    data = json.loads(subprocess.check_output(KUBECTL + ["get", "pods", "-l", "cnpg.io/cluster=napas-db", "-o", "json"], text=True))
    result = {}
    for pod in data["items"]:
        ready = any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))
        result[pod["metadata"]["name"]] = (pod["metadata"]["labels"].get("cnpg.io/instanceRole", "-"), ready)
    return result


print(f"{now_iso()} bắt đầu {TAG}, nhật ký tại {out}", flush=True)
# 1. Khách hàng giả (dùng lại tài khoản S1 nếu đã có) và số dư trước khi chạy; kiểm tra cụm CSDL đủ 3 instance.
numbers = prepare_customers(args.per_bank)
before = accounts_snapshot()
since = now_iso()
status = cluster()
if status.get("readyInstances") != 3:
    sys.exit(f"Cụm CSDL chưa khỏe: {status.get('phase')}, {status.get('readyInstances')}/3")

# 2. Chạy tải đều (không tăng bậc); mọi khách hàng bắt đầu trong 10 giây đầu.
recorder = Recorder()
order = [(bank, numbers[bank][i]) for i in range(args.per_bank) for bank in BANKS]
customers = [Customer(bank, number, recorder) for bank, number in order]
t0 = time.time() + 5
kill_at = t0 + args.before
stop_at = kill_at + args.after


def plan(index: int):
    def pick(customer: Customer):
        bank = random.choice([b for b in BANKS if b != customer.bank])
        return bank, regular_number(bank, random.randint(1, args.per_bank)), random.randint(10, 100) * 1000, "thuong"

    return t0 + index * 10 / len(customers), pick


threads = run_customers(customers, plan, stop_at, tuple(args.think), TAG)

# 3. Theo dõi vai trò từng pod mỗi giây trong suốt sự cố.
timeline: list[dict] = []
watching = threading.Event()


def watch() -> None:
    while not watching.is_set():
        try:
            timeline.append({"t": time.time(), "primary": cluster().get("currentPrimary"), "roles": roles()})
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            timeline.append({"t": time.time(), "error": True})
        time.sleep(1)


time.sleep(max(0, kill_at - 20 - time.time()))
watcher = threading.Thread(target=watch, daemon=True)
watcher.start()

# 4. Xác định primary hiện tại rồi xóa cưỡng bức pod đó (không chờ dừng êm).
time.sleep(max(0, kill_at - time.time()))
shell("get", "cluster", "napas-db")
shell("get", "pods", "-l", "cnpg.io/cluster=napas-db", "-L", "cnpg.io/instanceRole")
old_primary = cluster()["currentPrimary"]
killed_at = time.time()
shell("delete", "pod", old_primary, "--force", "--grace-period=0")

# 5. Chờ primary mới và pod cũ quay lại làm standby.
promoted_at = rejoined_at = None
new_primary = None
deadline = time.monotonic() + 600
while time.monotonic() < deadline and not rejoined_at:
    time.sleep(1)
    state = timeline[-1] if timeline else {}
    pods = state.get("roles", {})
    if not promoted_at and state.get("primary") not in (None, old_primary) and any(r == ("primary", True) for r in pods.values()):
        promoted_at, new_primary = state["t"], state["primary"]
        shell("get", "pods", "-l", "cnpg.io/cluster=napas-db", "-L", "cnpg.io/instanceRole")
    if promoted_at and pods.get(old_primary) == ("replica", True):
        rejoined_at = state["t"]
for thread in threads:
    thread.join()
load_end = time.time()
watching.set()
shell("get", "cluster", "napas-db")
shell("get", "pods", "-l", "cnpg.io/cluster=napas-db", "-L", "cnpg.io/instanceRole")
replication = shell(
    "exec",
    new_primary or cluster()["currentPrimary"],
    "-c",
    "postgres",
    "--",
    "psql",
    "-Atc",
    "select application_name, state, sync_state from pg_stat_replication order by 1",
)

# 6. Access log nginx quanh sự cố: mã trả về cho ngân hàng và khoảng không ghi được.
requests = nginx_log(int(load_end - t0) + 90)
(out / "nginx.jsonl").write_text("\n".join(json.dumps(r) for r in requests) + "\n", encoding="utf-8")
recorder.save(out / "events.jsonl")
(out / "timeline.json").write_text(json.dumps(timeline), encoding="utf-8")
kill_second = datetime.fromtimestamp(int(killed_at)).astimezone()
messages = sorted((datetime.fromisoformat(r["time"]), r["status"]) for r in requests if r["uri"] == "/v1/gateway/message")
window = [(t, s) for t, s in messages if t >= kill_second]
errors = [(t, s) for t, s in window if s >= 500]
first_error = errors[0][0] if errors else None
last_error = errors[-1][0] if errors else None
recovered = next((t for t, s in window if last_error and t > last_error and s == 201), None)
created = [e for e in recorder.events if e["kind"] == "created"]
unknown = [e for e in created if e["submit_status"] == "UNKNOWN"]
unknown_times = [e["t"] for e in unknown]

# 7. Chờ mọi lệnh có kết quả cuối (ngân hàng tự gửi lại lệnh UNKNOWN cùng Idempotency-Key), vào kỳ bù trừ, rồi đối soát.
left = wait_settled(TAG)
data = wait_cleared(TAG, since)
after = accounts_snapshot()
(out / "ledger.json").write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")
checks = ledger_checks(data, before, after)
sent_messages = {s["message_id"] for s in data["sent"]}
receipts = napas_query(
    "SELECT r.message_id, (SELECT count(*) FROM switch_payments p WHERE p.receipt_id=r.id) payments FROM ingress_receipts r "
    f"WHERE r.received_at >= '{since}'::timestamptz AND r.claimed_participant_id LIKE 'BANK_%'"
)
orphans = [r for r in receipts if r["message_id"] not in sent_messages or r["payments"] != 1]
unknown_ids = {e["transfer_id"] for e in unknown}
resolved = [s for s in data["sent"] if s["id"] in unknown_ids and s["receipt_id"] and s["outcome"]]
final = cluster()
checks += [
    ("Failover tự động: có primary mới khác pod bị dừng", bool(new_primary) and new_primary != old_primary, f"{old_primary} -> {new_primary}"),
    ("Pod primary cũ quay lại làm standby", bool(rejoined_at), f"sau {rejoined_at - killed_at:.0f}s" if rejoined_at else "chưa"),
    (
        "Lỗi trong lúc chuyển đổi là từ chối rõ ràng (5xx), không có biên nhận nửa vời",
        not orphans,
        f"{len(receipts)} biên nhận trong cửa sổ, {len(orphans)} không khớp lệnh/payment",
    ),
    (
        "Lệnh UNKNOWN được ngân hàng gửi lại cùng khóa và có đúng một kết quả",
        len(resolved) == len(unknown_ids),
        f"{len(resolved)}/{len(unknown_ids)}",
    ),
    ("Cụm CloudNativePG khỏe lại đủ 3 instance", final.get("readyInstances") == 3, f"{final.get('phase')}, {final.get('readyInstances')}/3"),
]
summary = {
    "tag": TAG,
    "started": since,
    "customers": len(customers),
    "old_primary": old_primary,
    "new_primary": new_primary,
    "killed_at": datetime.fromtimestamp(killed_at).astimezone().isoformat(timespec="milliseconds"),
    "promoted_after_s": round(promoted_at - killed_at, 1) if promoted_at else None,
    "rejoined_after_s": round(rejoined_at - killed_at, 1) if rejoined_at else None,
    "first_error": first_error.isoformat() if first_error else None,
    "last_error": last_error.isoformat() if last_error else None,
    "first_success_after_errors": recovered.isoformat() if recovered else None,
    "write_outage_s": (recovered - first_error).total_seconds() if recovered and first_error else None,
    "message_status_after_kill": dict(Counter(s for _, s in window)),
    "napas_status_all": dict(Counter(r["status"] for r in requests)),
    "napas_status_by_uri_errors": dict(Counter(f"{r['uri']} {r['status']}" for r in requests if r["status"] >= 500)),
    "created": len(created),
    "submit_status": dict(Counter(e["submit_status"] for e in created)),
    "unknown_first": datetime.fromtimestamp(min(unknown_times)).astimezone().isoformat(timespec="milliseconds") if unknown_times else None,
    "unknown_last": datetime.fromtimestamp(max(unknown_times)).astimezone().isoformat(timespec="milliseconds") if unknown_times else None,
    "bank_status": {k: status_counts(recorder.events, k) for k in ("login", "lookup", "otp", "confirm")},
    "accepted": sum(1 for s in data["sent"] if s["outcome"] == "ACCEPTED"),
    "unfinished_after_wait": left,
    "replication": replication.strip().splitlines(),
    "batches": [(b["business_date"], b["cycle_number"], b["cutoff_trigger"], b["transaction_count"]) for b in data["batches"]],
    **latency_summary(data),
    "checks": [{"check": label, "pass": ok, "detail": detail} for label, ok, detail in checks],
    "finished": now_iso(),
}
(out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
for label, ok, detail in checks:
    print(("PASS " if ok else "FAIL ") + label, detail, flush=True)
print(json.dumps({k: v for k, v in summary.items() if k != "checks"}, ensure_ascii=False, indent=2), flush=True)
passed = all(ok for _, ok, _ in checks)
print("E2E_DB_FAILOVER=" + ("PASS" if passed else "FAIL"), flush=True)
sys.exit(0 if passed else 1)
