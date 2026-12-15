# Cổng thành viên NAPAS

**Đã triển khai:** Next.js App Router + TypeScript, React 19, Tailwind v4, shadcn Base UI và Hairline Badge.
Ứng dụng tiếng Việt dành cho thành viên đã được quản trị phê duyệt/cấp mật khẩu: đăng nhập, hồ sơ, trạng thái, tải khóa riêng một lần,
xác minh sở hữu khóa và đăng xuất.

## Bước 1 · Xác thực ngân hàng tại gateway

**Đã triển khai trong môi trường cục bộ, 13/12/2026.** Người dùng đăng nhập cổng để xem hồ sơ
và nhận khóa của tổ chức. Cookie `napas_member_session` chỉ cấp quyền trên cổng thành viên.
Phiên vận hành `napas_operator_session` độc lập. Gateway không dùng hai cookie này để xác thực ngân hàng.

| Điều kiện và phạm vi của cổng | Nguồn chỉnh sửa | Xem nhanh |
| --- | --- | --- |
| Đăng nhập, xem hồ sơ, đăng xuất | [PlantUML](docs/member-session.puml) | [SVG](docs/member-session.svg) |
| Nhận khóa riêng một lần, xử lý mất phản hồi sau commit | [PlantUML](docs/member-key.puml) | [SVG](docs/member-key.svg) |
| Xác minh sở hữu khóa: ký challenge bằng WebCrypto trong trình duyệt | [PlantUML](docs/member-key-proof.puml) | [SVG](docs/member-key-proof.svg) |

Khi phê duyệt, Participants sinh cặp khóa Ed25519. Ngân hàng bảo quản khóa riêng sau khi nhận
và tự ký yêu cầu gửi trực tiếp tới `POST /v1/gateway/message`. Frontend không ký thay ngân hàng.
Khi bật [LOCAL_ED25519, envelope V2](../docs/services/gateway/handbook/modules/ingress/profile-local-ed25519.md),
gateway tra trạng thái và khóa công khai qua `GET /internal/v1/participants/{X-Participant-ID}` bằng lookup key chỉ đọc
do gateway giữ, kiểm tra trạng thái `ACTIVE` và chữ ký gắn với nội dung gửi; ngân hàng nhận cũng phải `ACTIVE`.
Nhận khóa không tự kích hoạt thành viên. Sau khi nhận, thành viên chọn tệp PEM trên thẻ **Xác minh sở hữu khóa**:
trình duyệt ký challenge bằng WebCrypto Ed25519 ngay trên máy, tệp khóa không được gửi lên máy chủ.
Quản trị chỉ kích hoạt được `ACTIVE` sau bước này. Cần trình duyệt hỗ trợ WebCrypto Ed25519 (Chrome/Edge 137+, Firefox 129+, Safari 17+).
Khi tắt profile, việc nhận hồ sơ không chứng minh danh tính bên gửi.

Đã kiểm tra cú pháp hai nguồn bằng `-checkonly` và xuất SVG UTF-8 cục bộ bằng PlantUML 1.2026.10
trong Docker với `--network none`. [Kiểm thử cổng](tests/member.integration.mjs) kiểm tra ký và xác minh
trên dữ liệu thử bằng khóa đã giao, rồi xác minh sở hữu khóa qua proxy (Origin, dữ liệu đích, 200/409).
Kiểm thử này không gửi thông điệp tới gateway. Thao tác chọn tệp/click trong trình duyệt thật chưa được tự động hóa.

## Vận hành mô phỏng

Trang `/operator` dùng phiên HttpOnly riêng cho nhân viên vận hành. Đặt `SWITCHING_URL` phía server
(mặc định `http://127.0.0.1:8002`) và `OPERATOR_ORIGIN` đúng với địa chỉ trình duyệt
(mặc định `http://localhost:3000`). Cấu hình Origin tương ứng tại switching theo
[hợp đồng tích hợp](../docs/handbook/backend-frontend-integration.md).
Proxy chỉ chuyển cookie `napas_operator_session`. Không dùng tài khoản thành viên hoặc khóa quản trị.

Nhập mã tiếp nhận để xử lý lệnh thử nghiệm. Dùng mã lệnh để tra cứu hoặc cập nhật.
Bảng **Lệnh gần đây** (đã triển khai 15/12/2026) đọc 10 lệnh mới nhất qua `GET /api/operator/payments?limit=10`, tự làm mới mỗi 3 giây (hoặc bấm **Làm mới**),
hiển thị thời điểm, ngân hàng gửi/nhận, số tiền, trạng thái (Đang xử lý, Đã chấp nhận, Bị từ chối, Chưa rõ kết quả) và lý do;
nút **Xem** tra cứu chi tiết lệnh. Bảng chỉ đọc, không gửi lại hay đổi trạng thái lệnh.
Nếu kết quả chưa rõ, kiểm tra lệnh hiện tại trước khi đối soát. Ngân hàng chấp nhận lệnh
chưa đồng nghĩa với quyết toán. Chỉ sử dụng dữ liệu giả trong môi trường cô lập.

Chọn **Tải kỳ và số dư** để xem 50 kỳ gần nhất. Vị thế âm là khoản phải trả, vị thế dương là khoản
được nhận. Chốt kỳ theo ngày nghiệp vụ, kiểm tra nguồn, nạp tiền giả nếu cần rồi quyết toán kỳ.
Khu **Hàng đợi quyết toán (FIFO)** chỉ cho quyết toán kỳ CLEARED cũ nhất; các kỳ sau hiển thị “Chờ kỳ trước quyết toán”.
Thiếu nguồn hiển thị số phải trả, số dư và phần thiếu của từng ngân hàng; kỳ vẫn chờ và lần thử được lưu trong
bảng **20 lần thử quyết toán gần nhất** (bên thực hiện là operator, khóa quản trị hoặc worker tự động).
Nếu mất kết nối khi nạp, giữ nguyên trang và dữ liệu biểu mẫu để dùng lại mã yêu cầu.
Sau khi tải lại trang, kiểm tra số dư trước khi nạp vì mã yêu cầu cũ không còn trên biểu mẫu.
Sau quyết toán, chọn **Cập nhật trạng thái** tại lệnh để đọc kết quả mới.
Chọn **Đối soát sổ** để kiểm tra số bút toán, tài khoản, lần thử quyết toán và sai lệch tại thời điểm đọc.
Thao tác này không ghi dữ liệu. Sổ trống được ghi rõ riêng. Khi có sai lệch, giữ mã lỗi để điều tra.
Với lệnh `UNKNOWN`, tra cứu theo mã lệnh rồi dùng **Đối soát lại với ngân hàng** cho chính lệnh đó.
Nếu mất phản hồi khi xử lý lần đầu, giữ nguyên mã tiếp nhận khi thử lại.
Xem màn hình vận hành trên [máy tính](evidence/operator-desktop.png) và [điện thoại](evidence/operator-mobile.png).

### Kiểm tra trên trình duyệt Orca

Ngày 13/12/2026, bản production chạy trên loopback với bốn dịch vụ thử nghiệm cô lập.
Luồng này dùng tiếp nhận thủ công, chưa kiểm tra chữ ký ngân hàng.

1. Sau đăng nhập, lệnh 100.000 VND từ BANK_A tới BANK_B được [chấp nhận và chờ quyết toán](evidence/payment-accepted.png).
2. Sau bù trừ, hệ thống [báo thiếu nguồn](evidence/settlement-insufficient.png).
   Sau khi [nạp 100.000 VND](evidence/settlement-funded.png), người vận hành [quyết toán lại cùng kỳ](evidence/settlement-complete.png).
3. [Cập nhật lệnh](evidence/payment-refreshed.png) và [tra cứu trên điện thoại](evidence/payment-lookup-mobile.png)
   cùng hiển thị đã quyết toán mô phỏng. [Mã không tồn tại](evidence/payment-missing-mobile.png) trả thông báo lỗi.
4. Sau [đăng xuất](evidence/operator-logout-mobile.png) và tải lại trang, kiểm tra phiên, đọc danh sách lệnh
   và gửi POST với nội dung rỗng `{}` tới `/api/operator/payments` đều trả HTTP 401.
   Không lưu hay phát lại cookie đã bị xóa để kiểm tra thu hồi trực tiếp tại backend.

### Kiểm tra riêng với chữ ký cục bộ

Môi trường thử nghiệm thứ hai dùng `LOCAL_ED25519_V1`. Backend đã tạo lệnh khi ngân hàng mô phỏng
tạm dừng, sau đó khởi động lại ngân hàng trước khi kiểm tra giao diện.

1. Tra cứu lệnh 120.000 VND cho thấy [kết quả chưa xác định](evidence/signed-unknown.png)
   và chưa đủ điều kiện quyết toán.
2. Khi [làm mới thất bại](evidence/signed-network-error.png), giao diện giữ mã lệnh và ghi rõ kết quả cũ.
   Làm mới lại trả `UNKNOWN`. Đối soát với ngân hàng trên [điện thoại](evidence/signed-recovered-mobile.png)
   giữ nguyên mã lệnh, trả `ACCEPTED` và [chờ quyết toán](evidence/signed-recovered.png).
3. [Đối soát sổ](evidence/signed-reconciliation.png) trả sổ cân bằng với 4 bút toán và 2 tài khoản.
   [Lỗi đọc sổ](evidence/signed-reconciliation-error.png) xóa thông báo cân bằng cũ. Thử lại thành công.
   Sau đăng xuất, đọc sổ trả HTTP 401.

Hai lỗi đọc được tạo bằng cách từ chối từng yêu cầu `fetch` trong trang Orca rồi khôi phục ngay.
Chưa mô phỏng mất phản hồi sau khi ghi tiền. Một số thao tác dùng `requestSubmit()` hoặc `click()`
trên DOM nên chưa kiểm tra bằng chuột toàn bộ nút.

Khi frontend đang chạy, dùng `node --test tests/operator.integration.mjs tests/reconciliation.test.mjs`
với Node 26 và `OPERATOR_ORIGIN` trỏ tới frontend để kiểm tra phiên thành viên bị từ chối,
yêu cầu thiếu Origin, đường dẫn ngoài danh sách cho phép, đối soát chỉ đọc và các trạng thái của sổ.
Ảnh đăng nhập thành viên trên [máy tính](evidence/member-desktop.png) và [điện thoại](evidence/member-mobile.png).

## Chạy cục bộ

1. Tại thư mục này chạy `npm ci`.
2. Sao chép `.env.example` thành `.env.local`; đặt `PARTICIPANTS_URL` (chỉ phía server) và `MEMBER_ORIGIN`.
3. Cấu hình participants theo [API và cấp tài khoản](../docs/services/participants/handbook/modules/membership/api-cong-thanh-vien.md).
4. Backend dùng schema `.05` trên database được quản trị chọn; việc triển khai migration thật do người vận hành thực hiện riêng.
5. `npm run dev -- --hostname 127.0.0.1` rồi mở `http://localhost:3000` (Origin phải khớp chính xác).
6. Bản production: `npm run build`, `npm start -- --hostname 127.0.0.1`.

Không đặt admin key hoặc secret mã hóa trong frontend hay biến `NEXT_PUBLIC`.
Cookie HttpOnly của thành viên có Path `/api/member`, phiên một giờ, SameSite Strict. Khi dùng HTTPS, đặt Secure=true ở participants.
Proxy thành viên chỉ cho phép login/me/logout/private-key. Backend quản trị và provisioning không được proxy.

Để giao khóa qua cổng, Participants dùng OpenBao Transit hoặc AES-GCM cục bộ theo cấu hình.
Khi nhận khóa, Participants xóa bản mã và ghi thời điểm nhận trong cùng transaction trước khi trả tệp.
**Mất response hoặc không lưu được file sau commit đồng nghĩa không thể tải lại.** UI yêu cầu xác nhận trước tải và không tự retry.
Thành viên cũ không có bản mã nhận trạng thái không có khóa; hệ thống không thể khôi phục khóa đã loại bỏ và không tự sinh lại khóa.

## Kiểm tra bằng dữ liệu tạm

Từ root repository, trong terminal thứ nhất:

```powershell
$env:UV_CACHE_DIR = "$env:LOCALAPPDATA/uv/cache"
uv run --locked --directory services/participants python -m tests.portal_fixture
```

Fixture tự tạo DB/mật khẩu/secret mới trong Temp, chạy `127.0.0.1:8108`, không đọc hoặc migrate DB thật.
Chỉ in đường dẫn `state_file`, không in mật khẩu/khóa; file state là bí mật thử nghiệm, không chia sẻ hoặc đưa vào Git.
Ba tổ chức thử: TEST-A cho thao tác trình duyệt, TEST-B cho integration, TEST-LEGACY cho trạng thái không thể tải.
Terminal thứ hai tại `frontend/`:

```powershell
$env:PARTICIPANTS_URL = 'http://127.0.0.1:8108'
$env:MEMBER_ORIGIN = 'http://localhost:3108'
npm run dev -- --hostname 127.0.0.1 --port 3108
```

Terminal kiểm tra:

```powershell
$env:NAPAS_TEST_STATE = '<DUONG_DAN_STATE_FILE_DO_FIXTURE_IN_RA>'
npm run test:integration
npm run lint
npm run typecheck
npm run build
```

Integration dùng backend thật, kiểm tra Origin, cookie, quyền sở hữu, ký/xác minh khóa tải và từ chối tải lần hai.
Fixture mới cần cho mỗi lần chạy integration vì khóa chỉ tải được một lần.
UI được kiểm tra bằng trình duyệt Orca; nhập mật khẩu với `orca fill --value-stdin`, không đưa bí mật vào argv hoặc chụp màn hình ô đã nhập.

## Docker kiểm tra cô lập

Từ root:

```powershell
docker compose -p napas-member-task-8fdd -f compose.member-test.yaml up -d --build
docker compose -p napas-member-task-8fdd -f compose.member-test.yaml ps
```

Stack chỉ mở frontend tại `127.0.0.1:3109`; participants chỉ trong mạng riêng Docker, DB nằm trong `/tmp` của container.
Build cuối dùng một worker Next và giới hạn Node heap1GiB trong builder để giảm áp lực bộ nhớ; build hai image tuần tự trên máy ít RAM trống.
Không mount DB hoặc volume đã có; mỗi container participants mới tạo fixture mới. Đây là stack **kiểm tra**, không phải cấu hình vận hành thật.
`docker logs napas-member-task-8fdd-participants-1` chỉ in vị trí state và log startup; sao chép state bằng `docker cp` đến Temp để kiểm tra,
đặt `NAPAS_TEST_STATE` tương ứng rồi chạy integration; Origin trong state là `http://localhost:3109`.
Dừng đúng stack bằng `docker compose -p napas-member-task-8fdd -f compose.member-test.yaml down`; không dùng prune hoặc xóa volume khác.

## Nguồn component

Worker đã đọc skill shadcn tại `C:/Users/dinhd/.orca/bots/supervisor/skills/shadcn/SKILL.md`, dùng CLI init/search/docs/add.
Hairline MCP không được expose trực tiếp cho worker (`orca mcp list` trả danh sách rỗng).
Supervisor gọi `search_components` và `get_component` cho `badge`/`page-header`, chuyển toàn bộ kết quả qua
`C:/Users/dinhd/AppData/Local/Temp/napas-hairline-relay-20261213.md`; worker dùng kết quả relay, không tự gọi MCP.
Đã cài Badge và dependency qua registry chính thức:

```powershell
npx shadcn@latest add 'https://hairlineui.com/r/badge.json' --yes
```

[Hairline Badge](https://hairlineui.com/ui/badge), NumberRoll/TextMorph và motion helper giữ giấy phép
[MIT](https://hairlineui.com/license#components); không dùng page-header vì màn hình này không cần header thu gọn.
ESLint dùng v9 để tương thích peer của plugin do eslint-config-next cung cấp; npm báo nhánh này đã hết hỗ trợ, cần theo dõi bản plugin hỗ trợ ESLint 10.
