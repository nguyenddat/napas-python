# Luồng tiếp nhận, phê duyệt và quản lý thành viên

**Trạng thái:** đã triển khai. **Ngày cập nhật:** 10/12/2026.
**Tác nhân:** quản trị viên hệ thống, tiếp nhận hồ sơ thay mặt ngân hàng.
**Module sở hữu:** `membership`, service `participants`.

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
| `POST /v1/membership-applications/{id}/approve` | `participant_code`, `reason` | 201, thành viên `INACTIVE` |
| `POST /v1/membership-applications/{id}/reject` | `reason` | 200, hồ sơ `REJECTED` |
| `GET /v1/participants` | `status`, `limit`, `offset` | 200, danh sách thành viên |
| `GET /v1/participants/{code}` | Mã thành viên | 200, chi tiết thành viên |
| `PATCH /v1/participants/{code}/status` | `status`, `reason` | 200, trạng thái mới |
| `GET /v1/participants/{code}/history` | Mã, `limit`, `offset` | 200, lịch sử trạng thái |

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
2. Tạo thành viên `INACTIVE` với mã được cấp, số đăng ký và tên tổ chức lấy từ hồ sơ; ghi sự kiện trạng thái ban đầu.
3. Commit cả hồ sơ, thành viên và sự kiện; trả 201. Nếu mã hoặc số đăng ký đã thuộc thành viên khác, rollback toàn bộ, hồ sơ vẫn `PENDING`.

Từ chối chỉ áp dụng cho hồ sơ `PENDING`, ghi `REJECTED` và thông tin duyệt trong một transaction; không tạo thành viên.
Hồ sơ đã duyệt/từ chối không được xử lý lần hai. Có thể nộp hồ sơ mới sau khi bị từ chối; chưa có luồng sửa/bổ sung hồ sơ cũ.

Phê duyệt chỉ xác nhận quyết định quản trị; chưa cấp khóa, chứng thư hoặc quyền gửi giao dịch.
Response thành viên gồm `id`, `application_id`, `code`, `legal_name`, `registration_number`, `status`, `created_at`, `updated_at`.

## 3. Quản lý trạng thái

Body ví dụ: `{"status":"ACTIVE","reason":"Đã kiểm tra điều kiện kết nối thủ công."}`.
Lý do có cùng giới hạn như quyết định duyệt.

| Trạng thái hiện tại | Được chuyển tới |
| --- | --- |
| `INACTIVE` | `ACTIVE`, `TERMINATED` |
| `ACTIVE` | `SUSPENDED`, `TERMINATED` |
| `SUSPENDED` | `ACTIVE`, `TERMINATED` |
| `TERMINATED` | Không có |

Pipeline: (1) kiểm tra thành viên và chuyển trạng thái; (2) update có điều kiện theo trạng thái đã đọc;
(3) ghi lịch sử gồm trạng thái trước/sau, lý do và actor, commit rồi trả 200.
Đặt lại cùng trạng thái hoặc mở lại thành viên đã chấm dứt trả 409, không ghi lịch sử mới.

**Giới hạn:** điều kiện khóa, kiểm thử kết nối trước kích hoạt do quản trị viên xác nhận thủ công.
API chưa tự kiểm tra HSM/chứng thư; việc chuyển `ACTIVE` hiện chưa khiến gateway chấp nhận hoặc từ chối thông điệp.

## Transaction, lỗi và gửi lại

Service sở hữu session và transaction; repository không commit. Mọi response ghi thành công được trả sau commit.
Review và đổi trạng thái dùng update có điều kiện để phát hiện bản ghi đã được xử lý/thay đổi; DB giữ unique mã, số đăng ký và application_id.
Chưa kiểm chứng cạnh tranh thực trên DBMS production; lỗi khóa DB được trả dưới dạng lỗi lưu trữ, không retry ngầm.

| HTTP / code | Tình huống | Dữ liệu |
| --- | --- | --- |
| 401 `ADMIN_AUTHENTICATION_FAILED` | Thiếu/sai khóa quản trị | Không đổi |
| 503 `ADMIN_ACCESS_NOT_CONFIGURED` | Chưa cấu hình khóa | Không truy cập nghiệp vụ |
| 422 (FastAPI) | Body/path/query/header không hợp lệ | Không đổi |
| 404 `MEMBERSHIP_NOT_FOUND` | Hồ sơ hoặc mã thành viên không tồn tại | Không đổi |
| 409 `MEMBERSHIP_CONFLICT` | Duyệt lặp, trùng định danh, chuyển trạng thái sai hoặc cập nhật cạnh tranh | Rollback |
| 503 `MEMBERSHIP_STORAGE_UNAVAILABLE` | Thiếu cấu hình DB, lỗi truy vấn/ghi/commit | Rollback khi còn transaction |

Lỗi nghiệp vụ có dạng `{"detail":{"code":"…","message":"…"}}`; không trả SQL, credential hoặc exception nội bộ.
Mất response sau commit vẫn có thể xảy ra: tra cứu trạng thái trước khi gửi lại; chưa có idempotency key đảm bảo replay response.

## Giới hạn và kiểm chứng

Khóa quản trị chung chưa phân quyền theo người hoặc tách người nhập/người duyệt; `participants.admin` chỉ là actor vai trò.
Chỉ dùng dữ liệu giả trong bài tập: thông tin liên hệ và tham chiếu tài liệu hiện lưu trực tiếp, chưa có mã hóa trường hoặc chính sách lưu trữ.
Chưa có upload, IAM, cấp khóa HSM, gateway client, hạn mức hoặc quyền sản phẩm.

Kiểm thử API trên ASGI và SQLite tạm bao phủ vòng đời, phân quyền, validation, tra cứu/phân trang,
duyệt lặp, trùng mã/số đăng ký, rollback commit, chuyển trạng thái sai, audit và readiness.
Xem [setup và lệnh kiểm tra](../../setup.md), [dữ liệu](du-lieu.md) và [mục lục module](README.md).
