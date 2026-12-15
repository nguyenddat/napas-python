import base64
import json
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from uuid import UUID, uuid5

import httpx
from fastapi import HTTPException
from lxml import etree
from pydantic import SecretStr, TypeAdapter, ValidationError

from core.settings import get_settings
from services.switching.common.http_client import tls_context

from ..exceptions import failure
from ..schemas.payments import BankCode, Instruction

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
# V1: lệnh ký trước khi có Idempotency-Key/UETR còn trong outbox; V2: envelope ký cả Idempotency-Key, UETR bắt buộc.
SIGNED_PROFILES = {"LOCAL_ED25519_V1", "LOCAL_ED25519_V2"}
IDEMPOTENCY_NAMESPACE = UUID("6f1d3c2e-8b4a-4c55-9e0f-1a2b3c4d5e6f")


def request(method: str, url: str, header: str, key: SecretStr | None, idempotency_key: str | None = None, **kwargs) -> httpx.Response:
    if key is None:
        raise failure(503, "UPSTREAM_NOT_CONFIGURED", "Chưa cấu hình khóa kết nối backend.")
    headers = {header: key.get_secret_value()}
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    with httpx.Client(verify=tls_context(), timeout=get_settings().timeout, follow_redirects=False, trust_env=False) as client:
        return client.request(method, url, headers=headers, **kwargs)


def derived_key(purpose: str, identifier: object) -> str:
    # Khóa idempotency cho từng chặng suy ra cố định từ định danh nghiệp vụ: mọi lần gửi lại cùng việc dùng đúng một khóa.
    return str(uuid5(IDEMPOTENCY_NAMESPACE, f"{purpose}:{identifier}"))


def load_instruction(receipt_id: UUID) -> tuple[Instruction, str]:
    settings = get_settings()
    try:
        response = request("GET", settings.gateway_url.rstrip("/") + f"/v1/gateway/receipts/{receipt_id}", "X-Internal-Key", settings.gateway_key)
        if response.status_code == 404:
            raise failure(404, "RECEIPT_NOT_FOUND", "Không tìm thấy hồ sơ gateway.")
        response.raise_for_status()
        receipt = response.json()
        if settings.require_signed_ingress and receipt.get("local_security_profile") not in SIGNED_PROFILES:
            raise failure(409, "INGRESS_NOT_AUTHENTICATED", "Hồ sơ chưa có bằng chứng chữ ký profile local.")
        payload = base64.b64decode(receipt["payload_base64"], validate=True)
        if str(receipt_id) != receipt["receipt_id"] or sha256(payload).hexdigest() != receipt["payload_sha256"]:
            raise ValueError
        root = etree.fromstring(payload, parser=etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
        if root.getroottree().docinfo.doctype or root.tag != f"{{{NAMESPACE}}}Document":
            raise ValueError
        ns = {"p": NAMESPACE}
        messages = root.findall("p:FIToFICstmrCdtTrf", ns)
        if len(messages) != 1:
            raise ValueError
        message = messages[0]
        transactions = message.findall("p:CdtTrfTxInf", ns)
        if len(transactions) != 1 or message.findtext("p:GrpHdr/p:NbOfTxs", namespaces=ns) != "1":
            raise ValueError
        transaction = transactions[0]

        def value(path: str) -> str:
            nodes = transaction.findall("p:" + path.replace("/", "/p:"), ns)
            if len(nodes) != 1 or not nodes[0].text:
                raise ValueError
            return nodes[0].text

        amount_node = transaction.find("p:IntrBkSttlmAmt", ns)
        if amount_node is None or amount_node.get("Ccy") != "VND":
            raise ValueError
        amount = Decimal(value("IntrBkSttlmAmt"))
        if not amount.is_finite() or amount != amount.to_integral_value() or not 0 < amount <= 999_999_999_999:
            raise ValueError
        memo_nodes = transaction.findall("p:RmtInf/p:Ustrd", ns)
        debtor_nodes = transaction.findall("p:Dbtr/p:Nm", ns)
        if len(memo_nodes) > 1 or len(debtor_nodes) > 1:
            raise ValueError
        instruction = Instruction(
            message_id=message.findtext("p:GrpHdr/p:MsgId", namespaces=ns),
            source_bank=value("DbtrAgt/FinInstnId/Othr/Id"),
            source_number=value("DbtrAcct/Id/Othr/Id"),
            destination_bank=value("CdtrAgt/FinInstnId/Othr/Id"),
            destination_number=value("CdtrAcct/Id/Othr/Id"),
            amount=int(amount),
            currency="VND",
            memo=(memo_nodes[0].text or "") if memo_nodes else "",
            debtor_name=(debtor_nodes[0].text or "") if debtor_nodes else "",
        )
        if (
            instruction.source_bank != receipt["claimed_participant_id"]
            or instruction.message_id != receipt["message_id"]
            or instruction.source_bank == instruction.destination_bank
            or message.findtext("p:GrpHdr/p:SttlmInf/p:SttlmMtd", namespaces=ns) != "CLRG"
            or message.findtext("p:GrpHdr/p:SttlmInf/p:ClrSys/p:Prtry", namespaces=ns) != "BANK_DEMO"
        ):
            raise ValueError
        fingerprint = sha256(json.dumps(instruction.model_dump(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        return instruction, fingerprint
    except (httpx.HTTPError, KeyError, TypeError) as error:
        raise failure(503, "GATEWAY_UNAVAILABLE", "Không đọc được hợp đồng hồ sơ gateway.") from error
    except (ValueError, InvalidOperation, etree.XMLSyntaxError, ValidationError) as error:
        raise failure(
            422, "UNSUPPORTED_DEMO_PROFILE", "Chỉ nhận profile BANK_DEMO, một giao dịch VND nguyên và mã ngân hàng/tài khoản dạng Othr/Id."
        ) from error


def receiver_directory() -> dict[str, str]:
    # 1. Đọc toàn bộ thành viên đang hoạt động bằng khóa tra cứu của switching.
    settings = get_settings()
    try:
        response = request(
            "GET", settings.participants_url.rstrip("/") + "/internal/v1/participants", "X-Switching-Key", settings.participants_lookup_key
        )
        response.raise_for_status()
        active = TypeAdapter(dict[BankCode, str]).validate_json(response.content)
    except (httpx.HTTPError, ValueError) as error:
        raise failure(503, "PARTICIPANTS_UNAVAILABLE", "Không đọc được danh bạ thành viên.") from error
    # 2. Chỉ công bố nơi đã cấu hình tuyến nhận tiền và khóa kết nối.
    return {code: name for code, name in active.items() if code in settings.bank_endpoints and code in settings.bank_keys}


def participant_status(bank: str) -> str:
    # Tra cứu chỉ đọc bằng credential riêng của switching; không giữ admin key participants.
    settings = get_settings()
    try:
        response = request(
            "GET", settings.participants_url.rstrip("/") + f"/internal/v1/participants/{bank}", "X-Switching-Key", settings.participants_lookup_key
        )
        response.raise_for_status()
        status = response.json()["status"]
        if status not in {"UNKNOWN", "INACTIVE", "ACTIVE", "SUSPENDED", "TERMINATED"}:
            raise ValueError
        return status
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise failure(503, "PARTICIPANTS_UNAVAILABLE", "Không kiểm tra được tư cách thành viên.") from error


def require_active(bank: str) -> None:
    if participant_status(bank) != "ACTIVE":
        raise failure(409, "PARTICIPANT_NOT_ACTIVE", "Thành viên chưa đăng ký hoặc chưa hoạt động.")


def credit_receiver(payment_id: UUID, destination_bank: str, instruction: dict) -> dict:
    # Gửi lệnh ghi có tới adapter của chính ngân hàng nhận; lỗi mạng/hợp đồng giữ UNKNOWN để đối soát cùng payment_id.
    settings = get_settings()
    try:
        url = settings.bank_endpoints[destination_bank].rstrip("/") + "/internal/switch/credits"
        response = request(
            "POST",
            url,
            "X-Switch-Key",
            settings.bank_keys[destination_bank],
            derived_key("bank-credit", payment_id),
            json={"payment_id": str(payment_id), **instruction},
        )
        response.raise_for_status()
        result = response.json()
        if (
            result["payment_id"] != str(payment_id)
            or result["message_id"] != instruction["message_id"]
            or result["status"] not in {"ACCEPTED", "REJECTED"}
            or not isinstance(result["reference"], str)
            or not 0 < len(result["reference"]) <= 64
            or not isinstance(result["reason"], str)
            or not 0 < len(result["reason"]) <= 64
        ):
            raise ValueError
        return result
    except (httpx.HTTPError, ValueError, KeyError, TypeError, HTTPException):
        return {"status": "UNKNOWN", "reference": None, "reason": "BANK_RESULT_UNKNOWN"}
