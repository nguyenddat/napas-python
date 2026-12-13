import re
from pathlib import Path

from lxml import etree

from ..exceptions import MessageValidationError, ParticipantUnacceptableError

MESSAGE_NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
_SCHEMA = etree.XMLSchema(etree.parse(str(Path(__file__).resolve().parents[1] / "schemas" / "pacs.008.001.08.xsd")))


def participant_code(value: str | None) -> str:
    code = value.strip() if value is not None else ""
    if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,63}", code) is None:
        raise ParticipantUnacceptableError
    return code


def validate_message(payload: bytes, claimed_code: str) -> tuple[str, list[str]]:
    # 1.1. Đọc XML bằng parser giới hạn tài nguyên và không phân giải entity.
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False, recover=False)
    try:
        document = etree.fromstring(payload, parser=parser)
    except etree.XMLSyntaxError as error:
        raise MessageValidationError(code="INVALID_XML") from error

    # 1.2. Từ chối DTD để giữ nội dung độc lập với khai báo bên ngoài.
    if document.getroottree().docinfo.doctype:
        raise MessageValidationError(code="XML_DTD_FORBIDDEN")
    # 1.3. Xác định đúng loại và phiên bản thông điệp đã hỗ trợ.
    if document.tag != f"{{{MESSAGE_NAMESPACE}}}Document":
        raise MessageValidationError(code="UNSUPPORTED_MESSAGE")
    # 1.4. Kiểm tra cấu trúc và kiểu dữ liệu theo XSD V08.
    try:
        _SCHEMA.assertValid(document)
    except etree.DocumentInvalid as error:
        raise MessageValidationError(code="INVALID_MESSAGE_SCHEMA") from error

    # 1.5. Profile hẹp: chỉ mã Othr/Id của hai ngân hàng, không suy diễn agent hoặc mã thay thế.
    namespaces = {"m": MESSAGE_NAMESPACE}
    message = document.find("m:FIToFICstmrCdtTrf", namespaces)
    if message is None:
        raise MessageValidationError(code="INVALID_MESSAGE_SCHEMA")
    if message.xpath(
        ".//m:InstgAgt | .//m:InstdAgt | .//m:PrvsInstgAgt1 | .//m:PrvsInstgAgt2 | .//m:PrvsInstgAgt3"
        " | .//m:IntrmyAgt1 | .//m:IntrmyAgt2 | .//m:IntrmyAgt3"
        " | .//m:InstgRmbrsmntAgt | .//m:InstdRmbrsmntAgt | .//m:ThrdRmbrsmntAgt | .//m:ChrgsInf/m:Agt",
        namespaces=namespaces,
    ):
        raise ParticipantUnacceptableError
    codes = dict.fromkeys([claimed_code])
    for transaction in message.findall("m:CdtTrfTxInf", namespaces):
        for name in ("DbtrAgt", "CdtrAgt"):
            agent = transaction.find(f"m:{name}", namespaces)
            if agent.find("m:BrnchId/m:Id", namespaces) is not None:
                raise ParticipantUnacceptableError
            institution = agent.find("m:FinInstnId", namespaces)
            if institution.xpath("m:BICFI | m:ClrSysMmbId | m:LEI", namespaces=namespaces):
                raise ParticipantUnacceptableError
            identifiers = institution.findall("m:Othr/m:Id", namespaces)
            if len(identifiers) != 1:
                raise ParticipantUnacceptableError
            other = institution.find("m:Othr", namespaces)
            if len(other) != 1:
                raise ParticipantUnacceptableError
            if len(identifiers[0]) != 0:
                raise ParticipantUnacceptableError
            code = participant_code(identifiers[0].text)
            if name == "DbtrAgt" and code != claimed_code:
                raise ParticipantUnacceptableError
            codes[code] = None
    return message.find("m:GrpHdr/m:MsgId", namespaces).text, list(codes)
