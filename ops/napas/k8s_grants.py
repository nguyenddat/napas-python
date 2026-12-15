import sys

from sqlalchemy import text

from database.session import get_engine


def main() -> None:
    # Cấp quyền tối thiểu cho KEDA sau migration: chỉ SELECT bảng outbox để đếm backlog; chạy lại không đổi kết quả.
    with get_engine().begin() as connection:
        if connection.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'napas_keda'")).first() is None:
            # Operator CloudNativePG tạo vai trò sau khi cụm DB sẵn sàng; thoát lỗi để Job chạy lại thay vì bỏ qua quyền.
            raise SystemExit("Chưa có vai trò napas_keda; Job migration sẽ thử lại.")
        connection.execute(text("GRANT SELECT ON ingress_handoffs TO napas_keda"))
    print("Đã cấp SELECT ingress_handoffs cho napas_keda.", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
