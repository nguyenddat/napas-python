# Handbook chung

Tài liệu ở đây mô tả workspace và quy ước áp dụng cho toàn repository.
Tài liệu riêng của service nằm tại `docs/services/<ten-service>/handbook/`.

- [Kiến trúc workspace](kien-truc.md).
- [Setup workspace](setup.md).
- [Môi trường Docker dev: NAPAS + hai ngân hàng](docker-local.md).
- [Kubernetes, nginx và autoscale cho NAPAS](kubernetes-nginx.md).
- [PostgreSQL sẵn sàng cao: 1 primary + 2 standby](postgresql-ha.md).
- [Idempotency-Key và chống trùng hai lớp](idempotency.md).
- [Dữ liệu và migration toàn cục](du-lieu-va-migration.md).
- [Quy ước viết mã và tài liệu](quy-uoc-code.md).
- [Luồng 1 — xác thực ngân hàng tại gateway](luong-1-xac-thuc-thanh-vien.md).
- [Kiểm thử E2E theo bốn luồng](kiem-thu-e2e.md).
- [Checklist nghiệp vụ theo thứ tự](../reports/2026-12-13-business-flow-checklist.md).
- [Mục lục service](../services/README.md).
- [Hợp đồng backend và frontend thanh toán local](backend-frontend-integration.md).

Mỗi service tiếp tục có tài liệu kiến trúc, setup, dữ liệu/migration,
tài liệu từng module và từng luồng API. Phải phân biệt đã triển khai, dự kiến và chưa quyết định.
