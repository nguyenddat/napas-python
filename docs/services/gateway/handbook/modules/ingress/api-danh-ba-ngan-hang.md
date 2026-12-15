# Đồng bộ danh bạ ngân hàng nhận

**Đã triển khai trong mô phỏng.** Khi ngân hàng C được kích hoạt và có tuyến nhận tiền, A và B sẽ thấy C sau lần đồng bộ thành công tiếp theo.
Không cần thêm C vào kho từng ngân hàng. Việc đăng ký tuyến và khóa adapter tại Switching vẫn do vận hành thực hiện.

## Hợp đồng HTTP

Ngân hàng gửi `POST /v1/gateway/participants` với `Content-Type: application/json` và đúng hai byte `{}`.
Dùng [chữ ký Ed25519 V2](profile-local-ed25519.md) với đường dẫn này, thời gian và nonce mới.
Đây là POST chỉ đọc, dòng khóa lũy đẳng trong chữ ký để trống và không gửi `Idempotency-Key`.
Phản hồi 200 có `Cache-Control: no-store`. Ví dụ dưới đây rút gọn giá trị phiên bản.

```json
{
  "participant_id": "BANK_A",
  "version": "…",
  "participants": [{"code": "BANK_B", "name": "Ngân hàng B", "status": "ACTIVE"}]
}
```

1. Gateway kiểm tra người gọi đang hoạt động và xác minh chữ ký bằng khóa hiện hành.
2. Gateway gọi `GET /internal/payments/participants` bằng `X-Internal-Key`. Switching gọi
   `GET /internal/v1/participants` bằng `X-Switching-Key`. Participants chỉ đọc mã và tên pháp lý của thành viên ACTIVE
   theo thứ tự mã. Cả hai phản hồi nội bộ đều là ánh xạ mã sang tên. Switching chỉ giữ mã đã có
   `BANK_ENDPOINTS` và `BANK_KEYS`. Danh bạ không kiểm tra trực tiếp tình trạng mạng của từng adapter.
3. Gateway loại bên gọi. `version` là SHA-256 dạng hex của ánh xạ mã sang tên còn lại, dùng nhận diện nội dung.
   Không trả URL, khóa, tài khoản hay hồ sơ đăng ký. Đây là chữ ký yêu cầu, không phải chữ ký phản hồi.

## Lưu trữ và xử lý lỗi

Trung tâm chỉ đọc, không tạo biên nhận. Gateway từ chối chữ ký sai hoặc người gọi không ACTIVE (401),
body quá lớn (413), dữ liệu sai hợp đồng (422) và lỗi phụ thuộc (503). API danh sách của Participants
từ chối khóa nội bộ sai hoặc thiếu (401), khóa tra cứu đúng nhưng sai vai trò (403).

Ngân hàng kiểm tra đúng mã bên gọi, cấu trúc, mã duy nhất, trạng thái ACTIVE và loại trường hợp có chính mình.
Chỉ sau đó mới mở giao dịch ghi trên PostgreSQL riêng, thay toàn bộ danh bạ trong `bank_meta` và commit.
Danh sách hợp lệ rỗng xóa các lựa chọn cũ. Lỗi ghi rollback, lỗi mạng hoặc dữ liệu sai giữ bản gần nhất.
Nếu chưa có bản nào, giao diện hiển thị danh sách trống. Danh bạ có thể cũ khi mất kết nối kéo dài.
Tra cứu tài khoản và tiếp nhận lệnh vẫn kiểm tra tư cách thành viên tại trung tâm.
Việc thay danh bạ không sửa lệnh cũ, số dư hoặc khoản giữ.

## Trình tự

```plantuml
@startuml
participant "Ngân hàng A" as A
database "Kho A" as DB
participant Gateway as G
participant Switching as S
participant Participants as P
database "Kho trung tâm" as N
loop Khởi động, sau 5 phút nếu thành công hoặc 10 giây nếu lỗi
  A -> G: POST /v1/gateway/participants đã ký
  G -> P: GET /internal/v1/participants/A
  P -> N: Đọc trạng thái và khóa công khai
  N --> P: Hồ sơ A
  P --> G: Trạng thái và khóa
  alt Sai chữ ký hoặc A không hoạt động
    G --> A: 401
  else Hợp lệ
    G -> S: GET /internal/payments/participants
    S -> P: GET /internal/v1/participants
    P -> N: Đọc mã và tên ACTIVE
    N --> P: Danh sách
    P --> S: Mã và tên
    S --> G: Chỉ các mã có tuyến và khóa
    G --> A: 200 danh bạ trừ A hoặc 503 nếu lỗi phụ thuộc
  end
  alt Đúng hợp đồng
    A -> DB: Khóa dòng chủ kho và thay danh bạ
    DB --> A: Commit hoặc rollback nếu lỗi
  else Lỗi, quá hạn hoặc sai dữ liệu
    A -> A: Giữ bản đã lưu
  end
end
@enduml
```
