import base64
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID, uuid4
from xml.etree.ElementTree import Element, SubElement, tostring

import httpx
from config import get_settings
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"


def build_message(transfer: dict) -> bytes:
    root = Element("Document", xmlns=NAMESPACE)

    def add(parent: Element, name: str, value: str | None = None, **attributes: str) -> Element:
        node = SubElement(parent, name, attributes)
        node.text = value
        return node

    message = add(root, "FIToFICstmrCdtTrf")
    header = add(message, "GrpHdr")
    add(header, "MsgId", transfer["message_id"])
    add(header, "CreDtTm", transfer["created_at"])
    add(header, "NbOfTxs", "1")
    settlement = add(header, "SttlmInf")
    add(settlement, "SttlmMtd", "CLRG")
    add(add(settlement, "ClrSys"), "Prtry", "BANK_DEMO")
    transaction = add(message, "CdtTrfTxInf")
    add(add(transaction, "PmtId"), "EndToEndId", transfer["message_id"])
    add(transaction, "IntrBkSttlmAmt", str(transfer["amount"]), Ccy="VND")
    add(transaction, "ChrgBr", "SHAR")
    add(add(transaction, "Dbtr"), "Nm", transfer["sender_name"])
    add(add(add(add(transaction, "DbtrAcct"), "Id"), "Othr"), "Id", transfer["source_number"])
    add(add(add(add(transaction, "DbtrAgt"), "FinInstnId"), "Othr"), "Id", transfer["source_bank"])
    add(add(add(add(transaction, "CdtrAgt"), "FinInstnId"), "Othr"), "Id", transfer["destination_bank"])
    add(add(transaction, "Cdtr"), "Nm", transfer["recipient_name"])
    add(add(add(add(transaction, "CdtrAcct"), "Id"), "Othr"), "Id", transfer["destination_number"])
    if transfer["memo"]:
        add(add(transaction, "RmtInf"), "Ustrd", transfer["memo"])
    return tostring(root, encoding="utf-8", xml_declaration=True)


def submit(transfer: dict) -> tuple[str, str | None, str]:
    settings = get_settings()
    headers = {
        "Content-Type": "application/xml",
        "X-Participant-ID": transfer["source_bank"],
        "X-Nonce": uuid4().hex,
        "X-Timestamp": str(int(datetime.now(UTC).timestamp() * 1000)),
    }
    payload = build_message(transfer)
    # 1. Signer local đọc PEM phía server mỗi lần; cấu hình signer lỗi thì giữ UNKNOWN, không gửi unsigned.
    path = settings.signing_key_files.get(transfer["source_bank"])
    if path is not None:
        try:
            with path.open("rb") as stream:
                pem = stream.read(4097)
            if len(pem) > 4096:
                raise ValueError
            key = serialization.load_pem_private_key(pem, password=None)
            if not isinstance(key, Ed25519PrivateKey):
                raise ValueError
            envelope = "\n".join(
                [
                    "NAPAS-LOCAL-ED25519-V1",
                    "POST",
                    "/v1/gateway/message",
                    headers["X-Participant-ID"],
                    headers["X-Timestamp"],
                    headers["X-Nonce"],
                    sha256(payload).hexdigest(),
                ]
            ).encode("ascii")
            headers["X-Signature"] = base64.b64encode(key.sign(envelope)).decode("ascii")
        except (OSError, ValueError, TypeError, UnsupportedAlgorithm):
            return "UNKNOWN", None, "Signer local chưa sẵn sàng; giữ tiền để đối soát."
    # 2. Gửi bytes đã ký; không tự retry HTTP hoặc suy timeout thành thất bại tài chính.
    try:
        with httpx.Client(timeout=settings.gateway_timeout, follow_redirects=False, trust_env=False) as client:
            response = client.post(settings.gateway_url.rstrip("/") + "/v1/gateway/message", content=payload, headers=headers)
        if response.status_code in {413, 415, 422}:
            return "REJECTED", None, "Gateway từ chối định dạng thông điệp; đã giải phóng tiền giữ chỗ."
        if response.status_code == 201:
            result = response.json()
            if not isinstance(result["receipt_id"], str):
                raise ValueError
            receipt = str(UUID(result["receipt_id"]))
            if (
                result["status"] == "RECEIVED"
                and result["verification_status"] == "PENDING"
                and result["message_type"] == "pacs.008.001.08"
                and result["message_id"] == transfer["message_id"]
            ):
                return "RECEIVED", receipt, "NAPAS đã tiếp nhận, chờ xử lý; chưa chuyển tiền hoặc ghi có người nhận."
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return "UNKNOWN", None, "Chưa rõ kết quả gửi; giữ tiền để đối soát, không tự gửi lại."
