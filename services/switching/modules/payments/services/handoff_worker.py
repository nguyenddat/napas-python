from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from core.settings import get_settings

from ..repositories.payments import PaymentRepository, transaction
from ..schemas.payments import ProcessReceipt
from . import clients, payments


class Claim(BaseModel):
    model_config = ConfigDict(extra="ignore")
    receipt_id: UUID
    lease_token: UUID


def run_once() -> bool:
    settings = get_settings()
    if not settings.local_demo_enabled or not settings.require_signed_ingress or not settings.handoff_worker_enabled:
        raise RuntimeError("Worker yêu cầu opt-in local, signed ingress và handoff_worker_enabled.")
    base = settings.gateway_url.rstrip("/") + "/v1/gateway/handoffs"
    # 1. Claim qua HTTP, không giữ DB transaction; lease có token do gateway cấp và có hạn 120 giây.
    response = clients.request("POST", base + "/claim", "X-Internal-Key", settings.gateway_key, str(uuid4()))
    response.raise_for_status()
    if response.json() is None:
        return False
    claim = Claim.model_validate(response.json())
    outcome = {"lease_token": str(claim.lease_token), "delivery_state": "RETRY", "reason": "WORKER_RESULT_UNKNOWN"}
    try:
        # 2. Ý định đã có dùng cùng payment ID để reconcile; lệnh mới đi qua xác thực/profile/idempotency hiện có.
        with transaction() as session:
            existing = PaymentRepository(session).find(claim.receipt_id)
            identifier = existing.id if existing else None
        payment = (
            payments.dispatch(identifier) if identifier else payments.process(ProcessReceipt(receipt_id=claim.receipt_id, local_demo_authorized=True))
        )
        outcome.update(
            payment_id=str(payment.id),
            processing_state=payment.processing_state,
            delivery_state="DELIVERED" if payment.processing_state in {"ACCEPTED", "REJECTED"} else "RETRY",
            reason="PAYMENT_" + payment.processing_state,
        )
    except HTTPException as error:
        code = error.detail.get("code", "WORKER_REQUEST_FAILED") if isinstance(error.detail, dict) else "WORKER_REQUEST_FAILED"
        outcome.update(delivery_state="FAILED" if error.status_code in {400, 404, 422} else "RETRY", reason=code)
    except Exception:
        # Crash thật có thể không chạy tới đây; lease hết hạn sẽ cho worker khác đọc lại cùng ý định.
        outcome["reason"] = "WORKER_PROCESSING_FAILED"
    # 3. Chỉ ack sau commit bằng chứng payment; mất response ack vẫn an toàn khi lease được giao lại.
    # Khóa ack suy ra từ lease: một lease chỉ có một kết quả, gửi lại ack cùng nội dung được phát lại.
    response = clients.request(
        "POST",
        base + f"/{claim.receipt_id}/result",
        "X-Internal-Key",
        settings.gateway_key,
        clients.derived_key("handoff-result", claim.lease_token),
        json=outcome,
    )
    response.raise_for_status()
    return True
