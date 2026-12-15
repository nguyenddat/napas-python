# Checkpoint trước reboot — KMS chưa hoàn thành

**Ngày local:** 13/12/2026, khoảng 01:57–02:01 Asia/Saigon.
**Worker:** task `task_f4ca0feee5c1`, dispatch `ctx_0cf7a71d5ab2`.
**Trạng thái:** đã ngừng triển khai theo yêu cầu Supervisor; chỉ backup/checkpoint sau thông báo reboot.
Không commit/push, không sửa frontend, không migrate DB thật, không xóa volume hoặc dừng container khác.
Không tự tiếp tục cho đến khi owner/Supervisor xác nhận reboot xong.

## Đã lưu và đã kiểm tra

Backup trên ổ persistent ngoài repo/home/TEMP:
`D:/Backups/NAPAS/checkpoint-20261213-015724/`.
NTFS ACL root đã tắt inheritance và chỉ cấp FullControl cho tài khoản hiện tại `DINH-DAT\dinhd` và `SYSTEM`;
`secret-state/` kế thừa đúng hai quyền này. Không chia sẻ thư mục này hoặc gửi nội dung archive secret ra ngoài.

| Artifact | Kiểm tra thực tế | SHA-256 |
| --- | --- | --- |
| `source.zip` | 191 entries; giải nén luồng từng entry để so byte count và SHA-256 với file gốc | `0992CEEFAB483F83ED0133A11EC217BADCC74AE30EF83A2CE1A7593D5F066720` |
| `source-manifest.json` | Tên, kích thước, SHA-256 từng file nguồn | `47E01CA705FEE28FBCC4E443325450916D4C0ED476DBC6E71FB9BADAD1361E83` |
| `tracked-dirty.patch` | Diff binary tracked để hỗ trợ đối chiếu; không thay archive đầy đủ | `4EE983FCB69557F4BBA37D25FAB25BB5586CEEBB6F8C9FC036B4696B7F1367DE` |
| `secret-state/manifest.json` | 8 archive volume; đọc lại từng file so SHA-256/size/uid/gid/mode với volume đã dừng | `F75FC561AEBF31263DABFEF8BD52D91A9765473BD2824D07749E1283CE264072` |

Nguồn archive gồm toàn bộ thay đổi đang dở và thay đổi cũ, không chỉ git diff: frontend 39 file, demo/src_bank 14,
ops 4, docs 45, services 60, database 17 và 12 file còn lại ở root/cấu hình.
Có các tệp untracked, hình/bằng chứng portal cũ, lockfile và `.env.example`.
`git-status.txt`, `container-state.txt`, script backup và manifest nằm cạnh archive để đối chiếu.
Tài liệu checkpoint này được ghi sau archive nguồn, được sao lưu riêng thành sidecar cùng tên ở backup root;
hash sidecar nằm trong `checkpoint-report.sha256.txt` để tránh vòng lặp tự hash.

Đã loại dependency/build/cache (`.git`, `.venv`, node_modules, .next, __pycache__, .ruff_cache, .pytest_cache, dist/build).
Script còn loại `.env` thật, PEM/key/token, DB/SQLite, credential/state file nếu tìm thấy; không có candidate loại theo file
trong danh sách nguồn sau loại các thư mục. Không backup Git object/history, dependency/image layers hoặc toàn bộ ổ đĩa.
Không backup `napas-clone` vì không sửa; reference vẫn được giữ nguyên trên ổ D:.

## Trạng thái persistent KMS và hash từng archive

Project compose: `napas-kms-local`, file `compose.kms-local.yaml`.
Container duy nhất đã khởi động của project: `napas-kms-local-openbao-1`;
đã `stop -t 30 openbao`, **exited, exit 0, restart policy no**.
Participants của KMS chưa khởi động; operator là các container `run --rm` đã kết thúc.
Không còn build/test/bootstrap/transaction của worker đang chạy khi backup.
Hai container baseline `napas-member-task-8fdd-frontend-1` và `napas-member-task-8fdd-participants-1`
vẫn chạy khi checkpoint, không bị worker tác động; frontend baseline cổng loopback 3109.

Đã chạy thành công snapshot được hỗ trợ bằng operator: `operator snapshot`, kết quả `OK: snapshot`.
Snapshot nằm ở volume `bao-backup`, tách volume recovery shares. Sau snapshot đã dừng OpenBao sạch và backup lạnh cả 8 volume.

| Volume / archive trong `secret-state/` | Số file | SHA-256 archive |
| --- | ---: | --- |
| `napas-kms-local_app-credentials` / `app-credentials.tar.gz` | 1 | `936baef2de551f7402776fecf8ee7e83dc411db74bc5cf0b1842eda8669e2bfd` |
| `napas-kms-local_app-data` / `app-data.tar.gz` | 0 | `755d264f43ad1adb366324bf512315feda255dc316abbde63e660ffe2d192ab7` |
| `napas-kms-local_bao-audit` / `bao-audit.tar.gz` | 1 | `9f606b8e72ca096424f6a5a342cd60176f3ef051c75cbe8becba5bab32724782` |
| `napas-kms-local_bao-backup` / `bao-backup.tar.gz` | 1 | `201c18025586a5fb345269af70d25f45b86477d35f71081985d3ccb5ebbf2029` |
| `napas-kms-local_bao-data` / `bao-data.tar.gz` | 2 | `668883a4af2ee0e20c75659e1e3148f478116921a3ff70e5469bd21dfea10a8e` |
| `napas-kms-local_ca` / `ca.tar.gz` | 1 | `a0d25bf4e471a4db1032cb20cc98dcbeddfcc3d145c005ab7dd40c7ff71098f7` |
| `napas-kms-local_operator-credentials` / `operator-credentials.tar.gz` | 5 | `30357e24130a01c3f68a40ee992154e4ae2b956c086794ae362be9a793d6d9a4` |
| `napas-kms-local_server-tls` / `server-tls.tar.gz` | 2 | `fc5a39e06b649fc805c8460a659f111600b867ddf4fd995675e53814b1fbfe6d` |

Các volume gốc vẫn tồn tại. Tar giữ uid/gid/mode và được đối chiếu từng file, không in secret values.
Operator volume chứa CA private key, unseal recovery shares, bootstrap root đang dùng dở, operator token và mật khẩu thử.
App volume hiện mới có admin credential; **chưa cấp được token app**, app DB còn rỗng.
Backup secret không phải encrypted archive: tính bí mật dựa NTFS ACL và bảo mật ổ D:/host.
Tất cả recovery shares hiện do một operator local giữ trong file, không phải kiểm soát kép thực tế.
**Chưa thực hiện restore thử**, không khẳng định backup đã được kiểm chứng phục hồi hoàn chỉnh hoặc chịu mất host/ổ D:.

## Mã đã làm và kiểm tra đã chạy

- ADR `docs/architecture/adr-key-management.md` đã sửa R1/R2 trước code theo review độc lập;
  có link trong `docs/analysis/kms-management-location.md`. Chưa đồng bộ các chi tiết bootstrap phát sinh bên dưới vào ADR/runbook cuối.
- Settings/env: thêm HTTPS/token-file/CA-file OpenBao và admin-export opt-in mặc định false.
- `modules/membership/services/transit.py`: HTTPX sync, TLS verify/SAN, no redirect/env proxy/retry,
  timeout/body bound, đọc token mỗi operation, UUID AAD.
- `member_security.py`: Transit write, AES legacy/prefixed đọc, định dạng versioned,
  không plaintext/AES fallback khi configured KMS write lỗi, kiểm tra PEM Ed25519.
- `migrate_key_escrow.py`: mặc định dry-run, apply opt-in, roundtrip/conditional update/rollback,
  giữ cột khác kể cả updated_at. Chưa chạy DB thật.
- Tests mới: `test_transit.py`, `test_kms_membership.py`; tests cũ bật explicit admin opt-in,
  test claim cạnh tranh khẳng định loser 409. Fixture KMS riêng ở `tests/kms_fixture.py`.
- Runtime HTTPX dependency participants/uv.lock đã cập nhật, Dockerfile copy ops;
  compose KMS và HCL/policy/manage script đang dở, toàn bộ đã vào source backup.
- Đã chạy bộ nền 23/23 đạt; client Transit 4/4 đạt; workflow/migration KMS 5/5 đạt sau sửa mock test.
  Các lượt mới dùng uv cache local vì biến môi trường máy trỏ cache ổ E: không tồn tại.
- Ruff participants/ops đã pass trước các sửa bootstrap cuối; chưa chạy lại Ruff/format/compileall hoặc full suite cuối.
- Đã build serial image `napas-kms-local-participants`, image ID
  `sha256:5cc6086a802bd6593c7eab212ce137b61a6e208f0dfb91fb3ed61f8399d40aa6`.
  Image **cũ hơn sửa manage/bootstrap cuối**; các lệnh sửa bootstrap vừa qua mount riêng thư mục ops read-only.
  OpenBao pin 2.7.3 index digest `sha256:ba4b133eb9586630024e71a617e66f37f29cc3534cdd46a6233e098ceded8dc9`.

## Lỗi hiện tại, phục hồi đã dùng và việc chưa xong

Lỗi cuối chính xác: `operator init --test-expiry` dừng ở
`POST auth/token/create/napas-member-app` **HTTP 403, expected 200**.
Role/policy đã tạo và operator orphan đã cấp, nhưng issuance app bị từ chối.
**Chưa chẩn đoán xong nguyên nhân 403**: cần đối chiếu ACL allowed/required_parameters với API/token-role semantics thật;
không nới policy thành quyền rộng hoặc root trong app để vượt lỗi.
Chưa chạy revoke bootstrap root hoặc acceptance root/app survival/expiry vì chưa qua bước issue.
Bootstrap root file hiện được giữ an toàn ở operator volume cho resume; phải thu hồi/xóa khi bootstrap hoàn tất.

Lỗi trước đã xác định và sửa trong source:

1. Script tên `operator.py` che stdlib `operator`; đã đổi thành `manage.py`.
2. Gọi mount ngay sau unseal trước Raft active gây audit HTTP500, log `cannot write to readonly storage`.
   Đã thêm chờ health200 hữu hạn sau unseal; không tắt audit.
3. Root chỉ ở memory của init lỗi nên cần quorum recovery. Đã phục hồi bằng API quorum `/sys/generate-root`
   trong cửa sổ listener cho phép tạm, sau đó **đã trả `disable_unauthed_generate_root_endpoints=true` và restart**.
   API `/sys/generate-root-token` không authenticated trả403; không coi nó là API public thay thế.
   Nguồn chính thức cho recovery cũ và giới hạn:
   <https://openbao.org/docs/api/system/generate-root/>.
4. Key creation/config thực tế trả HTTP200 thay vì204; đã sửa helper đúng kết quả binary 2.7.3.

Source đang có `recover-bootstrap --apply`, resume bootstrap file, cleanup root-token/accessor và probe expiry dự kiến;
đây là phần đang phát triển, **chưa review/kiểm chứng hoàn chỉnh**. Không chạy lại `prepare` hoặc init/reset volume tùy tiện.

## Sau khi được xác nhận reboot hoàn tất

1. Xác minh backup hashes/ACL, repo dirty/untracked và volume names còn đủ; giữ bản backup nguyên trạng.
   Không unzip đè source hoặc untar đè volume hiện tại. Chỉ thử restore vào volume mới sau khi được tiếp tục.
2. Xin/kiểm tra lại slot tài nguyên. Dùng `docker compose -f compose.kms-local.yaml up -d openbao`;
   node sẽ sealed. Unseal bằng helper source mới mount read-only, không image helper cũ:

   ```powershell
   docker compose -f compose.kms-local.yaml run --rm --no-deps -v 'D:/Code/RIPT/NAPAS/napas-python/ops/openbao:/app/ops/openbao:ro' operator unseal
   ```

3. Kiểm tra thời gian hết hạn: operator TTL24h không renewable, app TTL8h chưa cấp; reboot không gia hạn token.
   Nếu operator hết hạn, bootstrap root file đang dở còn dùng được nhưng phải xử lý trong terminal/helper riêng,
   không in/copy vào app/env/log. Không bật lại API recovery public trong cấu hình thường trực.
4. Chẩn đoán issuance403 theo policy/role chính thức, xác minh TTL/policy thực trả về;
   hoàn tất root revocation và chứng minh operator/app tồn tại độc lập root trước start app.
5. Chạy integration thật: restart/unseal persistence, ACL denial/export/token-create, directory ro/atomic replace,
   missing/empty/unreadable/revoked/expired token và invalid CA/partial config, outage503 giữ ciphertext,
   own download khớp public, repeat/cross denial, rotation đọc ciphertext cũ, snapshot/restore thử.
6. Hoàn thiện runbook và cập nhật ADR/handbook/API compatibility/index/AGENTS/báo cáo; chạy final checks;
   chuyển Supervisor review implementation độc lập. Chưa đạt acceptance KMS và không gửi worker_done hoàn thành KMS.

Nguồn và persistent state đã quiesce/backup; baseline stack không quiesce bởi worker này.
Reboot có thể tiến hành theo quyết định Supervisor, nhưng restore thực và các acceptance ở trên còn chưa kiểm chứng.
