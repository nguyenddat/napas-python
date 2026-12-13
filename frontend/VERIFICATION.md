# Bằng chứng frontend cổng thành viên

Ngày kiểm tra: 13/12/2026. Researcher B thực hiện trong `D:/Code/RIPT/NAPAS/napas-python`.
Đã nhận [hợp đồng API cuối](../docs/services/participants/handbook/modules/membership/api-cong-thanh-vien.md) của Researcher A.
Đã chốt hai image bất biến và kiểm tra lại trên stack dựng từ image; không coi kiểm tra container đã docker-cp là bằng chứng cuối.
Đây là baseline trước giai đoạn ADR/KMS tiếp theo; B không mở rộng triển khai KMS trong tác vụ này.

## Phạm vi đã thực hiện

Frontend mới nằm tại `frontend/`, ngang cấp `services/`; không đặt trong demo hoặc repo tham khảo.
Dùng Next.js 16.5.1 App Router, React/React DOM 19.3.1, Tailwind 4.3.3, TypeScript và lockfile npm thực.
UI tiếng Việt có đăng nhập/đăng xuất thật, hồ sơ tổ chức, trạng thái phê duyệt/thành viên/khóa, cảnh báo và xác nhận tải khóa một lần.
Không có chức năng tự duyệt hoặc chọn khóa của tổ chức khác. Frontend chỉ chuyển tiếp bốn endpoint cookie của thành viên, không giữ khóa quản trị.
Khóa riêng chỉ đi từ response vào Blob tạm và tệp người dùng chủ động tải; không vào SSR props, React state, log hoặc storage lưu bền.

Trước khi chuyển quyền backend cho A, đã hoàn thành và bàn giao backend authentication/session, cấp mật khẩu bởi admin,
mã hóa AES-GCM chờ giao tại phê duyệt và claim nguyên tử một lần. Backend/shared files không còn do B sửa sau thông báo `msg_267256815785`.
A đã chốt tài liệu/hợp đồng và bổ sung trạng thái UNAVAILABLE khi thiếu/sai secret hoặc bản mã không hợp lệ.
UI xử lý UNAVAILABLE bằng thông báo chưa thể cung cấp khóa và nút vô hiệu hóa; lỗi claim không tự POST lại và không đánh dấu CLAIMED.

## Khả năng shadcn và Hairline UI

Đã đọc skill shadcn và các quy tắc forms, styling, composition tại đường dẫn do Supervisor chỉ định.
Đã chạy CLI init, search `@shadcn`, docs và fetch tài liệu component trước khi add.
Hairline không được expose trực tiếp: `ALL_TOOLS` không có search/get_component, `orca mcp list --json` trả `servers: []`.
Supervisor gọi MCP `search_components` và `get_component` cho Badge/PageHeader rồi relay toàn bộ kết quả tại
`C:/Users/dinhd/AppData/Local/Temp/napas-hairline-relay-20261213.md`.
B dùng kết quả relay để cài [Badge chính thức](https://hairlineui.com/ui/badge), không tuyên bố tự gọi MCP.
Badge, NumberRoll, TextMorph và motion helper được cài qua registry [MIT](https://hairlineui.com/license#components).
Badge đã dùng thật cho trạng thái, đổi palette sang token ngữ nghĩa của giao diện; không dùng PageHeader vì màn hình không cần hiệu ứng thu gọn.

```powershell
npx create-next-app@latest frontend --ts --tailwind --eslint --app --use-npm --no-src-dir --import-alias '@/*' --disable-git --yes
npx shadcn@latest init --defaults --yes
npx shadcn@latest docs button card input field alert separator
npx shadcn@latest search '@shadcn' -q card
npx shadcn@latest add card input field alert separator --yes
npx shadcn@latest add 'https://hairlineui.com/r/badge.json' --yes
```

## Lệnh và kết quả đã ghi nhận

| Lệnh | Kết quả |
| --- | --- |
| `npm run build` tại frontend | Production build, TypeScript và prerender đạt |
| `npm run lint` | Đạt |
| `npm run typecheck` | Đạt |
| `npm run test:integration` với `NAPAS_TEST_STATE` trỏ file fixture Temp | Đạt trên backend thật qua bản production Docker |
| `docker build -f Dockerfile.participants -t napas-member-task-participants .` | Image backend build được; bàn giao A |
| `docker build -t napas-member-task-frontend .` tại frontend | Image production build được |
| `docker compose -p napas-member-task-8fdd -f compose.member-test.yaml up -d --build` | Backend healthy, frontend chạy loopback |
| `docker compose -p napas-member-task-8fdd -f compose.member-test.yaml ps` | Frontend `127.0.0.1:3109`, backend không publish port, không mount volume |

Lượt cuối chạy riêng, đúng thứ tự, đều exit0:

```powershell
docker build -f Dockerfile.participants -t napas-member-task-participants .
# Chỉ chạy sau khi build backend đã hoàn tất, tại frontend/:
docker build -t napas-member-task-frontend .
# Quay về root, không build thêm hoặc dùng docker-cp để vá runtime:
docker compose -p napas-member-task-8fdd -f compose.member-test.yaml up -d --no-build --force-recreate participants frontend
docker image inspect napas-member-task-participants napas-member-task-frontend --format '{{.Id}}'
docker inspect napas-member-task-8fdd-participants-1 napas-member-task-8fdd-frontend-1 --format '{{.Name}} {{.Image}}'
docker exec napas-member-task-8fdd-participants-1 sha256sum /app/services/participants/modules/membership/services/member_access.py
```

| Image bất biến cuối | ID đã đối chiếu với container chạy |
| --- | --- |
| Participants | `sha256:4364dd15e93eaf0e61845a10c37244e1a064af4f6a21aba1786be60df2b8b04e` |
| Frontend | `sha256:95f48d9f9eafbcefdf894cfd30ab2273c04b35212ea5afdcedceb1ea7c4b1b26` |

SHA-256 helper backend ở host và container đều `bdaea66d858ac0d4d10c304bdb65352143985ac2808307495f8057f0468875bd`.
Next build cuối xác nhận collect/prerender dùng một worker và build thành công trong18.1s; không chạy build song song.
Hai container dựng mới có mounts0; chỉ frontend publish loopback, backend healthy và không publish cổng.
Fixture cuối tự tạo DB/identities mới; file state được copy đến Temp riêng tư, không in nội dung.
Sau dựng mới, `npm run test:integration` đạt1/1 trong2.405s, gồm cả legacy UNAVAILABLE/409; `npm run lint` và `npm run typecheck` đạt.
Xem [metadata baseline không bí mật](../docs/reports/member-portal-2026-12-13/immutable-baseline.json).

Integration Node dùng HTTP thật, không mock authentication: kiểm tra sai/đúng mật khẩu, HttpOnly, no-store, Origin sai,
giới hạn proxy, từ chối mã tổ chức đích, tải PEM, ký/xác minh tương ứng public key, tải lại 409 và đăng xuất/phiên cũ 401.
Không đưa PEM, cookie hoặc mật khẩu vào assertion output; chỉ in tên kiểm tra và số lượng đạt.

Trước bàn giao A: 20 unittest participants, 8 unittest database, Ruff check/format, compileall và diff check đạt.
Các lệnh này đã chạy tăng dần khi bổ sung backend; đây là kết quả trước bàn giao, không thay thế xác nhận cuối của A.
Kết quả A sau chỉnh sửa: participants 23/23 và contract 1/1 đạt; database 7/8 ở lượt đầu có một timeout Alembic 20 giây,
kiểm tra bị timeout chạy lại riêng đạt 1/1 trong 17.846 giây. Không mô tả lượt của A là một full suite sạch.

## Trình duyệt Orca

Đã dùng trình duyệt do Orca cung cấp, page ID `850b4880-f978-4e5d-ae12-d39116a5a5c1`, đầu tiên trên dev loopback3108,
sau đó trên bản production Docker `http://localhost:3109/`.
Đã thao tác thật bằng fill/click/check và quan sát DOM/screenshot, không chỉ gọi HTTP.
Đã chạy lại sai/đúng mật khẩu, hồ sơ AVAILABLE, xác nhận/nhận tệp119byte, CLAIMED/409, từ chối đường dẫn tổ chức khác404,
đăng xuất401 và legacy UNAVAILABLE trên đúng image cuối; ảnh thông thường bên dưới đã thay bằng lượt cuối này.
Màn hình390px xác nhận wording mới, không tràn ngang và storage rỗng. Ảnh503 riêng vẫn ghi rõ thuộc lượt thử lỗi trước rebuild.

| Thao tác | Bằng chứng |
| --- | --- |
| Sai mật khẩu | Form hiển thị lỗi tiếng Việt; xóa cả hai ô trước khi chụp |
| Đăng nhập đúng | Form được reset, hồ sơ tổ chức và AVAILABLE xuất hiện |
| Tải khóa | Nút ban đầu disabled; check xác nhận rồi click; UI chuyển CLAIMED, trình duyệt lưu tệp PEM 119 byte |
| Tải lại | Nút UI disabled; fetch từ chính trang trả 409 |
| Thử đường dẫn khóa tổ chức khác | Fetch từ trang trả 404; backend và proxy cũng kiểm tra body/query đích |
| Đăng xuất | Click nút trả về form, GET me từ trang trả 401 |
| Không có khóa để giao | Hồ sơ legacy hiển thị UNAVAILABLE, thông báo giới hạn và nút disabled |
| Mobile390 | Không tràn ngang, nhãn/form và trạng thái đọc được |
| Dữ liệu bí mật | DOM không có BEGIN PRIVATE KEY; localStorage/sessionStorage rỗng; không có console exception được quan sát |
| Crypto lỗi sau khi mở trang | A chỉ làm hỏng envelope TEST-A trong DB tạm; kích hoạt bằng Enter gửi đúng một POST nhận503, đúng một GET me, UI UNAVAILABLE/disabled và không CLAIMED |

Kiểm tra503 là backend thật, không mock auth/response: wrapper fetch chỉ đếm method/status rồi gọi fetch gốc.
Orca pointer click ban đầu trả unchanged và bộ đếm0; focus+Enter kích hoạt đúng một yêu cầu.
Quan sát lại sau đó vẫn 1 POST/1 GET, không tự retry. A xác nhận chỉ một hàng fixture bị đổi, session/public key/claimed_at không đổi và TEST-B nguyên vẹn.
Đây là kiểm tra trên container được vá trước lượt rebuild cuối, được phân biệt với kiểm tra image bất biến bên dưới.

Các lệnh thực tế dùng:

```powershell
orca skills get orca-cli --reference references/browser.md
orca tab create --url http://localhost:3108 --json
orca snapshot --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --interactive --json
orca fill --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --selector '#code' --value TEST-A --json
# Mật khẩu lấy từ file state bí mật trong Temp, truyền stdin; chỉ giữ trường ok của kết quả.
# <secret reader> | orca fill --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --selector '#password' --value-stdin --json
orca click --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --selector 'button[type=submit]' --json
orca check --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --selector '#confirm' --json
orca click --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --selector 'main button' --json
orca eval --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --expression "fetch('/api/member/private-key',{method:'POST'}).then(r=>({repeatStatus:r.status}))" --json
orca eval --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --expression "fetch('/api/member/private-key/TEST-B',{method:'POST'}).then(r=>({crossMemberStatus:r.status}))" --json
orca viewport --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --width 390 --height 844 --mobile --json
orca full-screenshot --page 850b4880-f978-4e5d-ae12-d39116a5a5c1 --json
```

Ảnh đã lưu vào repo, không chứa mật khẩu/cookie/PEM; mã đăng nhập giả trong hồ sơ được thay bằng `[ĐÃ ẨN]` ở DOM trước khi chụp,
không thay đổi trạng thái hay hành vi API để tạo ảnh:

- [Đăng nhập desktop](../docs/reports/member-portal-2026-12-13/login-desktop.png).
- [Sai mật khẩu, ô trống](../docs/reports/member-portal-2026-12-13/wrong-password.png).
- [Hồ sơ và khóa đã bàn giao](../docs/reports/member-portal-2026-12-13/claimed-desktop.png).
- [Đăng xuất](../docs/reports/member-portal-2026-12-13/logout.png).
- [Không có khóa, mobile](../docs/reports/member-portal-2026-12-13/unavailable-mobile.png).
- [Claim503 thật, không tự retry](../docs/reports/member-portal-2026-12-13/claim-503.png) và [metadata không bí mật](../docs/reports/member-portal-2026-12-13/claim-503-metadata.json).

## File frontend và trạng thái bàn giao

Các file mới thuộc B: `app/page.tsx`, `app/layout.tsx`, `app/globals.css`, `app/icon.svg`, `app/api/member/[action]/route.ts`,
`components/member-portal.tsx`, các component shadcn trong `components/ui/`, Hairline Badge/NumberRoll/TextMorph/motion helper,
`lib/utils.ts`, `components.json`, `package.json`, `package-lock.json`, cấu hình TypeScript/Next/ESLint, `.env.example`,
`Dockerfile`, `.dockerignore`, `.gitignore`, `tests/member.integration.mjs`, README, VERIFICATION và ảnh frontend nêu trên.
`AGENTS.md` và tài sản public được create-next-app tạo; đã đọc hướng dẫn Next cục bộ trước khi viết code.

Hai tiến trình dev của B tại3108/8108 đã dừng; không còn build chạy. Giữ nguyên hai container `napas-member-task-8fdd-frontend-1`
và `napas-member-task-8fdd-participants-1` cho bước tiếp theo. Không xóa volume/container có trước, không migrate DB cấu hình thật.
Không commit/push/PR/deploy public; mọi sửa đổi Ed25519/demo có trước được giữ.

Sau khi gửi worker_done, B giải phóng quyền sở hữu frontend/verification và stack tác vụ cho Supervisor để điều phối giai đoạn ADR/KMS.
Không còn browser request/download/build/test đang chạy; trang cuối chỉ hiển thị hồ sơ legacy đã che định danh.
Credential và tệp khóa thử được giữ riêng tư trên máy, không đưa vào repo/báo cáo; các khóa TEST-A/B cuối đã bị claim bởi kiểm tra có chủ đích.

Đã nhận tài liệu cuối và thông báo reset của A; lượt build cuối được Supervisor cấp riêng, backend trước rồi frontend, không chạy đồng thời.
Trước build đo 4.26GiB RAM trống, CPU lấy mẫu100%; hai container khoảng61/72MiB. Trong lượt frontend còn3.3GiB RAM trống.
Next dùng `experimental.cpus=1` theo kiểu cấu hình và hàm worker của phiên bản đang cài, builder Node heap1024MiB.
Không chạy thêm build/agent và không dừng tiến trình ngoài tác vụ.
Phiên frontend chỉ có thể nhận lại khóa còn bản mã hợp lệ; mất response sau commit không thể tải lại, như cảnh báo UI và tài liệu.
Chưa kiểm tra HTTPS vận hành/DBMS production hoặc tích hợp HSM/gateway; không triển khai rotation hay tính năng ngoài phạm vi.
ESLint9 dùng vì peer của plugin Next, npm cảnh báo nhánh này hết hỗ trợ; dependency audit hiện không báo lỗ hổng.
