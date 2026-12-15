# Tra cứu receipt nội bộ

**Đã triển khai, 13/12/2026.** Switching đọc hồ sơ gateway qua HTTP, không import code gateway hoặc đọc bảng trực tiếp.

`GET /v1/gateway/receipts/{UUID}` dùng `X-Internal-Key`, đối chiếu `NAPAS_INTERNAL_KEY` tối thiểu 32 ký tự.
Thiếu cấu hình trả 503 `INTERNAL_ACCESS_NOT_CONFIGURED`, sai key 401, UUID không tồn tại 404 `RECEIPT_NOT_FOUND`;
storage lỗi 503 `RECEIPT_STORAGE_UNAVAILABLE`, validation UUID lỗi theo FastAPI.
Thành công HTTP 200/no-store trả receipt_id, message_id, claimed_participant_id, verification_status=PENDING,
payload_sha256, payload_base64 và local_security_profile (`LOCAL_ED25519_V2` nếu receipt có UETR, `LOCAL_ED25519_V1` cho receipt ký trước 15/12/2026, null nếu legacy).
Không trả provided_signature. XML chứa tài khoản khách hàng, chỉ backend có quyền nhận được.

Route xác thực trước khi gọi service; service mở session đọc repository, không ghi hoặc backfill receipt.
Profile flag chỉ mô tả bằng chứng local, không phải quyết toán hay chứng nhận giao thức NAPAS.
Xem [hợp đồng response](../../../../../handbook/backend-frontend-integration.md),
[profile ký và dữ liệu](profile-local-ed25519.md) và [luồng nhận](api-nhan-message.md).
Integration bốn HTTP service tại [setup switching](../../../../switching/handbook/setup.md) kiểm tra UUID/hash/profile qua API này.
