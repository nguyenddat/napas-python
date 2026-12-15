import argparse
import asyncio
import base64
import os
import secrets
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from math import ceil
from uuid import uuid4

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"


def add_idempotency_key(request: httpx.Request) -> None:
    if request.method in {"POST", "PATCH"} and "idempotency-key" not in request.headers:
        request.headers["Idempotency-Key"] = str(uuid4())


def admin_client(url: str) -> httpx.Client:
    return httpx.Client(
        base_url=url,
        headers={"X-Admin-Key": os.environ["NAPAS_PARTICIPANTS_ADMIN_KEY"]},
        timeout=20,
        trust_env=False,
        event_hooks={"request": [add_idempotency_key]},
    )


def provision(participants: str, origin: str, code: str) -> Ed25519PrivateKey:
    # 1. Thành viên thử tải riêng, mã ngẫu nhiên theo lượt chạy: không đụng ngân hàng demo, khóa chỉ nằm trong bộ nhớ tiến trình.
    password = secrets.token_urlsafe(18)
    with admin_client(participants) as admin:
        created = admin.post(
            "/v1/membership-applications",
            json={
                "legal_name": f"Thử tải {code}",
                "registration_number": f"LOAD-{code}",
                "representative_name": "Thử tải",
                "technical_contact_name": "Thử tải",
                "technical_contact_email": f"{code.lower()}@example.test",
                "document_refs": ["loadtest-only"],
            },
        )
        created.raise_for_status()
        admin.post(
            f"/v1/membership-applications/{created.json()['id']}/approve", json={"participant_code": code, "reason": "Thành viên thử tải"}
        ).raise_for_status()
        admin.put(f"/v1/member/credentials/{code}", json={"password": password}).raise_for_status()
        # 2. Nhận khóa và chứng minh sở hữu qua cổng thành viên như ngân hàng thật, rồi quản trị kích hoạt ACTIVE.
        with httpx.Client(
            base_url=participants + "/v1/member",
            headers={"Origin": origin},
            timeout=20,
            trust_env=False,
            event_hooks={"request": [add_idempotency_key]},
        ) as member:
            login = member.post("/login", json={"code": code, "password": password})
            login.raise_for_status()
            # Cookie jar của httpx không gửi lại cookie cho host một nhãn (participants); gắn phiên thủ công.
            member.headers["Cookie"] = "napas_member_session=" + login.cookies["napas_member_session"]
            member.cookies.clear()
            claimed = member.post("/private-key")
            claimed.raise_for_status()
            key = serialization.load_pem_private_key(claimed.content, password=None)
            challenge = member.post("/key-registration/challenge").json()["challenge"]
            signature = base64.b64encode(key.sign(challenge.encode("ascii"))).decode()
            member.post("/key-registration", json={"challenge": challenge, "signature": signature}).raise_for_status()
        admin.patch(f"/v1/participants/{code}/status", json={"status": "ACTIVE", "reason": "Thành viên thử tải"}).raise_for_status()
    return key


def message(sender: str, receiver: str, message_id: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="utf-8"?><Document xmlns="{NAMESPACE}"><FIToFICstmrCdtTrf><GrpHdr><MsgId>{message_id}</MsgId>'
        f"<CreDtTm>{datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%S')}</CreDtTm><NbOfTxs>1</NbOfTxs><SttlmInf><SttlmMtd>CLRG</SttlmMtd>"
        "<ClrSys><Prtry>BANK_DEMO</Prtry></ClrSys></SttlmInf></GrpHdr><CdtTrfTxInf><PmtId>"
        f'<EndToEndId>{message_id}</EndToEndId><UETR>{uuid4()}</UETR></PmtId><IntrBkSttlmAmt Ccy="VND">1000</IntrBkSttlmAmt><ChrgBr>SHAR</ChrgBr>'
        "<Dbtr><Nm>THU TAI</Nm></Dbtr><DbtrAcct><Id><Othr><Id>900001</Id></Othr></Id></DbtrAcct>"
        f"<DbtrAgt><FinInstnId><Othr><Id>{sender}</Id></Othr></FinInstnId></DbtrAgt>"
        f"<CdtrAgt><FinInstnId><Othr><Id>{receiver}</Id></Othr></FinInstnId></CdtrAgt>"
        "<Cdtr><Nm>THU TAI</Nm></Cdtr><CdtrAcct><Id><Othr><Id>900002</Id></Othr></Id></CdtrAcct>"
        "</CdtTrfTxInf></FIToFICstmrCdtTrf></Document>"
    ).encode()


def signed(key: Ed25519PrivateKey, sender: str, payload: bytes) -> dict:
    # Envelope V2: Idempotency-Key mới cho mỗi lệnh thử tải nằm trong nội dung ký.
    headers = {"Content-Type": "application/xml", "X-Participant-ID": sender, "X-Nonce": uuid4().hex, "Idempotency-Key": str(uuid4())}
    headers["X-Timestamp"] = str(int(datetime.now(UTC).timestamp() * 1000))
    envelope = "\n".join(
        [
            "NAPAS-LOCAL-ED25519-V2",
            "POST",
            "/v1/gateway/message",
            sender,
            headers["X-Timestamp"],
            headers["X-Nonce"],
            headers["Idempotency-Key"],
            sha256(payload).hexdigest(),
        ]
    )
    headers["X-Signature"] = base64.b64encode(key.sign(envelope.encode("ascii"))).decode("ascii")
    return headers


async def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo tải ký LOCAL_ED25519_V2 vào gateway qua nginx bằng các cặp thành viên thử tải riêng.")
    parser.add_argument("--gateway", default="http://nginx:8080")
    parser.add_argument("--participants", default="http://participants:8001")
    parser.add_argument("--origin", default="http://localhost:38030")
    parser.add_argument("--concurrency", type=int, default=32)
    parser.add_argument("--duration", type=int, default=120)
    parser.add_argument("--pairs", type=int, default=1)
    # In MsgId của mọi lệnh nhận 201 để đối chiếu với DB sau failover (kiểm chứng không mất lệnh đã xác nhận).
    parser.add_argument("--accepted-log", action="store_true")
    arguments = parser.parse_args()
    if arguments.duration < 1 or not 1 <= arguments.pairs <= arguments.concurrency:
        parser.error("Cần thời lượng dương và 1 <= số cặp <= số yêu cầu đồng thời.")
    prefix = "LOAD_" + secrets.token_hex(3).upper()
    pairs = []
    for index in range(arguments.pairs):
        pair_prefix = prefix if arguments.pairs == 1 else f"{prefix}_{index + 1}"
        sender, receiver = pair_prefix + "_A", pair_prefix + "_B"
        key = provision(arguments.participants, arguments.origin, sender)
        provision(arguments.participants, arguments.origin, receiver)
        pairs.append((sender, receiver, key))
        print(f"Thành viên thử tải: {sender} -> {receiver}", flush=True)
    print(f"Thử tiếp nhận: {arguments.pairs} cặp, tối đa {arguments.concurrency} yêu cầu đồng thời, {arguments.duration} giây", flush=True)

    # 3. Gửi song song trong khoảng thời gian cố định; ghi mã trạng thái và độ trễ, báo cáo theo từng 10 giây.
    codes: Counter = Counter()
    error_codes: Counter[tuple[int, str]] = Counter()
    latencies: list[float] = []
    accepted: dict[str, list[str]] = {sender: [] for sender, _, _ in pairs}
    in_flight = peak_in_flight = 0
    started = time.monotonic()
    deadline = started + arguments.duration

    async def run(client: httpx.AsyncClient, sender: str, receiver: str, key: Ed25519PrivateKey) -> None:
        nonlocal in_flight, peak_in_flight
        while time.monotonic() < deadline:
            message_id = "LT" + uuid4().hex[:30]
            payload = message(sender, receiver, message_id)
            request_started = time.monotonic()
            in_flight += 1
            peak_in_flight = max(peak_in_flight, in_flight)
            try:
                response = await client.post("/v1/gateway/message", content=payload, headers=signed(key, sender, payload))
                status = response.status_code
                if response.is_error and response.headers.get("content-type", "").startswith("application/json"):
                    try:
                        body = response.json()
                    except ValueError:
                        body = None
                    detail = body.get("detail") if isinstance(body, dict) else None
                    if isinstance(detail, dict) and isinstance(code := detail.get("code"), str):
                        error_codes[status, code] += 1
            except httpx.HTTPError as error:
                status = type(error).__name__
            finally:
                in_flight -= 1
            codes[status] += 1
            if status == 201 and arguments.accepted_log:
                accepted[sender].append(message_id)
            latencies.append(time.monotonic() - request_started)

    limits = httpx.Limits(max_connections=arguments.concurrency, max_keepalive_connections=arguments.concurrency)
    async with httpx.AsyncClient(base_url=arguments.gateway, timeout=15, trust_env=False, limits=limits) as client:
        workers = asyncio.gather(*(run(client, *pairs[index % len(pairs)]) for index in range(arguments.concurrency)))
        last, last_report = 0, started
        while not workers.done():
            await asyncio.wait({workers}, timeout=10)
            now = time.monotonic()
            total = sum(codes.values())
            print(f"t={now - started:5.0f}s  {(total - last) / (now - last_report):7.1f} req/s  in-flight={in_flight}  {dict(codes)}", flush=True)
            last, last_report = total, now
        await workers
    elapsed = time.monotonic() - started
    ordered = sorted(latencies)
    if not ordered:
        parser.exit(1, "Không gửi được yêu cầu nào trong thời gian thử tải.\n")
    total = len(ordered)
    print(
        f"TỔNG {total} request/{elapsed:.1f}s, {total / elapsed:.1f} req/s; in-flight cao nhất {peak_in_flight}; "
        f"HTTP 201: {codes[201]}/{total} ({codes[201] / total:.2%}); "
        f"mã {dict(codes)}; p50 {statistics.median(ordered) * 1000:.0f} ms, p95 {ordered[ceil(total * 0.95) - 1] * 1000:.0f} ms, "
        f"p99 {ordered[ceil(total * 0.99) - 1] * 1000:.0f} ms",
        flush=True,
    )
    if error_codes:
        print(f"Mã lỗi ứng dụng: {dict(error_codes)}", flush=True)
    if arguments.accepted_log:
        for sender, message_ids in accepted.items():
            for message_id in message_ids:
                print("ACCEPTED", message_id)
            print(f"ACCEPTED_TOTAL {len(message_ids)} sender {sender}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
