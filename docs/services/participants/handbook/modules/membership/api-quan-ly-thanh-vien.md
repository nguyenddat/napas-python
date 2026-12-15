# Luồng tiếp nhận, phê duyệt và quản lý thành viên

**Trạng thái:** đã triển khai. **Ngày cập nhật:** 12/12/2026.
**Tác nhân:** quản trị viên hệ thống, tiếp nhận hồ sơ thay mặt ngân hàng.
**Module sở hữu:** `membership`, service `participants`.

## Biểu đồ tuần tự — tiền đề của xác thực tại gateway

[Nguồn PlantUML](sequence-quan-ly-thanh-vien.puml) · [SVG](sequence-quan-ly-thanh-vien.svg).

![Tiếp nhận, phê duyệt, escrow và quản lý trạng thái](sequence-quan-ly-thanh-vien.svg)

Biểu đồ mô tả code hiện có; phê duyệt tạo INACTIVE, không tự xác thực ngân hàng tại gateway.
Đọc [luồng nghiệp vụ 1](../../../../../handbook/luong-1-xac-thuc-thanh-vien.md) để nối tiền đề với chữ ký ngân hàng gửi.

## Endpoint và quyền gọi

Tất cả endpoint bên dưới yêu cầu `X-Admin-Key` qua kết nối tin cậy. Không có API đăng ký công khai hoặc quyền ngân hàng tự duyệt hồ sơ.
Mã nguồn tại [route](../../../../../../services/participants/modules/membership/routes/membership.py),
[service](../../../../../../services/participants/modules/membership/services/membership.py) và
[schema](../../../../../../services/participants/modules/membership/schemas/membership.py).

| Method và path | Đầu vào | Kết quả thành công |
| --- | --- | --- |
| `POST /v1/membership-applications` | JSON hồ sơ | 201, hồ sơ `PENDING` |
| `GET /v1/membership-applications` | `status`, `limit`, `offset` | 200, danh sách hồ sơ |
| `GET /v1/membership-applications/{id}` | UUID hồ sơ | 200, chi tiết hồ sơ |
| `POST /v1/membership-applications/{id}/approve` | `participant_code`, `reason` | 201, thành viên `INACTIVE`, public key và private_key nullable theo chế độ giao khóa |
| `POST /v1/membership-applications/{id}/reject` | `reason` | 200, hồ sơ `REJECTED` |
| `GET /v1/participants` | `status`, `limit`, `offset` | 200, danh sách thành viên |
| `GET /v1/participants/{code}` | Mã thành viên | 200, chi tiết thành viên |
| `PATCH /v1/participants/{code}/status` | `status`, `reason` | 200, trạng thái mới |
| `GET /v1/participants/{code}/history` | Mã, `limit`, `offset` | 200, lịch sử trạng thái |

Bốn endpoint ghi (`POST` hồ sơ, `approve`, `reject`, `PATCH .../status`) bắt buộc header `Idempotency-Key` (UUID chữ thường),
principal `participants.admin`, scope lần lượt `participants:application-submit|application-approve|application-reject|status-change`.
Kiểu atomic: tra/lưu `idempotency_records` trong cùng transaction với thay đổi nghiệp vụ. Xem [Idempotency-Key](../../../../../handbook/idempotency.md).

Các danh sách trả mảng JSON, mặc định `limit=50`, tối đa 100; `offset>=0`. Không trả tổng số bản ghi.
Hồ sơ sắp xếp theo `created_at`, UUID; thành viên theo mã; lịch sử theo thời điểm tạo, UUID.
`status` lọc theo tập trạng thái tương ứng; giá trị không hợp lệ trả 422. Mã thành viên phân biệt hoa/thường và chỉ chấp nhận chữ hoa.

## 1. Tiếp nhận hồ sơ

Ví dụ JSON dùng dữ liệu giả:

```json
{
  "legal_name": "Ngân hàng thử nghiệm A",
  "registration_number": "DEMO-REG-001",
  "representative_name": "Đại diện thử nghiệm",
  "technical_contact_name": "Kỹ thuật thử nghiệm",
  "technical_contact_email": "technical@example.test",
  "document_refs": ["demo/registration.pdf"]
}
```

Các trường bắt buộc và được trim, không nhận rỗng. Giới hạn lần lượt: tên tổ chức 255, số đăng ký 64,
tên đại diện/đầu mối 150, email 254 ký tự. Email chỉ kiểm tra hình thức cơ bản, không xác minh quyền sở hữu.
`document_refs` có 1–20 tham chiếu, mỗi tham chiếu tối đa 512 ký tự. Không fetch URL, không upload file, không kiểm chứng nội dung pháp lý.
Body không nhận trường thừa; bên gọi không thể tự đặt trạng thái, actor, ngày duyệt hoặc mã thành viên.

Pipeline: (1) xác thực quản trị và kiểm tra định dạng; (2) ghi hồ sơ `PENDING`, audit `participants.admin`; (3) commit rồi trả 201.
Response gồm dữ liệu hồ sơ, `id`, `status`, `created_at`, `reviewed_at`, `reviewed_by`, `review_reason` (ba trường duyệt ban đầu là null).
Gửi lại cùng nội dung tạo hồ sơ mới; chưa có idempotency hoặc cấm nhiều hồ sơ chờ duyệt của cùng tổ chức.

## 2. Duyệt hoặc từ chối

Body phê duyệt: `{"participant_code":"BANK-A","reason":"Hồ sơ hợp lệ."}`.
Mã dài 1–64, bắt đầu bằng chữ hoa hoặc số, sau đó chỉ chứa `A-Z`, `0-9`, `_`, `-`.
Body từ chối chỉ có `reason`. Lý do bắt buộc, không rỗng sau trim, tối đa 2.000 ký tự; các body thao tác không nhận trường thừa.

Pipeline phê duyệt:

1. Tìm hồ sơ; cập nhật có điều kiện `PENDING → APPROVED`, ghi lý do/ngày/người duyệt.
2. Tạo thành viên `INACTIVE` với mã được cấp, số đăng ký và tên tổ chức lấy từ hồ sơ; flush để kiểm tra unique trước khi sinh khóa.
3. Sinh Ed25519, gắn public key; mã hóa escrow bằng OpenBao Transit hoặc AES tương thích, AAD UUID thành viên.
   Thiếu cấu hình mặc định từ chối 503; lỗi OpenBao không fallback sang AES hoặc xuất PEM cho admin.
4. Ghi sự kiện trạng thái ban đầu và commit cả hồ sơ, thành viên, public key, sự kiện; chỉ sau commit mới trả 201.
   Trùng định danh hoặc lỗi sinh/xuất khóa/ghi/commit làm rollback toàn bộ, hồ sơ vẫn `PENDING`, không trả khóa.

Từ chối chỉ áp dụng cho hồ sơ `PENDING`, ghi `REJECTED` và thông tin duyệt trong một transaction; không tạo thành viên.
Hồ sơ đã duyệt/từ chối không được xử lý lần hai. Có thể nộp hồ sơ mới sau khi bị từ chối; chưa có luồng sửa/bổ sung hồ sơ cũ.

Response thành viên gồm `id`, `application_id`, `code`, `legal_name`, `registration_number`, `status`, `created_at`, `updated_at`, `public_key`.
`public_key` là chuỗi PEM SubjectPublicKeyInfo chứa Ed25519; thành viên cũ chưa được cấp khóa có giá trị null.
Response duyệt 201 có `private_key`: `null` khi bật escrow; chỉ trả PEM PKCS#8 khi không có OpenBao/AES và opt-in `ALLOW_ADMIN_KEY_EXPORT=true`.
Header vẫn là `Cache-Control: no-store`; caller phải chấp nhận nullable. Xem [hợp đồng và giao khóa](api-cong-thanh-vien.md).
Response giữ các trường thành viên ở cấp gốc để tương thích bên gọi hiện có. Không có lựa chọn thuật toán ở request.
Nộp hồ sơ, từ chối, tra cứu và đổi trạng thái không sinh khóa; duyệt lại hoặc trùng mã/số đăng ký không sinh lại khóa.
Plaintext private key không lưu trong DB/audit/log hoặc các API đọc/đổi trạng thái; chỉ bản mã chờ giao được lưu khi bật escrow.
Trong nhánh admin opt-in, quản trị tiếp nhận qua HTTPS và lưu nơi bí mật; không ghi response body vào log/proxy/APM.
Việc cấp khóa này chưa cấp chứng thư hoặc quyền gửi giao dịch; chưa tích hợp HSM hay xác thực gateway.
Thuật toán và định dạng theo [tài liệu Ed25519 của cryptography](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

## 3. Quản lý trạng thái

Body ví dụ: `{"status":"ACTIVE","reason":"Đã kiểm tra điều kiện kết nối thủ công."}`.
Lý do có cùng giới hạn như quyết định duyệt.

| Trạng thái hiện tại | Được chuyển tới |
| --- | --- |
| `INACTIVE` | `ACTIVE`, `TERMINATED` |
| `ACTIVE` | `SUSPENDED`, `TERMINATED` |
| `SUSPENDED` | `ACTIVE`, `TERMINATED` |
| `TERMINATED` | Không có |

Pipeline: (1) kiểm tra thành viên và chuyển trạng thái; chuyển sang `ACTIVE` yêu cầu bằng chứng sở hữu public key hiện hành
khi `key_registration_required=true`, thiếu bằng chứng trả 409; (2) update có điều kiện theo trạng thái đã đọc, lặp lại điều kiện bằng chứng;
(3) ghi lịch sử gồm trạng thái trước/sau, lý do và actor, commit rồi trả 200.
Đặt lại cùng trạng thái hoặc mở lại thành viên đã chấm dứt trả 409, không ghi lịch sử mới.

Bằng chứng do thành viên nộp qua [cổng thành viên](api-cong-thanh-vien.md#chứng-minh-sở-hữu-khóa-ed25519).
**Giới hạn:** kiểm thử kết nối trước kích hoạt vẫn do quản trị viên xác nhận thủ công; API chưa kiểm tra HSM/chứng thư.
Gateway đọc trạng thái/public key mới cho từng request qua [tra cứu nội bộ](api-tra-cuu-noi-bo.md): chỉ ngân hàng `ACTIVE`
được gửi/nhận; thay đổi trạng thái có hiệu lực ở lần tra cứu tiếp theo, không thu hồi request đã qua lookup.

## Transaction, lỗi và gửi lại

Service sở hữu session và transaction; repository không commit. Mọi response ghi thành công được trả sau commit.
Review và đổi trạng thái dùng update có điều kiện để phát hiện bản ghi đã được xử lý/thay đổi; DB giữ unique mã, số đăng ký và application_id.
Ghi được tuần tự hóa bằng khóa advisory phạm vi `participants`; chưa kiểm chứng cạnh tranh trên PostgreSQL production; lỗi khóa DB được trả dưới dạng lỗi lưu trữ, không retry ngầm.

| HTTP / code | Tình huống | Dữ liệu |
| --- | --- | --- |
| 401 `ADMIN_AUTHENTICATION_FAILED` | Thiếu/sai khóa quản trị | Không đổi |
| 503 `ADMIN_ACCESS_NOT_CONFIGURED` | Chưa cấu hình khóa | Không truy cập nghiệp vụ |
| 400 `IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` | Endpoint ghi thiếu/sai `Idempotency-Key` | Không đổi |
| 422 `IDEMPOTENCY_KEY_REUSED` | Cùng khóa nhưng method/path/body khác lần đầu | Không đổi |
| 409 `IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE` | Gửi lại khóa của lần duyệt đã trả `private_key` (opt-in admin PEM) | Không đổi, không lộ lại khóa |
| 422 (FastAPI) | Body/path/query/header không hợp lệ | Không đổi |
| 404 `MEMBERSHIP_NOT_FOUND` | Hồ sơ hoặc mã thành viên không tồn tại | Không đổi |
| 409 `MEMBERSHIP_CONFLICT` | Duyệt lặp, trùng định danh, chuyển trạng thái sai, kích hoạt khi chưa chứng minh khóa hoặc cập nhật cạnh tranh | Rollback |
| 503 `MEMBERSHIP_STORAGE_UNAVAILABLE` | Thiếu cấu hình DB, lỗi truy vấn/ghi/commit | Rollback khi còn transaction |
| 503 `MEMBERSHIP_KEY_GENERATION_FAILED` | Không sinh hoặc xuất được cặp khóa | Rollback toàn bộ phê duyệt; không trả chi tiết crypto |

Lỗi nghiệp vụ có dạng `{"detail":{"code":"…","message":"…"}}`; không trả SQL, credential hoặc exception nội bộ.
Mất response sau commit: gửi lại cùng `Idempotency-Key` và cùng body nhận lại response đã lưu (7 ngày) kèm `Idempotent-Replayed: true`,
không ghi lần hai; khóa mới cho thao tác đã xong vẫn gặp 409 `MEMBERSHIP_CONFLICT` của lớp nghiệp vụ. Lỗi không được lưu.
Riêng duyệt có trả `private_key` (chế độ admin PEM opt-in) đánh dấu không phát lại: gửi lại cùng khóa trả 409
`IDEMPOTENCY_RESPONSE_NOT_REPLAYABLE`; private key không thể lấy lại và khóa thành viên không đổi.
Chưa có luồng phục hồi hoặc xoay khóa; không phê duyệt lại hay sửa thành viên cũ để khắc phục tự động.

## Giới hạn và kiểm chứng

Khóa quản trị chung chưa phân quyền theo người hoặc tách người nhập/người duyệt; `participants.admin` chỉ là actor vai trò.
Chỉ dùng dữ liệu giả trong bài tập: thông tin liên hệ và tham chiếu tài liệu hiện lưu trực tiếp, chưa có mã hóa trường hoặc chính sách lưu trữ.
Chưa có upload, IAM, cấp khóa HSM, gateway client, hạn mức hoặc quyền sản phẩm.

Kiểm thử API trên ASGI và database PostgreSQL tạm bao phủ vòng đời, phân quyền, validation, tra cứu/phân trang,
duyệt lặp, trùng mã/số đăng ký, rollback commit, chuyển trạng thái sai, audit và readiness.
Đã kiểm tra ký/xác minh Ed25519, khác khóa giữa hai thành viên, liên kết public key, rollback lỗi sinh/xuất khóa,
không sinh khóa khi thiếu quyền/validation sai/duyệt trùng, và không lưu hoặc trả private key qua các API đọc/đổi trạng thái.
Xem [setup và lệnh kiểm tra](../../setup.md), [dữ liệu](du-lieu.md) và [mục lục module](README.md).
