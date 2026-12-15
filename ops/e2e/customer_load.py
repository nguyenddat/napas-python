import json
import os
import random
import statistics
import subprocess
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
from harness import CUSTOMER_PASSWORD, KUBECTL, bank_compose

# Phần dùng chung của hai kịch bản thực nghiệm tải (peak_load.py, db_failover.py): khách hàng giả của năm ngân hàng demo
# đi đúng đường giao diện (đăng nhập, tra cứu người nhận, OTP, xác nhận), lấy mẫu autoscale và đối soát sổ sau khi chạy.
BANKS = {
    "BANK_A": ("a", os.environ.get("NAPAS_E2E_BANK_A_URL", "http://localhost:38110")),
    "BANK_B": ("b", os.environ.get("NAPAS_E2E_BANK_B_URL", "http://localhost:38120")),
    "BANK_C": ("c", os.environ.get("NAPAS_E2E_BANK_C_URL", "http://localhost:38130")),
    "BANK_D": ("d", os.environ.get("NAPAS_E2E_BANK_D_URL", "http://localhost:38140")),
    "BANK_E": ("e", os.environ.get("NAPAS_E2E_BANK_E_URL", "http://localhost:38150")),
}
# Khách hàng giả TN<A..E><số thứ tự>; tài khoản quỹ nhận dồn ở BANK_C; mật khẩu là mật khẩu demo công khai.
REGULAR_BALANCE = 50_000_000
HOT_BANK, HOT_NUMBER, HOT_NAME = "BANK_C", "TNHOT01", "QUY TU THIEN TN"
ADD_SCRIPT = r"""
import json, sys
from store import add_customer
spec = json.loads(sys.stdin.readline())
password = sys.stdin.readline().rstrip("\r\n")
print(json.dumps({"created": sum(add_customer(c["number"], c["name"], c["number"], c["balance"], password) for c in spec)}))
"""
HPA_FIELDS = ["gateway", "switching", "participants", "keda-hpa-switching-worker", "nginx", "frontend", "settlement"]


def regular_number(bank: str, index: int) -> str:
    return f"TN{BANKS[bank][0].upper()}{index:03d}"


def add_customers(bank: str, spec: list[dict]) -> int:
    # Dùng chức năng thêm khách hàng của chính ngân hàng demo (chỉ thêm, không ghi đè dữ liệu đã có).
    data = json.dumps(spec) + "\n" + CUSTOMER_PASSWORD + "\n"
    out = bank_compose(BANKS[bank][0], "exec", "-T", "bank", "python", "-c", ADD_SCRIPT, input=data, text=True).stdout
    return json.loads(out.strip().splitlines()[-1])["created"]


def prepare_customers(per_bank: int, burst: tuple[str, str, int] | None = None) -> dict[str, list[str]]:
    customers = {}
    for bank in BANKS:
        spec = [
            {"number": regular_number(bank, i), "name": f"KHACH HANG TN {regular_number(bank, i)[2:]}", "balance": REGULAR_BALANCE}
            for i in range(1, per_bank + 1)
        ]
        if bank == HOT_BANK:
            spec.append({"number": HOT_NUMBER, "name": HOT_NAME, "balance": 0})
        if burst and bank == burst[0]:
            spec.append({"number": burst[1], "name": "KHACH HANG GUI DON DAP", "balance": burst[2]})
        created = add_customers(bank, spec)
        customers[bank] = [c["number"] for c in spec[:per_bank]]
        print(f"{bank}: {len(spec)} khách hàng giả, tạo mới {created}", flush=True)
    return customers


def bank_query(bank: str, query: str):
    out = bank_compose(
        BANKS[bank][0],
        "exec",
        "-T",
        "postgres",
        "psql",
        "-U",
        "bank",
        "-d",
        "bank",
        "-Atq",
        "-f",
        "-",
        input=f"SELECT COALESCE(json_agg(t), '[]') FROM ({query}) t;",
        text=True,
    ).stdout
    return json.loads(out.strip() or "[]")


def napas_query(query: str):
    primary = subprocess.check_output(KUBECTL + ["get", "cluster", "napas-db", "-o", "jsonpath={.status.currentPrimary}"], text=True)
    out = subprocess.run(
        KUBECTL + ["exec", "-i", primary, "-c", "postgres", "--", "psql", "-d", "napas", "-Atq", "-f", "-"],
        input=f"SELECT COALESCE(json_agg(t), '[]') FROM ({query}) t;",
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    return json.loads(out.strip() or "[]")


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Recorder:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.lock = threading.Lock()

    def add(self, **event) -> None:
        with self.lock:
            self.events.append({"t": round(time.time(), 3), **event})

    def save(self, path: Path) -> None:
        path.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in self.events) + "\n", encoding="utf-8")


class Customer:
    def __init__(self, bank: str, number: str, recorder: Recorder) -> None:
        self.bank, self.number, self.recorder = bank, number, recorder
        base = BANKS[bank][1]
        self.client = httpx.Client(base_url=base, headers={"Origin": base}, timeout=60, trust_env=False)
        self.account_id: int | None = None

    def call(self, kind: str, method: str, path: str, **kwargs) -> httpx.Response | None:
        started = time.monotonic()
        try:
            response = self.client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            self.recorder.add(
                kind=kind, bank=self.bank, user=self.number, status="EXC:" + type(error).__name__, ms=round((time.monotonic() - started) * 1000)
            )
            return None
        self.recorder.add(kind=kind, bank=self.bank, user=self.number, status=response.status_code, ms=round((time.monotonic() - started) * 1000))
        return response

    def login(self) -> bool:
        # 1. Đăng nhập ngân hàng của khách hàng; phiên HttpOnly và CSRF như giao diện.
        for _ in range(3):
            response = self.call("login", "POST", "/api/login", json={"username": self.number, "password": CUSTOMER_PASSWORD})
            if response is not None and response.status_code == 200:
                self.client.headers["X-CSRF-Token"] = response.json()["csrf"]
                accounts = self.call("accounts", "GET", "/api/accounts")
                if accounts is not None and accounts.status_code == 200:
                    self.account_id = accounts.json()[0]["id"]
                    return True
            time.sleep(1)
        return False

    def lookup(self, bank: str, number: str) -> str | None:
        found = self.call("lookup", "POST", "/api/recipient-lookup", json={"destination_bank": bank, "account_number": number})
        return found.json()["account_name"] if found is not None and found.status_code == 200 else None

    def transfer(self, bank: str, number: str, amount: int, memo: str, name: str | None = None) -> dict | None:
        # 2. Tra cứu tên người nhận qua NAPAS như giao diện (bỏ qua khi đã có tên); chưa tra được thì không tạo lệnh.
        name = name or self.lookup(bank, number)
        if name is None:
            return None
        draft = {
            "request_id": str(uuid4()),
            "account_id": self.account_id,
            "destination_bank": bank,
            "destination_number": number,
            "recipient_name": name,
            "amount": amount,
            "memo": memo,
        }
        # 3. Xin OTP (ngân hàng kiểm tra số dư khả dụng trước khi phát mã), rồi xác nhận lệnh bằng mã.
        issued = self.call("otp", "POST", "/api/transfers/otp", json=draft)
        if issued is None or issued.status_code != 200:
            return None
        body = {**draft, "challenge_id": issued.json()["challenge_id"], "otp": issued.json()["demo_code"]}
        confirmed_at = time.time()
        response = self.call("confirm", "POST", "/api/transfers", json=body)
        if response is None or response.status_code != 200:
            return None
        row = response.json()
        self.recorder.add(
            kind="created",
            bank=self.bank,
            user=self.number,
            transfer_id=row["id"],
            submit_status=row["status"],
            to_bank=bank,
            to=number,
            amount=amount,
            confirmed_at=round(confirmed_at, 3),
        )
        return row


class HpaSampler(threading.Thread):
    # Lấy mẫu kubectl get hpa mỗi chu kỳ: số bản sao hiện tại và % CPU (KEDA: số việc outbox trung bình mỗi bản).
    def __init__(self, path: Path, interval: float = 10) -> None:
        super().__init__(daemon=True)
        self.path, self.interval, self.stop = path, interval, threading.Event()
        self.rows: list[dict] = []

    def sample(self) -> dict:
        data = json.loads(subprocess.check_output(KUBECTL + ["get", "hpa", "-o", "json"], text=True))
        row = {"time": now_iso()}
        for item in data["items"]:
            name = item["metadata"]["name"]
            metric = next(iter(item.get("status", {}).get("currentMetrics") or []), {})
            value = (metric.get("resource") or {}).get("current", {}).get("averageUtilization")
            if value is None:
                value = (metric.get("external") or {}).get("current", {}).get("averageValue")
            row[name] = item["status"].get("currentReplicas")
            row[name + ":metric"] = value
        nodes = json.loads(subprocess.check_output(KUBECTL + ["get", "nodes", "-o", "json"], text=True))
        row["nodes"] = len(nodes["items"])
        return row

    def run(self) -> None:
        with self.path.open("w", encoding="utf-8") as out:
            out.write("time,nodes," + ",".join(f"{n},{n}:metric" for n in HPA_FIELDS) + "\n")
            while not self.stop.is_set():
                try:
                    row = self.sample()
                    self.rows.append(row)
                    out.write(f"{row['time']},{row['nodes']}," + ",".join(f"{row.get(n)},{row.get(n + ':metric')}" for n in HPA_FIELDS) + "\n")
                    out.flush()
                except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError):
                    pass
                self.stop.wait(self.interval)

    def max_replicas(self) -> dict[str, int]:
        return {n: max((r.get(n) or 0) for r in self.rows) for n in HPA_FIELDS if self.rows}

    def at_minimum(self) -> bool:
        data = json.loads(subprocess.check_output(KUBECTL + ["get", "hpa", "-o", "json"], text=True))
        return all(i["status"].get("currentReplicas") == i["spec"]["minReplicas"] for i in data["items"])


def unfinished(tag: str) -> int:
    total = 0
    for bank in BANKS:
        rows = bank_query(
            bank,
            "SELECT count(*) n FROM transfers t WHERE t.memo LIKE '" + tag + "%' AND (t.status IN ('SUBMITTING','UNKNOWN') "
            "OR (t.status='RECEIVED' AND NOT EXISTS (SELECT 1 FROM transfer_outcomes o WHERE o.transfer_id=t.id)))",
        )
        total += rows[0]["n"]
    return total


def wait_settled(tag: str, timeout: float = 900) -> int:
    deadline = time.monotonic() + timeout
    left = unfinished(tag)
    while left and time.monotonic() < deadline:
        print(f"{now_iso()} còn {left} lệnh chưa có kết quả cuối", flush=True)
        time.sleep(10)
        left = unfinished(tag)
    return left


def collect(tag: str, since: str) -> dict:
    # Đọc sổ của năm ngân hàng và database NAPAS cho các lệnh có nhãn của lần chạy.
    sent, credits = [], []
    for bank in BANKS:
        for row in bank_query(
            bank,
            "SELECT t.id, t.message_id, t.receipt_id, t.status, t.amount, t.memo, t.created_at, t.destination_bank, "
            "t.destination_number, a.number source_number, o.status outcome, o.payment_id, o.finalized_at "
            "FROM transfers t JOIN accounts a ON a.id=t.account_id LEFT JOIN transfer_outcomes o ON o.transfer_id=t.id "
            f"WHERE t.memo LIKE '{tag}%'",
        ):
            sent.append({**row, "bank": bank})
        for row in bank_query(
            bank,
            f"SELECT payment_id, source_bank, message_id, destination_number, amount, status, reason FROM incoming_credits WHERE memo LIKE '{tag}%'",
        ):
            credits.append({**row, "bank": bank})
    payments = napas_query(
        "SELECT p.id, p.receipt_id, p.message_id, p.source_bank, p.destination_bank, p.amount, p.processing_state, "
        "p.reason, p.accepted_at, i.batch_id FROM switch_payments p LEFT JOIN settlement_clearing_items i ON i.payment_id=p.id "
        f"WHERE p.created_at >= '{since}'::timestamptz - interval '1 minute' AND p.source_bank LIKE 'BANK_%'"
    )
    sent_messages = {(r["bank"], r["message_id"]) for r in sent}
    payments = [p for p in payments if (p["source_bank"], p["message_id"]) in sent_messages]
    receipts = [r["receipt_id"] for r in sent if r["receipt_id"]]
    stored = napas_query("SELECT id FROM ingress_receipts WHERE id = ANY('{" + ",".join(receipts) + "}'::uuid[])") if receipts else []
    batch_ids = sorted({p["batch_id"] for p in payments if p["batch_id"]})
    batches = (
        napas_query(
            "SELECT b.id, b.business_date, b.cycle_number, b.cutoff_trigger, b.transaction_count, b.gross_amount, b.obligations, "
            "(SELECT count(*) FROM settlement_clearing_items i WHERE i.batch_id=b.id) items "
            "FROM settlement_clearing_batches b WHERE b.id = ANY('{" + ",".join(batch_ids) + "}'::uuid[])"
        )
        if batch_ids
        else []
    )
    return {"sent": sent, "credits": credits, "payments": payments, "stored_receipts": len(stored), "batches": batches}


def accounts_snapshot(numbers: list[str] | None = None) -> dict[str, dict]:
    # Số dư sổ, tiền giữ chỗ và số dư khả dụng của mọi tài khoản ở năm ngân hàng.
    result = {}
    for bank in BANKS:
        for row in bank_query(
            bank,
            "SELECT a.number, a.balance, COALESCE((SELECT SUM(t.amount) FROM transfers t WHERE t.account_id=a.id "
            "AND t.status IN ('SUBMITTING','RECEIVED','UNKNOWN') AND NOT EXISTS (SELECT 1 FROM transfer_outcomes o "
            "WHERE o.transfer_id=t.id)), 0) held FROM accounts a",
        ):
            if numbers is None or row["number"] in numbers:
                result[f"{bank}:{row['number']}"] = {**row, "bank": bank}
    return result


def wait_cleared(tag: str, since: str, timeout: float = 420) -> dict:
    # Worker chốt phiên tự động (2 phút/lần) đưa các lệnh ACCEPTED vào kỳ bù trừ.
    deadline = time.monotonic() + timeout
    data = collect(tag, since)
    while time.monotonic() < deadline:
        waiting = [p for p in data["payments"] if p["processing_state"] == "ACCEPTED" and not p["batch_id"]]
        if not waiting:
            break
        print(f"{now_iso()} còn {len(waiting)} lệnh ACCEPTED chưa vào kỳ bù trừ", flush=True)
        time.sleep(15)
        data = collect(tag, since)
    return data


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(p / 100 * len(ordered) + 0.5) - 1))]


def ledger_checks(data: dict, before: dict[str, dict], after: dict[str, dict]) -> list[tuple[str, bool, str]]:
    # Bất biến sổ: không mất/trùng lệnh, ghi nợ = ghi có = số ACCEPTED, không âm, bảo toàn tiền, vị thế ròng mỗi kỳ bằng 0.
    sent, credits, payments = data["sent"], data["credits"], data["payments"]
    by_message = Counter((p["source_bank"], p["message_id"]) for p in payments)
    with_receipt = [s for s in sent if s["receipt_id"]]
    accepted = [s for s in sent if s["outcome"] == "ACCEPTED"]
    napas_accepted = [p for p in payments if p["processing_state"] == "ACCEPTED"]
    credited = [c for c in credits if c["status"] == "ACCEPTED"]
    state_by_payment = {p["id"]: p["processing_state"] for p in payments}
    open_rows = [s for s in sent if s["status"] in ("SUBMITTING", "UNKNOWN") or (s["status"] == "RECEIVED" and not s["outcome"])]
    delta = {k: after[k]["balance"] - before.get(k, {"balance": 0})["balance"] for k in after}
    flows = Counter()
    for s in accepted:
        flows[f"{s['bank']}:{s['source_number']}"] -= s["amount"]
    for c in credited:
        flows[f"{c['bank']}:{c['destination_number']}"] += c["amount"]
    nets = [sum(o["net"] for o in b["obligations"].values()) for b in data["batches"]]
    in_batches = Counter(p["batch_id"] for p in napas_accepted)
    return [
        ("Mọi lệnh đã có kết quả cuối (không còn SUBMITTING/UNKNOWN/RECEIVED treo)", not open_rows, f"{len(open_rows)} lệnh treo"),
        (
            "Mọi biên nhận ngân hàng giữ đều có trong database NAPAS",
            data["stored_receipts"] == len(with_receipt),
            f"{data['stored_receipts']}/{len(with_receipt)}",
        ),
        (
            "Mỗi lệnh có biên nhận ứng với đúng một payment NAPAS",
            len(by_message) == len(with_receipt) and set(by_message.values()) <= {1},
            f"{len(by_message)} payment / {len(with_receipt)} lệnh có biên nhận",
        ),
        (
            "Kết quả tại ngân hàng gửi khớp trạng thái NAPAS",
            all(state_by_payment.get(s["payment_id"]) == s["outcome"] for s in sent if s["outcome"]),
            "",
        ),
        (
            "Mỗi payment ACCEPTED được ghi có đúng một lần",
            Counter((c["source_bank"], c["message_id"]) for c in credited).most_common(1)[0][1] == 1 if credited else True,
            f"{len(credited)} bản ghi ghi có",
        ),
        (
            "Số lệnh: ghi nợ = ghi có = ACCEPTED tại NAPAS",
            len(accepted) == len(credited) == len(napas_accepted),
            f"{len(accepted)} / {len(credited)} / {len(napas_accepted)}",
        ),
        (
            "Tổng tiền: ghi nợ = ghi có = ACCEPTED tại NAPAS",
            sum(s["amount"] for s in accepted) == sum(c["amount"] for c in credited) == sum(p["amount"] for p in napas_accepted),
            f"{sum(s['amount'] for s in accepted):,} VND",
        ),
        (
            "Không tài khoản nào âm số dư sổ hoặc số dư khả dụng",
            all(a["balance"] >= 0 and a["balance"] - a["held"] >= 0 for a in after.values()),
            f"{len(after)} tài khoản",
        ),
        (
            "Biến động số dư từng tài khoản = tiền nhận − tiền gửi ACCEPTED",
            all(delta.get(k, 0) == flows.get(k, 0) for k in set(delta) | set(flows)),
            f"tổng biến động {sum(delta.values()):,} VND",
        ),
        (
            "Mỗi payment ACCEPTED nằm trong đúng một kỳ bù trừ",
            all(p["batch_id"] for p in napas_accepted),
            f"{len(in_batches)} kỳ, {sum(in_batches.values())} lệnh",
        ),
        ("Tổng vị thế ròng của mỗi kỳ bằng 0", all(n == 0 for n in nets), f"{len(nets)} kỳ"),
    ]


def latency_summary(data: dict) -> dict:
    final = []
    for s in data["sent"]:
        if s["finalized_at"]:
            final.append((datetime.fromisoformat(s["finalized_at"]) - datetime.fromisoformat(s["created_at"])).total_seconds())
    return {
        "final_p50_s": percentile(final, 50),
        "final_p95_s": percentile(final, 95),
        "final_max_s": max(final) if final else None,
        "final_mean_s": round(statistics.mean(final), 2) if final else None,
        "final_count": len(final),
    }


def status_counts(events: list[dict], kind: str) -> dict[str, int]:
    return dict(Counter(str(e["status"]) for e in events if e["kind"] == kind))


def nginx_log(since_seconds: int) -> list[dict]:
    # Access log JSON của mọi pod nginx (lấy ngay sau tải, trước khi HPA thu hẹp pod).
    pods = subprocess.check_output(KUBECTL + ["get", "pods", "-l", "app=nginx", "-o", "jsonpath={.items[*].metadata.name}"], text=True).split()
    rows = []
    for pod in pods:
        out = subprocess.run(KUBECTL + ["logs", pod, f"--since={since_seconds}s"], text=True, capture_output=True).stdout
        for line in out.splitlines():
            if line.startswith("{"):
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return rows


def run_customers(customers: list[Customer], plan, stop_at: float, think: tuple[float, float], tag: str) -> list[threading.Thread]:
    # Mỗi khách hàng một luồng: chờ tới lượt kích hoạt, đăng nhập, rồi chuyển tiền liên tục theo plan cho tới stop_at.
    def worker(index: int, customer: Customer) -> None:
        start, pick = plan(index)
        time.sleep(max(0, start - time.time()))
        if not customer.login():
            return
        while time.time() < stop_at:
            target = pick(customer)
            if target is None:
                continue
            bank, number, amount, kind = target
            customer.transfer(bank, number, amount, f"{tag} {kind}")
            time.sleep(random.uniform(*think))

    threads = [threading.Thread(target=worker, args=(i, c), daemon=True) for i, c in enumerate(customers)]
    for thread in threads:
        thread.start()
    return threads
