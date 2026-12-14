from uuid import uuid4

import httpx
from fastapi import HTTPException

from core.settings import get_settings

from ..exceptions import failure
from ..schemas.payments import AccountInquiryRequest, AccountInquiryResult
from .clients import request, require_active


def inquire(data: AccountInquiryRequest) -> AccountInquiryResult:
    settings = get_settings()
    # 1. Chỉ tra cứu liên ngân hàng tới ngân hàng có trong danh bạ kết nối của switching.
    if data.source_bank == data.destination_bank:
        raise failure(422, "SAME_BANK_INQUIRY", "Không tra cứu qua NAPAS cho tài khoản cùng ngân hàng.")
    if data.destination_bank not in settings.bank_endpoints:
        raise failure(404, "BANK_NOT_CONNECTED", "Ngân hàng nhận chưa kết nối NAPAS.")

    # 2. Hai bên phải ACTIVE tại participants ở thời điểm tra cứu; không giữ admin key participants.
    require_active(data.source_bank)
    require_active(data.destination_bank)

    # 3. Hỏi adapter của chính ngân hàng nhận; lỗi mạng hoặc sai hợp đồng trả 503, không đoán tên người nhận.
    inquiry_id = uuid4()
    try:
        url = settings.bank_endpoints[data.destination_bank].rstrip("/") + "/internal/switch/accounts/inquiry"
        response = request(
            "POST", url, "X-Switch-Key", settings.bank_keys.get(data.destination_bank), json={"inquiry_id": str(inquiry_id), **data.model_dump()}
        )
        response.raise_for_status()
        result = response.json()
        status, name = result["status"], result["account_name"]
        if (
            result["inquiry_id"] != str(inquiry_id)
            or status not in {"FOUND", "NOT_FOUND"}
            or (status == "FOUND" and (not isinstance(name, str) or not 0 < len(name) <= 140))
            or (status == "NOT_FOUND" and name is not None)
        ):
            raise ValueError
    except (httpx.HTTPError, ValueError, KeyError, TypeError, HTTPException) as error:
        raise failure(503, "BANK_INQUIRY_UNAVAILABLE", "Ngân hàng nhận chưa phản hồi tra cứu tài khoản.") from error
    return AccountInquiryResult(inquiry_id=inquiry_id, **data.model_dump(), status=status, account_name=name)
