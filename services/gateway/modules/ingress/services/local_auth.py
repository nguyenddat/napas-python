import base64
import re
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from uuid import UUID

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException
from lxml import etree

from ..exceptions import ParticipantLookupUnavailableError
from ..schemas.messages import IngressHeaders
from .participants import participant_lookup

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"


def failure(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message})


def signed_bytes(payload: bytes, headers: IngressHeaders, path: str = "/v1/gateway/message") -> bytes:
    # Envelope V2 ký cả Idempotency-Key (rỗng với API chỉ đọc): đổi khóa sau khi ký sẽ làm hỏng chữ ký.
    return "\n".join(
        [
            "NAPAS-LOCAL-ED25519-V2",
            "POST",
            path,
            headers.x_participant_id,
            str(headers.x_timestamp),
            headers.x_nonce,
            headers.idempotency_key or "",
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

    # 2. Lấy khóa từ thành viên ACTIVE qua tra cứu quyền hẹp; không tin public key do request tự cung cấp.
    with participant_lookup() as lookup:
        participant = lookup(headers.x_participant_id)
    if participant.status != "ACTIVE":
        raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Thành viên không hoạt động.")
    try:
        pem = (participant.public_key or "").encode("ascii")
        public_key = serialization.load_pem_public_key(pem)
        if not isinstance(public_key, Ed25519PublicKey):
            raise ValueError
    except (ValueError, UnicodeError, UnsupportedAlgorithm) as error:
        raise ParticipantLookupUnavailableError from error

    # 3. Xác thực đúng nội dung envelope chuẩn hóa và hash bytes XML gốc; không canonicalize XML.
    try:
        signature = base64.b64decode(headers.x_signature, validate=True)
        if len(signature) != 64 or base64.b64encode(signature).decode("ascii") != headers.x_signature:
            raise ValueError
        public_key.verify(signature, signed_bytes(payload, headers, path))
    except (InvalidSignature, ValueError) as error:
        raise failure(401, "INGRESS_AUTHENTICATION_FAILED", "Chữ ký local không hợp lệ.") from error
    return sha256(pem).hexdigest()


def validate_profile(payload: bytes, participant: str, message_id: str) -> UUID:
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

    # 4.1. UETR bắt buộc dạng UUIDv4 chữ thường; là khóa chống trùng nghiệp vụ toàn hệ thống cùng với ngân hàng gửi + MsgId.
    uetr = transaction.findtext("p:PmtId/p:UETR", namespaces=ns) or ""
    try:
        value = UUID(uetr)
    except ValueError:
        value = None
    if value is None or value.version != 4 or str(value) != uetr:
        raise failure(422, "UNSUPPORTED_LOCAL_PROFILE", "Profile local yêu cầu UETR dạng UUIDv4 chữ thường.")
    return value
