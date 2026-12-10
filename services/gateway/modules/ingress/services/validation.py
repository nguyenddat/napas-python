from pathlib import Path

from lxml import etree

from ..exceptions import MessageValidationError

MESSAGE_NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
_SCHEMA = etree.XMLSchema(etree.parse(str(Path(__file__).resolve().parents[1] / "schemas" / "pacs.008.001.08.xsd")))


def validate_message(payload: bytes) -> str:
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

    return document.find(f"{{{MESSAGE_NAMESPACE}}}FIToFICstmrCdtTrf/{{{MESSAGE_NAMESPACE}}}GrpHdr/{{{MESSAGE_NAMESPACE}}}MsgId").text
