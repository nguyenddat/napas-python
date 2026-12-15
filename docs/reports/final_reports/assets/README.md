# Hình ảnh và sơ đồ của báo cáo

- `figures/`: ảnh minh chứng của nhóm và ảnh tham khảo có ghi tác giả, nguồn và giấy phép.
- `diagrams/`: sơ đồ và biểu đồ nhóm tự vẽ. Sơ đồ PlantUML giữ cả mã nguồn `.puml` và bản `.svg` đã render.
- `evidence/`: tệp kết quả và nhật ký thử nghiệm của nhóm, dùng để đối chiếu số liệu trong báo cáo.

## Bằng chứng thực nghiệm

| Kịch bản | Bằng chứng |
| --- | --- |
| KB-01 | [Ảnh trích nhật ký](figures/kb-01-nhat-ky.png), [nhật ký đã che số tài khoản](evidence/kb-01.log). Docker Linux, ba kho PostgreSQL tạm. |
| KB-02 | [Ảnh trích nhật ký](figures/kb-02-nhat-ky.png), [nhật ký đã che số tài khoản](evidence/kb-02.log). Proxy đóng phản hồi sau khi B ghi có, tiến trình xử lý khởi động lại. |
| KB-03 | [Ảnh trích nhật ký](figures/kb-03-k3d-tai-96.png), [nhật ký tải và số bản sao](evidence/kb-03-k3d.log). Cụm k3s một nút chạy bằng k3d trên Docker Desktop. |
| KB-04 | [Nhật ký đầu-cuối hai ngân hàng](evidence/kb-04.log), [kết quả đồng thời trên PostgreSQL](evidence/kb-04-postgresql.json), [nhật ký 27 kiểm thử chuyển mạch](evidence/kb-04-switching-tests.log). Phép đo đồng thời thay phản hồi ngân hàng để đếm chính xác lượt gọi ghi có. |

KB-01 và KB-02 dùng [bài kiểm thử tích hợp chuyển mạch](../../../../services/switching/tests/integration_local.py)
với `--signed --automatic --switching-only`. Lần chạy báo cáo dùng bản sao của bài kiểm thử với bộ số dư 1.200.000/400.000 đồng,
chuyển 500.000 đồng vào tài khoản Hiếu tại B và ghi các mốc trước, tạm giữ và sau xử lý. KB-02 thêm `--response-loss`.
Ảnh nhật ký là ảnh chụp trang hiển thị đầu ra thật đã rút gọn. Bản gốc bài kiểm thử sử dụng bộ số tiền mặc định riêng.

## Ảnh từ nguồn ngoài

| Tệp | Dùng tại | Tác giả, nguồn | Giấy phép |
| --- | --- | --- | --- |
| `figures/napas-ting-ting-day-2025.jpeg` | Hình 1.1 | [NAPAS, Ting Ting Day 2025](https://napas.com.vn/soi-dong-gian-hang-napas-tai-le-hoi-khong-tien-mat-ting-ting-day-2025-182250615181435062.htm), [ảnh gốc](https://napas.qltns.mediacdn.vn/479491956813160448/2025/6/15/photo-1749985502395-1749985502620921208199.jpeg) | Trang nguồn chưa nêu giấy phép tái sử dụng |
| `figures/ngan-hang-nha-nuoc.jpg` | Lưu tham khảo | Daaé, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:State_Bank_of_Vietnam.JPG), bản thu nhỏ rộng 1280 px | Phạm vi công cộng |
| `figures/he-thong-qr-chau-a.png` | Lưu tham khảo | Bamboofirdaus, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Integrated_QR_Code_Payment_Systems_in_Asia.svg), bản PNG rộng 1280 px | CC0; các logo trên bản đồ thuộc chủ sở hữu tương ứng |

## Sơ đồ và biểu đồ tự vẽ

| Tệp | Dùng tại | Ghi chú |
| --- | --- | --- |
| `diagrams/boi-canh-chuyen-tien-lien-ngan-hang.puml` | Lưu tham khảo | Mô hình nghiệp vụ tham chiếu, mức khái niệm |
| `diagrams/pham-vi-de-tai.puml` | Hình 4.1 | Thành phần đã triển khai và bốn luồng |
| `diagrams/tang-truong-ttkdtm-2025.svg` | Lưu tham khảo | Biểu đồ vẽ lại từ số liệu NHNN công bố 02/2026 |
| `diagrams/quy-trinh-gate-4-luong.puml` | Lưu tham khảo | Quy trình hoàn thiện theo luồng |
| [Bản Draw.io](diagrams/tac-nhan-chuyen-tien.drawio) · [Ảnh PNG](diagrams/tac-nhan-chuyen-tien.png) | Hình 2.1 | Các tác nhân trong giao dịch từ Đạt đến Hiếu. Xuất PNG từ Draw.io ở tỷ lệ 200% trên nền trắng. |
| `diagrams/chuyen-tien-co-ban.puml` | Hình 2.2 | Luồng chuyển tiền và nhánh mất phản hồi sau khi ngân hàng nhận đã ghi có |

Render lại sơ đồ PlantUML (chạy trong thư mục `diagrams/`, không cần mạng):

```bash
docker run --rm --network none --user $(id -u):$(id -g) --mount type=bind,source=$PWD,target=/work --workdir /work \
  plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507 -charset UTF-8 -tsvg -nometadata *.puml
```
