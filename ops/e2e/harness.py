import os
import subprocess
import sys
import time
from functools import cache
from pathlib import Path
from uuid import uuid4

import httpx

# Thành phần dùng chung cho các kịch bản E2E trên cụm k3s và hai ngân hàng Docker dev.
# Địa chỉ mặc định khớp deploy/k8s (nginx 38030) và deploy/bank (ngân hàng A 38110, B 38120); đổi qua biến môi trường.
ROOT = Path(__file__).resolve().parents[2]
BANK_A = os.environ.get("NAPAS_E2E_BANK_A_URL", "http://localhost:38110")
BANK_B = os.environ.get("NAPAS_E2E_BANK_B_URL", "http://localhost:38120")
FRONTEND = os.environ.get("NAPAS_E2E_FRONTEND_URL", "http://localhost:38030")
KUBECONFIG = os.path.expanduser(os.environ.get("NAPAS_E2E_KUBECONFIG", "~/.kube/k3s-napas.yaml"))
KUBECTL = ["kubectl", "--kubeconfig", KUBECONFIG, "-n", os.environ.get("NAPAS_E2E_NAMESPACE", "napas")]
# Mật khẩu dữ liệu giả của ngân hàng demo (demo/src_bank/README.md) và operator dev (deploy/k8s/base/secrets.dev.yaml).
CUSTOMER_PASSWORD = os.environ.get("NAPAS_E2E_CUSTOMER_PASSWORD", "1")
OPERATOR_PASSWORD = os.environ.get("NAPAS_E2E_OPERATOR_PASSWORD", "Operator@12345")


def check(label: str, condition, detail="") -> None:
    print(("PASS " if condition else "FAIL ") + label, detail, flush=True)
    if not condition:
        sys.exit(1)


def kube(*args: str) -> None:
    subprocess.run(KUBECTL + list(args), check=True, capture_output=True)


def scale(name: str, replicas: int) -> None:
    kube("scale", f"deployment/{name}", f"--replicas={replicas}")
    if replicas == 0:
        subprocess.run(KUBECTL + ["wait", "--for=delete", "pod", "-l", f"app={name}", "--timeout=180s"], capture_output=True)
    else:
        kube("rollout", "status", f"deployment/{name}", "--timeout=180s")


def set_participant_status(code: str, status: str) -> None:
    # Dùng công cụ quản trị có sẵn trong pod participants; admin key chỉ nằm trong secret của cụm.
    kube(
        "exec",
        "deploy/participants",
        "--",
        "env",
        "NAPAS_ADMIN_PARTICIPANTS_URL=http://127.0.0.1:8001",
        "python",
        "/app/ops/napas/admin.py",
        "status",
        code,
        status,
    )


def sql(query: str) -> list[list[str]]:
    primary = subprocess.check_output(KUBECTL + ["get", "cluster", "napas-db", "-o", "jsonpath={.status.currentPrimary}"], text=True)
    out = subprocess.check_output(KUBECTL + ["exec", primary, "-c", "postgres", "--", "psql", "-d", "napas", "-Atc", query], text=True)
    return [line.split("|") for line in out.strip().splitlines()]


@cache
def compose_env() -> dict[str, str]:
    # Ngân hàng gọi NAPAS qua IP bridge của Docker, giống deploy/up.sh; HOST_BRIDGE_IP đặt sẵn (vd. Docker Desktop) được ưu tiên.
    bridge = (
        os.environ.get("HOST_BRIDGE_IP")
        or subprocess.check_output(["docker", "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"], text=True).strip()
    )
    return {**os.environ, "HOST_BRIDGE_IP": bridge}


def bank_compose(code: str, *args: str, env: dict[str, str] | None = None, **kwargs) -> subprocess.CompletedProcess:
    command = ["docker", "compose", "-f", "deploy/bank/compose.yaml", "--env-file", f"deploy/bank/bank-{code}.env", *args]
    return subprocess.run(command, cwd=ROOT, check=True, env={**compose_env(), **(env or {})}, capture_output=True, **kwargs)


def wait_bank(base: str) -> None:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if httpx.get(base + "/api/bank", timeout=2, trust_env=False).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise AssertionError("ngân hàng chưa sẵn sàng: " + base)


def login(base: str, user: str) -> httpx.Client:
    client = httpx.Client(base_url=base, headers={"Origin": base}, timeout=15, trust_env=False)
    response = client.post("/api/login", json={"username": user, "password": CUSTOMER_PASSWORD})
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = response.json()["csrf"]
    return client


def operator() -> httpx.Client:
    client = httpx.Client(base_url=FRONTEND, headers={"Origin": FRONTEND}, timeout=30, trust_env=False)
    response = client.post("/api/operator/login", json={"username": "operator", "password": OPERATOR_PASSWORD})
    check("operator đăng nhập", response.status_code == 200, response.status_code)
    return client


def send(client: httpx.Client, bank: str, number: str, name: str, amount: int, memo: str = "E2E") -> dict:
    # Ngân hàng gửi cấp OTP rồi mới ký và gửi pacs.008 tới gateway.
    draft = {
        "request_id": str(uuid4()),
        "account_id": client.get("/api/accounts").json()[0]["id"],
        "destination_bank": bank,
        "destination_number": number,
        "recipient_name": name,
        "amount": amount,
        "memo": memo,
    }
    issued = client.post("/api/transfers/otp", json=draft)
    assert issued.status_code == 200, issued.text
    response = client.post("/api/transfers", json={**draft, "challenge_id": issued.json()["challenge_id"], "otp": issued.json()["demo_code"]})
    assert response.status_code == 200, response.text
    return response.json()


def transfer(client: httpx.Client, transfer_id: int) -> dict:
    return next(row for row in client.get("/api/transfers").json() if row["id"] == transfer_id)


def wait_final(client: httpx.Client, transfer_id: int, timeout: float = 90) -> dict:
    deadline = time.monotonic() + timeout
    row = None
    while time.monotonic() < deadline:
        row = transfer(client, transfer_id)
        if row["payment_status"]:
            return row
        time.sleep(1)
    raise AssertionError(f"chưa có kết quả cuối: {row}")


def account(client: httpx.Client) -> tuple[int, int]:
    first = client.get("/api/accounts").json()[0]
    return first["balance"], first["held"]


def unique_amount(base: int) -> int:
    # Số tiền có phần đuôi theo thời gian để phân biệt lệnh của lần chạy này với dữ liệu cũ.
    return base + int(time.time()) % 900
