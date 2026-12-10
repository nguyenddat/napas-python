# Kiến trúc workspace

**Trạng thái:** uv workspace đã có member `services/gateway`; chưa triển khai API hoặc nghiệp vụ.

```text
napas-python/
├── pyproject.toml
├── uv.lock
├── services/
│   └── gateway/
│       ├── pyproject.toml
│       ├── alembic.ini
│       └── gateway/
│           ├── __init__.py
│           ├── core/
│           └── migrations/
└── docs/
    ├── business/
    ├── handbook/
    ├── services/
    │   ├── gateway/handbook/
    │   └── switching/handbook/
    └── reports/
```

## Ranh giới service

Mỗi service có project uv, package Python, cấu hình và migration riêng.
Gốc workspace khai báo `members = ["services/*"]`, công cụ phát triển và dùng chung `uv.lock`.
Service mới chỉ được tạo khi có code thực sự cần triển khai.

Gateway hiện có entrypoint mẫu, settings và baseline Alembic chưa tạo bảng nghiệp vụ.
[Thiết kế switching](../services/switching/handbook/README.md) được giữ riêng và chưa có member uv.
Các service giao tiếp qua hợp đồng HTTP/thông điệp khi triển khai, không import trực tiếp package của nhau.
Không nối revision hoặc chia sẻ quyền sở hữu bảng giữa các service.

Workspace dùng chung môi trường phát triển và tập phiên bản dependency;
không tự tạo tiến trình, container hoặc kết nối giữa service.
Framework HTTP, database production và broker chưa được chốt.

## Tổ chức tài liệu

- `docs/business/`: phân tích nghiệp vụ và tác nhân toàn hệ thống.
- `docs/handbook/`: workspace, setup và quy ước chung.
- `docs/services/<ten-service>/handbook/`: kiến trúc, setup, dữ liệu, module và từng luồng API của service.
- `docs/reports/`: báo cáo tại một thời điểm theo yêu cầu.

Mỗi handbook service giữ cách viết hiện tại: mô tả đầu vào/đầu ra, điều kiện gọi,
luồng xử lý, lỗi, transaction, cách kiểm chứng và giới hạn.
Ghi rõ đã triển khai, dự kiến hoặc chưa quyết định.

Xem [handbook gateway](../services/gateway/handbook/README.md),
[setup workspace](setup.md) và [quy ước code](quy-uoc-code.md).
