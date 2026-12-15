import base64
import hashlib
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import text as sql

from database.session import create_database_engine
from database.testing import temporary_database

# Luồng 1: participants và gateway chạy thành hai tiến trình riêng trên database PostgreSQL tạm (NAPAS_TEST_DATABASE_URL),
# không cần cụm k3s. Mọi khóa quản trị/tra cứu sinh ngẫu nhiên cho mỗi lần chạy.
ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = (ROOT / "docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml").read_bytes()
BASE = EXAMPLE.replace(b"SIMULATOR", b"BANK_DEMO").replace(b"DEMO-BANK-A", b"BANK_A").replace(b"DEMO-BANK-B", b"BANK_B")
results = []
UETRS: dict[str, str] = {}


def message(msg_id: str, uetr: str | None = None) -> bytes:
    # Mỗi MsgId có UETR v4 riêng, cố định để gửi lại đúng bytes.
    uetr = uetr or UETRS.setdefault(msg_id, str(uuid4()))
    return (
        BASE.replace(b"DEMO-MSG-001", msg_id.encode())
        .replace(b"DEMO-PAYMENT-001", msg_id.encode())
        .replace(b"3f2b8c1e-5d4a-4e6f-9a7b-1c2d3e4f5a6b", uetr.encode())
    )


def reverse(msg_id: str) -> bytes:
    return message(msg_id).replace(b"BANK_A", b"TMP_X").replace(b"BANK_B", b"BANK_A").replace(b"TMP_X", b"BANK_B")


def port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def check(name: str, actual, expected) -> None:
    ok = actual == expected
    results.append(ok)
    print(("PASS" if ok else "FAIL"), name, "->", actual, "" if ok else f"(expected {expected})", flush=True)


def wait(url: str, proc) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("process exited " + url)
        try:
            if httpx.get(url, timeout=0.5, trust_env=False).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.1)
    raise RuntimeError("timeout " + url)


def signed(key, payload: bytes, sender="BANK_A", ts=None, nonce=None, idem=None) -> dict:
    ts = str(ts if ts is not None else int(time.time() * 1000))
    nonce = nonce or uuid4().hex
    idem = idem or str(uuid4())
    envelope = "\n".join(["NAPAS-LOCAL-ED25519-V2", "POST", "/v1/gateway/message", sender, ts, nonce, idem, hashlib.sha256(payload).hexdigest()])
    return {
        "Content-Type": "application/xml",
        "X-Participant-ID": sender,
        "X-Timestamp": ts,
        "X-Nonce": nonce,
        "Idempotency-Key": idem,
        "X-Signature": base64.b64encode(key.sign(envelope.encode("ascii"))).decode(),
    }


def keyed(request: httpx.Request) -> None:
    if request.method in {"POST", "PATCH"} and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())


with tempfile.TemporaryDirectory(prefix="napas-flow1-") as tmp, ExitStack() as stack:
    d = Path(tmp)
    database_url = stack.enter_context(temporary_database())
    gw, pp = port(), port()
    admin_key, lookup_key = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NAPAS_", "BANK_DEMO_"))}
    env.update(
        {
            "NAPAS_DATABASE_URL": database_url.render_as_string(hide_password=False),
            "NAPAS_HOST": "127.0.0.1",
            "NAPAS_PORT": str(gw),
            "NAPAS_INTERNAL_KEY": secrets.token_urlsafe(32),
            "NAPAS_PARTICIPANTS_URL": f"http://127.0.0.1:{pp}",
            "NAPAS_PARTICIPANTS_LOOKUP_KEY": lookup_key,
            "NAPAS_PARTICIPANTS_HOST": "127.0.0.1",
            "NAPAS_PARTICIPANTS_PORT": str(pp),
            "NAPAS_PARTICIPANTS_ADMIN_KEY": admin_key,
            "NAPAS_PARTICIPANTS_GATEWAY_LOOKUP_KEY": lookup_key,
            "NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET": base64.b64encode(secrets.token_bytes(32)).decode(),
            "PYTHONIOENCODING": "utf-8",
        }
    )
    # Không đặt NAPAS_LOCAL_SIGNED_INGRESS: dùng default của entrypoint.
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "database/alembic.ini", "upgrade", "head"], cwd=ROOT, env=env, check=True, capture_output=True
    )
    procs = []
    try:
        for folder in ["services/participants", "services/gateway"]:
            log = (d / (Path(folder).name + ".log")).open("w")
            procs.append(subprocess.Popen([sys.executable, "main.py"], cwd=ROOT / folder, env=env, stdout=log, stderr=log))
        P, G = f"http://127.0.0.1:{pp}", f"http://127.0.0.1:{gw}"
        wait(P + "/health", procs[0])
        wait(G + "/health", procs[1])
        admin = httpx.Client(base_url=P, headers={"X-Admin-Key": admin_key}, trust_env=False, timeout=10, event_hooks={"request": [keyed]})
        gateway = httpx.Client(base_url=G, trust_env=False, timeout=10)
        # 1. Vòng đời thành viên: duyệt INACTIVE, nhận khóa một lần, chứng minh sở hữu khóa, kích hoạt ACTIVE.
        keys = {}
        for code in ["BANK_A", "BANK_B"]:
            app = admin.post(
                "/v1/membership-applications",
                json={
                    "legal_name": code,
                    "registration_number": code,
                    "representative_name": "Demo",
                    "technical_contact_name": "Demo",
                    "technical_contact_email": "demo@example.test",
                    "document_refs": ["demo"],
                },
            )
            approved = admin.post(f"/v1/membership-applications/{app.json()['id']}/approve", json={"participant_code": code, "reason": "demo"})
            check(
                f"{code} approve -> INACTIVE, không xuất PEM admin",
                (approved.status_code, approved.json()["status"], approved.json()["private_key"]),
                (201, "INACTIVE", None),
            )
            check(
                f"{code} kích hoạt trước proof -> 409",
                admin.patch(f"/v1/participants/{code}/status", json={"status": "ACTIVE", "reason": "x"}).status_code,
                409,
            )
            password = secrets.token_urlsafe(24)
            admin.put(f"/v1/member/credentials/{code}", json={"password": password})
            with httpx.Client(base_url=P, headers={"Origin": "http://localhost:3000"}, trust_env=False, event_hooks={"request": [keyed]}) as member:
                login = member.post("/v1/member/login", json={"code": code, "password": password})
                member.headers["Cookie"] = "napas_member_session=" + login.cookies["napas_member_session"]
                check(f"{code} challenge trước claim -> 409", member.post("/v1/member/key-registration/challenge").status_code, 409)
                claim = member.post("/v1/member/private-key")
                check(f"{code} claim khóa lần 1", claim.status_code, 200)
                check(f"{code} claim lần 2 -> 409", member.post("/v1/member/private-key").status_code, 409)
                keys[code] = serialization.load_pem_private_key(claim.content, password=None)
                text = member.post("/v1/member/key-registration/challenge").json()["challenge"]
                wrong = Ed25519PrivateKey.generate().sign(text.encode())
                check(
                    f"{code} proof bằng khóa khác -> 409",
                    member.post("/v1/member/key-registration", json={"challenge": text, "signature": base64.b64encode(wrong).decode()}).status_code,
                    409,
                )
                text = member.post("/v1/member/key-registration/challenge").json()["challenge"]
                proof = {"challenge": text, "signature": base64.b64encode(keys[code].sign(text.encode())).decode()}
                check(f"{code} proof đúng", member.post("/v1/member/key-registration", json=proof).status_code, 200)
                portal_cookie = member.headers["Cookie"]
            if code == "BANK_A":
                check(
                    "BANK_A INACTIVE ký đúng -> 401",
                    gateway.post(
                        "/v1/gateway/message", content=message("M-INACTIVE"), headers=signed(keys["BANK_A"], message("M-INACTIVE"))
                    ).status_code,
                    401,
                )
            check(
                f"{code} kích hoạt sau proof",
                admin.patch(f"/v1/participants/{code}/status", json={"status": "ACTIVE", "reason": "x"}).status_code,
                200,
            )

        # 2. Tiếp nhận lệnh ký và chống trùng hai lớp: nonce, Idempotency-Key, MsgId, UETR.
        a = keys["BANK_A"]
        body = message("M-001")
        first_headers = signed(a, body)
        first = gateway.post("/v1/gateway/message", content=body, headers=first_headers)
        check(
            "ACTIVE ký đúng -> 201 RECEIVED/PENDING",
            (first.status_code, first.json().get("status"), first.json().get("verification_status")),
            (201, "RECEIVED", "PENDING"),
        )
        rid = first.json()["receipt_id"]
        idem = first_headers["Idempotency-Key"]
        r = gateway.post("/v1/gateway/message", content=body, headers=first_headers)
        check("gửi y nguyên (nonce cũ) -> 409 INGRESS_NONCE_REPLAYED", (r.status_code, r.json()["detail"]["code"]), (409, "INGRESS_NONCE_REPLAYED"))
        r = gateway.post("/v1/gateway/message", content=body, headers=signed(a, body, idem=idem))
        check(
            "ký lại nonce mới, cùng Idempotency-Key -> 201 cùng receipt + Idempotent-Replayed",
            (r.status_code, r.json()["receipt_id"], r.headers.get("idempotent-replayed")),
            (201, rid, "true"),
        )
        r = gateway.post("/v1/gateway/message", content=body + b" ", headers=signed(a, body + b" ", idem=idem))
        check(
            "cùng Idempotency-Key, bytes khác -> 422 IDEMPOTENCY_KEY_REUSED",
            (r.status_code, r.json()["detail"]["code"]),
            (422, "IDEMPOTENCY_KEY_REUSED"),
        )
        r = gateway.post("/v1/gateway/message", content=body, headers=signed(a, body))
        check(
            "Idempotency-Key mới, cùng MsgId -> 409 INGRESS_DUPLICATE_MESSAGE kèm receipt",
            (r.status_code, r.json()["detail"]["code"], r.json()["detail"].get("receipt_id")),
            (409, "INGRESS_DUPLICATE_MESSAGE", rid),
        )
        dup = message("M-UETR", UETRS["M-001"])
        r = gateway.post("/v1/gateway/message", content=dup, headers=signed(a, dup))
        check(
            "MsgId mới, UETR đã dùng -> 409 INGRESS_DUPLICATE_UETR không lộ receipt",
            (r.status_code, r.json()["detail"]["code"], "receipt_id" in r.json()["detail"]),
            (409, "INGRESS_DUPLICATE_UETR", False),
        )
        nokey = {k: v for k, v in signed(a, body).items() if k != "Idempotency-Key"}
        r = gateway.post("/v1/gateway/message", content=body, headers=nokey)
        check("thiếu Idempotency-Key -> 400 IDEMPOTENCY_KEY_REQUIRED", (r.status_code, r.json()["detail"]["code"]), (400, "IDEMPOTENCY_KEY_REQUIRED"))
        # 3. Từ chối chữ ký sai, thời gian lệch, giả danh ngân hàng khác.
        swapped = {**signed(a, body), "Idempotency-Key": str(uuid4())}
        check("đổi Idempotency-Key sau khi ký -> 401", gateway.post("/v1/gateway/message", content=body, headers=swapped).status_code, 401)
        check("đổi bytes giữ chữ ký -> 401", gateway.post("/v1/gateway/message", content=body + b"\n", headers=first_headers).status_code, 401)
        check(
            "khóa sai -> 401", gateway.post("/v1/gateway/message", content=body, headers=signed(Ed25519PrivateKey.generate(), body)).status_code, 401
        )
        nosig = {k: v for k, v in signed(a, body).items() if k != "X-Signature"}
        check(
            "cookie portal không chữ ký -> 401",
            gateway.post("/v1/gateway/message", content=body, headers={**nosig, "Cookie": portal_cookie}).status_code,
            401,
        )
        check("chữ ký base64 sai -> 401", gateway.post("/v1/gateway/message", content=body, headers={**nosig, "X-Signature": "%%%"}).status_code, 401)
        now = int(time.time() * 1000)
        check("timestamp -301s -> 401", gateway.post("/v1/gateway/message", content=body, headers=signed(a, body, ts=now - 301_000)).status_code, 401)
        check("timestamp +301s -> 401", gateway.post("/v1/gateway/message", content=body, headers=signed(a, body, ts=now + 301_000)).status_code, 401)
        reuse = signed(a, body + b" ", nonce=first_headers["X-Nonce"])
        check("nonce cũ, envelope khác -> 409", gateway.post("/v1/gateway/message", content=body + b" ", headers=reuse).status_code, 409)
        check(
            "cùng MsgId, bytes khác, ký đúng -> 409",
            gateway.post("/v1/gateway/message", content=body + b" ", headers=signed(a, body + b" ")).status_code,
            409,
        )
        fake = reverse("M-FAKE")
        check(
            "giả danh BANK_B (DbtrAgt BANK_B) bằng khóa A -> 401",
            gateway.post("/v1/gateway/message", content=fake, headers=signed(a, fake, sender="BANK_B")).status_code,
            401,
        )
        # 4. Trạng thái thành viên được đánh giá tại thời điểm tiếp nhận.
        admin.patch("/v1/participants/BANK_B/status", json={"status": "SUSPENDED", "reason": "x"})
        r = gateway.post("/v1/gateway/message", content=message("M-002"), headers=signed(a, message("M-002")))
        check("bên nhận SUSPENDED -> 422 PARTICIPANT_UNACCEPTABLE", (r.status_code, r.json()["detail"]["code"]), (422, "PARTICIPANT_UNACCEPTABLE"))
        admin.patch("/v1/participants/BANK_B/status", json={"status": "ACTIVE", "reason": "x"})
        admin.patch("/v1/participants/BANK_A/status", json={"status": "SUSPENDED", "reason": "x"})
        check("bên gửi SUSPENDED -> 401", gateway.post("/v1/gateway/message", content=body, headers=signed(a, body)).status_code, 401)
        admin.patch("/v1/participants/BANK_A/status", json={"status": "ACTIVE", "reason": "x"})
        check(
            "khôi phục ACTIVE, gửi lại cùng khóa -> cùng receipt",
            gateway.post("/v1/gateway/message", content=body, headers=signed(a, body, idem=idem)).json()["receipt_id"],
            rid,
        )
        admin.patch("/v1/participants/BANK_A/status", json={"status": "TERMINATED", "reason": "x"})
        check("bên gửi TERMINATED -> 401", gateway.post("/v1/gateway/message", content=body, headers=signed(a, body)).status_code, 401)
        # 5. Tách quyền: admin key và lookup key không dùng thay nhau.
        lookup = httpx.get(P + "/internal/v1/participants/BANK_B", headers={"X-Gateway-Key": admin_key}, trust_env=False)
        check("admin key không dùng được cho lookup nội bộ -> 401", lookup.status_code, 401)
        lookup = httpx.get(P + "/v1/participants/BANK_B", headers={"X-Admin-Key": lookup_key}, trust_env=False)
        check("lookup key không dùng được cho API quản trị -> 401", lookup.status_code, 401)
        check("gateway /ready", gateway.get("/ready").status_code, 200)
        check("gateway /ready/dependencies", gateway.get("/ready/dependencies").status_code, 200)
        # 6. Participants ngừng: gateway từ chối 503 nhưng /ready của chính gateway vẫn đạt.
        procs[0].terminate()
        procs[0].wait(10)
        r = gateway.post("/v1/gateway/message", content=reverse("M-003"), headers=signed(keys["BANK_B"], reverse("M-003"), sender="BANK_B"))
        check("participants offline -> 503", r.status_code, 503)
        check("gateway /ready khi participants offline vẫn 200 (không lỗi dây chuyền)", gateway.get("/ready").status_code, 200)
        check("gateway /ready/dependencies khi participants offline -> 503", gateway.get("/ready/dependencies").status_code, 503)
        # 7. Đối chiếu dữ liệu: chỉ một receipt/ủy quyền/handoff, chưa có payment.
        central = create_database_engine(database_url)
        with central.connect() as db:
            counts = [
                db.execute(sql(f"SELECT COUNT(*) FROM {t}")).scalar()
                for t in ["ingress_receipts", "ingress_local_authorizations", "ingress_handoffs", "switch_payments"]
            ]
            check("cuối: receipt/auth/handoff/payment", counts, [1, 1, 1, 0])
            check("verification_status", db.execute(sql("SELECT verification_status FROM ingress_receipts")).scalar(), "PENDING")
            check(
                "bản ghi idempotency gateway:message",
                db.execute(sql("SELECT COUNT(*) FROM idempotency_records WHERE scope='gateway:message'")).scalar(),
                1,
            )
            check("UETR lưu cùng ủy quyền", str(db.execute(sql("SELECT uetr FROM ingress_local_authorizations")).scalar()), UETRS["M-001"])
        central.dispose()
    finally:
        for p in procs:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
print(f"TOTAL {sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
