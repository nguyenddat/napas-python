# Quy ước viết mã và tài liệu

Các quy ước này áp dụng cho mã nguồn và tài liệu trong `napas-python`.

## 1. Docstring

- Không tự viết docstring cho module hoặc hàm.
- Chỉ bổ sung docstring khi người dùng yêu cầu rõ ràng.
- Không bật quy tắc lint bắt buộc phải có docstring.

## 2. Định dạng và kiểm tra mã bằng Ruff

- Sử dụng Ruff để kiểm tra và định dạng mã Python.
- Độ dài dòng Python tối đa là **150 ký tự**.
- Cấu hình nằm trong `pyproject.toml`; Ruff được cài trong nhóm phụ thuộc phát triển `dev` và khóa phiên bản trong `uv.lock`.
- Bật `E501` để kiểm tra dòng quá dài, ngoài cấu hình `line-length = 150` của bộ định dạng.
- Các nhóm quy tắc đang dùng: `E4`, `E7`, `E9`, `E501`, `F` và `I`.
- Không tự thêm `noqa` hoặc bỏ qua lỗi độ dài dòng để né quy ước. Ưu tiên viết lại hoặc tách dòng hợp lý.
- Ruff có một số ngoại lệ cho `E501`, chẳng hạn URL dài; bộ định dạng cũng không bảo đảm tự tách được mọi dòng.
  Khi rà soát mã, vẫn cần chú ý giới hạn 150 ký tự đã thống nhất.

```powershell
uv sync --all-packages --locked
uv run ruff check .
uv run ruff format --check .
```

Để áp dụng định dạng:

```powershell
uv run ruff format .
```

## 3. Ngôn ngữ của comment và tài liệu

- Comment trong mã phải viết bằng **tiếng Việt có dấu**.
- Hàm điều phối luồng xử lý có comment pipeline đánh số, đặt ngay trước code tương ứng:
  `# 1. Kiểm tra định dạng`, `# 2. Ghi hồ sơ tiếp nhận`; hàm con có thể dùng `1.1`, `1.2`.
  Số và tên bước phải khớp tài liệu luồng; chỉ ghi các bước đã triển khai, không tạo placeholder cho bước còn thiếu.
- Nội dung diễn giải trong tài liệu Markdown (`.md`) phải viết bằng **tiếng Việt có dấu**.
- Giữ nguyên tên định danh, lệnh, đường dẫn, URL, tên sản phẩm và thuật ngữ chuẩn khi cần tham chiếu chính xác.
- Không chuyển tiếng Việt sang dạng không dấu để tránh lỗi encoding; phải sửa cách đọc, ghi hoặc hiển thị văn bản.
- Nếu người dùng yêu cầu docstring, phần diễn giải trong docstring cũng viết bằng tiếng Việt có dấu.

## 4. Encoding và kiểm tra biên dịch

- Lưu mã nguồn và tài liệu ở **UTF-8**. `.editorconfig` khai báo encoding này cho trình soạn thảo hỗ trợ EditorConfig.
- Khi mã Python đọc hoặc ghi tệp văn bản, chỉ định `encoding="utf-8"` thay vì phụ thuộc encoding mặc định của máy.
- Khi đọc tệp bằng PowerShell, dùng `Get-Content -Encoding utf8` để tránh hiểu sai nội dung tiếng Việt.
- Không dùng cách ghi tệp phụ thuộc code page của terminal. Đặc biệt chú ý khi truyền nội dung tiếng Việt qua pipeline PowerShell.
- Sau khi sửa mã Python, phải chạy Ruff và kiểm tra biên dịch trước khi báo hoàn thành.
- Đọc lại các tệp Python/Markdown đã thay đổi bằng UTF-8 nghiêm ngặt và kiểm tra trực quan phần tiếng Việt.

Lệnh kiểm tra biên dịch mã nguồn hiện tại:

```powershell
uv run python -m compileall -q database services
```

Khi bổ sung thư mục chứa mã Python như `tests/` hoặc `scripts/`, đưa các thư mục đó vào phạm vi kiểm tra biên dịch.

Biên dịch giúp phát hiện lỗi cú pháp và lỗi giải mã mã nguồn. Tệp vẫn có thể biên dịch thành công dù chữ tiếng Việt đã bị biến dạng
thành một chuỗi Unicode hợp lệ; vì vậy kiểm tra biên dịch không thay thế việc đọc lại nội dung.

## 5. Kiểm tra trước khi hoàn thành thay đổi

1. Không tự thêm module docstring hoặc function docstring.
2. Comment và phần diễn giải Markdown dùng tiếng Việt có dấu.
3. Kiểm tra encoding và đọc lại nội dung đã thay đổi.
4. Chạy `uv run ruff check .`.
5. Chạy `uv run ruff format --check .`.
6. Chạy `uv run python -m compileall -q database services` nếu có thay đổi mã Python; mở rộng phạm vi khi có thêm thư mục mã.
7. Chạy kiểm thử hoặc lệnh thực thi phù hợp với thay đổi nếu cần xác minh hành vi.

## 6. Cấu trúc code và trách nhiệm

- Đặt mã tại `services/<ten_service>/`; gateway dùng cấu trúc phẳng với `main.py`, `core/`, `modules/`; migration toàn cục đặt tại `database/`; chỉ thêm cấu trúc theo [kiến trúc](kien-truc.md) khi phát sinh code thực sự cần dùng.
- Không tạo trước module, package hoặc thư mục con rỗng; code đến đâu bổ sung cấu trúc đến đó.
- Khi có API, route xử lý HTTP, service xử lý nghiệp vụ, repository truy cập dữ liệu và không tự commit.
- Các module nghiệp vụ tổ chức `routes/`, `schemas/`, `services/`, `repositories/`, `models/` theo trách nhiệm thực tế.
  Riêng `health` dùng một file `routes.py` trực tiếp trong module vì đơn giản, không có nghiệp vụ hoặc lưu trữ.
- Đặt tên theo nghiệp vụ, giữ type hints; không đọc HTTP request trực tiếp trong service.
- Import trong cùng module ưu tiên tương đối; import giữa các module hoặc từ phần dùng chung dùng đường dẫn package đầy đủ.
- Trong gateway, dùng `common/type_formatters.py` để thống nhất định dạng/kiểu dữ liệu (UTC, ISO 8601, chuỗi đã trim).
  `common/app_exceptions.py` định nghĩa exception nền theo nhóm; module kế thừa trong `exceptions.py` và tùy chỉnh code/message.
  Chỉ áp dụng chuẩn hóa vào trường phù hợp; không trim hoặc tái serialize XML gốc dùng lưu/hash/chữ ký.
- Cấu hình dùng chung được tập trung trong `core/` khi triển khai; không đọc biến môi trường rải rác trong module.
- Không sao chép nguyên phiên bản Python, giới hạn dòng hoặc framework từ repository tham khảo.
  Project hiện dùng Python 3.12 và giới hạn 150 ký tự mỗi dòng Python.

## 7. Tài liệu đi cùng mỗi thay đổi

Tài liệu là một phần của thay đổi, cập nhật trước khi báo hoàn thành:

| Thay đổi | Tài liệu phải tạo hoặc cập nhật |
| --- | --- |
| Thêm module | `docs/services/<ten_service>/handbook/modules/<ten_module>/README.md`, mục lục handbook và tài liệu dữ liệu khi có lưu trữ |
| Thêm/sửa luồng API | File `api-<ten-luong>.md` của module, mục lục module và tài liệu dữ liệu liên quan |
| Setup/đổi công cụ hoặc hạ tầng | Hướng dẫn setup, cấu hình, lệnh chạy, cách kiểm tra và giới hạn |
| Thay đổi schema/dữ liệu | `du-lieu.md` của module, migration và ảnh hưởng tới dữ liệu hiện có |
| Đổi kiến trúc/quy ước chung | Trang handbook tương ứng, `AGENTS.md` và mục lục nếu bị ảnh hưởng |
| Có yêu cầu báo cáo | Báo cáo theo ngày trong `docs/reports/`, ghi phạm vi và bằng chứng |

Mỗi luồng API có tài liệu riêng, theo [mẫu API](../services/gateway/handbook/templates/api-flow.md). Một luồng có thể gồm nhiều endpoint liên quan.
Tài liệu phải mô tả đầu vào/đầu ra, điều kiện gọi, các bước xử lý, transaction, lỗi và giới hạn; không chỉ liệt kê endpoint.

### Biểu đồ tuần tự cho luồng quan trọng

- API, service hoặc luồng quan trọng **bắt buộc có sequence diagram bằng PlantUML**, dạng lifeline và mũi tên gọi/phản hồi.
  Áp dụng cho xác thực/phân quyền, sinh/giao khóa, tiếp nhận/chuyển mạch thanh toán, bù trừ/quyết toán,
  thay đổi dữ liệu nghiệp vụ, tương tác liên service và xử lý nền có retry/phục hồi.
- Đặt biểu đồ trong trang tài liệu API/luồng tương ứng; với tương tác tổng thể của service, đặt tại trang kiến trúc service.
  Nhiều endpoint thuộc cùng một luồng có thể dùng chung biểu đồ; không cần vẽ riêng từng endpoint health đơn giản.
- Giữ nguồn có thể chỉnh sửa bằng khối fenced code `plantuml` trong Markdown hoặc file `.puml` cạnh trang docs và liên kết tới nó.
  Có thể kèm SVG/PNG để xem nhanh nếu nơi đọc không render PlantUML; ảnh không thay thế mã nguồn biểu đồ.
- Thể hiện đúng tác nhân, service và DB thực tế, thứ tự request/response, xác thực, điểm commit/rollback và ranh giới transaction.
  Dùng `alt`/`else`, `opt`, `loop` khi cần cho lỗi/timeout, chống trùng, retry và phục hồi; tách biểu đồ nếu luồng quá dài.
  Phân biệt xử lý đồng bộ, worker chạy nền, trạng thái tiếp nhận, kết quả thanh toán và quyết toán.
- Dùng tiếng Việt có dấu cho diễn giải, giữ nguyên method/path và tên trạng thái theo code; không đưa secret hoặc dữ liệu thật vào hình.
  Luồng dự kiến phải ghi rõ **dự kiến**, không vẽ như chức năng đã chạy.
- Khi thêm/sửa luồng quan trọng, cập nhật biểu đồ cùng code và docs; khi sửa luồng cũ chưa có biểu đồ, bổ sung cho luồng đó.
  Trước khi bàn giao, đối chiếu với code và kiểm tra cú pháp bằng PlantUML hoặc trình xem hỗ trợ PlantUML;
  báo rõ nếu chưa render/kiểm tra được. Biểu đồ không thay thế mô tả nghiệp vụ hoặc kiểm thử.

Ghi rõ **đã triển khai**, **dự kiến** và **chưa quyết định**. Các tài liệu mô tả triển khai phải căn cứ vào code hiện tại;
tài liệu mới hoặc thay đổi API ghi ngày cập nhật thực tế. Dùng liên kết tương đối và kiểm tra liên kết nội bộ trước khi hoàn thành.

`docs/business/` dùng để phân tích bài toán; `docs/handbook/` giữ quy ước chung; `docs/services/<ten_service>/handbook/` giữ tài liệu riêng từng service; `docs/reports/` ghi kết quả theo yêu cầu tại một thời điểm.
Không cần tạo báo cáo riêng cho mỗi thay đổi code.

## 8. Quy trình hoàn thành thay đổi

1. Đọc tài liệu nghiệp vụ, kiến trúc, module và code liên quan.
2. Thực hiện phần được yêu cầu, xác định rõ hành vi đã thay đổi.
3. Cập nhật tài liệu phù hợp theo bảng trên, gồm sequence diagram PlantUML cho luồng quan trọng, giữ đồng bộ code và handbook.
4. Kiểm tra link, UTF-8, Ruff, biên dịch và hành vi theo phạm vi thay đổi.
5. Nêu kết quả thực tế và giới hạn kiểm chứng khi bàn giao.

Không tự commit hoặc push khi chưa được yêu cầu. Khi có yêu cầu commit, dùng Conventional Commits:
`<type>(<scope>): <description>`.
Giữ `type` và `scope` theo định danh kỹ thuật; mô tả và nội dung commit viết bằng tiếng Việt có dấu.
Ví dụ: `feat(participants): bổ sung phê duyệt hồ sơ thành viên`, `docs(gateway): cập nhật luồng tiếp nhận thông điệp`.

## Tham khảo cấu hình Ruff

- [Cấu hình độ dài dòng](https://docs.astral.sh/ruff/settings/#line-length).
- [Quy tắc kiểm tra dòng quá dài E501](https://docs.astral.sh/ruff/rules/line-too-long/).
