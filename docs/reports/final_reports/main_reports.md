# Báo cáo kết thúc học phần — Hệ thống chuyển mạch, bù trừ và quyết toán liên ngân hàng mô phỏng NAPAS

> **Trạng thái** — Đã viết đủ bảy phần theo bố cục của báo cáo mẫu. Đã có kết quả phần mở rộng KB-02 (giao diện), KB-03/S1 và KB-03/S2 (chạy ngày 16/12/2026) và bảng phân công. Còn điền mã nguồn nộp kèm và ngày nộp. [Đọc bản PDF](INT1405-20261-02_BaoCaoBTL_CacHeThongPhanTan_NAPAS.pdf).
> Các tệp Markdown trong `contents/` là nguồn nội dung chính thức. Sau mỗi lần viết xong một chương, sửa hoặc xóa nội dung,
> xuất lại toàn bộ PDF theo thứ tự chương từ các tệp còn lại. Dàn ý này không đưa vào PDF.

| Mục | Nội dung |
| --- | --- |
| Học phần | Các hệ thống phân tán |
| Giảng viên | TS. Nguyễn Khánh Tùng |
| Nhóm / sinh viên | Nguyễn Đình Đạt (B23DCCC032), Nguyễn Minh Quang (B23DCCC140), Nguyễn Chí Minh Hiếu (B23DCCC064) |
| Mã nguồn nộp kèm | [cần điền] |
| Ngày nộp | [cần điền] |

## Phần đầu

- Trang bìa.
- [Mục lục, Danh mục hình ảnh, Danh mục bảng biểu và Danh mục viết tắt](contents/phan_dau.md).

## [1. Bài toán và nhu cầu phân tán](contents/chuong_1.md) — đã viết

Đoạn mở đầu chỉ ra vị trí ba nội dung bắt buộc. 1.1. Bối cảnh; 1.1.1. Mô hình tổ chức (Hình 1.1, Bảng 1.1).
1.2. Vì sao cần phân tán (Bảng 1.2), mục tiêu học tập.
1.3. Phân tán những điểm nào: 1.3.1. Không phân tán mọi thứ (Bảng 1.3, 1.4); 1.3.2. Bốn luồng phân tán trọng tâm (Hình 1.2), giới thiệu bốn kịch bản KB-01–KB-04.
1.4. Yêu cầu: 1.4.1. YC1–YC12 (Bảng 1.5, YC12 kiểm soát hạn mức và tần suất); 1.4.2. Sáu ràng buộc dữ liệu; 1.4.3. Mức nhất quán (Bảng 1.6).
1.5. Các quyết định nghiệp vụ Q01–Q12 (Bảng 1.7), phạm vi và giới hạn mô phỏng.

## [2. Phân tích bốn luồng phân tán](contents/chuong_2.md) — đã viết

2.1. Nguyên tắc chung: tác nhân (Hình 2.1, Bảng 2.1); RACI (Bảng 2.2); BFD 19 chức năng (Hình 2.2).
2.2–2.5. Luồng 1 xác thực thành viên, luồng 2 chuyển mạch (có kiểm soát hạn mức và tần suất), luồng 3 bù trừ, luồng 4 quyết toán (Bảng 2.3–2.10).
2.6. Các kịch bản kiểm chứng KB-01–KB-04 và phần mở rộng (Bảng 2.11).
2.7. Tóm tắt quyền sở hữu dữ liệu (Bảng 2.12).

## [3. Giải pháp phân tán](contents/chuong_3.md) — đã viết

3.1. Tiêu chí đánh giá TĐ1–TĐ8 (Bảng 3.1).
3.2. Bốn giải pháp tổ chức GP1–GP4 (Hình 3.1); 3.3. So sánh và lựa chọn GP4 (Bảng 3.2–3.4).
3.4. Kỹ thuật bên trong: Saga giữ tiền trước (Hình 3.2), chống trùng, hộp thư đi, gom kỳ và quyết toán, xác thực, tổ chức dữ liệu, kiểm soát hạn mức và tần suất (Bảng 3.12), điểm phụ trợ.
3.5. Công nghệ: giao tiếp, chuẩn thông điệp, CSDL và nhân bản, điều phối và co giãn, chữ ký và bảo vệ khóa, tổng hợp (Bảng 3.20).

## [4. Thiết kế hệ thống phân tán](contents/chuong_4.md) — đã viết

4.1. Kiến trúc logic (Hình 4.1 và sáu luồng đánh số, Bảng 4.1–4.3).
4.2. Thiết kế dữ liệu phân tán (Hình 4.2, Bảng 4.4–4.6).
4.3. Chống trùng và giao nhận tin cậy (Bảng 4.7–4.9).
4.4. Các luồng xử lý: tiếp nhận, chuyển mạch (có kiểm soát hạn mức và tần suất), chốt kỳ, quyết toán, mất phản hồi, chuyển đổi dự phòng, tải đồng thời (Hình 4.3–4.8, Bảng 4.10–4.13).
4.5. Bảo mật liên site (Bảng 4.14–4.16); 4.6. Triển khai vật lý (Hình 4.9, Bảng 4.17).

## [5. Thực nghiệm và đánh giá](contents/chuong_5.md) — đã viết

5.1. Môi trường và cách đối chiếu (Bảng 5.1, 5.2).
5.2. KB-01 chuyển 500.000 đồng (Bảng 5.3, 5.4, Hình 5.1).
5.3. KB-02 B hết thời gian chờ (Bảng 5.5, Hình 5.2); 5.3.3 minh họa giao diện (Hình 5.3–5.6, Bảng 5.6).
5.4. KB-03 tải và dừng pod chuyển mạch (Bảng 5.7, Hình 5.7); 5.4.3 chẩn đoán 503 (Bảng 5.8); 5.4.4 S1 500 khách hàng (Bảng 5.9, Hình 5.8–5.9); 5.4.5 S2 tắt bản chính PostgreSQL (Bảng 5.10, Hình 5.10); 5.4.6 các lần đo trước (Bảng 5.11).
5.5. KB-04 vượt hạn mức và tần suất (Bảng 5.12).
5.6. Đánh giá tổng hợp theo TĐ1–TĐ8 (Bảng 5.13) và YC1–YC12 (Bảng 5.14), giới hạn.

## [6. Kết luận](contents/chuong_6.md) — đã viết

6.1. Kết quả đạt được theo tiêu chí hệ phân tán: trong suốt, mở rộng, sẵn sàng và chịu lỗi, nhất quán, đồng thời, bảo mật, tính mở và không đồng nhất (Bảng 6.1), đối chiếu mục tiêu học tập ở mục 1.2; 6.2. Hạn chế; 6.3. Hướng phát triển. Đã cập nhật số liệu S1, S2 và giao diện KB-02.

## [7. Phụ lục](contents/chuong_7.md) — đã viết

7.1. Lệnh quan sát và tạo sự cố trên cụm thực nghiệm; 7.2. Phân công công việc (Bảng 7.1).

## [Tài liệu tham khảo](contents/tai_lieu_tham_khao.md)

23 nguồn theo IEEE, đánh số theo thứ tự xuất hiện đầu tiên; [22], [23] là sách giáo khoa hệ phân tán dùng cho tiêu chí ở mục 6.1.
