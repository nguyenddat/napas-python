# Hình ảnh và sơ đồ của báo cáo

- `figures/`: ảnh minh chứng của nhóm và ảnh tham khảo có ghi tác giả, nguồn và giấy phép.
- `diagrams/`: sơ đồ và biểu đồ nhóm tự vẽ. Sơ đồ PlantUML giữ cả mã nguồn `.puml` và bản `.svg` đã render.
  Trên hình chỉ có nhãn thành phần ngắn và số thứ tự luồng; không có chú giải, `note`, `legend` hay câu in nghiêng. Ý nghĩa ký hiệu nằm trong đoạn văn hoặc chú thích dưới hình.
- `evidence/`: tệp kết quả và nhật ký thử nghiệm của nhóm, dùng để đối chiếu số liệu trong báo cáo.

## Bằng chứng thực nghiệm

| Kịch bản | Bằng chứng |
| --- | --- |
| KB-01 | [Ảnh trích nhật ký](figures/kb-01-nhat-ky.png), [nhật ký đã che số tài khoản](evidence/kb-01.log). Docker Linux, ba kho PostgreSQL tạm. |
| KB-02 | [Ảnh trích nhật ký](figures/kb-02-nhat-ky.png), [nhật ký đã che số tài khoản](evidence/kb-02.log). Proxy đóng phản hồi sau khi B ghi có, tiến trình xử lý khởi động lại. |
| KB-03 | [Ảnh trích nhật ký](figures/kb-03-k3d-tai-96.png), [nhật ký tải và số bản sao](evidence/kb-03-k3d.log). Cụm k3s một nút chạy bằng k3d trên Docker Desktop. |
| KB-03/S1 | [Biểu đồ số bản sao](figures/kb-03-s1-ban-sao.png), [biểu đồ mã phản hồi](figures/kb-03-s1-tai.png), [tóm tắt kết quả và 14 phép đối soát](evidence/kb-03-s1-summary.json), [mẫu HPA/KEDA mỗi 10 giây](evidence/kb-03-s1-hpa.csv). Ngày 16/12/2026, k3d trên Docker Desktop máy 16 CPU, 500 khách hàng giả năm ngân hàng. Biểu đồ dựng bằng matplotlib từ mẫu HPA và nhật ký nginx; thay cho ảnh Headlamp dự kiến vì cụm dựng lại không cài Headlamp. |
| KB-03/S2 | [Biểu đồ quanh lúc tắt bản chính](figures/kb-03-s2-chuyen-ban-chinh.png), [tóm tắt kết quả và 16 phép kiểm tra](evidence/kb-03-s2-summary.json), [lệnh và trạng thái cụm trước/sau](evidence/kb-03-s2-terminal.txt). Chạy ngay sau S1 trên cùng cụm. Trường `write_outage_s` của bản tóm tắt tính từ lỗi 5xx đầu tới lần thành công sau lỗi 5xx cuối nên gộp cả 503 do quá tải; báo cáo dùng khoảng 27 giây không có HTTP 201 đọc từ nhật ký nginx. |
| KB-04 | [Nhật ký đầu-cuối hai ngân hàng](evidence/kb-04.log), [kết quả đồng thời trên PostgreSQL](evidence/kb-04-postgresql.json), [nhật ký 27 kiểm thử chuyển mạch](evidence/kb-04-switching-tests.log). Phép đo đồng thời thay phản hồi ngân hàng để đếm chính xác lượt gọi ghi có. |

KB-01 và KB-02 dùng [bài kiểm thử tích hợp chuyển mạch](../../../../services/switching/tests/integration_local.py)
với `--signed --automatic --switching-only`. Lần chạy báo cáo dùng bản sao của bài kiểm thử với bộ số dư 1.200.000/400.000 đồng,
chuyển 500.000 đồng vào tài khoản Hiếu tại B và ghi các mốc trước, tạm giữ và sau xử lý. KB-02 thêm `--response-loss`.
Ảnh nhật ký là ảnh chụp trang hiển thị đầu ra thật đã rút gọn. Bản gốc bài kiểm thử sử dụng bộ số tiền mặc định riêng.

## Ảnh từ nguồn ngoài

| Tệp | Dùng tại | Tác giả, nguồn | Giấy phép |
| --- | --- | --- | --- |
| `figures/napas-ting-ting-day-2025.jpeg` | Lưu tham khảo (đã bỏ khỏi chương 1) | [NAPAS, Ting Ting Day 2025](https://napas.com.vn/soi-dong-gian-hang-napas-tai-le-hoi-khong-tien-mat-ting-ting-day-2025-182250615181435062.htm), [ảnh gốc](https://napas.qltns.mediacdn.vn/479491956813160448/2025/6/15/photo-1749985502395-1749985502620921208199.jpeg) | Trang nguồn chưa nêu giấy phép tái sử dụng |
| `figures/ngan-hang-nha-nuoc.jpg` | Lưu tham khảo | Daaé, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:State_Bank_of_Vietnam.JPG), bản thu nhỏ rộng 1280 px | Phạm vi công cộng |
| `figures/he-thong-qr-chau-a.png` | Lưu tham khảo | Bamboofirdaus, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Integrated_QR_Code_Payment_Systems_in_Asia.svg), bản PNG rộng 1280 px | CC0; các logo trên bản đồ thuộc chủ sở hữu tương ứng |
| `figures/bia/khung-vien.png`, `figures/bia/logo-ptit.png`, `figures/bia/logo-vien-khkt-buu-dien.png` | Trang bìa | Tách từ trang bìa báo cáo mẫu của nhóm (giữ lớp trong suốt của logo) | Logo thuộc Học viện Công nghệ Bưu chính Viễn thông và Viện Khoa học Kỹ thuật Bưu điện |

## Sơ đồ và biểu đồ tự vẽ

| Tệp | Dùng tại | Ghi chú |
| --- | --- | --- |
| `diagrams/boi-canh-chuyen-tien-lien-ngan-hang.puml` | Lưu tham khảo | Mô hình nghiệp vụ tham chiếu, mức khái niệm |
| `diagrams/pham-vi-de-tai.puml` | Lưu tham khảo | Thành phần đã triển khai và bốn luồng; thay bằng kiến trúc tổng thể ở Hình 4.1 |
| `diagrams/tang-truong-ttkdtm-2025.svg` | Lưu tham khảo | Biểu đồ vẽ lại từ số liệu NHNN công bố 02/2026 |
| `diagrams/quy-trinh-gate-4-luong.puml` | Lưu tham khảo | Quy trình hoàn thiện theo luồng |
| [Bản Draw.io](diagrams/mo-hinh-to-chuc-site.drawio) · [Ảnh PNG](diagrams/mo-hinh-to-chuc-site.png) | Hình 1.1 | Mô hình tổ chức các site: ngân hàng A (gửi) bên trái, trung tâm NAPAS mô phỏng ở giữa, ngân hàng B (nhận) bên phải, NHNN mô phỏng cùng cột với trung tâm, C, D, E thu gọn ở hàng dưới. Không có ghi chú trong hình; ý nghĩa nét liền, nét đứt và khung nét chấm giải thích ở chương 1. Chữ cỡ 22–27 trên khổ 1.580 px để dễ đọc khi in. Xuất PNG ở tỷ lệ 200% trên nền trắng. |
| [Bản Draw.io](diagrams/bon-luong-phan-tan.drawio) · [Ảnh PNG](diagrams/bon-luong-phan-tan.png) | Hình 1.2 | Bốn luồng phân tán và hướng đi của dữ liệu; phân biệt luồng bằng nét liền, nét đứt, nét chấm và nét đậm. Đã bỏ khung chú giải; ý nghĩa từng kiểu nét giải thích trong đoạn văn sau hình ở chương 1. Xuất PNG ở tỷ lệ 200% trên nền trắng. |
| [Bản Draw.io](diagrams/tac-nhan-chuyen-tien.drawio) · [Ảnh PNG](diagrams/tac-nhan-chuyen-tien.png) | Hình 2.1 | Các tác nhân trong giao dịch từ Đạt đến Hiếu, gồm NHNN là đơn vị quyết toán ròng. Không đặt tiêu đề trong hình, tên hình nằm ở chú thích dưới hình. Xuất PNG từ Draw.io ở tỷ lệ 200% trên nền trắng. |
| [Bản Draw.io](diagrams/bfd-chuc-nang-trung-tam.drawio) · [Ảnh PNG](diagrams/bfd-chuc-nang-trung-tam.png) | Hình 2.2 | Biểu đồ phân rã chức năng của hệ thống trung tâm, 19 chức năng (gồm 2.4 kiểm soát hạn mức và tần suất). Xuất PNG ở tỷ lệ 200% trên nền trắng. |
| `diagrams/chuyen-tien-co-ban.puml` | Chưa dùng | Luồng chuyển tiền và nhánh mất phản hồi sau khi ngân hàng nhận đã ghi có. Đã bỏ khỏi chương 2 khi thay mục 2.2 bằng BFD; có thể dùng lại ở chương luồng chuyển mạch |
| [PlantUML](diagrams/giai-phap-to-chuc.puml) · [SVG](diagrams/giai-phap-to-chuc.svg) | Hình 3.1 | Bốn giải pháp tổ chức tổng thể (GP1–GP4), xếp lưới 2×2 |
| [PlantUML](diagrams/hai-pha-va-saga.puml) · [SVG](diagrams/hai-pha-va-saga.svg) | Hình 3.2 | Cam kết hai pha bị chặn so với chuỗi giao dịch cục bộ giữ tiền trước; các bước T1–T6 đánh số như Bảng 3.6, không có note |
| [Bản Draw.io](diagrams/kien-truc-tong-the.drawio) · [Ảnh PNG](diagrams/kien-truc-tong-the.png) | Hình 4.1 | Kiến trúc tổng thể: năm ngân hàng, mạng giữa các site, trung tâm NAPAS với nginx, tầng ứng dụng, tiến trình nền và CSDL một primary hai standby. Xuất PNG ở tỷ lệ 200% trên nền trắng. |
| [Bản Draw.io](diagrams/phan-bo-du-lieu.drawio) · [Ảnh PNG](diagrams/phan-bo-du-lieu.png) | Hình 4.2 | Phân bổ bản chủ, bản sao tại ngân hàng và trung tâm, hướng trao đổi dữ liệu. Không có ghi chú in nghiêng trong hình. Xuất PNG ở tỷ lệ 200% trên nền trắng. |
| [PlantUML](diagrams/tiep-nhan-lenh-co-ky.puml) · [SVG](diagrams/tiep-nhan-lenh-co-ky.svg) | Hình 4.3 | Xác thực ngân hàng gửi và tiếp nhận lệnh có chữ ký |
| [PlantUML](diagrams/chuyen-mach-ban-giao.puml) · [SVG](diagrams/chuyen-mach-ban-giao.svg) | Hình 4.4 | Bàn giao, chuyển mạch tới ngân hàng nhận và chốt ghi nợ tại ngân hàng gửi |
| [PlantUML](diagrams/chot-ky-bu-tru.puml) · [SVG](diagrams/chot-ky-bu-tru.svg) | Hình 4.5 | Chốt kỳ bù trừ theo danh sách có thứ tự và báo cáo cho ngân hàng |
| [PlantUML](diagrams/quyet-toan-fifo.puml) · [SVG](diagrams/quyet-toan-fifo.svg) | Hình 4.6 | Quyết toán FIFO trên sổ mô phỏng NHNN, nhánh chưa tới lượt và thiếu nguồn |
| [PlantUML](diagrams/mat-phan-hoi-khoi-phuc.puml) · [SVG](diagrams/mat-phan-hoi-khoi-phuc.svg) | Hình 4.7 | Mất phản hồi sau khi ngân hàng nhận đã ghi có và đối soát lại cùng lệnh; không có note, trạng thái phía ngân hàng gửi giải thích trong chương 4 |
| [PlantUML](diagrams/failover-postgresql.puml) · [SVG](diagrams/failover-postgresql.svg) | Hình 4.8 | Chuyển đổi dự phòng PostgreSQL tại trung tâm |
| [Bản Draw.io](diagrams/trien-khai-vat-ly.drawio) · [Ảnh PNG](diagrams/trien-khai-vat-ly.png) | Hình 4.9 | Triển khai vật lý trên một máy: năm ngân hàng Docker, node k3s và cụm CloudNativePG. Không có ghi chú in nghiêng trong hình; image dùng chung, mạng và ổ lưu trữ riêng, ổ 5 GiB của mỗi instance được nêu trong chương 4 và Bảng 4.17. Xuất PNG ở tỷ lệ 200% trên nền trắng. |

Render lại sơ đồ PlantUML (chạy trong thư mục `diagrams/`, không cần mạng):

```bash
docker run --rm --network none --user $(id -u):$(id -g) --mount type=bind,source=$PWD,target=/work --workdir /work \
  plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507 -charset UTF-8 -tsvg -nometadata *.puml
```
