import argparse
import base64
import ipaddress
import json
import os
import secrets
import ssl
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

PRIVATE = Path("/private/operator")
APP = Path("/private/app")
CA = Path("/private/ca")
SERVER = Path("/private/server")
BACKUP = Path("/private/backup")
POLICY = "napas-member-app"
# OpenBao 2.7.3 so khớp allowed_parameters theo giá trị scalar trước khi API chuẩn hóa danh sách policy.
APP_REQUEST = {"policies": POLICY, "ttl": "8h", "explicit_max_ttl": "8h", "renewable": False, "no_default_policy": True}


def save(path: Path, value: str | bytes, group: int = 0):
    temporary = path.with_suffix(".next")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(value.encode("ascii") if isinstance(value, str) else value)
            stream.flush()
            os.fsync(stream.fileno())
        os.chown(temporary, 0, group)
        os.chmod(temporary, 0o640 if group else 0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def call(path: str, token: str | None = None, payload=None, method="POST", expected=200):
    context = ssl.create_default_context(cafile=str(CA / "ca.pem"))
    with httpx.Client(verify=context, trust_env=False, follow_redirects=False, timeout=10) as client:
        response = client.request(method, "https://openbao:8200/v1/" + path, headers={"X-Vault-Token": token} if token else {}, json=payload)
    if response.status_code != expected:
        raise RuntimeError(f"OpenBao {path}: HTTP {response.status_code}, expected {expected}")
    return response


def operator_token():
    return (PRIVATE / "operator").read_text(encoding="ascii").strip()


def issue():
    # 1. Role/ACL cố định giới hạn policy và tuổi thọ; xác minh response trước atomic replace.
    auth = call("auth/token/create/" + POLICY, operator_token(), APP_REQUEST).json()["auth"]
    if set(auth["policies"]) != {POLICY} or auth["renewable"] or auth["orphan"] or not 0 < auth["lease_duration"] <= 28800:
        raise RuntimeError("Unexpected app token policy/lifetime")
    save(APP / "token", auth["client_token"], 1000)
    save(PRIVATE / "app-accessor", auth["accessor"])
    return {"ttl_seconds": auth["lease_duration"], "renewable": auth["renewable"], "orphan": auth["orphan"]}


def prepare():
    # 1. Directory mount ngoài build context, root ghi; app chỉ đọc group 1000.
    for directory in [APP, CA, SERVER, PRIVATE]:
        directory.mkdir(parents=True, exist_ok=True)
        os.chown(directory, 0, 0 if directory == PRIVATE else 1000)
        os.chmod(directory, 0o700 if directory == PRIVATE else 0o750)
    # 1.1. Thư mục xuất escrow cho diễn tập restore chỉ root đọc/ghi; database nằm ở PostgreSQL, không ở volume này.
    for directory in [BACKUP, Path("/data")]:
        directory.mkdir(parents=True, exist_ok=True)
        os.chown(directory, 0, 0)
        os.chmod(directory, 0o700)
    for directory in [Path("/bao/data"), Path("/bao/audit")]:
        os.chown(directory, 1000, 1000)
        os.chmod(directory, 0o700)
    if (CA / "ca.pem").exists() or (SERVER / "server-key.pem").exists():
        raise RuntimeError("TLS already prepared; refusing to replace trust material")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "NAPAS local KMS demo CA")])
    now = datetime.now(UTC)
    ca = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
        .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
        .sign(key, hashes.SHA256())
    )
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "openbao")]))
        .issuer_name(name)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("openbao"), x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
        .sign(key, hashes.SHA256())
    )
    save(CA / "ca.pem", ca.public_bytes(serialization.Encoding.PEM), 1000)
    save(PRIVATE / "ca-key.pem", key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    save(SERVER / "server.pem", certificate.public_bytes(serialization.Encoding.PEM), 1000)
    save(
        SERVER / "server-key.pem",
        server_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()),
        1000,
    )
    save(APP / "admin", secrets.token_urlsafe(40), 1000)
    save(PRIVATE / "member-password", secrets.token_urlsafe(24))


def unseal():
    # shortcut: file recovery chứa đủ shares chỉ cho demo local, phân phối ra hai người trước khi cần kiểm soát kép.
    shares = json.loads((PRIVATE / "unseal.json").read_text(encoding="ascii"))
    for share in shares[:2]:
        call("sys/unseal", payload={"key": share})
    for _ in range(50):
        try:
            call("sys/health", method="GET")
            return
        except RuntimeError:
            time.sleep(0.2)
    raise RuntimeError("OpenBao did not become active after unseal")


def recover_bootstrap():
    # 1. Chỉ dùng trong cửa sổ recovery local đã bật API quorum; tắt lại listener ngay sau đó.
    attempt = call("sys/generate-root/attempt", payload={}).json()
    shares = json.loads((PRIVATE / "unseal.json").read_text(encoding="ascii"))
    for share in shares[:2]:
        result = call("sys/generate-root/update", payload={"nonce": attempt["nonce"], "key": share}).json()
    if not result["complete"]:
        raise RuntimeError("Root recovery quorum incomplete")
    encoded = result["encoded_token"]
    data = base64.b64decode(encoded + "=" * (-len(encoded) % 4))
    otp = attempt["otp"].encode("ascii")
    if len(data) != len(otp):
        raise RuntimeError("Unexpected root recovery format")
    save(PRIVATE / "bootstrap", bytes(a ^ b for a, b in zip(data, otp)))


def initialize(test_expiry=False):
    # 1. Init một lần; lưu recovery ngoài app, không in root/token/shares.
    if not call("sys/init", method="GET").json()["initialized"]:
        initialized = call("sys/init", payload={"secret_shares": 3, "secret_threshold": 2}).json()
        save(PRIVATE / "unseal.json", json.dumps(initialized["keys_base64"]))
        save(PRIVATE / "bootstrap", initialized["root_token"])
    if not (PRIVATE / "bootstrap").exists():
        raise RuntimeError("Already initialized; use unseal/issue or explicit recovery, never reset volumes")
    root = (PRIVATE / "bootstrap").read_text(encoding="ascii").strip()
    unseal()
    # 2. Root bootstrap chỉ tạo mount/key/policy/role và operator orphan có lifetime hữu hạn.
    mounts = call("sys/mounts", root, method="GET").json()["data"]
    if "transit/" not in mounts:
        call("sys/mounts/transit", root, {"type": "transit"}, expected=204)
    call(
        "transit/keys/napas-member-escrow",
        root,
        {"type": "aes256-gcm96", "derived": False, "exportable": False, "allow_plaintext_backup": False},
        expected=200,
    )
    call("transit/config/keys", root, {"disable_upsert": True})
    for name, filename in [(POLICY, "app-policy.hcl"), ("napas-operator", "operator-policy.hcl")]:
        call("sys/policies/acl/" + name, root, {"policy": Path(__file__).with_name(filename).read_text(encoding="utf-8")}, expected=204)
    call(
        "auth/token/roles/" + POLICY,
        root,
        {
            "allowed_policies": [POLICY],
            "disallowed_policies": ["default", "root", "napas-operator"],
            "orphan": False,
            "renewable": False,
            "token_no_default_policy": True,
            "token_explicit_max_ttl": 28800,
        },
        expected=204,
    )
    auth = call(
        "auth/token/create",
        root,
        {"policies": ["napas-operator"], "no_parent": True, "no_default_policy": True, "ttl": "24h", "explicit_max_ttl": "24h", "renewable": False},
    ).json()["auth"]
    if not auth["orphan"] or auth["renewable"] or set(auth["policies"]) != {"napas-operator"} or not 0 < auth["lease_duration"] <= 86400:
        raise RuntimeError("Unexpected operator token lifetime/policies")
    save(PRIVATE / "operator", auth["client_token"])
    lifetime = issue()
    if test_expiry:
        probe = call(
            "auth/token/create",
            root,
            {"policies": [POLICY], "no_parent": True, "no_default_policy": True, "ttl": "1s", "explicit_max_ttl": "1s", "renewable": False},
        ).json()["auth"]
        time.sleep(2)
        call("transit/encrypt/napas-member-escrow", probe["client_token"], {"plaintext": "dGVzdA=="}, expected=403)
    # 3. Revoke root rồi kiểm tra operator và app thực sự sống độc lập root.
    accessors = call("auth/token/accessors", root, method="LIST").json()["data"]["keys"]
    current = call("auth/token/lookup-self", root, method="GET").json()["data"]["accessor"]
    for accessor in accessors:
        info = call("auth/token/lookup-accessor", root, {"accessor": accessor}).json()["data"]
        if "root" in info["policies"] and accessor != current:
            call("auth/token/revoke-accessor", root, {"accessor": accessor}, expected=204)
    call("auth/token/revoke-self", root, expected=204)
    (PRIVATE / "bootstrap").unlink()
    call("auth/token/lookup-self", root, method="GET", expected=403)
    verify()
    return lifetime


def verify():
    token = (APP / "token").read_text(encoding="ascii").strip()
    operator = operator_token()
    data = call("auth/token/lookup-self", operator, method="GET").json()["data"]
    assert data["orphan"] and not data["renewable"] and set(data["policies"]) == {"napas-operator"}
    key = call("transit/keys/napas-member-escrow", operator, method="GET").json()["data"]
    assert key["type"] == "aes256-gcm96" and not key["exportable"] and not key["allow_plaintext_backup"]
    aad = base64.b64encode(b"11111111-1111-4111-8111-111111111111").decode()
    plaintext = base64.b64encode(b"disposable ACL check").decode()
    encrypted = call("transit/encrypt/napas-member-escrow", token, {"plaintext": plaintext, "associated_data": aad}).json()["data"]["ciphertext"]
    assert (
        call("transit/decrypt/napas-member-escrow", token, {"ciphertext": encrypted, "associated_data": aad}).json()["data"]["plaintext"] == plaintext
    )
    for path, method in [
        ("auth/token/create", "POST"),
        ("auth/token/renew-self", "POST"),
        ("auth/token/lookup-self", "GET"),
        ("sys/policies/acl/test", "POST"),
        ("transit/keys/napas-member-escrow", "POST"),
        ("transit/keys/napas-member-escrow/rotate", "POST"),
        ("transit/export/encryption-key/napas-member-escrow", "GET"),
        ("transit/backup/napas-member-escrow", "GET"),
    ]:
        call(path, token, method=method, expected=403)
    for payload in [
        {**APP_REQUEST, "policies": ["root"]},
        {**APP_REQUEST, "ttl": "24h"},
        {**APP_REQUEST, "renewable": True},
        {**APP_REQUEST, "no_default_policy": False},
        {**APP_REQUEST, "policies": ["napas-operator"]},
        {**APP_REQUEST, "policies": "default"},
        {**APP_REQUEST, "explicit_max_ttl": "24h"},
        {**APP_REQUEST, "no_parent": True},
        {key: value for key, value in APP_REQUEST.items() if key != "policies"},
    ]:
        call("auth/token/create/" + POLICY, operator, payload, expected=403)
    call("auth/token/create", operator, APP_REQUEST, expected=403)
    call("auth/token/roles/" + POLICY, operator, {}, expected=403)
    call("transit/decrypt/napas-member-escrow", operator, {}, expected=403)
    call("transit/export/encryption-key/napas-member-escrow", operator, method="GET", expected=403)


def main():
    parser = argparse.ArgumentParser(description="Vận hành OpenBao local riêng; không in secret.")
    parser.add_argument(
        "action", choices=["prepare", "init", "unseal", "issue", "verify", "revoke-app", "rotate", "snapshot", "restore", "recover-bootstrap"]
    )
    parser.add_argument("--apply", action="store_true", help="Bắt buộc cho restore vào kho thử đã dừng app.")
    parser.add_argument("--test-expiry", action="store_true", help="Chỉ init kho giả: thêm token probe 1 giây để kiểm tra hết hạn.")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
    elif args.action == "init":
        print(json.dumps(initialize(args.test_expiry)))
    elif args.action == "unseal":
        unseal()
    elif args.action == "recover-bootstrap":
        if not args.apply:
            raise RuntimeError("Recovery requires --apply and trusted quorum custody")
        recover_bootstrap()
    elif args.action == "issue":
        print(json.dumps(issue()))
    elif args.action == "verify":
        verify()
    elif args.action == "revoke-app":
        call("auth/token/revoke-accessor", operator_token(), {"accessor": (PRIVATE / "app-accessor").read_text(encoding="ascii")}, expected=204)
    elif args.action == "rotate":
        call("transit/keys/napas-member-escrow/rotate", operator_token())
    elif args.action == "snapshot":
        save(BACKUP / "raft.snap", call("sys/storage/raft/snapshot", operator_token(), method="GET").content)
    elif args.action == "restore":
        if not args.apply:
            raise RuntimeError("Restore requires --apply and a stopped disposable app")
        with httpx.Client(verify=ssl.create_default_context(cafile=str(CA / "ca.pem")), trust_env=False, timeout=20) as client:
            response = client.post(
                "https://openbao:8200/v1/sys/storage/raft/snapshot",
                headers={"X-Vault-Token": operator_token()},
                content=(BACKUP / "raft.snap").read_bytes(),
            )
            if response.status_code != 204:
                raise RuntimeError(f"Restore HTTP {response.status_code}")
    print(f"OK: {args.action}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        detail = str(error) if type(error) is RuntimeError else type(error).__name__
        print(f"FAILED: {detail}; không in response hoặc credential.")
        raise SystemExit(1) from None
