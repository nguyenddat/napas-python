# ADR: OpenBao Transit cho khóa riêng thành viên chờ bàn giao

**Ngày:** 13/12/2026. **Trạng thái:** đã triển khai và review độc lập trong phạm vi dev local, dữ liệu giả.
Xem [runbook](../services/participants/handbook/kms-local.md) và
[hợp đồng API thành viên](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md).

## Quyết định

Dùng OpenBao Transit local, một named key `napas-member-escrow` kiểu `aes256-gcm96`,
`derived=false`, `exportable=false`, `allow_plaintext_backup=false`.
Participants sinh Ed25519 ngẫu nhiên độc lập cho từng thành viên lúc duyệt và mã hóa trực tiếp PEM PKCS#8 nhỏ;
không thêm DEK trung gian, KDF theo ngân hàng hoặc framework nhiều provider.

AES secret trong cấu hình vẫn được đọc để tương thích dữ liệu cũ. OpenBao cung cấp ACL, audit và key versions
nhưng thêm vận hành TLS, unseal, token hữu hạn và backup. Cloud KMS cần tài khoản/mạng ngoài;
thành viên tự sinh khóa hoặc dùng remote signer sẽ đổi hợp đồng sinh/giao PEM nên chưa chọn.

## Luồng và ranh giới tin cậy

1. Quản trị xác thực bằng admin key, duyệt hồ sơ; participants sinh PEM trong bộ nhớ.
2. App gửi `base64(PEM)` tới Transit qua HTTPS với CA/SAN được xác minh, dùng
   `associated_data=base64(ASCII(str(UUID)))` lấy từ DB.
3. DB lưu public key và envelope `openbao:v1:vault:vN:...` trong cùng transaction với hồ sơ.
4. Phiên thành viên xác định UUID; Transit giải mã cùng AAD, backend xác minh PEM Ed25519.
5. UPDATE có điều kiện kiểm tra ciphertext, chưa claim, phiên còn hiệu lực và trạng thái chưa TERMINATED;
   xóa envelope, đặt claim marker, commit trước trả PEM. Chỉ một claim thắng cạnh tranh.

App đọc token từ file mỗi thao tác; directory token/CA ngoài source, mount read-only.
Client không dùng env proxy, redirect hay retry tự động, giới hạn timeout và response 16KiB.
Trước lưu kiểm tra envelope, base64 chuẩn và độ dài ciphertext bằng plaintext + nonce12 + tag16.
App chỉ update encrypt/decrypt đúng named key; không create/upsert, rotate, export, backup hoặc issue/renew token.

Operator orphan TTL24h/nonrenewable có policy riêng, cấp app child TTL8h/nonrenewable qua role/payload cố định.
Revoke/expiry operator thu hồi app con. Operator có rotate/snapshot/restore/revoke-accessor,
không decrypt/export hoặc sửa ACL/role. Bootstrap root chỉ phục vụ khởi tạo/recovery có quorum, phải revoke sau đó.
Raft, audit, server TLS, CA, app credentials, operator recovery, DB và backup dùng volume tách biệt.
OpenBao không publish port, network internal; API app chỉ publish loopback. Operator root là miền tin cậy quản trị.

## Tương thích và lỗi

OpenBao đã đặt bất kỳ trường nào thì cấu hình phải đầy đủ; lỗi token/TLS/sealed/outage/response trả503,
rollback approval hoặc giữ ciphertext claim. Không fallback sang AES hay plaintext.
GET me trả200/UNAVAILABLE khi giải mã không được. Không có OpenBao/AES mặc định từ chối approval;
nhánh admin PEM cần `ALLOW_ADMIN_KEY_EXPORT=true` riêng và không có escrow.

Migration .04 thêm public key, .05 thêm phiên/hash/envelope mà không đổi public key hay trạng thái cũ.
Không tạo lại khóa thành viên cũ. Tool migrate AES chỉ dry-run mặc định; apply cần backup/dừng ghi,
xác minh round-trip Transit và conditional update; lỗi rollback toàn lượt. Startup không tự migrate escrow.

## Giới hạn và vận hành

Đây là một host local, một node Raft, không phải HSM phần cứng, HA, chứng nhận PCI/FIPS/NAPAS
hay ký/xác thực giao dịch gateway. App thấy PEM khi sinh/giao và credential app có thể mở mọi escrow pending.
Root OS/operator có quyền mạnh; shares cùng người vận hành local không tạo kiểm soát kép thực tế.
Frontend/proxy phát hành riêng; backend giữ cookie Path `/api/member` và exact Origin cho tích hợp cùng origin.
Client backend trực tiếp phải gửi Cookie header rõ ràng.

Commit claim và HTTP response không nguyên tử xuyên mạng: mất response sau commit không tải lại.
Backup DB cũ có thể mở lại escrow đã claim; không restore DB cũ lên hệ thống sống để chữa claim.
Backup phải nhất quán giữa DB/Bao/config/TLS/recovery và được bảo vệ ngoài repository.
Restore chỉ vào project/volume mới cô lập; giữ key versions còn cần để đọc ciphertext cũ.
Audit retention, log rotation, phát hành token, recovery và backup off-host còn do operator thực hiện thủ công.
Chưa xác minh DBMS production, tải lớn, IAM/MFA hoặc HSM/gateway integration.
