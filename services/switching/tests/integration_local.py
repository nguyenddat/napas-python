import argparse
import base64
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
from cryptography.hazmat.primitives import serialization
from sqlalchemy import text

from database.session import create_database_engine
from database.testing import temporary_database


def add_idempotency_key(request: httpx.Request) -> None:
    # Mỗi lệnh ghi không đặt khóa tường minh là một thao tác mới; kiểm tra phát lại đặt khóa cố định.
    # Các truy vấn chỉ đọc đã ký với dòng Idempotency-Key rỗng.
    if request.url.path in {"/v1/gateway/status", "/v1/gateway/clearing-report", "/v1/gateway/participants"}:
        return
    if request.method in {"POST", "PATCH"} and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())


KEYED = {"request": [add_idempotency_key]}

ROOT = Path(__file__).resolve().parents[3]


def confirmed_transfer(client: httpx.Client, bank: str, headers: dict, json: dict) -> httpx.Response:
    # Ngân hàng demo bắt buộc OTP; fixture nhận mã qua kênh tin nhắn mô phỏng của chính ngân hàng.
    issued = client.post(bank + "/api/transfers/otp", headers=headers, json=json)
    assert issued.status_code == 200, issued.text
    return client.post(
        bank + "/api/transfers", headers=headers, json={**json, "challenge_id": issued.json()["challenge_id"], "otp": issued.json()["demo_code"]}
    )


def central_rows(url, statement: str) -> list[tuple]:
    engine = create_database_engine(url)
    try:
        with engine.connect() as connection:
            return [tuple(row) for row in connection.execute(text(statement))]
    finally:
        engine.dispose()


def wait_for_server(url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Tiến trình HTTP kết thúc trước khi sẵn sàng; xem log tạm trong lúc kiểm tra.")
        try:
            if httpx.get(url, timeout=0.5, trust_env=False).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Quá thời gian chờ HTTP local.")


def stop_server(process: subprocess.Popen) -> None:
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, timeout=10)
        else:
            process.terminate()
    process.wait(timeout=10)


def run(
    *,
    serve: bool = False,
    signed: bool = False,
    unknown: bool = False,
    automatic: bool = False,
    response_loss: bool = False,
    switching_only: bool = False,
) -> None:
    assert not automatic or (signed and not unknown), "Automatic fixture cần signed và không giữ UNKNOWN cho frontend."
    assert not response_loss or automatic, "Response-loss fixture cần automatic worker."
    assert not switching_only or signed, "Stage2 fixture cần receipt ký; không mở legacy bypass."
    with tempfile.TemporaryDirectory(prefix="napas-payment-http-") as temporary, ExitStack() as stack:
        directory = Path(temporary)
        # Database NAPAS là PostgreSQL tạm, tạo mới cho lần chạy và xóa khi kết thúc.
        database_url = stack.enter_context(temporary_database())
        private = directory / "private"
        private.mkdir(mode=0o700)
        if os.name == "nt":
            identity = subprocess.run(["whoami"], check=True, capture_output=True, text=True).stdout.strip()
            subprocess.run(
                ["icacls", str(private), "/inheritance:r", "/grant:r", identity + ":(OI)(CI)F"], check=True, capture_output=True, timeout=10
            )
        listeners = [stack.enter_context(socket.socket()) for _ in range(6)]
        for listener in listeners:
            listener.bind(("127.0.0.1", 0))
        gateway, participants, bank_a, bank_b, switch, settlement = [f"http://127.0.0.1:{listener.getsockname()[1]}" for listener in listeners]
        bank = bank_a
        gateway_key, participants_key, bank_a_key, bank_b_key, admin_key, lookup_key, switching_lookup_key = [
            secrets.token_urlsafe(32) for _ in range(7)
        ]
        feed_key, settlement_lookup_key, settlement_gateway_key = [secrets.token_urlsafe(32) for _ in range(3)]
        password = secrets.token_urlsafe(24)
        salt = secrets.token_bytes(16)
        password_hash = salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024 * 1024).hex()
        # 1. Chỉ cấu hình kho tạm và khóa ngẫu nhiên; chặn mọi .env/KMS của môi trường đang dùng.
        environment = {key: value for key, value in os.environ.items() if not key.startswith(("NAPAS_", "BANK_DEMO_"))}
        environment.update(
            {
                "PYTHONIOENCODING": "utf-8",
                "NAPAS_DATABASE_URL": database_url.render_as_string(hide_password=False),
                "NAPAS_HOST": "127.0.0.1",
                "NAPAS_PORT": gateway.rsplit(":", 1)[1],
                "NAPAS_INTERNAL_KEY": gateway_key,
                "NAPAS_LOCAL_SIGNED_INGRESS": "false",
                "NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS": "false",
                "NAPAS_SWITCHING_URL": switch,
                "NAPAS_SETTLEMENT_URL": settlement,
                "NAPAS_SETTLEMENT_KEY": settlement_gateway_key,
                "NAPAS_PARTICIPANTS_HOST": "127.0.0.1",
                "NAPAS_PARTICIPANTS_PORT": participants.rsplit(":", 1)[1],
                "NAPAS_PARTICIPANTS_ADMIN_KEY": participants_key,
                "NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY": lookup_key,
                "NAPAS_PARTICIPANTS_SWITCHING_LOOKUP_KEY": switching_lookup_key,
                "NAPAS_PARTICIPANTS_SETTLEMENT_LOOKUP_KEY": settlement_lookup_key,
                "NAPAS_PARTICIPANTS_URL": participants,
                "NAPAS_PARTICIPANTS_LOOKUP_KEY": lookup_key,
                "NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET": base64.b64encode(secrets.token_bytes(32)).decode(),
                "NAPAS_PARTICIPANTS_ALLOW_ADMIN_KEY_EXPORT": "false",
                "BANK_DEMO_HOST": "127.0.0.1",
                "BANK_DEMO_GATEWAY_URL": gateway,
                "BANK_DEMO_SECURE_COOKIE": "false",
                "BANK_DEMO_RECONCILE_INTERVAL": "0.5",
                "NAPAS_SWITCHING_HOST": "127.0.0.1",
                "NAPAS_SWITCHING_PORT": switch.rsplit(":", 1)[1],
                "NAPAS_SWITCHING_LOCAL_DEMO_ENABLED": "true",
                "NAPAS_SWITCHING_ADMIN_KEY": admin_key,
                "NAPAS_SWITCHING_GATEWAY_URL": gateway,
                "NAPAS_SWITCHING_GATEWAY_KEY": gateway_key,
                "NAPAS_SWITCHING_PARTICIPANTS_URL": participants,
                "NAPAS_SWITCHING_PARTICIPANTS_LOOKUP_KEY": switching_lookup_key,
                "NAPAS_SWITCHING_BANK_ENDPOINTS": json.dumps({"BANK_A": bank_a, "BANK_B": bank_b}),
                "NAPAS_SWITCHING_BANK_KEYS": json.dumps({"BANK_A": bank_a_key, "BANK_B": bank_b_key}),
                "NAPAS_SWITCHING_OPERATOR_USERNAME": "isolated-operator",
                "NAPAS_SWITCHING_OPERATOR_PASSWORD_HASH": password_hash,
                "NAPAS_SWITCHING_OPERATOR_ORIGIN": "http://127.0.0.1:3000",
                "NAPAS_SWITCHING_SECURE_COOKIES": "false",
                "NAPAS_SWITCHING_SETTLEMENT_KEY": feed_key,
                # Service bù trừ/quyết toán riêng: kéo feed switching, xác minh phiên operator qua switching.
                "NAPAS_SETTLEMENT_HOST": "127.0.0.1",
                "NAPAS_SETTLEMENT_PORT": settlement.rsplit(":", 1)[1],
                "NAPAS_SETTLEMENT_LOCAL_DEMO_ENABLED": "true",
                "NAPAS_SETTLEMENT_OPERATOR_ORIGIN": "http://127.0.0.1:3000",
                "NAPAS_SETTLEMENT_SWITCHING_URL": switch,
                "NAPAS_SETTLEMENT_SWITCHING_FEED_KEY": feed_key,
                "NAPAS_SETTLEMENT_GATEWAY_KEY": settlement_gateway_key,
                "NAPAS_SETTLEMENT_PARTICIPANTS_URL": participants,
                "NAPAS_SETTLEMENT_PARTICIPANTS_LOOKUP_KEY": settlement_lookup_key,
            }
        )
        if signed:
            environment.pop("NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET")
            environment.update(
                {
                    "NAPAS_LOCAL_SIGNED_INGRESS": "true",
                    "NAPAS_PARTICIPANTS_ALLOW_ADMIN_KEY_EXPORT": "true",
                    "NAPAS_SWITCHING_REQUIRE_SIGNED_INGRESS": "true",
                }
            )
        # Mỗi ngân hàng là một tiến trình riêng với kho dữ liệu, cổng, khóa switch và khóa ký riêng.
        bank_environments = {
            code: {
                "BANK_DEMO_BANK_CODE": code,
                "BANK_DEMO_PORT": url.rsplit(":", 1)[1],
                "BANK_DEMO_DATABASE_URL": stack.enter_context(temporary_database())
                .set(drivername="postgresql")
                .render_as_string(hide_password=False),
                "BANK_DEMO_SWITCH_KEY": key,
                **(
                    {"BANK_DEMO_SIGNING_KEY_FILE": str(private / (code + ".pem"))}
                    if signed
                    else {"BANK_DEMO_COUNTERPARTY_BANKS": '["BANK_A","BANK_B"]'}
                ),
            }
            for code, url, key in [("BANK_A", bank_a, bank_a_key), ("BANK_B", bank_b, bank_b_key)]
        }
        if automatic:
            environment["NAPAS_SWITCHING_HANDOFF_WORKER_ENABLED"] = "true"
        lost_response = threading.Event()
        if response_loss:
            # Proxy chỉ trong test: ngân hàng commit trước khi cố ý đóng response đầu tiên.
            class ResponseLossHandler(BaseHTTPRequestHandler):
                def log_message(self, *_):
                    pass

                def forward(self):
                    if self.path not in {"/internal/switch/credits", "/internal/switch/ready"}:
                        self.send_error(404)
                        return
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 <= size <= 4096:
                        self.send_error(413)
                        return
                    response = httpx.request(
                        self.command,
                        bank_b + self.path,
                        content=self.rfile.read(size),
                        headers={
                            "X-Switch-Key": self.headers.get("X-Switch-Key", ""),
                            "Idempotency-Key": self.headers.get("Idempotency-Key", ""),
                            "Content-Type": "application/json",
                        },
                        timeout=10,
                        trust_env=False,
                    )
                    if self.path == "/internal/switch/credits" and response.status_code == 200 and not lost_response.is_set():
                        lost_response.set()
                        self.close_connection = True
                        return
                    self.send_response(response.status_code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(response.content)))
                    self.end_headers()
                    self.wfile.write(response.content)

                do_GET = forward
                do_POST = forward

            proxy = ThreadingHTTPServer(("127.0.0.1", 0), ResponseLossHandler)
            thread = threading.Thread(target=proxy.serve_forever, daemon=True)
            thread.start()
            stack.callback(proxy.server_close)
            stack.callback(proxy.shutdown)
            proxied = f"http://127.0.0.1:{proxy.server_port}"
            environment["NAPAS_SWITCHING_BANK_ENDPOINTS"] = json.dumps({"BANK_A": bank_a, "BANK_B": proxied})
        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "database/alembic.ini", "upgrade", "head"],
            cwd=ROOT,
            env=environment,
            check=True,
            capture_output=True,
            timeout=30,
        )
        for overrides in bank_environments.values():
            subprocess.run(
                [sys.executable, "main.py", "--seed"],
                cwd=ROOT / "demo/src_bank",
                env={**environment, **overrides},
                check=True,
                capture_output=True,
                timeout=20,
            )
        for listener in listeners:
            listener.close()
        processes = []

        def start_server(folder: str, url: str, probe: str, overrides: dict | None = None):
            name = overrides["BANK_DEMO_BANK_CODE"].lower() if overrides else Path(folder).name
            log = stack.enter_context((directory / (name + ".log")).open("a", encoding="utf-8"))
            config_module = "config" if folder == "demo/src_bank" else "core.settings"
            command = (
                f"import {config_module} as config; config.get_settings=lambda: config.Settings(_env_file=None); "
                "import main, uvicorn; settings=config.get_settings(); uvicorn.run(main.app, host=settings.host, port=settings.port)"
            )
            process = subprocess.Popen(
                [sys.executable, "-c", command], cwd=ROOT / folder, env={**environment, **(overrides or {})}, stdout=log, stderr=log
            )
            processes.append(process)
            wait_for_server(url + probe, process)
            return process

        def start_reconciler():
            log = stack.enter_context((directory / "bank_a-reconciler.log").open("a", encoding="utf-8"))
            command = "import config; config.get_settings=lambda: config.Settings(_env_file=None); import reconciler; reconciler.main()"
            env = {**environment, **bank_environments["BANK_A"]}
            processes.append(subprocess.Popen([sys.executable, "-c", command], cwd=ROOT / "demo/src_bank", env=env, stdout=log, stderr=log))

        def start_worker(*, once: bool = False):
            log = stack.enter_context((directory / "worker.log").open("a", encoding="utf-8"))
            command = "from core import settings; settings.get_settings=lambda: settings.Settings(_env_file=None); "
            command += "from modules.payments.services.handoff_worker import run_once; run_once()" if once else "import worker; worker.main()"
            process = subprocess.Popen([sys.executable, "-c", command], cwd=ROOT / "services/switching", env=environment, stdout=log, stderr=log)
            processes.append(process)
            return process

        try:
            for folder, url, probe in [
                ("services/gateway", gateway, "/health"),
                ("services/participants", participants, "/health"),
                ("services/switching", switch, "/health"),
                ("services/settlement", settlement, "/health"),
            ]:
                start_server(folder, url, probe)
            bank_processes = {
                code: start_server("demo/src_bank", url, "/", bank_environments[code]) for code, url in [("BANK_A", bank_a), ("BANK_B", bank_b)]
            }
            if signed:
                # Ngân hàng gửi chốt ghi nợ/giải phóng giữ chỗ bằng status ký qua gateway; legacy unsigned không có kênh này.
                start_reconciler()
            with (
                httpx.Client(timeout=10, trust_env=False, event_hooks=KEYED) as client,
                httpx.Client(base_url=switch, timeout=10, trust_env=False, event_hooks=KEYED) as operator,
            ):

                def signed_post(path: str, data: dict, bank_code: str = "BANK_A") -> httpx.Response:
                    payload = json.dumps(data, separators=(",", ":")).encode("ascii")
                    timestamp, nonce = str(int(time.time() * 1000)), uuid4().hex
                    envelope = "\n".join(
                        ["NAPAS-LOCAL-ED25519-V2", "POST", path, bank_code, timestamp, nonce, "", hashlib.sha256(payload).hexdigest()]
                    ).encode("ascii")
                    key = serialization.load_pem_private_key((private / (bank_code + ".pem")).read_bytes(), password=None)
                    return client.post(
                        gateway + path,
                        content=payload,
                        headers={
                            "Content-Type": "application/json",
                            "X-Participant-ID": bank_code,
                            "X-Timestamp": timestamp,
                            "X-Nonce": nonce,
                            "X-Signature": base64.b64encode(key.sign(envelope)).decode("ascii"),
                        },
                    )

                def sender_status(receipt_id: str) -> dict:
                    response = signed_post("/v1/gateway/status", {"receipt_id": receipt_id})
                    assert response.status_code == 200, response.text
                    assert response.headers["cache-control"] == "no-store"
                    return response.json()

                # 2. Tạo hai thành viên ACTIVE qua API thật; không dùng fixture giả phản hồi upstream.
                for code in ["BANK_A", "BANK_B"]:
                    headers = {"X-Admin-Key": participants_key}
                    created = client.post(
                        participants + "/v1/membership-applications",
                        headers=headers,
                        json={
                            "legal_name": code,
                            "registration_number": code,
                            "representative_name": "Demo",
                            "technical_contact_name": "Demo",
                            "technical_contact_email": "demo@example.test",
                            "document_refs": ["demo-only"],
                        },
                    )
                    assert created.status_code == 201
                    approved = client.post(
                        participants + f"/v1/membership-applications/{created.json()['id']}/approve",
                        headers=headers,
                        json={"participant_code": code, "reason": "Kiểm thử local"},
                    )
                    assert approved.status_code == 201
                    if signed:
                        pem = approved.json()["private_key"]
                        key_path = private / (code + ".pem")
                        key_path.write_text(pem, encoding="ascii")
                        key_path.chmod(0o600)
                    else:
                        assert approved.json()["private_key"] is None
                    # 2.1. Thành viên chứng minh sở hữu khóa qua phiên portal trước khi quản trị kích hoạt.
                    member_password = secrets.token_urlsafe(24)
                    credential = client.put(participants + f"/v1/member/credentials/{code}", headers=headers, json={"password": member_password})
                    assert credential.status_code == 200
                    with httpx.Client(
                        base_url=participants, headers={"Origin": "http://localhost:3000"}, timeout=10, trust_env=False, event_hooks=KEYED
                    ) as member:
                        member_login = member.post("/v1/member/login", json={"code": code, "password": member_password})
                        assert member_login.status_code == 200, member_login.text
                        # Cookie portal có path /api/member; client trực tiếp chuyển cookie rõ ràng cho API participants.
                        member.headers["Cookie"] = "napas_member_session=" + member_login.cookies["napas_member_session"]
                        if not signed:
                            claimed = member.post("/v1/member/private-key")
                            assert claimed.status_code == 200, claimed.text
                            pem = claimed.text
                        challenge = member.post("/v1/member/key-registration/challenge")
                        assert challenge.status_code == 200, challenge.text
                        text = challenge.json()["challenge"]
                        signer = serialization.load_pem_private_key(pem.encode("ascii"), password=None)
                        proof = {"challenge": text, "signature": base64.b64encode(signer.sign(text.encode("ascii"))).decode("ascii")}
                        assert member.post("/v1/member/key-registration", json=proof).status_code == 200
                    assert (
                        client.patch(
                            participants + f"/v1/participants/{code}/status", headers=headers, json={"status": "ACTIVE", "reason": "Kiểm thử local"}
                        ).status_code
                        == 200
                    )

                def total_balance() -> int:
                    total = 0
                    for env in bank_environments.values():
                        with psycopg.connect(env["BANK_DEMO_DATABASE_URL"]) as connection:
                            total += connection.execute("SELECT SUM(balance) FROM accounts").fetchone()[0]
                    return total

                if signed:
                    initial_total = total_balance()
                    deadline = time.monotonic() + 20
                    while client.get(bank + "/api/bank").json()["counterparties"] != ["BANK_B"]:
                        assert time.monotonic() < deadline, "Ngân hàng A chưa đồng bộ danh bạ"
                        time.sleep(0.25)
                    # 2.1. Đình chỉ có hiệu lực ở trung tâm ngay cả khi A đang giữ danh bạ cũ.
                    for state in ("SUSPENDED", "ACTIVE"):
                        changed = client.patch(
                            participants + "/v1/participants/BANK_B/status",
                            headers={"X-Admin-Key": participants_key},
                            json={"status": state, "reason": "Kiểm tra danh bạ"},
                        )
                        assert changed.status_code == 200, changed.text
                        listing = signed_post("/v1/gateway/participants", {})
                        assert listing.status_code == 200, listing.text
                        expected = [{"code": "BANK_B", "name": "BANK_B", "status": "ACTIVE"}] if state == "ACTIVE" else []
                        assert listing.json()["participants"] == expected
                        if state == "SUSPENDED":
                            assert signed_post("/v1/gateway/participants", {}, "BANK_B").status_code == 401
                login = client.post(bank + "/api/login", json={"username": "0967231469", "password": "1"})
                assert client.get(gateway + "/ready").status_code == 200
                assert client.get(switch + "/ready").status_code == 200
                assert client.get(settlement + "/ready").status_code == 200, client.get(settlement + "/ready").text
                assert login.status_code == 200
                transfer = confirmed_transfer(
                    client,
                    bank,
                    headers={"X-CSRF-Token": login.json()["csrf"]},
                    json={
                        "request_id": str(uuid4()),
                        "account_id": 1,
                        "destination_bank": "BANK_B",
                        "destination_number": "0867226364",
                        "recipient_name": "NGUYEN DINH DAT",
                        "amount": 250000,
                        "memo": "Kiểm thử thanh toán local",
                    },
                ).json()
                assert transfer["status"] == "RECEIVED"
                if signed:
                    receipt = client.get(gateway + f"/v1/gateway/receipts/{transfer['receipt_id']}", headers={"X-Internal-Key": gateway_key})
                    assert receipt.status_code == 200 and receipt.json()["local_security_profile"] == "LOCAL_ED25519_V2"
                assert client.get(bank + "/api/accounts").json()[0]["held"] == 250000
                # 3. Operator cookie có Origin; xử lý thật và retry không ghi nợ lần hai.
                operator.headers["Origin"] = environment["NAPAS_SWITCHING_OPERATOR_ORIGIN"]
                assert operator.post("/v1/operator/login", json={"username": "isolated-operator", "password": password}).status_code == 200
                assert operator.get("/v1/operator/me").json()["role"] == "LOCAL_OPERATOR"
                if automatic:
                    # Chỉ khởi động worker sau receipt đã commit; không gọi POST payment để tạo lệnh.
                    if response_loss:
                        first_worker = start_worker(once=True)
                        assert first_worker.wait(timeout=30) == 0
                        assert lost_response.is_set()
                        first_payment = operator.get("/v1/payments").json()[0]
                        assert first_payment["processing_state"] == "UNKNOWN"
                        # Ngân hàng nhận đã commit ghi có dù response bị mất; switching giữ UNKNOWN chờ retry cùng payment_id.
                        with psycopg.connect(bank_environments["BANK_B"]["BANK_DEMO_DATABASE_URL"]) as connection:
                            assert connection.execute("SELECT COUNT(*) FROM incoming_credits").fetchone()[0] == 1
                            assert connection.execute("SELECT balance FROM accounts WHERE number='0867226364'").fetchone()[0] == 100250000
                        start_worker()
                    else:
                        start_worker()
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline:
                        delivery = client.get(gateway + f"/v1/gateway/handoffs/{transfer['receipt_id']}", headers={"X-Internal-Key": gateway_key})
                        if delivery.status_code == 200 and delivery.json()["state"] == "DELIVERED":
                            break
                        time.sleep(0.2)
                    else:
                        raise AssertionError("Worker không hoàn tất bàn giao receipt ký local.")
                    existing = operator.get("/v1/payments").json()
                    assert len(existing) == 1 and existing[0]["processing_state"] == "ACCEPTED"
                    if response_loss:
                        assert existing[0]["id"] == first_payment["id"]
                        assert delivery.json()["attempts"] == 2
                data = {"receipt_id": transfer["receipt_id"], "local_demo_authorized": True}
                process_key = {"Idempotency-Key": str(uuid4())}
                response = operator.post("/v1/payments", json=data, headers=process_key)
                assert response.status_code == 200, response.text
                payment = response.json()
                assert (payment["processing_state"], payment["clearing_sequence"]) == ("ACCEPTED", 1), payment
                if signed:
                    status = sender_status(transfer["receipt_id"])
                    assert (status["processing_state"], status["settlement_state"]) == ("ACCEPTED", "PENDING")
                # Gửi lại cùng khóa nhận đúng kết quả; khóa mới cho cùng receipt đi qua lớp chống trùng nghiệp vụ.
                replay = operator.post("/v1/payments", json=data, headers=process_key)
                assert (replay.json(), replay.headers["Idempotent-Replayed"]) == (payment, "true")
                assert operator.post("/v1/payments", json=data).json()["id"] == payment["id"]
                assert operator.post(f"/v1/payments/{payment['id']}/reconcile").json()["processing_state"] == "ACCEPTED"
                # 3.1. Ngân hàng nhận ghi có đúng một lần trên kho riêng.
                with psycopg.connect(bank_environments["BANK_B"]["BANK_DEMO_DATABASE_URL"]) as connection:
                    assert connection.execute("SELECT balance FROM accounts WHERE number='0867226364'").fetchone()[0] == 100250000
                    assert connection.execute("SELECT COUNT(*) FROM incoming_credits").fetchone()[0] == 1
                if signed:
                    # 3.2. Ngân hàng gửi đọc status ký, trừ sổ đúng một lần và giải phóng giữ chỗ.
                    deadline = time.monotonic() + 20
                    while (account := client.get(bank + "/api/accounts").json()[0])["held"] and time.monotonic() < deadline:
                        time.sleep(0.2)
                    assert (account["balance"], account["held"]) == (99750000, 0), account
                    assert total_balance() == initial_total
                else:
                    # Legacy unsigned không có status ký: ngân hàng gửi giữ chỗ, chưa trừ sổ cho tới khi đối soát ngoài hệ thống.
                    account = client.get(bank + "/api/accounts").json()[0]
                    assert (account["balance"], account["held"]) == (100000000, 250000), account
                batch = None
                if not switching_only:
                    # 4. Chốt phiên tại service settlement: kéo feed switching, hệ thống gán ngày làm việc/số phiên, nghĩa vụ cân bằng.
                    # Cookie operator (do switching cấp) được settlement xác minh qua HTTP; mutation cần Origin.
                    # Mã yêu cầu chốt kỳ nằm ở Idempotency-Key (thiếu khóa trả 400, xem kiểm thử settlement).
                    batch_key = {"Idempotency-Key": str(uuid4())}
                    created = operator.post(settlement + "/v1/clearing/batches", headers=batch_key)
                    assert created.status_code == 200, created.text
                    batch = created.json()
                    assert batch["positions"] == {"BANK_A": -250000, "BANK_B": 250000}
                    assert (batch["cycle_number"], batch["cutoff_trigger"], batch["transaction_count"]) == (1, "MANUAL", 1)
                    assert batch["obligations"]["BANK_A"] == {
                        "payable": 250000,
                        "receivable": 0,
                        "net": -250000,
                        "sent_count": 1,
                        "received_count": 0,
                    }
                    assert batch["carry_over"]["unknown"] == {"count": 0, "amount": 0}
                    assert operator.post(settlement + "/v1/clearing/batches", headers=batch_key).json()["id"] == batch["id"]
                    assert operator.post(settlement + "/v1/clearing/batches").status_code == 409
                    if signed:
                        assert sender_status(transfer["receipt_id"])["settlement_state"] == "BATCHED"
                        # 4.1. Ngân hàng đọc báo cáo bù trừ của chính mình qua API ký ở gateway; chỉ thấy nghĩa vụ của mình.
                        report = signed_post("/v1/gateway/clearing-report", {})
                        assert report.status_code == 200, report.text
                        assert [(item["id"], item["obligation"]["net"]) for item in report.json()["batches"]] == [(batch["id"], -250000)]
                        detail = signed_post("/v1/gateway/clearing-report", {"batch_id": batch["id"]}, "BANK_B").json()["batch"]
                        assert [(item["direction"], item["counterparty"], item["amount"]) for item in detail["transactions"]] == [
                            ("RECEIVED", "BANK_A", 250000)
                        ]
                    # 5. Luồng 4: thiếu nguồn trả thiếu hụt và không ghi sổ, nạp rồi quyết toán local giữ sổ cân bằng.
                    path = f"{settlement}/v1/clearing/batches/{batch['id']}/settle-local"
                    rejected = operator.post(path)
                    assert rejected.status_code == 409
                    assert rejected.json()["detail"]["shortfalls"] == [{"bank": "BANK_A", "required": 250000, "available": 0, "shortfall": 250000}]
                    assert operator.get(settlement + "/v1/settlement/accounts").json() == []
                    assert operator.get(settlement + "/v1/settlement/entries").json() == []
                    funding, funding_key = {"bank": "BANK_A", "amount": 250000}, {"Idempotency-Key": str(uuid4())}
                    assert operator.post(settlement + "/v1/settlement/fundings", json=funding, headers=funding_key).status_code == 200
                    assert operator.post(settlement + "/v1/settlement/fundings", json=funding, headers=funding_key).status_code == 200
                    assert operator.post(path).json()["state"] == "SETTLED_LOCAL"
                    assert operator.post(path).json()["state"] == "SETTLED_LOCAL"
                    assert operator.get(f"{settlement}/v1/clearing/payments/{payment['id']}").json()["settlement_state"] == "SETTLED_LOCAL"
                    if signed:
                        assert sender_status(transfer["receipt_id"])["settlement_state"] == "SETTLED_LOCAL"
                    entries = operator.get(settlement + "/v1/settlement/entries").json()
                    assert len(entries) == 4 and sum(entry["amount"] for entry in entries) == 0
                    assert operator.get(settlement + "/v1/settlement/reconciliation").json()["balanced"] is True
                assert central_rows(database_url, "SELECT verification_status FROM ingress_receipts")[0][0] == "PENDING"
                unknown_state = {}
                if unknown:
                    # Chỉ dừng tiến trình ngân hàng của fixture sau khi đã có receipt ký; không thêm fault route vào sản phẩm.
                    second = confirmed_transfer(
                        client,
                        bank,
                        headers={"X-CSRF-Token": login.json()["csrf"]},
                        json={
                            "request_id": str(uuid4()),
                            "account_id": 1,
                            "destination_bank": "BANK_B",
                            "destination_number": "0867226364",
                            "recipient_name": "NGUYEN DINH DAT",
                            "amount": 120000,
                            "memo": "UNKNOWN local fixture",
                        },
                    ).json()
                    assert second["status"] == "RECEIVED"
                    stop_server(bank_processes["BANK_B"])
                    pending = operator.post("/v1/payments", json={"receipt_id": second["receipt_id"], "local_demo_authorized": True}).json()
                    assert pending["processing_state"] == "UNKNOWN"
                    bank_processes["BANK_B"] = start_server("demo/src_bank", bank_b, "/", bank_environments["BANK_B"])
                    unknown_state = {"unknown_receipt_id": second["receipt_id"], "unknown_payment_id": pending["id"]}
                    print(f"UNKNOWN_RECEIPT_ID={second['receipt_id']}; UNKNOWN_PAYMENT_ID={pending['id']}", flush=True)
                if switching_only:
                    for table in ["settlement_clearing_batches", "settlement_fundings", "settlement_accounts", "settlement_ledger_entries"]:
                        assert central_rows(database_url, "SELECT COUNT(*) FROM " + table)[0][0] == 0
                assert operator.post("/v1/operator/logout").status_code == 200
                assert operator.get("/v1/payments").status_code == 401
                print(
                    "PASS: stage2-only payment/UNKNOWN and logout; no clearing/funding/settlement."
                    if switching_only
                    else "PASS: 6 HTTP services (2 banks); credit once, settlement-service clearing, member report, settlement rollback, logout."
                )
                print(f"SIGNATURE_PROFILE={'LOCAL_ED25519_V2' if signed else 'LEGACY_MANUAL'}", flush=True)
                if automatic:
                    print(f"AUTO_HANDOFF=PASS; POST_COMMIT_RESPONSE_LOSS_RESTART={'PASS' if response_loss else 'not_requested'}", flush=True)
                if serve:
                    # 5. Bàn giao fixture chỉ cho tài khoản hiện tại; không ghi khóa/mật khẩu vào source hoặc stdout.
                    fresh = None
                    if switching_only and not automatic:
                        fresh = confirmed_transfer(
                            client,
                            bank,
                            headers={"X-CSRF-Token": login.json()["csrf"]},
                            json={
                                "request_id": str(uuid4()),
                                "account_id": 1,
                                "destination_bank": "BANK_B",
                                "destination_number": "0867226364",
                                "recipient_name": "NGUYEN DINH DAT",
                                "amount": 90000,
                                "memo": "Fresh stage2 receipt",
                            },
                        ).json()
                        assert fresh["status"] == "RECEIVED"
                    state = {
                        "switching_url": switch,
                        "settlement_url": settlement,
                        "gateway_url": gateway,
                        "participants_url": participants,
                        "bank_url": bank_a,
                        "bank_b_url": bank_b,
                        "origin": environment["NAPAS_SWITCHING_OPERATOR_ORIGIN"],
                        "username": "isolated-operator",
                        "password": password,
                        "receipt_id": transfer["receipt_id"],
                        "payment_id": payment["id"],
                        "batch_id": batch["id"] if batch else None,
                        "stage2_only": switching_only,
                        "worker_mode": "automatic" if automatic else "manual",
                        "fresh_receipt_id": fresh["receipt_id"] if fresh else None,
                        **unknown_state,
                    }
                    path = private / "frontend-state.json"
                    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                    path.chmod(0o600)
                    print(f"FIXTURE_STATE_PATH={path}", flush=True)
                    if fresh:
                        print(f"FRESH_RECEIPT_ID={fresh['receipt_id']}", flush=True)
                    print(f"SWITCHING_URL={switch}; OPERATOR_ORIGIN={state['origin']}; Ctrl+C để dọn fixture.", flush=True)
                    while True:
                        time.sleep(1)
        finally:
            for process in processes:
                stop_server(process)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--signed", action="store_true")
    parser.add_argument("--unknown", action="store_true")
    parser.add_argument("--automatic", action="store_true")
    parser.add_argument("--response-loss", action="store_true")
    parser.add_argument("--switching-only", action="store_true")
    arguments = parser.parse_args()
    try:
        run(
            serve=arguments.serve,
            signed=arguments.signed,
            unknown=arguments.unknown,
            automatic=arguments.automatic,
            response_loss=arguments.response_loss,
            switching_only=arguments.switching_only,
        )
    except KeyboardInterrupt:
        pass
