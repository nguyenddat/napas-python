# Phiên vận hành local

**Đã triển khai, 13/12/2026.** Hợp đồng request/response, cookie, Origin, cấu hình và lỗi nằm tại
[handoff frontend](../../../../../handbook/backend-frontend-integration.md#phiên-operator-đã-triển-khai).

1. Login yêu cầu Origin chính xác và demo bật; username/hash mật khẩu lấy từ cấu hình server.
2. Khóa `switching:operator` (advisory PostgreSQL), kiểm tra scrypt và bộ đếm dùng chung; sau 5 lần sai khóa 15 phút, commit lần sai trước khi trả 401.
3. Login đúng thu hồi mọi phiên cũ, lưu digest token/phiên bản credential/thời hạn một giờ rồi commit trước Set-Cookie.
4. Me và quyền thanh toán kiểm tra token digest, expiry và fingerprint credential hiện hành.
5. Logout yêu cầu Origin, xóa phiên cùng digest trong transaction, xóa cookie sau commit.

Migration `.07` nối `.06` thêm `switch_operator_login_states` (username unique, failures 0..4,
locked_until UTC) và `switch_operator_sessions` (token_hash unique, credential_version, expires_at UTC).
Các bảng dùng UUID/audit base, không lưu mật khẩu hay token thô. Thay cấu hình credential và restart làm phiên cũ vô hiệu.
Upgrade không đổi payment/thành viên; downgrade xóa bộ đếm và thu hồi phiên operator.
Service sở hữu commit/rollback, repository không commit; lỗi DB trả 503, không coi login đã thành công khi commit thất bại.

Kiểm thử `test_operator.py` dùng database PostgreSQL tạm kiểm tra Origin/login CSRF, member isolation, khóa đăng nhập,
hash token, cookie, phiên thay thế, logout, expiry và đổi credential. Chưa có MFA/IAM phân vai hoặc bảo vệ DoS phân tán.
