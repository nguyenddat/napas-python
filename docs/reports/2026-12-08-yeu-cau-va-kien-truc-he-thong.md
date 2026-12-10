# Yêu cầu hệ thống và kiến trúc đề xuất cho napas-python

**Ngày phân tích:** 08/12/2026. **Trạng thái:** đề xuất để triển khai và kiểm chứng, chưa phải kiến trúc đang chạy hoặc SLA đã được cam kết.

**Phạm vi:** chuyển tiền tài khoản VND giữa ngân hàng thành viên; trung tâm thực hiện chuyển mạch, ghi nhận nghĩa vụ, bù trừ và theo dõi quyết toán bên ngoài.
Người dùng chưa có SLA/TPS bắt buộc và đã đồng ý để đề xuất mục tiêu có giả định.
Khảo sát trực tiếp workspace hiện tại; `napas-python` chưa có commit `HEAD`, nên không có SHA để gắn báo cáo.
`napas-clone` chỉ được đọc để đối chiếu, không phải kiến trúc cần sao chép hoặc bằng chứng về hệ thống NAPAS thật.

## 1. Kết luận thiết kế

Chọn **ứng dụng Python chia module theo nghiệp vụ, triển khai API và worker thành các tiến trình riêng**, dùng PostgreSQL làm nguồn dữ liệu có thẩm quyền.
Lưu hồ sơ lệnh, lịch sử và ý định gửi bằng transactional outbox trong cùng transaction.
Adapter ngân hàng, worker truy vấn trạng thái, xử lý nghĩa vụ, bù trừ và quyết toán có pool tài nguyên riêng.

Độ chính xác của tiền và khả năng phục hồi sau mất phản hồi quyết định kiến trúc trước TPS.
Chỉ trả đã tiếp nhận sau khi lưu bền vững; chỉ trả giao dịch thành công khi có xác nhận đúng mốc của ngân hàng nhận;
chỉ ghi quyết toán hoàn tất khi có bằng chứng từ phía quyết toán. Ba mốc này độc lập.

PostgreSQL/outbox là lựa chọn ban đầu. Kafka, Redis, Kubernetes và việc tách thêm service là các phương án có điều kiện,
không phải điều kiện tiên quyết để triển khai bản mô phỏng đúng nghiệp vụ.

## 2. Cơ sở và những điều đã biết

| Bằng chứng trong repository | Kết luận có thể sử dụng |
| --- | --- |
| [Phân tích nghiệp vụ toàn cục](../business/global-interbank-payment-analysis.md), mục 5–11 | Cần chống trùng, lưu trước khi gửi, xử lý chưa rõ kết quả, tách trạng thái chuyển tiền/bù trừ/quyết toán |
| [Tác nhân](../business/interbank-transfer-actors.md) | Trung tâm không quản lý số dư khách hàng; ngân hàng gửi/nhận và phía quyết toán có thẩm quyền riêng |
| [Dữ liệu switching](../services/switching/handbook/du-lieu.md), mục 3 | Sáu thực thể dự kiến: `transfers`, `messages`, `verification_checks`, `transfer_events`, `outbox_messages`, `dispatch_attempts` |
| [Kiến trúc hiện tại](../handbook/kien-truc.md) và [pyproject.toml](../../pyproject.toml) | Đã có Python 3.12, settings, SQLAlchemy/Alembic cho migration; chưa có API, bảng nghiệp vụ, worker hoặc database production |
| `napas-clone/core-switch/internal/service/processor.go`, hàm `ProcessTransaction` | Clone đặt khóa theo correlation ID, ghi DB rồi publish riêng; không giải quyết nguyên tử hai thao tác này |
| `napas-clone/infrastructure/docker-compose.yml` | Cấu hình tham khảo có một Kafka broker và replication factor 1; không phải triển khai HA |

Chưa có đặc tả kết nối, lịch quyết toán, thời hạn giữ khóa chống trùng, lưu lượng đo thực tế hoặc ngân sách hạ tầng.
Các lựa chọn dưới đây là **đề xuất**, không biến các mục “chưa quyết định” trong handbook thành “đã triển khai”.

## 3. Giả định và các mức mục tiêu

### 3.1. Phạm vi nghiệp vụ của phiên bản đầu

- Chỉ VND; số tiền dùng số nguyên theo đơn vị đồng đã thỏa thuận, không dùng `float`.
- Bản mô phỏng chọn ghi nhận kết quả chuyển tiền trước, sau đó bù trừ ròng theo kỳ và gửi quyết toán giả lập.
  Đây là lựa chọn của mô hình, không khẳng định mọi dịch vụ NAPAS vận hành như vậy.
- Với ngân hàng giả lập, “thành công” nghĩa là bên nhận đã ghi có bền vững và trả bằng chứng. Khi nối đối tác thật phải ánh xạ lại theo profile của họ.
- Ngân hàng giả lập hỗ trợ ID ổn định, xử lý lệnh lặp và truy vấn trạng thái. Đây là điều kiện thiết kế, không được mặc định cho mọi core banking.
- Lịch chốt kỳ, cửa sổ quyết toán, hạn mức và thời hạn hiệu lực đều là cấu hình phiên bản hóa theo dịch vụ.
  Không tự đặt một giờ cutoff hoặc thời hạn lưu như quy tắc NAPAS/NHNN.

### 3.2. Mục tiêu hiệu năng và độ tin cậy

| Chỉ tiêu | Mục tiêu cho phiên bản đầu có thể nghiệm thu | Mức khảo sát khi mở rộng |
| --- | --- | --- |
| Tải đầu vào | 100 lệnh mới/giây trong 1 giờ; 500/giây trong 15 phút; burst 1.000/giây trong 60 giây | 1.000/giây liên tục, đỉnh 5.000/giây; phải benchmark lại trước khi cam kết |
| Đọc trạng thái | Kịch bản test thêm 2 truy vấn trạng thái/lệnh; retry và callback được tính riêng | Đo tỷ lệ poll/callback thực tế, không tính tất cả request là lệnh chuyển tiền |
| Tiếp nhận bền vững | p99 ≤ 200 ms ở 100 TPS; p99 ≤ 500 ms ở 500 TPS | Giữ cùng mục tiêu nếu đo chứng minh được |
| Kết quả chuyển tiền | p95 ≤ 2 giây, p99 ≤ 5 giây khi ngân hàng giả lập khỏe và không quá hạn mức tải | Phụ thuộc SLA ngân hàng đích, mạng, HSM và quy tắc dịch vụ |
| API trạng thái | p99 ≤ 150 ms ở tải thiết kế | Đọc nguồn có thẩm quyền cho kết quả cần nhất quán |
| Sẵn sàng trung tâm | SLO dự kiến 99,95% theo tháng cho tiếp nhận và truy vấn | 99,99% chỉ là mục tiêu giai đoạn sau, cần bằng chứng vận hành |
| Mất một miền lỗi | RTO mục tiêu ≤ 60 giây; RPO = 0 cho commit đã được xác nhận đồng bộ, trong mô hình lỗi đã kiểm chứng | Không suy rộng thành RPO = 0 khi mất toàn bộ vùng |
| Thảm họa toàn vùng | Đề xuất RTO ≤ 30 phút, RPO ≤ 60 giây với DR bất đồng bộ; cần diễn tập để chấp nhận | Muốn RPO = 0 toàn vùng phải thay thiết kế và đánh đổi độ trễ/khả dụng |
| Độ mới công việc | Outbox online: p99 bắt đầu xử lý ≤ 50 ms ở tải bình thường; cảnh báo tuổi lâu nhất > 1 giây | Backlog tăng phải giảm tiếp nhận, không tự kéo dài hiệu lực lệnh |
| Bù trừ giả lập | Chốt snapshot và tính batch tối đa 450.000 nghĩa vụ trong ≤ 60 giây; chạy lại không đổi kết quả | Phải hoàn thành trước cửa sổ quyết toán đã thỏa thuận, có khoảng dự phòng |

Đây là **mục tiêu kiểm chứng**, không phải kết quả đo. Chưa có căn cứ khẳng định Python hoặc một PostgreSQL đạt các mức trên.
Burst được đánh giá cả tỷ lệ xử lý thành công và tỷ lệ từ chối có kiểm soát; không tính một loạt lỗi 429 là đạt TPS chuyển tiền.

**Cách đo:** thời gian tiếp nhận bắt đầu khi gateway nhận đủ request hợp lệ và kết thúc khi trả kết quả sau commit;
thời gian chuyển tiền kết thúc khi kết quả có thẩm quyền đã được lưu và sẵn sàng cung cấp cho ngân hàng gửi.
Đo thêm đầu cuối từ phía simulator để phát hiện thời gian chờ tại máy phát tải. Chỉ tính giao dịch hoàn tất sẽ che giấu các giao dịch treo.

SLI tiếp nhận = số yêu cầu hợp lệ, trong hạn mức đã công bố, được trả kết quả đúng và đúng hạn / tổng số yêu cầu đó.
Từ chối nghiệp vụ đúng và đúng hạn có thể là kết quả tốt; lỗi quá tải, 5xx, timeout hoặc trả thành công sai là kết quả xấu.
SLI đầu cuối theo từng ngân hàng đích được báo riêng; không loại lỗi đối tác khỏi dashboard khách hàng chỉ để làm đẹp SLO trung tâm.

SLO thời gian 99,95% tương ứng khoảng **21 phút 36 giây/30 ngày**; 99,99% tương ứng **4 phút 19 giây/30 ngày**.
Không dùng phép quy đổi này cho SLI theo số request khi lưu lượng không đều. Một lần DR kéo dài 30 phút có thể làm trượt SLO tháng;
RTO tối đa không phải giấy phép loại sự cố khỏi error budget.

### 3.3. Ngân sách độ trễ theo vị trí

| Chặng trong lần tiếp nhận | Ngân sách ban đầu ở tải bình thường |
| --- | --- |
| Gateway, kiểm soát kết nối/request | 20 ms với kết nối đã thiết lập; đo riêng lần TLS handshake mới |
| Parse, xác thực, chữ ký và kiểm tra nghiệp vụ | 50 ms, có bao gồm phần HSM nếu profile yêu cầu |
| DB: chống trùng, reserve, hồ sơ và outbox | 100 ms, có bao gồm synchronous commit khi dùng HA |
| Tạo phản hồi và khoảng dự phòng | 30 ms |

Sau tiếp nhận: dự trù 50 ms đến khi dispatch, 4.000 ms cho mạng/ngân hàng nhận và 750 ms cho lưu kết quả/cung cấp kết quả cùng phần dự phòng còn lại.
Tổng ngân sách thiết kế là 5 giây tính từ đầu tiếp nhận; không phải phép cộng các giá trị p99 độc lập để chứng minh p99 đầu cuối.
Mỗi histogram phải đo riêng và đối chiếu trace; nếu HSM hoặc sync replication vượt ngân sách, phải sửa sizing/mục tiêu, không bỏ xác thực hoặc độ bền.
Mốc 500 ms ở tải đỉnh là giới hạn tiếp nhận riêng, không được tự cộng thêm vào deadline 5 giây.

### 3.4. Sizing sơ bộ

Theo Little's Law, 500 TPS và trung bình 2 giây chờ đối tác tạo khoảng 1.000 giao dịch đang chờ;
ở 5.000 TPS là khoảng 10.000. Đây là số giao dịch đang xử lý, **không phải số connection DB cần mở**.
Không giữ transaction/connection DB trong thời gian gọi ngân hàng.

Giả sử tạm thời tổng dữ liệu nóng là 3 kB/lệnh: 100 TPS liên tục tạo 8,64 triệu lệnh/ngày, khoảng 25,9 GB/ngày;
1.000 TPS tạo khoảng 259,2 GB/ngày. Đây chưa gồm index, WAL, replica, backup và payload lớn.
Phải đo kích thước tổng của cả sáu bảng, sự kiện nghĩa vụ và audit trước khi chốt lưu trữ; không dùng số lượng lệnh làm số lượng SQL write.
Thiết kế partition/archive chỉ áp dụng sau khi có dữ liệu sizing; unique chống trùng toàn phạm vi không được mất hiệu lực khi chia bảng theo ngày.

## 4. Yêu cầu nằm ở đâu trong hệ thống?

Các mã R dưới đây xuất hiện lại trong sơ đồ để nối yêu cầu với thành phần chịu trách nhiệm.

| Mã | Yêu cầu và điều kiện đúng | Vị trí chịu trách nhiệm | Cách kiểm chứng |
| --- | --- | --- | --- |
| R01 | Một lệnh không gây tác động tài chính lặp; cùng ID khác nội dung bị phát hiện; tiền tính chính xác | Switching, unique key PostgreSQL, inbox/outbox, adapter và ngân hàng nhận; obligations có khóa nguồn riêng | Gửi cùng lệnh đồng thời 100 lần; đổi nội dung với cùng ID; kiểm số lần ghi có và nghĩa vụ |
| R02 | Tiếp nhận nhanh; kết quả cuối có thời hạn và ý nghĩa rõ ràng | Gateway → API → commit → dispatcher → ngân hàng nhận → cập nhật kết quả | Histogram p95/p99 theo từng chặng; test chậm đối tác và mất phản hồi |
| R03 | Chịu tải và cô lập thành viên chậm; backlog hữu hạn | Gateway admission control, worker pool từng ngân hàng, DB pool, outbox scheduler | Tải hỗn hợp, hot participant, burst; đo queue age, tỷ lệ từ chối và thời gian phục hồi |
| R04 | Dịch vụ trực tuyến liên tục, không có node đơn lẻ quyết định toàn hệ thống | Gateway/API nhiều replica; DB HA; mạng, HSM, danh tính và DNS/LB cũng có dự phòng | Dừng từng replica/miền lỗi trong khi phát tải; đo SLI và lỗi |
| R05 | Không mất lệnh đã xác nhận trong phạm vi lỗi được bảo vệ; phục hồi công việc và chống hai nơi cùng ghi | PostgreSQL WAL/sync replica, HA quorum/fencing, outbox lease, backup và DR | Kill sau commit; mất primary/quorum; restore; đo RPO/RTO bằng ID đã ACK |
| R06 | Timeout không tự đồng nghĩa thất bại; phản hồi muộn và mâu thuẫn có quy tắc | State machine switching, inbox, worker truy vấn, đối soát/tra soát | Bank đã ghi có nhưng rơi response; restart worker; callback muộn hoặc trái kết quả cũ |
| R07 | Đúng thành viên, đúng quyền, toàn vẹn thông điệp; an toàn khi khóa/chứng thư lỗi | Gateway mTLS, service authorization, nonce/timestamp theo profile, PKI/HSM và phân vùng | Chứng thư hết hạn, giả danh header, replay, key rotation, HSM mất kết nối |
| R08 | Kiểm soát nghĩa vụ/hạn mức của thành viên nguyên tử; không dùng số dư khách hàng đọc cũ | Module hạn mức/thanh khoản với dữ liệu có thẩm quyền trong PostgreSQL; ngân hàng quản lý tài khoản khách hàng | Hai lệnh cạnh tranh phần hạn mức cuối; UNKNOWN không được tự giải phóng giữ nghĩa vụ |
| R09 | Chốt đúng tập giao dịch; không vào hai kỳ; tổng vị thế ròng cân bằng | Module obligations và clearing, business calendar, snapshot/membership bất biến | Chốt kỳ đồng thời; giao dịch đến muộn; chạy lại cùng batch; kiểm tổng ròng = 0 |
| R10 | Chỉ đánh dấu quyết toán hoàn tất theo bằng chứng đúng thẩm quyền | Settlement module, adapter NHNN/giả lập, idempotency và đối chiếu lệnh quyết toán | Rơi ACK quyết toán; xác nhận lặp; thiếu thanh khoản; trả kết quả từng phần nếu profile hỗ trợ |
| R11 | Truy vết được, hạn chế dữ liệu nhạy cảm và chống sửa lịch sử | Event journal theo module, payload được bảo vệ, audit archive, quyền DB/object storage | Truy từ transfer → batch → settlement; kiểm sửa/xóa trái quyền; kiểm restore và truy cập dữ liệu |
| R12 | Nhìn thấy giao dịch treo và vận hành có kiểm soát | OpenTelemetry, Prometheus/Grafana, cảnh báo; công cụ tra soát với RBAC và maker/checker | Cảnh báo UNKNOWN/backlog/lag; diễn tập hết chứng thư; kiểm phê duyệt điều chỉnh và audit |
| R13 | Có thể phát triển và vận hành với nhóm hiện tại, không tăng số điểm lỗi vô ích | Một codebase, module sở hữu dữ liệu rõ, API/worker tách tiến trình; triển khai theo giai đoạn | Thay một adapter không sửa logic bù trừ; triển khai tương thích schema; đo chi phí vận hành |

R01, R05–R11 là các điều kiện đúng/an toàn, không phải phần trăm lỗi tài chính được phép.
Một trường hợp ghi có lặp hoặc quyết toán nhầm đã là sự cố, kể cả khi đạt p99 và availability.

## 5. Giải pháp công nghệ và lý do lựa chọn

### 5.1. API, mô hình tiến trình và tích hợp

**Đề xuất:** Python 3.12 + FastAPI/ASGI cho API; SQLAlchemy đã có trong project, thêm driver PostgreSQL khi triển khai;
worker dùng cùng code nghiệp vụ nhưng process/pool riêng. Một session cho mỗi đơn vị công việc; không chia sẻ `AsyncSession` giữa các task đồng thời.

Lý do: phần lớn thời gian chờ là DB/mạng/ngân hàng, nên I/O bất đồng bộ hữu ích; việc tách process giúp API không bị batch bù trừ hoặc HSM blocking chiếm hết tài nguyên.
Async không làm chữ ký, XML lớn hay tính toán CPU tự nhanh hơn: giới hạn kích thước, offload vào pool có giới hạn và chỉ tách runtime khác khi profiling chứng minh cần.
[FastAPI về concurrency](https://fastapi.tiangolo.com/async/), [SQLAlchemy về asyncio](https://docs.sqlalchemy.org/en/21/orm/extensions/asyncio.html).

**Gateway đề xuất:** Envoy cho mTLS, timeout và giới hạn kết nối. Phân quyền thành viên/dịch vụ vẫn do lớp nghiệp vụ xác nhận.
Gateway xóa header danh tính do client tự gửi; kênh gateway → app phải được xác thực và ràng buộc danh tính đã kiểm tra.
Không cho một request tự khai `participant_id` để vượt quyền.

Adapter tách theo profile ngân hàng, chuyển về mô hình nghiệp vụ chuẩn nội bộ.
JSON/HTTP chỉ là giao thức của simulator ban đầu; ISO 20022/ISO 8583 là hướng ánh xạ khi có profile,
không đồng nghĩa mọi core phải dùng cùng endpoint, transport hoặc mốc “thành công”.

### 5.2. Tính đúng: PostgreSQL, ràng buộc và outbox

**Đề xuất:** PostgreSQL cho dữ liệu nghiệp vụ có thẩm quyền, transaction ACID, unique constraints và kiểm soát cạnh tranh.
Switching sở hữu sáu thực thể đã phân tích; các module khác sở hữu schema/thực thể của mình.
Một database ban đầu giúp thực hiện transaction ngắn qua các module liên quan mà chưa cần transaction phân tán.
Ứng dụng gọi service của module sở hữu dữ liệu; không truy cập tùy tiện bảng của module khác.

Khóa lệnh dự kiến là `(sender_participant_id, service_code, client_transfer_id)` kèm hash nội dung nghiệp vụ được chuẩn hóa.
Hash không bao gồm timestamp/nonce của từng lần gửi và phải có quy tắc canonicalization rõ ràng.
Correlation/trace ID phục vụ truy vết từng lần giao tiếp, không thay khóa chống trùng.
Unique constraint là trọng tài khi hai request đồng thời tới; không dùng chuỗi “SELECT rồi INSERT” thiếu ràng buộc.
[PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

**Transaction tiếp nhận:** kiểm tra điều kiện → kiểm soát hạn mức qua module sở hữu → ghi transfer/checks/event/outbox liên quan → commit → ACK.
Nếu một bước ghi lỗi thì rollback toàn bộ thay đổi cục bộ. Điều này không tạo transaction nguyên tử với ngân hàng bên ngoài.
Chi tiết transaction qua các module phải được mô tả trong API khi triển khai.

Worker claim công việc bằng transaction ngắn, có thể dùng `FOR UPDATE SKIP LOCKED`, sau đó lưu lease và commit trước khi gọi mạng.
Lease cần owner/token, deadline, gia hạn và compare-and-set khi hoàn tất; job dài cần heartbeat.
Việc hết lease không chứng minh lần gửi cũ chưa tới ngân hàng: worker cũ vẫn có thể tiếp tục một network call.
Vì vậy còn cần ID ổn định, chống trùng phía nhận và quy tắc truy vấn trước khi gửi lại.
[PostgreSQL SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html).

Transactional outbox giải quyết khe hở “DB đã ghi nhưng message chưa gửi”. Nó vẫn có thể gửi lặp sau crash;
consumer phải idempotent và phát hiện sự kiện trùng. Không tuyên bố exactly-once end-to-end từ riêng outbox hoặc broker.
[AWS — transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

### 5.3. Thời hạn và trạng thái chưa rõ kết quả

Phân biệt: timeout kết nối, timeout chờ HTTP, deadline xử lý dịch vụ, thời hạn hiệu lực lệnh, hạn truy vấn và hạn tra soát.
Trong simulator, deadline 5 giây là mốc trả trạng thái cho phía gọi; **không phải bằng chứng việc ghi có đã bị hủy**.

| Mốc lỗi | Hành vi đề xuất |
| --- | --- |
| Chưa commit | Không ACK đã tiếp nhận; client dùng lại cùng khóa để xác định có lệnh cũ hay không |
| Đã commit, chưa có khả năng gửi ra ngoài | Giữ PENDING; nếu hết hiệu lực, có thể hủy theo quy tắc bảo đảm chưa dispatch |
| Đã bắt đầu gửi, không chắc đích đã xử lý | UNKNOWN/PENDING_RECONCILIATION; giữ bằng chứng và phần hạn mức đang chịu rủi ro |
| Có từ chối đúng thẩm quyền | Ghi từ chối; giải phóng phần giữ nghĩa vụ theo quy tắc, không tự hoàn tác tài khoản tại ngân hàng |
| Có xác nhận ghi có đúng mốc | Ghi kết quả switching và sự kiện chuyển sang ghi nhận nghĩa vụ |
| Có phản hồi muộn/mâu thuẫn | Xác thực và dedup; áp dụng quy tắc chuyển trạng thái, đưa mâu thuẫn vào tra soát thay vì last-write-wins |

Truy vấn dùng ID lệnh gốc, retry có backoff/jitter và giới hạn tổng theo đối tác.
Gửi lại lệnh tiền chỉ khi hợp đồng chống trùng cho phép; không failover sang rail khác bằng một ID mới khi kết quả cũ còn UNKNOWN.
Một job gửi hết deadline không bị xử lý lại bằng thao tác “replay tất cả DLQ”.

### 5.4. Tải, backpressure và công bằng

Mỗi ngân hàng có giới hạn inflight và worker pool riêng; pool trả kết quả/truy vấn không dùng hết quota của lệnh mới.
Khi một ngân hàng chậm, giảm admission cho tuyến đó trước khi backlog chiếm hết DB/disk; các tuyến khác tiếp tục chạy.
Không tự tăng timeout để hấp thụ một hàng đợi không có giới hạn.
Envoy hỗ trợ giới hạn kết nối/request; giới hạn tài chính vẫn cần quyết định nguyên tử của module hạn mức.
[Envoy circuit breaking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/circuit_breaking).

Cache danh mục có version và thời hạn; trạng thái thành viên bị đình chỉ, thu hồi khóa và mức phơi nhiễm không được phục vụ từ cache cũ ngoài policy.
Điểm nóng như một dòng hạn mức của ngân hàng lớn cần đo lock wait. Tăng API replica không làm dòng khóa đó chạy song song vô hạn.
Chưa đặt số connection, số worker hoặc kích thước máy như một cấu hình production đã được chứng minh.

### 5.5. HA, độ bền và DR

Kiến trúc production tham chiếu trải trên **ba miền lỗi độc lập** trong vùng chính:
gateway/API/worker có nhiều replica; PostgreSQL có một primary và hai standby, điều phối bằng Patroni/quorum hoặc dịch vụ được quản lý tương đương.
HA control plane ba nút và cơ chế fencing phải ngăn primary cũ tiếp tục nhận ghi.

Đề xuất synchronous quorum commit, tối thiểu một standby xác nhận WAL đã flush, với strict mode không tự hạ xuống async khi thiếu bản sao hợp lệ.
Chỉ promote node đáp ứng điều kiện quorum/dữ liệu của HA manager; không chọn một replica bất kỳ chỉ vì nó trả health check.
Thiết kế cần kiểm thử cả mất primary và mất standby; quorum điều khiển khác với số bản sao dữ liệu.
Đổi lại, sync replication tăng độ trễ; thiếu quorum thì dừng ghi để giữ tính đúng.
[PostgreSQL synchronous replication](https://www.postgresql.org/docs/current/warm-standby.html#SYNCHRONOUS-REPLICATION),
[Patroni replication modes](https://patroni.readthedocs.io/en/latest/replication_modes.html).

DR khác vùng dùng standby/WAL bất đồng bộ, baseline backup và phục hồi theo thời điểm.
Replication không thay thế backup trước lỗi xóa dữ liệu hoặc lỗi logic.
RPO ≤ 60 giây là mục tiêu cần đo bằng commit/LSN và độ mới bản sao, không suy ra từ cấu hình `archive_timeout`.
Theo dõi lag và có policy hạn chế tiếp nhận nếu mức bảo vệ đã cam kết không còn đạt.
[PostgreSQL PITR](https://www.postgresql.org/docs/current/continuous-archiving.html).

Sau chuyển DR có thể thiếu dữ liệu về lệnh đã gửi trước sự cố: giữ nguyên ID, đối soát với thành viên, kiểm tra hạn mức và phạm vi batch trước khi mở lại gửi tiền.
Không replay toàn bộ outbox ngay khi primary mới lên. RTO phải gồm kiểm tra tính toàn vẹn này, không chỉ thời gian VM khởi động.
Ngân hàng đích hoặc NHNN cũng có thể gián đoạn; HA nội bộ không tạo sẵn sàng cho hệ thống ngoài.

### 5.6. Hạn mức, nghĩa vụ, bù trừ và quyết toán

Module hạn mức/thanh khoản kiểm soát **rủi ro nghĩa vụ thành viên**, không giữ số dư tài khoản khách hàng.
Reserve theo khóa lệnh trong transaction có kiểm soát cạnh tranh; khi UNKNOWN chưa được giải phóng như một giao dịch bị từ chối.
Sau kết quả hợp lệ, module nghĩa vụ nhận sự kiện theo khóa nguồn duy nhất và chuyển phần reserve thành nghĩa vụ đúng một lần.
Không giải phóng rồi tạo lại nghĩa vụ trong hai bước tạo khoảng trống hạn mức; cần một transaction của module sở hữu hoặc giao thức bàn giao được chứng minh.

Clearing chốt một snapshot/membership theo ngày nghiệp vụ, tiền tệ và phiên bản quy tắc; cutoff là dữ liệu nghiệp vụ.
Unique membership ngăn nghĩa vụ vào nhiều batch. Chạy lại cùng batch phải cho cùng kết quả; sửa sai bằng điều chỉnh có liên kết, không sửa lịch sử đã chốt.
Chốt và publish kết quả dùng outbox; ledger nghĩa vụ dùng quy tắc cân bằng được duyệt, không tái hiện tài khoản khách hàng ở trung tâm.

Settlement tạo ID chỉ thị ổn định, theo dõi tiếp nhận/chờ/hoàn tất/từ chối/chưa rõ và phần nghĩa vụ chưa thực hiện.
Thiếu vốn hoặc hết cửa sổ không biến một batch thành đã thanh toán.
Chỉ phía quyết toán có thẩm quyền xác nhận mốc cuối; DB commit tại switch và broker ACK không có ý nghĩa này.

### 5.7. Bảo mật, audit và vận hành

Production cần mTLS và quyền dịch vụ theo thành viên; chữ ký/MAC, nonce, timestamp và thuật toán áp dụng theo profile được chốt.
Nếu profile yêu cầu chữ ký mà hệ thống không thể kiểm tra thì không nhận lệnh mới như đã xác thực.
HSM/PKCS#11 có session pool giới hạn và dự phòng; SoftHSM/chứng thư thử chỉ dùng cho simulator, không coi là bảo vệ khóa production.

Lưu trạng thái hiện tại và event trong cùng transaction; tách lịch sử theo module với audit vận hành.
Hạn chế quyền UPDATE/DELETE, lưu bằng chứng vào archive bất biến nếu cần; hash chain đơn lẻ không chống được quản trị viên viết lại toàn chuỗi.
Mã hóa payload/backup, che dữ liệu nhạy cảm trong logs, kiểm soát truy cập và quyền giải mã.
Thời hạn lưu/xóa, tombstone chống trùng và legal hold chưa chốt; không sao chép TTL 24 giờ hoặc retention 7 ngày làm quy tắc tiền.

OpenTelemetry nối trace qua API/worker/adapter; Prometheus/Grafana quan sát p99, unknown count/age, outbox age,
lease hết hạn, DB lock/replication lag, hạn mức sử dụng, tổng chênh lệch, batch quá cutoff và chứng thư sắp hết hạn.
Không đặt transfer ID/tài khoản vào metric labels. Audit nghiệp vụ phải đầy đủ, khác với trace có sampling.
Maker/checker áp dụng cho điều chỉnh nghĩa vụ, đổi hạn mức/tuyến và xử lý ngoại lệ quan trọng; không cho nhân viên sửa trực tiếp state bằng SQL.

## 6. Các hệ thống thực tế giải quyết thế nào?

| Hệ thống/nguồn công khai | Điều xác minh được | Áp dụng vào thiết kế này | Điều không được suy ra |
| --- | --- | --- | --- |
| [NAPAS ACH/CMA](https://www.cma.se/news/the-national-payment-corporation-of-vietnam-napas-launched-a-new-ach-system) | Công bố có NRT/DNS, ISO 20022 và integration platform ISO 8583 | Tách chuyển mạch/bù trừ; dùng adapter theo profile | Không chứng minh NAPAS dùng Python, Kafka, database nào hoặc SLA cụ thể |
| [ECB TIPS](https://www.ecb.europa.eu/paym/target/tips/html/index.en.html) và [facts](https://www.ecb.europa.eu/paym/target/tips/facts/html/index.en.html) | Quyết toán tức thời bằng tiền ngân hàng trung ương, 24/7/365; trang facts công bố 99,99% giao dịch dưới 5 giây | Đặt mục tiêu đầu cuối và phân biệt ngân hàng trung tâm có quyền quyết toán với switch trung gian | 99,99% giao dịch dưới 5 giây không phải availability 99,99%; không áp mô hình TIPS cho DNS |
| [FedNow Readiness Guide, bản 23/09/2026, tr. 38–40](https://explore.fednow.org/resources/customer-readiness-guide.pdf#page=38) | Có clock 20 giây trước quyết toán; có thông điệp truy vấn trạng thái khi không nhận kết quả | Thời hạn phải có mốc bắt đầu/kết thúc và bên có thẩm quyền; mất phản hồi thì truy vấn | FedNow có thể xác nhận từ chối theo giao thức của họ; timeout HTTP cục bộ tại switch này không tự có quyền tương tự |
| [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests) | Cùng idempotency key được xử lý theo quy tắc lặp; API v1 phát hiện thay đổi tham số | Tách khóa nghiệp vụ khỏi trace ID, so nội dung và xử lý cạnh tranh | Không lấy retention hoặc mọi quy tắc retry của Stripe làm quy tắc chuyển tiền liên ngân hàng |

Các ví dụ chứng minh các quyết định thiết kế về mốc kết quả, chống trùng và ranh giới quyết toán.
Không có nguồn công khai ở trên chứng minh toàn bộ stack nội bộ; lựa chọn PostgreSQL/outbox của project là lập luận kỹ thuật riêng.

## 7. Sơ đồ kiến trúc

Mọi sơ đồ là **đề xuất**. Các khối nghiệp vụ không mặc định là microservice; API và các worker có thể chạy cùng một codebase.
Sơ đồ HA là topology hướng tới production, không phải yêu cầu chạy đủ toàn bộ ở máy phát triển.
Các sơ đồ 00–03 dùng miền nền xanh nhạt, viền đứt, đường nối xanh và assets máy chủ/database/người dùng/điện thoại của draw.io.
Icons được nhúng trong file để không cần tải lại từ mạng khi mở. Icon máy chủ trong sơ đồ logic biểu diễn một thành phần, không tự quy định một máy hay service độc lập.

[Mở bộ bốn sơ đồ ban đầu — một file draw.io có bốn trang](diagrams/2026-12-08-kien-truc/kien-truc-he-thong.drawio).
Bản kiến trúc toàn hệ thống bổ sung bên dưới là file riêng; giữ nguyên bộ ban đầu và luồng nghiệp vụ đã được duyệt.

### 7.0. Kiến trúc toàn hệ thống theo vùng triển khai — bổ sung theo ảnh mẫu mới

![Kiến trúc toàn hệ thống: ngân hàng, trung tâm, vận hành và DR](diagrams/2026-12-08-kien-truc/04-kien-truc-toan-he-thong.png)

[Mở file draw.io có thể chỉnh sửa](diagrams/2026-12-08-kien-truc/04-kien-truc-toan-he-thong.drawio),
[PNG để xem nhanh](diagrams/2026-12-08-kien-truc/04-kien-truc-toan-he-thong.png),
[SVG để phóng lớn](diagrams/2026-12-08-kien-truc/04-kien-truc-toan-he-thong.svg).

Đây là góc nhìn **toàn hệ thống theo vùng triển khai**, bổ sung cho góc nhìn luồng ở 00–01 và chi tiết HA/trạng thái ở 02–03.
Ảnh mẫu mới được dùng làm căn cứ trình bày: các khu vực có ranh giới, thiết bị/người dùng ở phía tổ chức sở hữu,
máy chủ và kho dữ liệu ở trung tâm, kênh liên tổ chức ở giữa, vận hành và phục hồi thành vùng riêng.
Không đưa POS, kho hàng, số máy hoặc cấu hình mạng của ảnh mẫu vào yêu cầu NAPAS.

| Vùng trong sơ đồ | Thành phần và trách nhiệm | Căn cứ |
| --- | --- | --- |
| Ngân hàng gửi / nhận | Kênh khách hàng, core banking/kết nối, tài khoản do từng ngân hàng sở hữu; hai vai trò minh họa cho nhiều thành viên | [Tác nhân](../business/interbank-transfer-actors.md), [Ba bước nghiệp vụ](../business/interbank-transfer-three-stages.md) |
| Kênh thành viên | Lệnh/truy vấn và kết quả hai chiều; mTLS/toàn vẹn theo profile, chưa chốt WAN/VPN, nhà mạng hay topology | Mục 5.1 và 5.7 của báo cáo này |
| Trung tâm — vùng chính | Cổng kết nối, API Python, worker trực tuyến và worker theo kỳ; cùng code nghiệp vụ, pool và tiến trình riêng | Mục 5.1, 5.3, 5.4 và 5.6 |
| Dữ liệu / bảo mật / HA tại trung tâm | PostgreSQL primary và standby, outbox/inbox, nghĩa vụ/kỳ/kết quả; PKI/HSM, quorum và fencing | Mục 5.2, 5.5 và 5.7; chi tiết topology vẫn ở sơ đồ 02 |
| Phía quyết toán bên ngoài | Nhận chỉ thị, trả bằng chứng quyết toán; phiên bản đầu dùng simulator | Mục 3.1 và 5.6; thẩm quyền theo [Tác nhân](../business/interbank-transfer-actors.md) |
| Vận hành / quản trị | Truy cập có RBAC/maker-checker, giám sát và nhật ký/tra soát; không sửa DB trực tiếp | Mục 5.7 |
| DR khác vùng | Standby bất đồng bộ và các kho backup/WAL có quyền riêng; replication và backup là hai luồng khác nhau | Mục 5.5 |

Các đường liền thể hiện giao tiếp trực tuyến, đường đứt xanh thể hiện trao đổi dữ liệu/công việc bền vững,
đường chấm nâu thể hiện truy cập quản trị, lời gọi module hoặc kiểm soát bảo mật/HA.
API commit qua module nghiệp vụ trước khi xác nhận tiếp nhận; worker truy cập PostgreSQL độc lập để claim công việc và lưu kết quả.
Khối mã nghiệp vụ chung không phải một server hay một microservice mới.
Các kết nối giám sát, audit và HSM không vẽ toàn bộ để tránh giao cắt; chúng áp dụng cho cả API, worker và dữ liệu.
Luồng chuyển tiền, bù trừ và quyết toán trong bộ sơ đồ cũ không thay đổi.

**Giả định và giới hạn:** toàn bộ phần trung tâm, HA và DR trong sơ đồ là đề xuất từ báo cáo, chưa phải triển khai hiện hữu.
Handbook hiện chỉ xác nhận khung Python/settings/migration; sơ đồ không thay đổi trạng thái đó.
Hai standby và ba voter là phương án HA đã nêu ở mục 5.5, không lấy từ ảnh mẫu và chưa phải sizing được duyệt.
Khối gộp DR/backup không có nghĩa dùng chung một máy hoặc một kho; máy chủ, vị trí vật lý, phân vùng mạng, profile đối tác,
cơ chế triển khai PKI/HSM và lịch quyết toán vẫn cần chốt trước triển khai.

**Kiểm tra lần bổ sung:** sinh từ YAML, kiểm tra XML và tham chiếu connector; xuất trực tiếp bằng draw.io Desktop portable 32.8.0
và xem PNG 2.000 px để kiểm tra icon, chữ, ranh giới và chiều nối; bản PNG bàn giao dùng tỷ lệ 300 dpi và SVG có nhúng sơ đồ.
Renderer YAML cần chuẩn hóa data URI và ID của `UserObject` để icon và connector được Desktop đọc đúng;
bước này nằm trong mã sinh hình ở thư mục làm việc, không sửa mã ứng dụng hoặc skill đã cài.
Kiểm tra hình học không còn đường đi xuyên node; còn cảnh báo heuristic về số khối, waypoint/port,
hai cạnh ở cùng mặt DB và ước lượng nhãn DB dư khoảng 1 px; đã đối chiếu PNG, không thấy chữ bị che hoặc tràn.
Một giao cắt giữa đường quản trị và đường kiểm soát không phải điểm nối; hai đường có đích riêng.
Đã so SHA-256 của toàn bộ 13 artifact cũ trước/sau để bảo đảm giữ nguyên chúng.
Nguồn YAML, mã sinh/xuất và biên bản kiểm tra bổ sung nằm tại
`C:/Users/dinhd/AppData/Local/Temp/codex/napas-architecture-20261208/system-overview/`.

### 7.1. Tổng quan ba miền theo style ảnh mẫu

![Tổng quan ba miền ngân hàng gửi, trung tâm và ngân hàng nhận](diagrams/2026-12-08-kien-truc/00-tong-quan-ba-mien.png)

[Mở file draw.io có thể chỉnh sửa](diagrams/2026-12-08-kien-truc/00-tong-quan-ba-mien.drawio),
[bản SVG](diagrams/2026-12-08-kien-truc/00-tong-quan-ba-mien.svg).

Sơ đồ này trình bày luồng tài khoản khách hàng và hồ sơ lệnh ở trung tâm. Các thành phần bù trừ/quyết toán được mở rộng ở sơ đồ tiếp theo.
Giao thức bảo mật được thể hiện theo trách nhiệm; thuật toán, khóa và profile cụ thể chưa được mặc định từ ảnh mẫu.

### 7.2. Luồng nghiệp vụ và thành phần chịu trách nhiệm

![Kiến trúc nghiệp vụ và xử lý](diagrams/2026-12-08-kien-truc/01-xu-ly-va-nghiep-vu.png)

[Mở file draw.io có thể chỉnh sửa](diagrams/2026-12-08-kien-truc/01-xu-ly-va-nghiep-vu.drawio).

Đường liền thể hiện tương tác trực tuyến; đường đứt thể hiện dữ liệu/công việc bền vững hoặc xử lý sau.
Các đường DB không vẽ hết để giữ khả năng đọc: mọi module vẫn ghi schema do mình sở hữu qua transaction được quản lý.
R07/R11/R12 áp dụng xuyên suốt, không chỉ ở gateway hoặc dashboard.

### 7.3. Độ sẵn sàng, dữ liệu và dự phòng

![Kiến trúc HA và dự phòng](diagrams/2026-12-08-kien-truc/02-ha-va-khoi-phuc.png)

[Mở file draw.io có thể chỉnh sửa](diagrams/2026-12-08-kien-truc/02-ha-va-khoi-phuc.drawio).

Primary là vai trò có thể di chuyển, không cố định ở miền A. Control plane chỉ bầu leader, không lưu thay dữ liệu giao dịch.
Quorum/fencing, HSM và mạng phải được kiểm chứng cùng luồng tiền. Async DR có nguy cơ mất phần commit chưa truyền sang.

### 7.4. Phục hồi khi ngân hàng đã xử lý nhưng mất phản hồi

![Luồng xử lý mất phản hồi](diagrams/2026-12-08-kien-truc/03-timeout-va-trang-thai.png)

[Mở file draw.io có thể chỉnh sửa](diagrams/2026-12-08-kien-truc/03-timeout-va-trang-thai.drawio).

Mục đích là thể hiện vì sao state machine bền vững, idempotency, truy vấn và tra soát là thành phần kiến trúc bắt buộc.
Đây là workflow trạng thái của simulator, không phải sequence giao tiếp chính thức của một rail.

## 8. Những công nghệ chưa cần chọn ngay

| Lựa chọn | Đánh giá và điều kiện bổ sung |
| --- | --- |
| Kafka | Thêm khi nhiều consumer độc lập thực sự cần replay/retention và DB outbox đã được đo là hạn chế. Khi đó relay outbox/CDC → Kafka, consumer inbox; thứ tự theo key/partition. Replication factor và quorum phải phù hợp mô hình lỗi; exactly-once trong Kafka không làm nguyên tử DB hoặc bank API. [Kafka design](https://kafka.apache.org/41/design/design/) |
| Redis | Có thể thêm cho cache/rate limiting chia sẻ khi đo thấy cần. Không làm nguồn chân lý của idempotency tiền, hạn mức hoặc nghĩa vụ; mất cache không được làm mất lệnh hay mở lại hạn mức |
| Temporal/Celery | Chỉ cân nhắc khi số workflow, timer và retry thực sự vượt khả năng outbox worker có kiểm soát. Không thay thế transaction nghiệp vụ, ID ổn định hay đối soát |
| Nhiều ngôn ngữ/microservice | Tách adapter hoặc vùng CPU nóng khi có nhu cầu scale/quyền sở hữu/isolating rõ ràng. Tách DB sẽ làm mất transaction cục bộ qua module, cần thiết kế lại bàn giao và tính nhất quán |
| Kubernetes | Chọn khi có nền tảng và người vận hành; nhiều replica trên VM/container cũng là phương án. K8s không tự giải quyết split brain, chống trùng hoặc DR |
| Multi-primary đa vùng | Chưa chọn: tính nhất quán khóa lệnh, hạn mức và quyền điều phối đòi hỏi giao thức phức tạp. Bắt đầu một writer có fencing, không phân vùng theo ngày làm mất unique key |

## 9. Lộ trình triển khai và điều kiện nghiệm thu

### Giai đoạn 1 — chứng minh nghiệp vụ

Một PostgreSQL, API, worker và bank/settlement simulator; schema theo module và outbox bền vững.
Triển khai đầy đủ ca thành công/từ chối/lặp/UNKNOWN trước; chưa gắn SLO HA production cho môi trường một node.
Không tạo sẵn package hoặc migration rỗng cho tất cả khối trong sơ đồ.

### Giai đoạn 2 — chứng minh tải và cách ly

Chạy 100/500/1.000 TPS theo thời lượng đã nêu, bao gồm truy vấn, callback, retry, payload có kích thước khác nhau và ngân hàng chậm.
Ưu tiên test có arrival rate cố định, ghi cả thời gian chờ máy phát tải để tránh bỏ sót giao dịch chậm.
Không rút kết luận từ một test toàn happy path hoặc chỉ report throughput của HTTP 202.

### Giai đoạn 3 — chứng minh HA/DR và quyền vận hành

Triển khai miền lỗi, quorum/fencing, sync replication, backup/restore, DR và HSM phù hợp.
Diễn tập trong lúc phát tải, đối chiếu danh sách ID đã ACK với dữ liệu và tác động phía ngân hàng giả lập.
Chỉ xem xét mức TPS/SLO mở rộng sau khi có báo cáo p99, lỗi, lag, chi phí và giới hạn.

| Ca nghiệm thu bắt buộc | Kết quả cần thấy |
| --- | --- |
| Cùng lệnh gửi đồng thời 100 lần; ID giống nhưng tiền khác | Một transfer/tác động ghi có/nghĩa vụ; phát hiện xung đột nội dung |
| Crash ngay sau commit, trước gửi; crash sau gửi, trước lưu kết quả | Công việc không mất; trạng thái chưa rõ được phục hồi; không ghi có lặp |
| Receiver ghi có nhưng mất response; sau đó callback muộn | UNKNOWN → xác nhận hợp lệ; không tự hoàn tiền hoặc tạo lệnh mới |
| Tranh phần hạn mức cuối; callback trùng | Không vượt hạn mức do race; nghĩa vụ và phần reserve chuyển đúng một lần |
| Một ngân hàng treo khi những ngân hàng khác tiếp tục chạy | Pool/quota cách ly; queue age có giới hạn; không sập toàn bộ API/DB |
| Hai scheduler cùng chốt kỳ; batch được chạy lại | Membership không trùng; tổng ròng cân bằng; kết quả xác định |
| Settlement đã thực hiện nhưng ACK rơi | Truy vấn/đối chiếu ID cũ; không tạo quyết toán thứ hai |
| Mất primary hoặc partition mạng | Tối đa một writer hợp lệ; giữ commit đã ACK trong phạm vi sync; đo RTO thực tế |
| Mất vùng và phục hồi backup/DR | Đo RPO; khoanh lệnh thiếu/UNKNOWN; đối soát trước khi mở lại dispatch |
| Chứng thư hết hạn, HSM lỗi, sửa danh tính hoặc thiếu quyền | Từ chối an toàn; có cảnh báo/bằng chứng; không fallback bỏ qua xác thực |

## 10. Giới hạn và quyết định cần chốt tiếp

1. Profile ngân hàng/rail, ý nghĩa từng response, quy tắc truy vấn và gửi lại chưa được cấp.
2. Lịch kỳ/cutoff, hạn mức, cơ chế bảo đảm nghĩa vụ và điều kiện giải phóng reserve chưa được phê duyệt.
3. Hardware, mạng, kích thước payload, phân bố tải thành viên và chi phí HSM chưa được đo.
4. Chưa có schema nghiệp vụ, load test, failure injection hoặc diễn tập HA/DR; số liệu mục tiêu chưa được chứng minh.
5. Retention, khóa chống trùng lâu dài, quyền truy cập, lưu/xóa payload và lưu bằng chứng cần chốt trước DDL production.
6. Chưa có cơ sở để tuyên bố tương thích hoặc đáp ứng quy định của NAPAS/NHNN. Báo cáo này phân tích kỹ thuật, không chứng nhận kết nối hay tuân thủ.

## 11. Kiểm tra artefact khi bàn giao

- Đã đối chiếu tài liệu nghiệp vụ, thiết kế switching, cấu hình Python và đường ghi/publish trong code tham khảo.
- Đã đọc nguồn công khai của ECB, FedNow, CMA và tài liệu chính thức của các công nghệ được đề xuất.
- Bốn sơ đồ dùng phần tử riêng, connector có source/target và các miền có parent/child chỉnh sửa được;
  không đặt toàn bộ ảnh mẫu thành một hình nền thay cho diagram.
- Xuất PNG và SVG bằng **draw.io Desktop portable 32.8.0**, kiểm tra hình PNG từ renderer gốc;
  bản portable nằm trong thư mục tạm của công việc, không cài thêm ứng dụng hoặc dependency vào project.
- Đã kiểm tra XML, tham chiếu connector, tên file, UTF-8 và liên kết nội bộ; chạy Ruff và `git diff --check`.
  Validator hình học được dùng bổ sung, không thay thế kiểm tra trực quan và kiểm tra ý nghĩa luồng.
- Mã sinh hình, nguồn YAML trung gian, assets tải từ thư viện draw.io và log làm việc nằm tại
  `C:/Users/dinhd/AppData/Local/Temp/codex/napas-architecture-20261208/`.
  File `.drawio` là bản chỉnh sửa được của bộ hình bàn giao; PNG dùng để xem nhanh và SVG dùng để phóng lớn.
- Chưa chạy API/ngân hàng thật, benchmark TPS, failure injection hoặc kiểm chứng HA/DR; không có thay đổi code hay dependency nghiệp vụ trong lần này.
