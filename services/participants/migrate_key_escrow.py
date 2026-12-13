import argparse

from sqlalchemy import select, update

from core.settings import get_settings
from modules.membership.services import transit
from modules.membership.services.member_security import decrypt_key, encrypt_key
from modules.membership.services.membership import transaction
from services.participants.modules.membership.models.membership import Participant


def migrate(apply: bool = False) -> int:
    # 1. Chỉ đọc/đếm pending legacy; không tự chọn database hoặc sinh khóa mới.
    with transaction() as session:
        members = list(
            session.scalars(
                select(Participant).where(
                    Participant.key_envelope.is_not(None),
                    Participant.key_claimed_at.is_(None),
                    ~Participant.key_envelope.startswith("openbao:v1:"),
                )
            )
        )
        if not apply:
            return len(members)
        if not transit.configured(get_settings()):
            raise ValueError("OpenBao is required for migration")
        # 2. Xác minh cả hai bản, chỉ thay ciphertext còn nguyên; mọi lỗi rollback toàn lượt DB.
        for member in members:
            original = member.key_envelope
            pem = decrypt_key(original, str(member.id))
            replacement = encrypt_key(pem.decode("ascii"), str(member.id))
            if not replacement or not replacement.startswith("openbao:v1:") or decrypt_key(replacement, str(member.id)) != pem:
                raise ValueError("Escrow migration verification failed")
            result = session.execute(
                update(Participant)
                .where(Participant.id == member.id, Participant.key_envelope == original, Participant.key_claimed_at.is_(None))
                .values(key_envelope=replacement, updated_at=member.updated_at)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                raise ValueError("Escrow changed during migration")
    return len(members)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chuyển escrow AES sang Transit; chỉ apply sau backup và dừng ghi.")
    parser.add_argument("--apply", action="store_true", help="Ghi thay đổi vào database đã cấu hình; mặc định chỉ đếm.")
    arguments = parser.parse_args()
    try:
        count = migrate(arguments.apply)
    except Exception:
        parser.exit(1, "Không chuyển đổi được escrow; đã rollback, không in dữ liệu nhạy cảm.\n")
    print(f"{'Đã chuyển' if arguments.apply else 'Dry-run, chưa ghi'}: {count} bản ghi.")
