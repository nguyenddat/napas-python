# 3. GIẢI PHÁP PHÂN TÁN

Chương này đi từ yêu cầu đến giải pháp. Đầu vào là các yêu cầu YC1–YC12 (Bảng 1.5), sáu ràng buộc dữ liệu (mục 1.4.2), mức nhất quán theo nhóm thao tác (Bảng 1.6), các quyết định nghiệp vụ Q01–Q12 (Bảng 1.7) và quyền sở hữu dữ liệu của bốn luồng (Bảng 2.12). Mục 3.1 đặt tiêu chí đánh giá. Mục 3.2 và 3.3 so sánh các cách tổ chức tổng thể rồi chọn một cách. Mục 3.4 chọn kỹ thuật cho từng điểm phân tán bên trong giải pháp đã chọn. Mục 3.5 chọn công nghệ. Thiết kế chi tiết của giải pháp được trình bày ở Phần 4.

## 3.1. Tiêu chí đánh giá

*Bảng 3.1. Tiêu chí đánh giá giải pháp*

| Mã | Tiêu chí | Câu hỏi đánh giá | Căn cứ |
| --- | --- | --- | --- |
| TĐ1 | Ngân hàng tự chủ sổ tài khoản | Ngân hàng có tự giữ và tự ghi sổ của khách hàng mình không? Trung tâm có phải sửa số dư tại ngân hàng không? | Ràng buộc 1 (mục 1.4.2), Bảng 1.1 |
| TĐ2 | Đúng tiền khi gửi lại, mất phản hồi | Gửi lại, mất phản hồi hoặc khởi động lại có gây ghi có hai lần, ghi nợ hai lần hay giải phóng khoản giữ sớm không? | YC3, YC4, YC5; ràng buộc 2–4 |
| TĐ3 | Không bị chặn bởi bên đang ngừng | Khi một ngân hàng ngừng, sổ của ngân hàng khác có phải khóa chờ không? | YC4, YC5; Bảng 1.6 |
| TĐ4 | Đúng vai trò của các bên trong thực tế | Trung tâm có giữ vai trò chuyển mạch và bù trừ, còn quyết toán ròng thuộc NHNN [2] không? | Q06; mục 2.1.1 |
| TĐ5 | Nghĩa vụ đúng kỳ, truy vết được | Mỗi giao dịch có thuộc đúng một kỳ và mỗi kỳ có được quyết toán đúng một lần không? Có lần được từ biên nhận đến bút toán không? | YC6, YC7, YC11; ràng buộc 5, 6 |
| TĐ6 | Xác thực và phạm vi quyền | Trung tâm có xác định được ngân hàng gửi, nội dung còn nguyên và lệnh không bị phát lại không? Mỗi bên có chỉ thấy dữ liệu của mình không? | YC1, YC2, YC8 |
| TĐ7 | Sẵn sàng và mở rộng tại trung tâm | Khi hỏng một tiến trình hoặc bản chính cơ sở dữ liệu (CSDL), hay khi tải tăng, trung tâm có còn phục vụ mà không mất biên nhận và không xử lý trùng không? | YC9, YC10, YC12; Q11 |
| TĐ8 | Độ phức tạp, chi phí | Cần thêm bao nhiêu thành phần phải vận hành? Có chạy được trên một máy thực nghiệm và giải thích được không? | Phạm vi mục 1.3 |

TĐ1–TĐ3 là điều kiện bắt buộc. Phương án không đạt một trong ba tiêu chí này bị loại. TĐ4, TĐ5 và TĐ8 dùng để chọn giữa các phương án còn lại. TĐ6 và TĐ7 phụ thuộc chủ yếu vào kỹ thuật và công nghệ bên trong giải pháp, nên được giải quyết ở mục 3.4 và 3.5. Ký hiệu trong các bảng so sánh: ● đáp ứng tốt, ◐ đáp ứng có điều kiện, ○ không đáp ứng.

## 3.2. Các giải pháp có thể dùng

Bốn giải pháp khác nhau ở chỗ đặt sổ khách hàng và cách các sổ phối hợp với nhau (Hình 3.1).

![Bốn giải pháp tổ chức: trung tâm giữ mọi sổ, quyết toán tổng từng lệnh, nhân bản hai chiều giữa các sổ, sổ tại ngân hàng với trung tâm chuyển mạch và bù trừ ròng theo kỳ](../assets/diagrams/giai-phap-to-chuc.svg)

*Hình 3.1. Bốn giải pháp tổ chức tổng thể cho bài toán chuyển tiền liên ngân hàng*

### 3.2.1. Giải pháp 1 – Trung tâm giữ sổ khách hàng của mọi ngân hàng

Trung tâm giữ một CSDL chứa tài khoản khách hàng của mọi ngân hàng. Ngân hàng chỉ còn là kênh giao tiếp với khách hàng. Lệnh 500.000 đồng của Đạt là một giao dịch CSDL duy nhất: trừ tài khoản Đạt và cộng tài khoản Hiếu. Không có mất phản hồi giữa hai sổ, cũng không cần bù trừ. Tuy nhiên, giải pháp này trái với tiền đề của bài toán: ngân hàng là tổ chức độc lập, tự quản lý sổ (mục 1.2). Khi trung tâm ngừng, mọi ngân hàng ngừng theo, kể cả giao dịch nội bộ. Trung tâm cũng trở thành nơi giữ toàn bộ dữ liệu khách hàng của mọi ngân hàng.

### 3.2.2. Giải pháp 2 – Quyết toán tổng từng lệnh theo thời gian thực (RTGS)

Mỗi ngân hàng giữ sổ của mình. Mỗi lệnh được quyết toán ngay trên tài khoản thanh toán của hai ngân hàng tại NHNN trước khi B ghi có. Cách làm này không để lại nghĩa vụ chưa thanh toán giữa các ngân hàng. Đổi lại, mỗi lệnh phụ thuộc đồng bộ vào bên quyết toán. Nhu cầu nguồn bằng tổng giá trị các lệnh thay vì phần ròng. Trong ví dụ ở Bảng 2.8, các ngân hàng cần 850.000 đồng thay vì 300.000 đồng. Mỗi lệnh phải ghi vào ba sổ (A, tài khoản quyết toán, B), nên bài toán phối hợp nhiều sổ vẫn còn nguyên, chỉ thêm một bên. RTGS là mô hình có thật, nhưng không khớp với lựa chọn bù trừ ròng theo kỳ của đề tài (Q06).

### 3.2.3. Giải pháp 3 – Nhân bản hai chiều giữa các sổ

Mỗi site giữ bản sao sổ của các site khác. Hệ quản trị CSDL tự đồng bộ thay đổi theo nhiều chiều. Trung tâm có thể ghi có thẳng vào bản sao sổ của B, rồi thay đổi tự lan về B. Cách này cần ít mã đồng bộ, nhưng không còn một nơi ghi cho mỗi dữ liệu. Nếu B và trung tâm cùng thay đổi số dư của Hiếu, quy tắc giải quyết xung đột như “bản ghi sau thắng” có thể bỏ mất một bút toán hợp lệ hoặc làm số dư âm. Mỗi ngân hàng cũng giữ dữ liệu khách hàng của ngân hàng khác.

### 3.2.4. Giải pháp 4 – Sổ tại ngân hàng, trung tâm chuyển mạch và bù trừ ròng theo kỳ

Mỗi ngân hàng giữ và tự ghi sổ của khách hàng mình. Trung tâm ghi biên nhận, kết quả chuyển mạch, kỳ bù trừ và sổ quyết toán mô phỏng thay cho NHNN. Mỗi dữ liệu có đúng một nơi ghi (Bảng 2.12). Các site phối hợp bằng thông điệp mang mã định danh cố định.

- **Lệnh có chữ ký:** cổng vào xác thực ngân hàng gửi rồi ghi biên nhận và việc cần bàn giao trong cùng một giao dịch (hộp thư đi).
- **Chuỗi giao dịch cục bộ (Saga):** A giữ tiền, trung tâm ghi biên nhận, B ghi có, rồi A ghi nợ hoặc giải phóng khoản giữ. Mỗi bước là một giao dịch trọn vẹn tại một site.
- **Chống trùng tại nơi ghi:** bên nhận nhận ra lần gửi lại theo mã lệnh. Kết quả chưa rõ được thử lại với cùng mã.
- **Bù trừ và quyết toán:** dịch vụ bù trừ kéo giao dịch đã chấp nhận theo số thứ tự và tính vị thế ròng đa phương. Các kỳ được quyết toán ròng theo thứ tự chốt.

Đổi lại, lệnh có trạng thái trung gian “chưa rõ kết quả” có thể kéo dài. Hệ thống cần tiến trình nền, đối soát và người vận hành theo dõi các lệnh này.

## 3.3. So sánh và lựa chọn

*Bảng 3.2. So sánh bốn giải pháp theo tiêu chí*

| Tiêu chí | GP1. Trung tâm giữ mọi sổ | GP2. RTGS từng lệnh | GP3. Nhân bản hai chiều | GP4. Sổ tại ngân hàng, bù trừ ròng |
| --- | --- | --- | --- | --- |
| TĐ1 Tự chủ sổ | ○ trung tâm ghi sổ mọi ngân hàng | ● | ○ trung tâm và ngân hàng khác cùng ghi | ● |
| TĐ2 Đúng tiền | ● một giao dịch | ◐ vẫn phải phối hợp ba sổ cho mỗi lệnh | ○ hợp nhất xung đột có thể mất bút toán | ● chống trùng tại nơi ghi, khoản giữ |
| TĐ3 Không bị chặn | ○ trung tâm ngừng thì mọi ngân hàng ngừng | ◐ mỗi lệnh chờ bên quyết toán | ● mỗi site ghi bản sao cục bộ | ● B ngừng chỉ giữ tiền của lệnh gửi B |
| TĐ4 Đúng vai trò | ○ | ◐ mô hình có thật, khác Q06 | ○ | ● khớp phân công ở mục 2.1.1 [2] |
| TĐ5 Nghĩa vụ đúng kỳ | ● tính ngay trên sổ chung | ● không cần kỳ | ◐ tính trên bản sao có thể chưa đồng bộ | ◐ cần chốt kỳ có mốc (mục 3.4.4) |
| TĐ8 Độ phức tạp | ● thấp | ◐ kết nối thời gian thực với bên quyết toán | ○ cao ở tầng đồng bộ và xử lý xung đột | ◐ tiến trình nền, hộp thư đi, đối soát |
| Kết luận | Loại (TĐ1, TĐ3) | Loại (TĐ4) | Loại (TĐ1, TĐ2) | **Chọn** |

GP2 đạt cả ba điều kiện bắt buộc ở mức có điều kiện nhưng bị loại ở TĐ4. Mỗi lệnh cần nguồn tổng tại thời điểm chuyển. Mỗi lệnh cũng phụ thuộc đồng bộ vào một bên mà đề tài không kết nối được. Bảng 3.3 cho thấy cách mỗi giải pháp xử lý bốn luồng ở mục 1.3.2.

*Bảng 3.3. Cách mỗi giải pháp xử lý bốn luồng phân tán*

| Luồng | GP1 | GP2 | GP3 | GP4 |
| --- | --- | --- | --- | --- |
| 1. Xác thực thành viên | Ngân hàng đăng nhập trung tâm như một người dùng; không có lệnh liên site cần ký | Như GP4 | Thay đổi được nhân bản vào sổ, không đi qua cổng vào; khó biết bên nào đã ghi | Chữ ký trên từng thông điệp; tra cứu tư cách thành viên ở mỗi lệnh |
| 2. Chuyển mạch | Một giao dịch CSDL, không cần chuyển mạch | Chuyển mạch kèm quyết toán ngay; ba sổ phải ghi cho mỗi lệnh | Trung tâm ghi vào bản sao sổ B; xung đột khi B cũng ghi | Saga: giữ tiền, biên nhận, ghi có chống trùng, ghi nợ khi chấp nhận |
| 3. Bù trừ | Tính được ngay từ sổ chung | Không cần | Tính trên bản sao có thể chưa đồng bộ | Kéo giao dịch đã chấp nhận theo số thứ tự, chốt tại một mốc |
| 4. Quyết toán | Không phản ánh tài khoản tại NHNN | Từng lệnh tại NHNN, cần nguồn tổng | Không có nơi ghi quyết toán rõ ràng | Ròng theo kỳ, theo thứ tự chốt, đúng một lần trên sổ mô phỏng |

**Chọn giải pháp 4.** Đây là giải pháp duy nhất đạt đủ TĐ1–TĐ3 và giữ đúng phân công giữa ngân hàng, trung tâm và NHNN. Bảng 3.4 tóm tắt cách áp dụng giải pháp cho bốn luồng.

*Bảng 3.4. Giải pháp cho bốn luồng phân tán*

| Luồng | Nơi ghi (tác nhân) | Cơ chế | Cái giá |
| --- | --- | --- | --- |
| 1. Xác thực thành viên | Dịch vụ thành viên (quản trị viên) ghi tư cách và khóa công khai; cổng vào ghi biên nhận | Chữ ký trên từng thông điệp, mã chống phát lại kèm khoảng thời gian 5 phút, tra cứu tư cách ở mỗi lệnh | Dịch vụ thành viên ngừng thì cổng vào từ chối lệnh |
| 2. Chuyển mạch | A ghi khoản giữ và ghi nợ; trung tâm ghi kết quả; B ghi có | Saga giữ tiền trước; hộp thư đi và tiến trình bàn giao có thời hạn giữ việc; mã lệnh cố định cho mọi lần gửi; A tự tra cứu kết quả; kiểm soát hạn mức và tần suất tùy chọn trước khi gọi B | Khoản giữ kéo dài khi kết quả chưa rõ; cần đối soát |
| 3. Bù trừ | Dịch vụ bù trừ (người vận hành hoặc tiến trình chốt kỳ) | Kéo giao dịch đã chấp nhận theo số thứ tự liên tục; điểm chốt cố định; lệnh chưa rõ chuyển sang kỳ sau | Cấp số thứ tự là điểm tuần tự; ngân hàng đối chiếu theo kỳ, không theo ngày |
| 4. Quyết toán | Dịch vụ quyết toán (thay cho NHNN) | Một khóa ghi, theo thứ tự chốt, ghi cả kỳ hoặc không ghi gì, lưu lịch sử lần thử | Kỳ thiếu nguồn chặn các kỳ sau |

Theo định lý CAP [3], khi mạng bị chia cắt, hệ thống phải chọn giữa tính sẵn sàng và tính nhất quán. Giải pháp 4 chọn như sau. Trong một site, dữ liệu nhất quán mạnh vì mỗi bước là một giao dịch CSDL cục bộ. Giữa các site, dữ liệu đạt nhất quán cuối cùng qua thử lại với cùng mã lệnh. Với các thao tác làm thay đổi tiền, hệ thống ưu tiên tính đúng: khi chưa chắc chắn thì giữ tiền và chờ, không tự kết luận (Bảng 1.6).

## 3.4. Lựa chọn kỹ thuật bên trong giải pháp

### 3.4.1. Giao dịch liên ngân hàng cho một lệnh chuyển tiền

Lệnh 500.000 đồng ghi vào ba CSDL của ba tổ chức, và đường truyền giữa chúng có thể đứt bất kỳ lúc nào. Phương án đầu tiên là cam kết hai pha (2PC). Trung tâm làm bộ điều phối, yêu cầu A và B chuẩn bị, rồi chỉ cam kết khi cả hai sẵn sàng. Giao thức 2PC cổ điển bị chặn khi bộ điều phối hỏng [5]. Bên đã báo sẵn sàng phải giữ khóa cho tới khi biết kết quả. Phương án thứ hai là Saga, tức một chuỗi giao dịch cục bộ nối với nhau bằng thông điệp. Khi một bước bị từ chối, các bước trước được bù bằng giao dịch ngược [6]. Saga lại có hai biến thể, tùy việc ngân hàng gửi ghi nợ ngay hay chỉ giữ tiền trước khi gửi lệnh.

![Cam kết hai pha bị chặn khi ngân hàng nhận mất kết nối, so với chuỗi giao dịch cục bộ giữ tiền trước](../assets/diagrams/hai-pha-va-saga.svg)

*Hình 3.2. Cam kết hai pha bị chặn khi ngân hàng nhận mất kết nối, so với Saga giữ tiền trước*

Ở nhánh (a) của Hình 3.2, A đã báo sẵn sàng nên phải giữ khóa trên sổ của mình. A không biết nên cam kết hay hủy cho tới khi trung tâm và B phục hồi. Ở nhánh (b), mỗi bước T1–T6 là một giao dịch cục bộ hoàn tất ngay tại một site, cùng cách đánh số với Bảng 3.6. Khi phản hồi từ B bị mất, trung tâm gửi lại cùng mã lệnh. B nhận ra lần gửi lại theo mã lệnh và trả kết quả đã lưu, không ghi có lần hai. Hình chỉ vẽ nhánh lệnh được chấp nhận. Nếu lệnh bị từ chối, A thực hiện bước bù C1 là giải phóng khoản giữ. Nếu kết quả còn chưa rõ, A giữ nguyên khoản giữ.

*Bảng 3.5. So sánh phương án giao dịch liên ngân hàng*

| Tiêu chí | Cam kết hai pha | Saga ghi nợ trước, hoàn khi bị từ chối | Saga giữ tiền trước, ghi nợ khi chấp nhận (chọn) |
| --- | --- | --- | --- |
| Cách làm | Trung tâm điều phối, A và B cùng chuẩn bị rồi cùng cam kết | A ghi nợ rồi gửi lệnh; bị từ chối thì ghi bút toán hoàn | A giữ tiền rồi gửi lệnh; chấp nhận thì ghi nợ, bị từ chối thì giải phóng khoản giữ |
| A vẫn hoạt động khi B mất kết nối | ○ giữ khóa, chờ bộ điều phối | ● | ● |
| Đúng số tiền | ● nguyên tử | ◐ đúng khi Saga kết thúc; khách hàng thấy bút toán hoàn | ● khoản giữ chặn chi vượt, không có bút toán hoàn |
| Khi kết quả chưa rõ | Bên tham gia không tự quyết được | ◐ không được hoàn, phải chờ | ● giữ nguyên khoản giữ |
| Đòi hỏi ở ngân hàng | Cho trung tâm điều phối giao dịch trên CSDL ngân hàng | Bút toán hoàn | Chức năng giữ tiền |
| Giữ khóa qua mạng | Có | Không | Không |

**Chọn Saga giữ tiền trước.** Cam kết hai pha buộc ngân hàng giao quyền điều phối giao dịch trên sổ của mình cho trung tâm. Ngân hàng đã báo sẵn sàng cũng phải giữ khóa khi bên kia mất kết nối, trái với TĐ1 và TĐ3. Biến thể giữ tiền trước khớp với quyết định Q02 và tránh phát sinh bút toán hoàn khi lệnh bị từ chối. Bảng 3.6 liệt kê các bước của Saga cho lệnh của Đạt.

*Bảng 3.6. Các bước Saga của lệnh 500.000 đồng từ Đạt đến Hiếu*

| Bước | Site | Giao dịch cục bộ | Khi thất bại hoặc chưa rõ |
| --- | --- | --- | --- |
| T1 | Ngân hàng A | Kiểm tra số dư, giữ 500.000 đồng, lưu lệnh cùng mã thông điệp, mã giao dịch và khóa chống trùng | Chưa có biên nhận: giữ tiền, gửi lại cùng nội dung |
| T2 | Trung tâm (cổng vào) | Ghi biên nhận, bằng chứng chữ ký, mã chống phát lại và việc cần bàn giao | Lỗi trước khi ghi xong: không có gì được ghi, A gửi lại |
| T3 | Trung tâm (chuyển mạch) | Ghi lệnh ở trạng thái đang xử lý với mã lệnh cố định, trước khi gọi B | A hoặc B không còn hoạt động: từ chối cuối cùng |
| T4 | Ngân hàng B | Ghi có cho Hiếu và ghi bản ghi tiền đến, chống trùng theo mã lệnh | Hết thời gian chờ: trung tâm ghi chưa rõ, thử lại cùng mã lệnh |
| T5 | Trung tâm (chuyển mạch) | Ghi kết quả chấp nhận hoặc từ chối kèm bằng chứng; cấp số thứ tự nếu chấp nhận | Lỗi bàn giao hết lượt: người vận hành đối soát rồi đưa lại hàng đợi |
| T6 / C1 | Ngân hàng A | Chấp nhận: ghi nợ và xóa khoản giữ. Từ chối: giải phóng khoản giữ (bước bù C1) | Chưa rõ: giữ nguyên, tra cứu lại |

Saga trong đề tài không có bước bù sau khi lệnh đã được chấp nhận, vì tra soát và hoàn trả nằm ngoài phạm vi (Q12). Trung tâm điều phối chặng từ biên nhận đến B. Ngân hàng A tự kết thúc Saga bằng cách tra cứu trạng thái. Hệ thống không cần thêm bộ điều phối quy trình riêng.

### 3.4.2. Chống trùng và chống phát lại

Lệnh có thể bị gửi lại vì mất phản hồi, bị gửi đồng thời từ nhiều luồng hoặc bị bên thứ ba phát lại. Ba tình huống này cần ba cơ chế khác nhau (Bảng 3.7).

*Bảng 3.7. So sánh phương án chống trùng và chống phát lại*

| Phương án | Gửi lại hợp lệ nhận lại kết quả cũ | Chặn lệnh trùng khi đổi khóa hoặc khóa hết hạn | Chặn phát lại thông điệp đã ký | Ghi chú |
| --- | --- | --- | --- | --- |
| Chỉ dùng mã nghiệp vụ (mã thông điệp, mã giao dịch) | ◐ nhận lỗi trùng thay vì kết quả cũ | ● | ◐ không áp dụng được cho yêu cầu chỉ đọc | Không phân biệt gửi lại với lệnh trùng |
| Chỉ dùng khóa chống trùng của yêu cầu [7] | ● | ○ khóa mới tạo lệnh thứ hai | ○ | Khóa chỉ lưu có thời hạn |
| Chỉ kiểm tra thời điểm ký | ○ | ○ | ◐ vẫn phát lại được trong khoảng cho phép | — |
| Hai lớp chống trùng, kèm mã chống phát lại và khoảng thời gian (chọn) | ● | ● | ● | Mỗi cơ chế một nhiệm vụ |

**Chọn hai lớp chống trùng kèm mã chống phát lại.** Khóa chống trùng của yêu cầu được lưu 7 ngày, cho phép gửi lại cùng một thao tác và nhận lại đúng kết quả. Mã nghiệp vụ không hết hạn và chặn lệnh trùng kể cả khi bên gọi dùng khóa mới. Mã chống phát lại (nonce) chỉ dùng một lần, kèm thời điểm ký lệch không quá 5 phút. Khi gửi lại, ngân hàng giữ nguyên nội dung và khóa chống trùng nhưng ký lại với nonce mới. Hệ thống không cam kết mỗi thông điệp chỉ được truyền một lần. Hệ thống chỉ bảo đảm tác động lên tiền xảy ra một lần, nhờ bên nhận chống trùng bền vững. Chi tiết của hai lớp được trình bày ở mục 4.3.1.

### 3.4.3. Bàn giao tin cậy giữa cổng vào và chuyển mạch

Cổng vào và chuyển mạch là hai dịch vụ, không có giao dịch chung. Lệnh đã có biên nhận không được mất khi chuyển mạch ngừng (YC5).

*Bảng 3.8. So sánh phương án bàn giao lệnh*

| Phương án | Lệnh có biên nhận khi chuyển mạch ngừng | Nhiều tiến trình cùng xử lý | Thành phần thêm |
| --- | --- | --- | --- |
| Cổng vào gọi chuyển mạch ngay trong yêu cầu nhận lệnh | ○ phải trả lỗi dù đã ghi biên nhận; thời gian phản hồi phụ thuộc B | — | Không |
| Ghi CSDL rồi đẩy lên hàng đợi thông điệp (ghi kép) | ◐ tiến trình dừng giữa hai bước thì mất việc hoặc lệch dữ liệu | Theo cơ chế xác nhận của hàng đợi | Hệ thống hàng đợi |
| Hộp thư đi trong cùng giao dịch, tiến trình bàn giao nhận việc có thời hạn (chọn) [8] | ● việc nằm trong CSDL cùng biên nhận | ● khóa dòng bỏ qua dòng đang bị khóa [9], token rào chắn [10] | Tiến trình nền, không thêm hạ tầng |

**Chọn hộp thư đi.** Ngay cả khi dùng hàng đợi thông điệp, vẫn cần hộp thư đi để tránh ghi kép. Vì vậy hàng đợi riêng chỉ làm tăng số thành phần phải vận hành. Các tham số được chọn như sau.

- **Thời hạn giữ việc 120 giây**, dài hơn nhiều so với thời gian chờ ngân hàng nhận 5 giây. Tiến trình đang chạy có đủ thời gian hoàn tất. Tiến trình chết thì việc được nhận lại sau khi hết hạn.
- **Thử lại với độ trễ min(2<sup>n</sup>, 300) giây** (n là số lần đã thử), tối đa 8 lần. Cách này tránh dồn yêu cầu vào ngân hàng nhận đang gặp sự cố.
- **Hết lượt thì chuyển sang lỗi bàn giao, không coi là bị từ chối.** Lỗi bàn giao không chứng minh B chưa ghi có (Bảng 2.7). Người vận hành đối soát rồi đưa việc trở lại hàng đợi với cùng mã lệnh.

### 3.4.4. Gom giao dịch vào kỳ và quyết toán

*Bảng 3.9. Phương án cho bù trừ và quyết toán*

| Vấn đề | Các phương án | Lựa chọn | Lý do |
| --- | --- | --- | --- |
| Xác định tập giao dịch của kỳ | Theo thời điểm chấp nhận; đánh dấu “đã bù trừ” trên dữ liệu chuyển mạch; số thứ tự tăng liên tục cấp lúc chấp nhận | Số thứ tự liên tục; điểm chốt là số lớn nhất tại lần đọc đầu | Thứ tự thời điểm có thể khác thứ tự xác nhận giao dịch, nên lệnh xác nhận muộn mang thời điểm sớm có thể bị bỏ sót. Đánh dấu buộc bù trừ ghi vào dữ liệu của dịch vụ khác. Số liên tục cho phép phát hiện thiếu giao dịch |
| Đưa giao dịch sang bù trừ | Chuyển mạch đẩy sự kiện; bù trừ kéo theo con trỏ; đọc chung bảng | Kéo theo con trỏ (Bảng 2.9) | Bù trừ tự chủ nhịp đọc; dừng giữa chừng không mất gì; không đọc chéo dữ liệu dịch vụ khác |
| Chống tạo hai kỳ cho một phiên | Bầu một bản dẫn chạy chốt kỳ; mã yêu cầu duy nhất | Mã yêu cầu là khóa chống trùng; tiến trình tự động suy mã từ khung thời gian của phiên | Nhiều bản sao chỉ tạo tối đa một kỳ mỗi phiên, không cần cơ chế bầu chọn |
| Thứ tự quyết toán | Tùy ý; theo thứ tự chốt (FIFO) | FIFO (Bảng 2.10) | Vị thế kỳ sau tính trên giả định kỳ trước đã hoàn tất |
| Nhiều bên cùng quyết toán một kỳ | Khóa phân tán ngoài CSDL; khóa ghi trong CSDL kèm kiểm tra trạng thái kỳ | Khóa ghi trong CSDL, kiểm tra trạng thái kỳ trong cùng giao dịch | Khóa và dữ liệu ở cùng một nơi, không có khoảng hở giữa lấy khóa và ghi sổ; không thêm thành phần |
| Kỳ thiếu nguồn | Ghi một phần; từ chối cả kỳ không lưu vết; từ chối cả kỳ và lưu lần thử | Từ chối cả kỳ, lưu lần thử kèm số thiếu | Không ghi sổ một phần; người vận hành biết lý do kỳ còn chờ (YC11) |

### 3.4.5. Xác thực và phân quyền liên site

Bảng 2.5 đã chốt ở mức nghiệp vụ: xác thực bằng chữ ký số, trung tâm sinh và giao khóa một lần, tra cứu tư cách ở mỗi yêu cầu. Bảng 3.10 so sánh các phương án xác thực ở mức kỹ thuật.

*Bảng 3.10. So sánh phương án xác thực ngân hàng gửi*

| Tiêu chí | Khóa truy cập dùng chung | TLS hai chiều (mTLS) | Chữ ký số trên từng thông điệp (chọn) |
| --- | --- | --- | --- |
| Xác định bên gửi | ◐ ai biết khóa cũng giả mạo được | ● theo chứng thư của kênh | ● theo khóa công khai của thành viên |
| Toàn vẹn sau bộ cân bằng tải | ○ | ◐ chỉ bảo vệ trên kênh, hết tác dụng tại điểm kết thúc TLS | ● gắn với nguyên văn nội dung, kiểm tra lại được |
| Bằng chứng lưu cùng biên nhận | ○ | ○ | ● |
| Chống phát lại | ○ | ◐ trong phạm vi một phiên kết nối | ● kết hợp mã chống phát lại |
| Hạ tầng cần thêm | Không | Tổ chức cấp chứng thư, cấp và thu hồi chứng thư | Cặp khóa; nơi tra khóa công khai |

**Chọn chữ ký số trên từng thông điệp.** Chữ ký được kiểm tra tại cổng vào, sau nginx, và được lưu làm bằng chứng của biên nhận. TLS và mTLS bảo vệ kênh truyền, bổ sung cho chữ ký chứ không thay thế. Hai cơ chế này là **dự kiến**, môi trường thực nghiệm dùng HTTP. Bên trong trung tâm, mỗi cặp dịch vụ dùng một khóa riêng. Các khóa tra cứu chỉ có quyền đọc, nên không dịch vụ nào ngoài dịch vụ thành viên giữ khóa quản trị. Phiên cổng thành viên, chữ ký ngân hàng và phiên vận hành tách biệt theo Bảng 2.3.

### 3.4.6. Tổ chức dữ liệu tại trung tâm

Trong trung tâm, mỗi dịch vụ chạy nhiều bản sao (YC10). Cần chọn cách đặt dữ liệu cho các bản sao này. Mục 1.2 đã nêu lựa chọn dùng chung một CSDL. Bảng 3.11 so sánh lựa chọn này với hai phương án khác.

*Bảng 3.11. So sánh cách tổ chức dữ liệu tại trung tâm*

| Tiêu chí | Mỗi bản sao ứng dụng một CSDL, đồng bộ hai chiều | Mỗi dịch vụ một CSDL riêng | Một CSDL logic dùng chung, chỉ bản chính nhận ghi (chọn) |
| --- | --- | --- | --- |
| Chống trùng mã thông điệp và nonce giữa các bản sao | ○ hai bản cùng thấy “chưa có” | ● | ● |
| Biên nhận, việc bàn giao, khóa chống trùng trong một giao dịch | ○ | ● cùng dịch vụ cổng vào | ● |
| Số thứ tự bù trừ liên tục, khóa dòng, khóa tư vấn | ○ chỉ có hiệu lực trong một máy chủ CSDL | ● | ● |
| Ranh giới giữa các dịch vụ | — | ● CSDL cưỡng chế | ◐ theo quy ước: mỗi nhóm bảng thuộc một dịch vụ, đọc chéo qua HTTP |
| Số cụm CSDL cần sẵn sàng cao | Mỗi bản sao một cụm | Bốn cụm | Một cụm |
| Thay đổi lược đồ | Phức tạp | Bốn lịch sử độc lập | Một lịch sử chung, cần phối hợp giữa các dịch vụ |

**Chọn một CSDL logic dùng chung.** Các bất biến chống trùng và số thứ tự chỉ cần một nơi ghi duy nhất (Bảng 4.4). Phương án mỗi dịch vụ một CSDL cũng giữ được các bất biến này, nhưng cần vận hành bốn cụm sẵn sàng cao trên một máy thực nghiệm. Ranh giới dịch vụ được giữ bằng quy ước. Mỗi dịch vụ chỉ ghi bảng của mình, đọc dữ liệu dịch vụ khác qua HTTP và không dùng giao dịch CSDL chung giữa các dịch vụ. Nhờ vậy, sau này có thể tách CSDL theo dịch vụ mà không phải đổi luồng nghiệp vụ.

### 3.4.7. Kiểm soát hạn mức và tần suất khi nhiều bản sao

Đề tài bổ sung một kiểm soát giao dịch bất thường ở mức mô phỏng (YC12). Quy tắc thứ nhất giới hạn số tiền của mỗi lệnh. Quy tắc thứ hai giới hạn số lệnh của một tài khoản gửi trong một cửa sổ thời gian trượt, tính theo ngân hàng gửi kết hợp tài khoản gửi. Lệnh vi phạm phải bị chặn trước khi B ghi có. Quy tắc số tiền chỉ cần nội dung của chính lệnh. Quy tắc tần suất khó hơn vì nhiều bản sao chuyển mạch và nhiều tiến trình bàn giao có thể cùng xử lý các lệnh của Đạt.

*Bảng 3.12. So sánh cách kiểm soát tần suất theo tài khoản gửi*

| Tiêu chí | Ngân hàng gửi tự kiểm tra | Mỗi bản sao chuyển mạch tự đếm trong bộ nhớ | Đếm trên CSDL dùng chung, khóa theo tài khoản gửi (chọn) |
| --- | --- | --- | --- |
| Trung tâm áp một chính sách chung | ○ mỗi ngân hàng một cách làm | ● | ● |
| Không vượt ngưỡng khi xử lý đồng thời | ◐ tùy ngân hàng | ○ mỗi bản sao cho qua đủ ngưỡng, tổng có thể gấp nhiều lần | ● đếm và ghi lệnh trong cùng một giao dịch, giữ khóa tới khi xác nhận |
| Gửi lại không chiếm thêm lượt | ◐ tùy ngân hàng | ○ bản sao khác không biết lần gửi trước | ● kiểm tra lệnh trùng trước khi đếm |
| Kết quả còn sau khi bản sao khởi động lại | Tùy ngân hàng | ○ mất bộ đếm | ● bộ đếm suy từ các lệnh đã ghi |
| Thành phần thêm | Không | Không | Không, dùng khóa tư vấn của PostgreSQL |

**Chọn đếm trên CSDL dùng chung tại chuyển mạch.** Trung tâm loại lệnh trùng trước, nên lần gửi lại nhận lại kết quả cũ và không được đếm. Sau đó, trong cùng giao dịch tạo lệnh chuyển mạch, trung tâm kiểm tra số tiền, lấy khóa tư vấn theo ngân hàng gửi và tài khoản gửi [11], đếm các lệnh đã được cho qua trong cửa sổ rồi mới ghi lệnh mới. Khóa được giữ tới khi giao dịch xác nhận, nên hai bản sao xử lý cùng một tài khoản phải lần lượt đếm và ghi. Khóa không được giữ trong lúc gọi B. Lệnh đang xử lý, chưa rõ kết quả, đã chấp nhận, hoặc đã tới B rồi bị B từ chối đều chiếm lượt. Lệnh bị chặn ngay tại trung tâm không chiếm lượt. Lệnh vượt ngưỡng bị từ chối cuối cùng, kèm lý do, và không được gửi sang B.

Cái giá là thêm một khóa và một truy vấn đếm trên đường xử lý lệnh. Mọi bản sao phải dùng cùng chính sách. Hai quy tắc mặc định tắt và được bật riêng. Đây là quy tắc ngưỡng của mô hình, không phải hệ thống phòng, chống rửa tiền (AML) hay sàng lọc theo quy định pháp lý.

### 3.4.8. Các điểm phân tán phụ trợ

*Bảng 3.13. Phương án cho các điểm phụ trợ*

| Điểm | Các phương án | Lựa chọn | Lý do |
| --- | --- | --- | --- |
| Ngân hàng gửi biết kết quả | Trung tâm gọi lại ngân hàng gửi; ngân hàng gửi tự tra cứu | A tự tra cứu bằng yêu cầu có chữ ký, mặc định 3 giây một lần (Bảng 2.7) | Trung tâm không cần gọi vào A. Sau sự cố, A chỉ cần tra cứu lại. Cái giá là độ trễ và tải tra cứu |
| Danh bạ ngân hàng tại ngân hàng thành viên | Hỏi trung tâm mỗi lệnh; bản sao đồng bộ định kỳ | Đồng bộ 5 phút một lần, 10 giây khi lỗi | Danh bạ ít thay đổi; cổng vào vẫn kiểm tra ngân hàng nhận khi nhận lệnh (Bảng 1.6) |
| Tư cách ngân hàng gửi tại cổng vào | Lưu đệm có thời hạn; tra cứu mỗi yêu cầu | Tra cứu mỗi yêu cầu, không lưu đệm | Đình chỉ có hiệu lực ngay. Cái giá là phụ thuộc trực tiếp vào dịch vụ thành viên |
| Chờ ngân hàng nhận | Chờ lâu; chờ ngắn và coi hết hạn là chưa rõ | 5 giây, hết hạn thì ghi chưa rõ | Không giữ luồng xử lý lâu; kết luận an toàn (Q05) |
| Sinh mã định danh | Bộ đếm tập trung; mã ngẫu nhiên tại nơi tạo | UUID ngẫu nhiên tại nơi tạo; UUID suy ra từ tên cho khóa phải giống nhau qua các lần gửi [12]; chỉ số thứ tự bù trừ cấp tập trung | Không cần phối hợp giữa các site; gửi lại tự sinh đúng khóa cũ |
| Thời gian và ngày làm việc | Theo đồng hồ từng máy; do hệ thống gán | Kiểm tra độ lệch thời điểm ký ±5 phút; ngày làm việc UTC+7 và số phiên do dịch vụ bù trừ gán; thứ tự dựa vào số thứ tự | Đồng hồ lệch không làm thay đổi thứ tự giao dịch hay thứ tự kỳ (Q08) |
| Kiểm tra sẵn sàng của bản sao | Kiểm tra cả các dịch vụ phụ thuộc; chỉ kiểm tra chính dịch vụ | Chỉ kiểm tra chính dịch vụ; kiểm tra sâu tách riêng cho giám sát | Sự cố CSDL hoặc dịch vụ phía sau không kéo mọi bản sao ra khỏi bộ cân bằng tải cùng lúc |

## 3.5. Lựa chọn công nghệ cho phần phân tán

Công nghệ được chọn phải đáp ứng các cơ chế ở mục 3.3 và 3.4, là phần mềm mã nguồn mở và chạy được trên một máy thực nghiệm. Nhóm chỉ thêm thành phần hạ tầng khi các thành phần đã có không đáp ứng được cơ chế cần thiết.

### 3.5.1. Giao tiếp giữa các site và giữa các dịch vụ

*Bảng 3.14. So sánh công nghệ giao tiếp*

| Tiêu chí | HTTP đồng bộ, thông điệp có chữ ký (chọn) | RabbitMQ | Apache Kafka | gRPC |
| --- | --- | --- | --- | --- |
| Mô hình | Hỏi – đáp | Hàng đợi, định tuyến thông điệp | Nhật ký phân vùng | Gọi hàm từ xa trên HTTP/2 |
| Tra cứu tài khoản, ghi có cần trả lời ngay | ● | ◐ phải dựng hỏi – đáp trên hàng đợi | ◐ như RabbitMQ | ● |
| Giữ việc khi bên nhận ngừng | ◐ nhờ hộp thư đi trong PostgreSQL | ● hàng đợi bền | ● lưu theo thời gian | ○ tự làm |
| Đọc lại theo thứ tự | ◐ nhờ số thứ tự và con trỏ | ○ | ● theo vị trí trong nhật ký | ○ |
| Ghi nguyên tử cùng dữ liệu nghiệp vụ | ● cùng giao dịch CSDL | ○ vẫn cần hộp thư đi | ○ vẫn cần hộp thư đi | — |
| Ký nguyên văn thông điệp, đi qua nginx | ● | ◐ | ◐ | ◐ cần định nghĩa giao diện riêng |
| Thành phần thêm | Không | Một máy chủ trung gian | Cụm máy chủ trung gian | Thư viện, định nghĩa giao diện |

**Chọn HTTP.** Phần lớn tương tác giữa các site là hỏi – đáp. Độ bền đã được hộp thư đi trong PostgreSQL bảo đảm, và hộp thư đi vẫn cần thiết ngay cả khi có máy chủ trung gian. Bù trừ cần đọc theo thứ tự, việc này đã có số thứ tự liên tục đáp ứng. Cái giá là ngân hàng gửi phải tự tra cứu kết quả. Chuyển mạch gọi ngân hàng nhận đồng bộ, nên ngân hàng nhận chậm sẽ giữ luồng xử lý của trung tâm. Máy chủ trung gian thông điệp là hướng mở rộng khi cần phát một sự kiện tới nhiều bên.

### 3.5.2. Chuẩn thông điệp chuyển tiền

*Bảng 3.15. So sánh chuẩn thông điệp*

| Tiêu chí | ISO 20022 pacs.008.001.08, XML (chọn) | ISO 8583 | JSON tự định nghĩa |
| --- | --- | --- | --- |
| Ngữ nghĩa chuyển tiền khách hàng giữa các định chế | ● | ◐ nguồn gốc từ giao dịch thẻ | ◐ tự định nghĩa |
| Mã đối chiếu xuyên suốt (mã thông điệp, UETR) | ● có sẵn trong thông điệp | ◐ | Tự đặt |
| Kiểm tra cấu trúc bằng lược đồ | ● lược đồ XML công bố | ○ cần đặc tả riêng của mạng | ◐ tự viết lược đồ |
| Mở rộng sang báo trạng thái, hoàn trả, thu hồi | ● có thông điệp tương ứng trong cùng danh mục | ◐ | ○ |
| Kích thước, chi phí phân tích | ◐ XML dài | ● gọn | ● gọn |

**Chọn pacs.008.001.08** [4] (Q01). Thông điệp có sẵn các trường người chuyển, người nhận, ngân hàng phục vụ, số tiền và mã đối chiếu mà bốn luồng cần. Lược đồ công bố cho phép từ chối thông điệp sai cấu trúc trước khi xử lý nghiệp vụ. Giới hạn: chỉ hỗ trợ một phiên bản, mỗi thông điệp một giao dịch. Kết quả tra cứu trạng thái trả về dạng JSON, chưa dùng thông điệp báo trạng thái theo chuẩn. Cách ký là quy ước riêng của đề tài.

### 3.5.3. Cơ sở dữ liệu và nhân bản tại trung tâm

Hệ thống dùng PostgreSQL cho CSDL trung tâm và CSDL riêng của từng ngân hàng. Giai đoạn đầu dùng SQLite, nhưng SQLite ghi vào một tệp trên một máy, không phục vụ được nhiều bản sao dịch vụ và không có nhân bản. PostgreSQL có sẵn các cơ chế mà mục 3.4 cần: khóa tư vấn trong phạm vi giao dịch [11], khóa dòng bỏ qua dòng đang bị khóa [9] và nhân bản đồng bộ theo số đông [13]. Bảng 3.16 so sánh cách nhân bản và chuyển đổi dự phòng.

*Bảng 3.16. So sánh cách nhân bản và chuyển đổi dự phòng CSDL trung tâm*

| Tiêu chí | Nhân bản bất đồng bộ, chuyển đổi thủ công | CloudNativePG, đồng bộ theo số đông 1 trong 2 bản dự phòng (chọn) | Patroni và kho cấu hình phân tán [14] |
| --- | --- | --- | --- |
| Giữ giao dịch đã xác nhận khi bản chính hỏng | ◐ có thể mất phần chưa gửi | ● chỉ xác nhận khi một bản dự phòng đã ghi bền [15] | ● khi bật đồng bộ |
| Tự chuyển đổi | ○ cần người vận hành | ● operator chỉ thăng cấp bản dự phòng có đủ giao dịch đã xác nhận [16] | ● |
| Chống hai bản chính cùng ghi | Theo thủ tục | ● thời hạn vai trò bản chính; bản cũ được tua lại thành bản dự phòng | ● khóa bản dẫn trong kho cấu hình |
| Hỏng một bản dự phòng | Không ảnh hưởng | Vẫn ghi được | Tùy cấu hình |
| Tích hợp Kubernetes | ○ | ● tài nguyên riêng, địa chỉ ghi luôn trỏ tới bản chính hiện tại | ◐ cần etcd, Consul, ZooKeeper hoặc dùng Kubernetes làm kho |
| Thành phần thêm | Không | Operator (2 bản) | Tác tử Patroni trên mỗi máy CSDL và kho cấu hình |

**Chọn CloudNativePG với đồng bộ theo số đông.** Biên nhận đã trả cho ngân hàng không bị mất khi bản chính hỏng (YC9). Ứng dụng không cần biết bản chính đang ở đâu. Cái giá: mỗi lần xác nhận giao dịch phải chờ thêm một vòng ghi bền. Nếu cả hai bản dự phòng cùng hỏng, thao tác ghi bị chặn. Trên k3s một node, ba bản CSDL nằm chung một máy nên cơ chế không bảo vệ khi mất cả máy (Q11). Sao lưu và khôi phục về thời điểm bất kỳ là **dự kiến**.

### 3.5.4. Điều phối, cân bằng tải và tự co giãn

*Bảng 3.17. Lựa chọn nền chạy, cân bằng tải và tự co giãn*

| Nhóm | Các lựa chọn | Chọn | Lý do |
| --- | --- | --- | --- |
| Nền chạy trung tâm | Docker Compose; kind nhiều node; k3s một node | k3s một node. Docker Compose giữ cho phát triển, kind dùng để thử mất node | Có tự khởi động lại, cập nhật cuốn chiếu, tự co giãn; k3s gọn, có sẵn bộ đo tài nguyên. Cái giá: mất máy là dừng cả trung tâm |
| Cân bằng tải tầng ứng dụng | ingress-nginx; Traefik có sẵn trong k3s; nginx tự cấu hình | nginx tự cấu hình | ingress-nginx ngừng bảo trì từ tháng 3/2026 [17]. Tự cấu hình kiểm soát được việc chia tải theo pod, chặn API nội bộ, giới hạn tốc độ theo ngân hàng và chỉ chuyển sang pod khác khi yêu cầu chưa được gửi đi. Traefik được tắt vì đã có nginx |
| Co giãn dịch vụ HTTP | Số bản cố định; HPA theo CPU [18] | HPA, ngưỡng CPU 70% | Dịch vụ xử lý đồng bộ, CPU phản ánh tải |
| Co giãn tiến trình bàn giao | HPA theo CPU; KEDA theo số việc chờ [19] | KEDA, 20 việc đến hạn mỗi bản | Tiến trình chủ yếu chờ mạng, CPU không phản ánh độ dài hàng đợi |
| Nhiều bản tiến trình chốt kỳ | Bầu bản dẫn; mã yêu cầu theo phiên | Mã yêu cầu theo phiên | Không thêm cơ chế bầu chọn (mục 3.4.4) |
| Ngân hàng thành viên | Chạy trong cụm trung tâm; bản triển khai Docker riêng | Bản triển khai Docker riêng, mạng riêng, CSDL riêng | Mô phỏng tổ chức độc lập kết nối qua mạng ngoài |

### 3.5.5. Chữ ký số và bảo vệ khóa

*Bảng 3.18. So sánh thuật toán ký thông điệp*

| Tiêu chí | Ed25519 (chọn) [20] | ECDSA P-256 | RSA 2048 bit | HMAC khóa chung |
| --- | --- | --- | --- | --- |
| Bên kiểm tra có thể tạo chữ ký thay | Không | Không | Không | Có, trung tâm giữ cùng khóa |
| Phụ thuộc số ngẫu nhiên khi ký | Không, ký tất định | Có, lộ khóa nếu số ngẫu nhiên lặp lại | Tùy lược đồ đệm | Không |
| Kích thước chữ ký | 64 byte | Khoảng 64–72 byte | 256 byte | 32 byte |
| Làm bằng chứng nguồn gửi | ● | ● | ● | ○ |

**Chọn Ed25519.** Ed25519 cho chữ ký ngắn, ký tất định và không phụ thuộc chất lượng nguồn số ngẫu nhiên khi ký. HMAC bị loại vì trung tâm cũng giữ khóa, nên chữ ký không chứng minh được ngân hàng là bên lập lệnh.

Khóa riêng do trung tâm sinh phải được mã hóa trong thời gian chờ giao (Bảng 2.5). Bảng 3.19 so sánh cách bảo vệ khóa này.

*Bảng 3.19. So sánh cách bảo vệ khóa riêng chờ giao*

| Tiêu chí | Mã hóa AES-GCM bằng khóa trong cấu hình | OpenBao Transit tự vận hành [21] | Dịch vụ quản lý khóa (KMS) đám mây | Mô-đun bảo mật phần cứng (HSM), ký không xuất khóa |
| --- | --- | --- | --- | --- |
| Ứng dụng giữ khóa mở được mọi bản mã | Có | Không, chỉ có quyền gọi mã hóa, giải mã | Không | Không |
| Nhật ký truy cập, phiên bản khóa | Tự làm | Có | Có | Có |
| Chạy cục bộ, không phí | ● | ● | ○ cần tài khoản, mạng ngoài, phí | ○ cần thiết bị |
| Vận hành thêm | Không | Khởi tạo, mở khóa kho, cấp quyền, sao lưu, TLS | Tài khoản và phân quyền | Thiết bị; đổi giao khóa thành ký từ xa |
| Trạng thái trong đề tài | Đang dùng trên Docker và k3s | Đã cài đặt và thử trong môi trường quản lý khóa cục bộ riêng | Không chọn | Không chọn, trái yêu cầu giao khóa một lần |

**Chọn OpenBao Transit làm hướng quản lý khóa tập trung.** Ứng dụng không giữ khóa mở được mọi bản mã, và mọi lần giải mã đều có nhật ký. Cụm thực nghiệm vẫn dùng AES-GCM tương thích. Nếu không cấu hình cách mã hóa nào, dịch vụ thành viên mặc định từ chối phê duyệt hồ sơ. Khi kho khóa gặp lỗi, dịch vụ cũng không tự chuyển sang cách khác. Không phương án nào ở đây là HSM phần cứng.

### 3.5.6. Tổng hợp

*Bảng 3.20. Công nghệ chốt cho các cơ chế phân tán*

| Cơ chế phân tán | Công nghệ | Đặt tại | Trạng thái |
| --- | --- | --- | --- |
| Giao tiếp liên site và giữa dịch vụ | HTTP; ISO 20022 pacs.008.001.08 (XML) cho lệnh; JSON cho tra cứu | Ngân hàng ↔ trung tâm; trong trung tâm | Đã triển khai; TLS, mTLS dự kiến |
| Xác thực, toàn vẹn, chống phát lại | Ed25519 trên nội dung ký gồm giá trị băm SHA-256 của thông điệp, nonce, thời điểm, khóa chống trùng | Ngân hàng ký, cổng vào kiểm tra | Đã triển khai |
| Xác thực giữa dịch vụ | Khóa riêng cho từng cặp; khóa tra cứu chỉ đọc | Trung tâm | Đã triển khai |
| Chống trùng | Khóa chống trùng của yêu cầu (UUID, lưu 7 ngày); mã nghiệp vụ; ràng buộc duy nhất của PostgreSQL | Mọi API ghi; điểm nhận ghi có của ngân hàng | Đã triển khai |
| Giao dịch liên ngân hàng | Saga giữ tiền trước, phối hợp qua HTTP, không có bộ điều phối riêng | A, trung tâm, B | Đã triển khai |
| Bàn giao tin cậy | Hộp thư đi trong PostgreSQL; tiến trình bàn giao; khóa dòng bỏ qua dòng đang khóa; token rào chắn | Trung tâm | Đã triển khai |
| Bù trừ | Kéo danh sách giao dịch theo số thứ tự qua HTTP | Trung tâm | Đã triển khai; chốt tự động tùy chọn |
| Quyết toán | Khóa tư vấn PostgreSQL; FIFO; lịch sử lần thử | Trung tâm, thay cho NHNN | Đã triển khai; quyết toán tự động tùy chọn |
| Kiểm soát hạn mức và tần suất | Đếm trên PostgreSQL dùng chung; khóa tư vấn theo ngân hàng gửi và tài khoản gửi | Trung tâm (chuyển mạch) | Đã triển khai; mặc định tắt |
| CSDL trung tâm | PostgreSQL 18; CloudNativePG 1.30.3; 1 bản chính, 2 bản dự phòng, đồng bộ theo số đông | Trung tâm | Đã triển khai; sao lưu dự kiến |
| CSDL ngân hàng | PostgreSQL 18 riêng cho từng ngân hàng | Mỗi ngân hàng | Đã triển khai |
| Điều phối, cân bằng tải, co giãn | k3s một node; nginx 1.28; HPA; KEDA 2.21.1 | Trung tâm | Đã triển khai |
| Bảo vệ khóa riêng chờ giao | AES-GCM trên cụm thực nghiệm; OpenBao Transit trong môi trường riêng | Trung tâm | Đã triển khai; gắn OpenBao vào cụm dự kiến |
| Khung ứng dụng | Python 3.12, FastAPI, Uvicorn, SQLAlchemy, psycopg, httpx; Next.js cho cổng thành viên và vận hành; React, Vite cho giao diện ngân hàng | Mọi site | Đã triển khai |
| Triển khai ngân hàng | Docker Compose, mỗi ngân hàng một bản triển khai và mạng riêng | Máy thực nghiệm | Đã triển khai |

Phần 4 mô tả chi tiết thiết kế của giải pháp đã chọn: kiến trúc, phân bổ dữ liệu, cơ chế chống trùng và giao nhận, bốn luồng, chuyển đổi dự phòng, bảo mật và triển khai. Kết quả kiểm chứng các lựa chọn trên được trình bày ở Phần 5.
