# Hình ảnh và sơ đồ của báo cáo

- `figures/`: ảnh lấy từ nguồn bên ngoài. Chỉ dùng ảnh có giấy phép cho phép sử dụng lại; ghi đủ tác giả, nguồn và giấy phép.
- `diagrams/`: sơ đồ và biểu đồ nhóm tự vẽ. Sơ đồ PlantUML giữ cả mã nguồn `.puml` và bản `.svg` đã render.

## Ảnh từ nguồn ngoài

| Tệp | Dùng tại | Tác giả, nguồn | Giấy phép |
| --- | --- | --- | --- |
| `figures/ngan-hang-nha-nuoc.jpg` | Hình 1.2 | Daaé, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:State_Bank_of_Vietnam.JPG), bản thu nhỏ rộng 1280 px | Phạm vi công cộng |
| `figures/he-thong-qr-chau-a.png` | Hình 1.5 | Bamboofirdaus, [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Integrated_QR_Code_Payment_Systems_in_Asia.svg), bản PNG rộng 1280 px | CC0; các logo trên bản đồ thuộc chủ sở hữu tương ứng |

## Sơ đồ và biểu đồ tự vẽ

| Tệp | Dùng tại | Ghi chú |
| --- | --- | --- |
| `diagrams/boi-canh-chuyen-tien-lien-ngan-hang.puml` | Hình 1.1 | Mô hình nghiệp vụ tham chiếu, mức khái niệm |
| `diagrams/pham-vi-de-tai.puml` | Hình 1.3 | Thành phần đã triển khai và bốn luồng |
| `diagrams/tang-truong-ttkdtm-2025.svg` | Hình 1.4 | Biểu đồ vẽ lại từ số liệu NHNN công bố 02/2026; số liệu gốc ở Bảng 1.2 của chương 1 |
| `diagrams/quy-trinh-gate-4-luong.puml` | Hình 1.6 | Quy trình hoàn thiện theo luồng |

Render lại sơ đồ PlantUML (chạy trong thư mục `diagrams/`, không cần mạng):

```bash
docker run --rm --network none --user $(id -u):$(id -g) --mount type=bind,source=$PWD,target=/work --workdir /work \
  plantuml/plantuml@sha256:2cf2f097652701319e29b9e6a809e68d4ddb06fbeeb696705c097da8fa6d0507 -charset UTF-8 -tsvg -nometadata *.puml
```
