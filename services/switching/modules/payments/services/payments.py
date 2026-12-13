from uuid import UUID

from sqlalchemy.orm import Session

from core.settings import get_settings

from ..exceptions import failure
from ..models.payments import ClearingBatch, Payment
from ..repositories.payments import PaymentRepository, transaction
from ..schemas.payments import PaymentResult, ProcessReceipt
from . import clients


def result(session: Session, payment: Payment) -> PaymentResult:
    settlement = "NOT_ELIGIBLE"
    if payment.processing_state == "ACCEPTED":
        settlement = "PENDING"
        if payment.batch_id:
            batch = session.get(ClearingBatch, payment.batch_id)
            settlement = "SETTLED_LOCAL" if batch.state == "SETTLED_LOCAL" else "BATCHED"
    return PaymentResult(
        **{name: getattr(payment, name) for name in PaymentResult.model_fields if hasattr(payment, name)}, settlement_state=settlement
    )


def get(identifier: UUID) -> PaymentResult:
    with transaction() as session:
        return result(session, PaymentRepository(session).get(identifier))


def get_by_receipt(identifier: UUID) -> PaymentResult:
    with transaction() as session:
        payment = PaymentRepository(session).find(identifier)
        if payment is None:
            raise failure(404, "PAYMENT_NOT_FOUND", "Receipt chưa có payment.")
        return result(session, payment)


def list_payments(limit: int, offset: int) -> list[PaymentResult]:
    with transaction() as session:
        return [result(session, payment) for payment in PaymentRepository(session).list(limit, offset)]


def process(data: ProcessReceipt) -> PaymentResult:
    # 1. Retry hồ sơ đã lưu trả trạng thái hiện tại, không gửi lại tới ngân hàng.
    with transaction() as session:
        existing = PaymentRepository(session).find(data.receipt_id)
        if existing:
            return result(session, existing)

    # 2. Đọc hồ sơ qua HTTP; quyền local không phải xác thực chữ ký ISO.
    instruction, fingerprint = clients.load_instruction(data.receipt_id)

    # 2.1. Thành viên không còn ACTIVE hoặc ngân hàng nhận chưa kết nối là từ chối nghiệp vụ cuối cùng, không gọi ngân hàng.
    rejection = None
    for role, bank in [("SOURCE", instruction.source_bank), ("RECEIVER", instruction.destination_bank)]:
        if clients.participant_status(bank) != "ACTIVE":
            rejection = f"{role}_NOT_ACTIVE"
            break
    if rejection is None and instruction.destination_bank not in get_settings().bank_endpoints:
        rejection = "RECEIVER_NOT_CONNECTED"

    # 3. Khóa ghi, chống trùng theo ngân hàng gửi/MsgId và commit ý định (hoặc từ chối cuối) trước HTTP.
    with transaction(write=True) as session:
        repository = PaymentRepository(session)
        existing = repository.find(data.receipt_id, instruction.source_bank, instruction.message_id)
        if existing:
            if existing.fingerprint != fingerprint:
                raise failure(409, "PAYMENT_IDEMPOTENCY_CONFLICT", "Ngân hàng gửi/MsgId đã dùng với nội dung khác.")
            return result(session, existing)
        payment = repository.add(
            Payment(
                receipt_id=data.receipt_id,
                message_id=instruction.message_id,
                source_bank=instruction.source_bank,
                destination_bank=instruction.destination_bank,
                amount=instruction.amount,
                currency=instruction.currency,
                fingerprint=fingerprint,
                instruction=instruction.model_dump(),
                processing_state="REJECTED" if rejection else "PROCESSING",
                reason=rejection,
            )
        )
        if rejection:
            return result(session, payment)
        identifier = payment.id
    return dispatch(identifier)


def dispatch(identifier: UUID) -> PaymentResult:
    # 4. Gửi cùng định danh tới adapter ngân hàng nhận có chống trùng bền vững; không giữ khóa DB khi chờ HTTP.
    with transaction() as session:
        payment = PaymentRepository(session).get(identifier)
        if payment.processing_state not in {"PROCESSING", "UNKNOWN"}:
            return result(session, payment)
        destination_bank, instruction = payment.destination_bank, payment.instruction
    bank_result = clients.credit_receiver(identifier, destination_bank, instruction)

    # 5. Lưu bằng chứng sau phản hồi; ngân hàng gửi đọc kết quả qua status ký để chốt ghi nợ hoặc giải phóng giữ chỗ.
    # UNKNOWN không được đưa vào bù trừ hoặc tự giải phóng tiền.
    with transaction(write=True) as session:
        payment = PaymentRepository(session).get(identifier)
        if payment.processing_state in {"PROCESSING", "UNKNOWN"}:
            payment.processing_state = bank_result["status"]
            payment.bank_reference = bank_result["reference"]
            payment.reason = bank_result["reason"]
            session.flush()
        return result(session, payment)
