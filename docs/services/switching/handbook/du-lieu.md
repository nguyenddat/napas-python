# Dữ liệu của module tiếp nhận, xác thực và chuyển mạch

**Trạng thái:** thiết kế dự kiến; chưa có bảng hoặc migration tạo bảng nghiệp vụ.
**Ngày khảo sát:** 08/12/2026.
**Phạm vi:** chỉ dữ liệu do module `switching` sở hữu; tên bảng và trường bên dưới là đề xuất cho Python.

## 1. Bằng chứng từ napas-clone

Đối chiếu code và SQL trong repository tham khảo, chưa chạy stack hoặc xác nhận tích hợp ngân hàng thật.
Đường dẫn trong bảng tính từ gốc `napas-clone`.

| Nguồn | Dữ liệu/hành vi thực tế | Ý nghĩa với thiết kế Python |
| --- | --- | --- |
| `core-switch/migrations/0001_switch_schema.sql` | Bảng `transactions` có ID, correlation ID, external ID, participant, ngân hàng gửi/nhận, số tiền, tiền tệ, loại, state, route ID và thời gian | Cần hồ sơ lệnh bền vững; tách mã lệnh nghiệp vụ khỏi mã thông điệp |
| `core-switch/internal/domain/transaction.go` | Envelope vào còn có payload, chữ ký, tham chiếu chứng thư; thông điệp điều phối có tài khoản nguồn/đích và schema version | Những trường cần xử lý không chỉ nằm trong bảng `transactions` của clone |
| `core-switch/internal/repository/postgres.go` | Ghi và đọc `transactions`; không ghi/đọc `route_id` hoặc `metadata`; có hàm cập nhật state | Phải kiểm tra đường ghi thực tế thay vì chỉ nhìn struct/schema |
| `core-switch/internal/service/processor.go` | Chống trùng Redis bằng correlation ID, ghi PostgreSQL rồi publish Kafka; mã `idempotencyKey` được đưa vào thông điệp điều phối | Cần chống trùng lệnh bằng mã ổn định và lưu ý định gửi nguyên tử với hồ sơ lệnh |
| `edge-gateway/src/gateway/gateway.service.ts` | Tạo correlation ID mới, chuyển payload/data/chữ ký vào `switch.inbound`; trả `ACCEPTED` sau khi publish | Tiếp nhận kỹ thuật và kết quả xử lý tại ngân hàng nhận là hai mốc khác nhau |
| `edge-gateway/src/middleware/replay.prevention.ts` | Redis lưu `nonce:<participant>:<nonce>` với TTL 300 giây | Chống phát lại có phạm vi và thời hạn riêng với chống trùng lệnh |
| `edge-gateway/src/security/signature.verifier.ts` và `elixir-orchestrator/lib/payment_switch/saga/steps/auth_step.ex` | Xác minh chữ ký qua HSM, hoặc bỏ qua ở một số nhánh cấu hình/thiếu chữ ký | Cần lưu kiểm tra đã chạy, bị bỏ qua, từ chối hay lỗi; không ghi chung thành đã xác thực |
| `elixir-orchestrator/lib/payment_switch/saga/steps/route_step.ex` | Lưu partner/routing key vào trạng thái xử lý và phát yêu cầu sang `partner.requests` | Cần ghi quyết định tuyến, lần gửi và thời hạn chờ phản hồi |
| `elixir-orchestrator/lib/payment_switch/saga/transaction_process.ex` | Giữ trạng thái saga, bước hoàn tất, thời điểm bắt đầu, phản hồi đối tác trong GenServer; phát audit qua Kafka | Dữ liệu cần phục hồi không nên chỉ nằm trong bộ nhớ tiến trình |
| `elixir-orchestrator/lib/payment_switch/messaging/partner_resp_consumer.ex` | Đọc phản hồi từ `partner.responses`, tìm tiến trình theo transaction ID | Phải lưu và đối chiếu phản hồi kể cả khi tiến trình cũ không còn |
| `elixir-orchestrator/lib/payment_switch/messaging/kafka_producer.ex` | Phát thông điệp ngân hàng, phản hồi, audit và DLQ; DLQ có thông điệp gốc, lỗi, số lần thử và thời gian | Cần hồ sơ thông điệp, lỗi, lần gửi và công việc tồn đọng thuộc module |

## 2. Những khoảng trống không sao chép từ clone

1. Gateway tạo correlation ID mới cho mỗi lần gọi. Khóa Redis theo ID này không chống được việc gửi lại cùng lệnh với correlation ID mới.
2. `processor.go` không gán `ExternalID` cho đối tượng `Transaction` trước khi ghi PostgreSQL, dù có chuyển mã gốc sang thông điệp điều phối.
   `external_id` trong SQL cũng không có ràng buộc duy nhất theo thành viên/dịch vụ.
3. Ghi PostgreSQL rồi publish Kafka là hai thao tác riêng, chưa có transactional outbox trong luồng này.
   Lỗi sau khi đặt khóa Redis có thể khiến lần phát lại bị bỏ qua trong thời gian khóa còn hiệu lực.
4. `route_id` có trong schema nhưng chưa được repository ghi/đọc. API routing hiện trả tuyến mẫu và UUID mới,
   không tra cứu `routing_table`; API cập nhật state trả JSON mà chưa gọi hàm cập nhật PostgreSQL.
5. Tham số timestamp được nhận nhưng luồng gateway khảo sát chưa kiểm tra độ mới của timestamp.
   `cert_fingerprint` đang được gán chuỗi định danh khóa, không phải dấu vân tay chứng thư đã tính và xác minh.
6. Luồng phản hồi đối tác chưa đồng nhất: consumer gửi tuple ba phần có `decision`,
   còn tiến trình giao dịch xử lý tuple hai phần và đọc `status`. Không xem đây là luồng đã chạy hoàn chỉnh.
7. Timeout trong tiến trình dẫn sang nhánh thất bại/compensation. Python cần giữ trạng thái chưa rõ kết quả sau khi đã gửi,
   không coi timeout là bằng chứng ngân hàng chưa xử lý hoặc tự hoàn tiền.

## 3. Sáu bảng do module sở hữu

Đây là thực thể logic dự kiến, chưa chọn database production hoặc chốt DDL.
ID nội bộ dự kiến dùng UUID; thời gian dùng kiểu có múi giờ, chuẩn hóa UTC.
Mã từ bên ngoài dùng chuỗi có giới hạn theo profile kết nối; không ép thành UUID nội bộ.

### 3.1. `transfers` — hồ sơ lệnh

| Nhóm | Trường dự kiến | Quy tắc |
| --- | --- | --- |
| Định danh | `id`, `sender_participant_id`, `service_code`, `client_transfer_id`, `business_content_hash` | Bắt buộc sau khi đủ điều kiện tạo lệnh; mã thành viên là tham chiếu bên ngoài |
| Nội dung | `source_bank_id`, `destination_bank_id`, `source_account`, `destination_account`, `amount`, `currency`, `description` | Dữ liệu tối thiểu để định tuyến/thực hiện lệnh; tên khách hàng chỉ thêm khi profile yêu cầu |
| Ngày | `business_date`, `received_at`, `updated_at`, `result_received_at` | Ngày nghiệp vụ xác định theo dịch vụ; thời điểm nhận kết quả nullable khi chưa có |
| Tiến độ | `processing_status`, `recipient_status`, `result_code`, `result_source`, `response_deadline_at` | Tách tiến độ nội bộ với xác nhận từ ngân hàng nhận; kết quả/thời hạn có thể chưa có |
| Tuyến đã chọn | `route_reference`, `route_version`, `destination_reference`, `routed_at` | Nullable trước khi định tuyến; giữ bằng chứng cấu hình đã chọn, không quản lý bảng tuyến gốc |
| Cạnh tranh | `version` | Dự kiến dùng số phiên bản để ngăn cập nhật trên trạng thái cũ |

Khóa chống trùng dự kiến: `(sender_participant_id, service_code, client_transfer_id)`.
Phải chốt quy tắc tái sử dụng mã và thời hạn giữ khóa trước DDL. Không tự thêm ngày vào khóa để cho phép mã cũ phát sinh tác động mới.
Cùng khóa/cùng nội dung trả lại hồ sơ cũ; cùng khóa/khác nội dung ghi nhận xung đột và không thay lệnh gốc.
Số tiền dương, dùng số nguyên theo đơn vị đã chốt hoặc decimal chính xác, không dùng float.
Không lưu số dư khách hàng tại đây.

### 3.2. `messages` — hồ sơ thông điệp

- `id`, `transfer_id` nullable, `direction`, `message_type`, `schema_version`, `external_message_id`, `correlation_id`, `in_reply_to_message_id`.
- Bên gửi/nhận, danh tính tự khai và danh tính đã xác thực phải phân biệt; yêu cầu chưa xác thực có thể chưa xác định được thành viên.
- `raw_content_hash`, `protected_payload_reference`, `received_at`/`created_at`, `processing_status`, `processed_at`, `error_code`.
- Nếu giao thức dùng chữ ký: tham chiếu chữ ký/bằng chứng và tập nội dung được ký theo profile; không giữ khóa bí mật hoặc header chứa token thô.

Một lệnh có nhiều thông điệp: yêu cầu, phản hồi, truy vấn, thông báo muộn.
Một thông điệp logic có thể được gửi nhiều lần; các lần gửi nằm trong `dispatch_attempts`.
Thông điệp nhận lại phải được phát hiện trùng theo phạm vi ID mà giao thức quy định, trước khi áp dụng lại thay đổi trạng thái.
Yêu cầu sai hoặc chưa xác thực vẫn có thể có hồ sơ tiếp nhận an toàn mà không tạo `transfer`.
Không yêu cầu lưu toàn bộ payload thô không giới hạn; cần giới hạn dung lượng, phân quyền, mã hóa và chính sách lưu/xóa.

### 3.3. `verification_checks` — kết quả kiểm tra

- `id`, `message_id`, `check_type`, `outcome`, `reason_code`, `checked_at`.
- `verified_participant_id`, `credential_reference`, `verified_certificate_fingerprint` nếu thực sự có, `policy_reference`, `policy_version`.
- Tham chiếu quyết định hạn mức/rủi ro từ module khác nếu luồng có gọi; không lưu cấu hình hạn mức hoặc tự sở hữu bộ đếm tại đây.

`outcome` phải phân biệt đạt, không đạt, bỏ qua và lỗi kỹ thuật.
Xác thực chữ ký, phân quyền dịch vụ, kiểm tra schema, chống trùng và chống phát lại là các bước khác nhau.
Danh tính người chuyển/OTP thuộc ngân hàng; module xác thực nguồn gửi và thông điệp theo hợp đồng kết nối.

### 3.4. `transfer_events` — lịch sử giao dịch của module

- `id`, `transfer_id`, `event_type`, `sequence_number`, `occurred_at`, `recorded_at`.
- `previous_status`, `new_status`, `message_id`, `check_id` nếu có, `actor_reference`, `reason_code`.

Lịch sử bổ sung theo sự kiện, không ghi đè. Số thứ tự trong một giao dịch phải duy nhất và khớp cập nhật phiên bản giao dịch.
Đây là lịch sử thuộc module, không phải bảng audit chung của toàn hệ thống.
Không đưa state ledger, bù trừ hoặc quyết toán vào state machine của module này.

### 3.5. `outbox_messages` — ý định gửi bền vững

- `id`, `message_id`, `transfer_id` nếu có, `destination_reference`, `purpose`, `status`.
- `created_at`, `available_at`, `attempt_count`, `lease_owner`, `lease_expires_at`, `last_error_code`, `sent_at`.

Lưu thông điệp đích đến ngân hàng, phản hồi ngân hàng gửi và sự kiện bàn giao ra ngoài module nếu có.
Hồ sơ lệnh, sự kiện và outbox liên quan được commit trong cùng transaction cục bộ.
Worker chỉ gửi dữ liệu đã commit; lease hết hạn phải cho phép phục hồi công việc.
Unique theo ý định gửi ổn định để retry nghiệp vụ không tạo thêm một công việc tương đương.
Outbox không tự bảo đảm tác động tài chính đúng một lần; bên nhận vẫn cần chống trùng.

### 3.6. `dispatch_attempts` — từng lần gửi

- `id`, `outbox_id`, `attempt_number`, `started_at`, `finished_at`.
- `actual_destination`, `transport_reference`, `transport_result`, `error_code`, `response_message_id` nếu có.

Unique `(outbox_id, attempt_number)`; lần đang chạy có thể chưa có `finished_at`.
Phân biệt chưa gửi, lỗi chắc chắn trước khi gửi, broker/đường truyền đã nhận và chưa rõ bên đích đã nhận hay chưa.
Broker xác nhận lưu thông điệp không phải bằng chứng ngân hàng đã ghi có.
Không gửi lại lệnh chuyển tiền vô điều kiện khi hết thời gian chờ kết quả; cần hợp đồng chống trùng, truy vấn và đối soát.

## 4. Dữ liệu tạm và phụ thuộc ngoài module

- Nonce/ID chống phát lại cần kho chia sẻ có ghi nhận nguyên tử, thời hạn hiệu lực và xử lý khi kho lỗi.
  Clone dùng Redis; Python chưa chọn Redis hoặc database cho phần này, chưa tự thêm bảng nonce.
- Tình trạng thành viên, quyền dịch vụ, danh mục tuyến, khóa và hạn mức thuộc bên sở hữu; chỉ lưu bằng chứng/tham chiếu đã dùng.
- Quan hệ nội bộ dự kiến dùng FK; tham chiếu module khác chưa tạo FK hoặc bảng giả khi chưa có hợp đồng dữ liệu.
- Những trường ảnh hưởng đến kết quả đã chấp nhận cần giữ bằng chứng phiên bản; không chỉ trỏ tới cấu hình có thể bị thay đổi hoặc xóa.
- Trạng thái hiện tại và lịch sử phải cập nhật nguyên tử. Trước chuyển trạng thái, kiểm tra trạng thái cũ và `version`.
- Tiếp nhận trùng, phản hồi muộn và phản hồi mâu thuẫn được ghi nhận; không lấy thông điệp đến cuối làm đúng mặc định.

## 5. Vai trò Kafka trong repository tham khảo

Nguồn chính: `infrastructure/create-topics.sh`, `infrastructure/docker-compose.yml`,
`core-switch/internal/service/processor.go`, `edge-gateway/src/kafka/`,
`elixir-orchestrator/lib/payment_switch/messaging/` và `go-settlement/internal/messaging/`.

| Topic | Luồng trong code/cấu hình |
| --- | --- |
| `switch.inbound` | Gateway phát, core-switch đọc |
| `switch.orchestrate` | Core-switch phát lệnh điều phối, orchestrator đọc |
| `partner.requests` | Orchestrator phát yêu cầu cho adapter/ngân hàng nhận; không phải bằng chứng đã nối ngân hàng thật |
| `partner.responses` | Dự kiến adapter/ngân hàng phát, orchestrator đọc phản hồi |
| `switch.outbound` | Orchestrator phát kết quả; gateway có consumer nhưng chưa thấy đăng ký handler để trả kết quả cho request ban đầu |
| `settlement.events` | Orchestrator phát sự kiện sau nhánh hoàn tất; settlement đọc, nằm ngoài module switching |
| `tx.audit` | Các thành phần phát sự kiện audit; chưa thấy consumer lưu WORM trong stack |
| `switch.inbound.dlq` | Lưu thông điệp lỗi để xử lý riêng; chưa thấy consumer xử lý lại/cảnh báo |
| `tx.ledger.append` | Ledger có consumer, chưa thấy producer trong luồng hiện tại; LedgerStep gọi HTTP |

Kafka chuyển và giữ luồng thông điệp, cho phép consumer xử lý độc lập, chia tải theo partition và đọc tiếp theo offset.
Các công việc khác nhau dùng consumer group khác nhau; consumer cùng group chia công việc theo partition.
Thứ tự được bảo đảm trong từng partition, không phải một thứ tự chung cho tất cả giao dịch.
Khả năng đọc lại phụ thuộc retention và cách quản lý offset; không thay thế hồ sơ giao dịch hoặc nhật ký có thời hạn lưu riêng.

Compose tham khảo chỉ có một broker, replication factor 1 và retention 7 ngày.
Đây chưa phải cấu hình Kafka chịu lỗi nhiều broker. Nhiều partition không tạo thêm bản sao dữ liệu.
Kafka acknowledgement hoặc producer idempotence không làm nguyên tử việc ghi PostgreSQL và hạch toán ngân hàng.
Chưa quyết định đưa Kafka vào Python; nhu cầu broker phải được đánh giá theo ranh giới tiến trình, lưu lượng và yêu cầu vận hành thực tế.

## 6. Revision và giới hạn kiểm chứng

Chưa có service hoặc đường dẫn migration riêng cho switching. Khi triển khai, revision phải thuộc service switching, không đặt trong gateway.
Chưa tạo revision cho sáu bảng trên hoặc chạy DDL nghiệp vụ.
Baseline chỉ thiết lập mốc lịch sử Alembic; chưa chọn database production, driver, ORM, độ dài trường, index và thời hạn lưu cụ thể.
Khi triển khai, mỗi revision mô tả bảng/ràng buộc thay đổi, ảnh hưởng dữ liệu và cách phục hồi.

Nguồn kỹ thuật bổ sung:

- [Apache Kafka — giới thiệu](https://kafka.apache.org/41/getting-started/introduction/).
- [Apache Kafka — thiết kế và bảo đảm xử lý](https://kafka.apache.org/41/design/design/).
- [Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).
- [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
