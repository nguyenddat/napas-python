import argparse
import base64
import hashlib
import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

import httpx
import manage
import psycopg
from cryptography.hazmat.primitives import serialization

STATE = manage.PRIVATE / "acceptance.json"
ORIGIN = "http://localhost:3119"
EXPORT = Path("/data/escrow-source.json")
SOURCE = Path("/source-data/escrow-source.json")


def database():
    # Database toàn cục chỉ chạy PostgreSQL; psycopg dùng URL không kèm tên driver SQLAlchemy.
    return psycopg.connect(os.environ["NAPAS_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1))


def envelope(code):
    with database() as connection:
        return connection.execute("SELECT key_envelope FROM participants WHERE code=%s", (code,)).fetchone()[0]


def request(method, path, expected=200, headers=None, **options):
    with httpx.Client(base_url="http://participants:8001", trust_env=False, timeout=12) as client:
        response = client.request(method, path, headers={"Origin": ORIGIN, **(headers or {})}, **options)
    assert response.status_code == expected, f"{method} {path}: HTTP {response.status_code}, expected {expected}"
    return response


def admin():
    return {"X-Admin-Key": (manage.APP / "admin").read_text().strip()}


def login(code):
    response = request("POST", "/v1/member/login", json={"code": code, "password": (manage.PRIVATE / "member-password").read_text()})
    return {"Cookie": "napas_member_session=" + response.cookies["napas_member_session"]}


def rows():
    with database() as connection:
        return {
            code: [hashlib.sha256((value or "").encode()).hexdigest(), claimed and claimed.isoformat()]
            for code, value, claimed in connection.execute("SELECT code, key_envelope, key_claimed_at FROM participants")
        }


def approve(identifier, code, expected=201):
    return request(
        "POST",
        f"/v1/membership-applications/{identifier}/approve",
        expected,
        headers=admin(),
        json={"participant_code": code, "reason": "Kiểm tra KMS bằng dữ liệu giả."},
    )


def provision():
    assert not STATE.exists(), "Fixture already exists; do not overwrite it"
    prefix = "KMS-" + secrets.token_hex(4).upper()
    accounts = []
    for suffix in ["A", "B", "C"]:
        code = prefix + "-" + suffix
        application = request(
            "POST",
            "/v1/membership-applications",
            201,
            headers=admin(),
            json={
                "legal_name": "Ngân hàng kiểm tra KMS",
                "registration_number": code,
                "representative_name": "Demo",
                "technical_contact_name": "Demo",
                "technical_contact_email": "kms@example.test",
                "document_refs": ["demo/test.pdf"],
            },
        ).json()
        account = {"code": code, "application": application["id"]}
        if suffix != "C":
            approved = approve(application["id"], code).json()
            assert approved["private_key"] is None
            account["public_key"] = approved["public_key"]
            request("PUT", f"/v1/member/credentials/{code}", headers=admin(), json={"password": (manage.PRIVATE / "member-password").read_text()})
            assert request("GET", "/v1/member/me", headers=login(code)).json()["key_status"] == "AVAILABLE"
        accounts.append(account)
    assert accounts[0]["public_key"] != accounts[1]["public_key"]
    manage.save(STATE, json.dumps({"accounts": accounts, "rows": rows()}))
    print("PASS: approval escrow, independent public keys, member login")


def unavailable():
    state = json.loads(STATE.read_text())
    headers = login(state["accounts"][0]["code"])
    assert request("GET", "/v1/member/me", headers=headers).json()["key_status"] == "UNAVAILABLE"
    request("POST", "/v1/member/private-key", 503, headers=headers)
    pending = state["accounts"][2]
    approve(pending["application"], pending["code"], 503)
    assert request("GET", f"/v1/membership-applications/{pending['application']}", headers=admin()).json()["status"] == "PENDING"
    assert rows() == state["rows"]
    print("PASS: outage503, UNAVAILABLE, pending approval and ciphertext unchanged")


def credentials():
    state = json.loads(STATE.read_text())
    headers = login(state["accounts"][0]["code"])
    original = rows()
    token_path = manage.APP / "token"
    ca_path = manage.CA / "ca.pem"
    token, ca = token_path.read_bytes(), ca_path.read_bytes()

    def denied():
        assert request("GET", "/v1/member/me", headers=headers).json()["key_status"] == "UNAVAILABLE"
        request("POST", "/v1/member/private-key", 503, headers=headers)
        assert rows() == original

    try:
        manage.save(token_path, "", 1000)
        denied()
        token_path.unlink()
        denied()
        manage.save(token_path, token)
        denied()
        manage.save(token_path, token, 1000)
        manage.save(ca_path, "invalid CA", 1000)
        denied()
    finally:
        manage.save(token_path, token, 1000)
        manage.save(ca_path, ca, 1000)
    assert request("GET", "/v1/member/me", headers=headers).json()["key_status"] == "AVAILABLE"
    manage.call("auth/token/revoke-accessor", manage.operator_token(), {"accessor": (manage.PRIVATE / "app-accessor").read_text()}, expected=204)
    denied()
    manage.issue()
    assert request("GET", "/v1/member/me", headers=headers).json()["key_status"] == "AVAILABLE"
    print("PASS: missing/empty/unreadable/revoked token, invalid CA, atomic replacement through live mounts")


def rotation():
    state = json.loads(STATE.read_text())
    before = envelope(state["accounts"][1]["code"])
    manage.call("transit/keys/napas-member-escrow/rotate", manage.operator_token())
    for account in state["accounts"][:2]:
        assert request("GET", "/v1/member/me", headers=login(account["code"])).json()["key_status"] == "AVAILABLE"
    account = state["accounts"][2]
    approved = approve(account["application"], account["code"]).json()
    assert approved["private_key"] is None
    after = envelope(account["code"])
    assert before.split(":")[3] != after.split(":")[3]
    print("PASS: old ciphertext decrypts after rotation; new escrow uses new key version")


def claim():
    state = json.loads(STATE.read_text())
    request("POST", "/v1/member/private-key", 401)
    for account in state["accounts"][:2]:
        headers = login(account["code"])
        request("POST", "/v1/member/private-key?code=OTHER", 422, headers=headers)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: request_claim(headers), range(2)))
        assert sorted(response.status_code for response in responses) == [200, 409]
        response = next(response for response in responses if response.status_code == 200)
        assert response.headers["cache-control"] == "no-store"
        private = serialization.load_pem_private_key(response.content, password=None)
        serialization.load_pem_public_key(account["public_key"].encode()).verify(private.sign(b"kms-acceptance"), b"kms-acceptance")
        request("POST", "/v1/member/private-key", 409, headers=headers)
        assert request("GET", "/v1/member/me", headers=headers).json()["key_status"] == "CLAIMED"
    print("PASS: own PEM matches public key, concurrent loser409, repeat/cross/anonymous denial")


def request_claim(headers):
    with httpx.Client(base_url="http://participants:8001", trust_env=False, timeout=12) as client:
        return client.post("/v1/member/private-key", headers={"Origin": ORIGIN, **headers})


def export():
    # Bản xuất chỉ gồm UUID, ciphertext và public key để diễn tập restore ở project tách biệt; không có PEM/token.
    with database() as connection:
        pending = connection.execute("SELECT id, key_envelope, public_key FROM participants WHERE key_envelope IS NOT NULL").fetchall()
    assert pending, "Need pending escrow to export"
    manage.save(EXPORT, json.dumps([[str(identifier), value, public] for identifier, value, public in pending]))
    print(f"PASS: exported {len(pending)} pending escrow rows for restore drill")


def restored():
    manage.unseal()
    manage.issue()
    manage.verify()
    token = (manage.APP / "token").read_text().strip()
    pending = json.loads(SOURCE.read_text(encoding="ascii"))
    assert pending, "Need pending escrow to verify restored key versions"
    for identifier, value, public in pending:
        plaintext = manage.call(
            "transit/decrypt/napas-member-escrow",
            token,
            {
                "ciphertext": value.removeprefix("openbao:v1:"),
                "associated_data": base64.b64encode(str(UUID(identifier)).encode()).decode(),
            },
        ).json()["data"]["plaintext"]
        private = serialization.load_pem_private_key(base64.b64decode(plaintext), password=None)
        serialization.load_pem_public_key(public.encode()).verify(private.sign(b"restore-check"), b"restore-check")
    print(f"PASS: restored snapshot decrypts {len(pending)} pending member escrows; source export mounted read-only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kiểm tra stack KMS giả; không in PEM/token/ciphertext.")
    parser.add_argument("phase", choices=["provision", "unavailable", "credentials", "rotation", "export", "claim", "restored"])
    args = parser.parse_args()
    try:
        globals()[args.phase]()
    except Exception as error:
        print("FAILED:", str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__)
        raise SystemExit(1) from None
