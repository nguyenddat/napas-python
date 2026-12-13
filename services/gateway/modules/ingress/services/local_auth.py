import base64
import re
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

import httpx
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException
from lxml import etree

from core.settings import get_settings

from ..schemas.messages import IngressHeaders

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"


def failure(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def signed_bytes(payload: bytes, headers: IngressHeaders, path: str = "/v1/gateway/message") -> bytes:
    return "\n".join(
        [
            "NAPAS-LOCAL-ED25519-V1",
            "POST",
            path,
            headers.x_participant_id,
            str(headers.x_timestamp),
            headers.x_nonce,
            sha256(payload).hexdigest(),
        ]
    ).encode("ascii")


def authenticate(payload: bytes, headers: IngressHeaders, received_at: datetime, path: str = "/v1/gateway/message") -> str:
    # 1. Kiểm tra profile ký local và cửa sổ thời gian; không thay đặc tả rail NAPAS thật.
    if (
        re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", headers.x_participant_id) is None
        or re.fullmatch(r"[A-Za-z0-9_-]{16,128}", headers.x_nonce) is None
        or not headers.x_signature
    ):
        raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Header ký local không hợp lệ.")
    if abs(int(received_at.timestamp() * 1000) - headers.x_timestamp) > 300_000:
        raise failure(401, "INGRESS_TIMESTAMP_EXPIRED", "Thời gian ký nằm ngoài cửa sổ local 300 giây.")

    # 2. Lấy khóa từ thành viên ACTIVE qua HTTP; không tin public key do request tự cung cấp.
    settings = get_settings()
    if settings.participants_key is None:
        raise failure(503, "INGRESS_AUTH_NOT_CONFIGURED", "Chưa cấu hình kết nối xác thực thành viên.")
    try:
        with httpx.Client(timeout=5, follow_redirects=False, trust_env=False) as client:
            response = client.get(
                settings.participants_url.rstrip("/") + f"/v1/participants/{headers.x_participant_id}",
                headers={"X-Admin-Key": settings.participants_key.get_secret_value()},
            )
        if response.status_code == 404:
            raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Thành viên không hợp lệ.")
        response.raise_for_status()
        participant = response.json()
        if participant["code"] != headers.x_participant_id or participant["status"] != "ACTIVE":
            raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Thành viên không hoạt động.")
        pem = participant["public_key"].encode("ascii")
        public_key = serialization.load_pem_public_key(pem)
        if not isinstance(public_key, Ed25519PublicKey):
            raise ValueError
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError, UnsupportedAlgorithm) as error:
        raise failure(503, "PARTICIPANTS_UNAVAILABLE", "Không đọc được khóa thành viên hợp lệ.") from error

    # 3. Xác thực đúng nội dung envelope chuẩn hóa và hash bytes XML gốc; không canonicalize XML.
    try:
        signature = base64.b64decode(headers.x_signature, validate=True)
        if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != headers.x_signature:
            raise ValueError
        public_key.verify(signature, signed_bytes(payload, headers, path))
    except (InvalidSignature, ValueError) as error:
        raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Chữ ký local không hợp lệ.") from error
    return sha256(pem).hexdigest()


def validate_profile(payload: bytes, participant: str, message_id: str) -> None:
    # 4. Sau XSD/chữ ký, kiểm tra tập nghiệp vụ local một lệnh VND, khớp ngân hàng gửi.
    root = etree.fromstring(payload, parser=etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False))
    ns = {"p": NAMESPACE}
    message = root.find("p:FIToFICstmrCdtTrf", ns)
    transactions = message.findall("p:CdtTrfTxInf", ns)
    if len(transactions) != 1 or message.findtext("p:GrpHdr/p:NbOfTxs", namespaces=ns) != "1":
        raise failure(422, "UNSUPPORTED_LOCAL_PROFILE", "Profile local chỉ nhận một giao dịch.")
    transaction = transactions[0]
    source = transaction.findtext("p:DbtrAgt/p:FinInstnId/p:Othr/p:Id", namespaces=ns) or ""
    destination = transaction.findtext("p:CdtrAgt/p:FinInstnId/p:Othr/p:Id", namespaces=ns) or ""
    amount_node = transaction.find("p:IntrBkSttlmAmt", ns)
    amount = Decimal(amount_node.text)
    if (
        source != participant
        or source == destination
        or re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", destination) is None
        or amount_node.get("Ccy") != "VND"
        or amount != amount.to_integral_value()
        or not 0 < amount <= 999_999_999_999
        or message.findtext("p:GrpHdr/p:SttlmInf/p:SttlmMtd", namespaces=ns) != "CLRG"
        or message.findtext("p:GrpHdr/p:SttlmInf/p:ClrSys/p:Prtry", namespaces=ns) != "BANK_DEMO"
        or transaction.findtext("p:PmtId/p:EndToEndId", namespaces=ns) != message_id
        or not transaction.findtext("p:DbtrAcct/p:Id/p:Othr/p:Id", namespaces=ns)
        or not transaction.findtext("p:CdtrAcct/p:Id/p:Othr/p:Id", namespaces=ns)
    ):
        raise failure(422, "UNSUPPORTED_LOCAL_PROFILE", "Nội dung không khớp profile local BANK_DEMO nguyên VND.")
