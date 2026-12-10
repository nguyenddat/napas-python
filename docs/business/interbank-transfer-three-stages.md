# Ba bước trong bài toán chuyển tiền liên ngân hàng

Tài liệu phân tích theo nghiệp vụ, chưa đề cập cách chia service, mã nguồn hay lựa chọn công nghệ. Phạm vi là chuyển tiền giữa khách hàng tại các ngân hàng khác nhau, qua một hệ thống chuyển mạch và bù trừ.

Ở mức tổng thể, bài toán gồm ba nhóm chức năng:

1. Tiếp nhận, xác thực thành viên và xử lý chuyển mạch giao dịch.
2. Bù trừ để xác định nghĩa vụ thanh toán giữa các ngân hàng.
3. Quyết toán để hoàn thành các nghĩa vụ đó.

Đây là cách phân chia trách nhiệm nghiệp vụ. Không mặc định mỗi giao dịch đều phải đợi hết một kỳ bù trừ mới được xử lý hoặc khách hàng mới được nhận tiền.

## 1. Phân biệt giao dịch khách hàng và nghĩa vụ liên ngân hàng

Một lần khách hàng chuyển tiền là một giao dịch (transaction). Trong giao dịch đó, cần phân biệt hai lớp:

| Lớp nghiệp vụ | Nội dung được ghi nhận | Bên chịu trách nhiệm chính |
| --- | --- | --- |
| Tài khoản khách hàng | Số tiền ghi nợ người gửi, ghi có người nhận và lịch sử giao dịch của từng người | Ngân hàng quản lý tài khoản tương ứng |
| Nghĩa vụ liên ngân hàng | Ngân hàng nào phải trả hoặc được nhận bao nhiêu từ việc xử lý các giao dịch | Các thành viên và hệ thống chuyển mạch, bù trừ, quyết toán theo quy tắc tham gia |

Hệ thống chuyển mạch xác thực ngân hàng thành viên gửi yêu cầu. Việc xác thực khách hàng, kiểm tra quyền sử dụng tài khoản và số dư khách hàng thuộc trách nhiệm của ngân hàng quản lý tài khoản theo quy trình áp dụng.

### Ví dụ xuyên suốt

An có tài khoản tại ngân hàng A, Bình có tài khoản tại ngân hàng B. Ban đầu An có 200 triệu đồng, Bình có 50 triệu đồng.

| Giao dịch | Nội dung | Số dư An sau giao dịch | Số dư Bình sau giao dịch | Nghĩa vụ liên ngân hàng phát sinh |
| --- | --- | ---: | ---: | --- |
| TX1 | An chuyển Bình 100 triệu | 100 triệu | 150 triệu | A phải trả B 100 triệu |
| TX2 | Bình chuyển An 70 triệu | 170 triệu | 80 triệu | B phải trả A 70 triệu |

Ví dụ giả định cả hai giao dịch thành công, cùng loại tiền và chưa xét phí.

An có hai lần thay đổi số dư: giảm 100 triệu rồi tăng 70 triệu. Bình cũng có hai lần thay đổi số dư theo chiều ngược lại. Các ngân hàng vẫn phải lưu riêng TX1 và TX2; thông báo giao dịch cho khách hàng phản ánh từng lần ghi nợ hoặc ghi có.

Bù trừ không thay hai giao dịch này bằng một giao dịch khách hàng trị giá 30 triệu. Con số 30 triệu chỉ là nghĩa vụ ròng giữa hai ngân hàng trong ví dụ.

## 2. Bước 1 — Tiếp nhận, xác thực thành viên và chuyển mạch

### Mục tiêu

Tiếp nhận một yêu cầu hợp lệ từ đúng ngân hàng thành viên, chuyển tới đúng ngân hàng đích và xác định kết quả xử lý của giao dịch.

### Các công việc nghiệp vụ

1. Ngân hàng gửi tiếp nhận lệnh của khách hàng, xác thực khách hàng và kiểm tra điều kiện chuyển tiền.
2. Hệ thống chuyển mạch xác thực ngân hàng gửi, kiểm tra tư cách thành viên và quyền sử dụng dịch vụ.
3. Kiểm tra thông tin lệnh: mã giao dịch, ngân hàng đích, tài khoản, số tiền, tiền tệ và các điều kiện nghiệp vụ liên quan.
4. Xác minh thông tin người thụ hưởng nếu dịch vụ có bước truy vấn này.
5. Định tuyến và chuyển thông điệp tới ngân hàng đích.
6. Nhận phản hồi, ghi nhận kết quả và trả thông tin cho ngân hàng gửi. Việc ghi nợ, ghi có hoặc giữ tiền thực hiện theo quy trình của các ngân hàng và quy tắc hệ thống.

### Kết quả đầu ra

- Trạng thái của từng giao dịch: được chấp nhận, bị từ chối hoặc chưa rõ kết quả.
- Chi tiết giao dịch phục vụ truy vấn, đối soát và tra soát.
- Giao dịch và nghĩa vụ đủ điều kiện để đưa vào bù trừ/quyết toán theo quy tắc hệ thống.

Trong ví dụ, TX1 và TX2 được xử lý riêng. Ngân hàng A vừa có giao dịch gửi đi, vừa có giao dịch nhận về; cả hai đều có thông điệp và lịch sử riêng.

### Tình huống cần phân biệt

- **Gửi lại yêu cầu:** một lệnh bị gửi lại do mất phản hồi không được trở thành hai lần chuyển tiền.
- **Hết thời gian chờ:** chưa nhận phản hồi không chứng minh ngân hàng đích chưa xử lý. Cần truy vấn, đối soát hoặc xử lý phản hồi muộn để xác định kết quả.
- **Thông báo thành công:** cần nêu rõ đó là thành công ở bước nào. Tiếp nhận được lệnh, ngân hàng đích chấp nhận và quyết toán hoàn tất là các mốc khác nhau.

## 3. Bước 2 — Bù trừ (clearing)

### Mục tiêu

Xác định nghĩa vụ phải trả và được nhận của từng ngân hàng từ tập giao dịch đủ điều kiện. Trong mô hình bù trừ ròng, các nghĩa vụ được tính ròng để giảm lượng tiền cần dùng cho quyết toán.

### Đầu vào và cách xử lý

Đầu vào là tập giao dịch đủ điều kiện thuộc phạm vi bù trừ đã xác định, chẳng hạn theo dịch vụ, tiền tệ và kỳ xử lý. Hệ thống kiểm tra tính đầy đủ, xử lý các điều chỉnh/hoàn trả liên quan theo quy tắc, rồi tính nghĩa vụ của từng thành viên.

Với TX1 và TX2:

```text
A phải trả B:       100 triệu
B phải trả A:        70 triệu
---------------------------------
Nghĩa vụ ròng: A phải trả B 30 triệu
```

Có thể biểu diễn vị thế ròng theo quy ước:

```text
Vị thế ròng = Tổng được nhận - Tổng phải trả

Ngân hàng A:  70 - 100 = -30 triệu → phải trả ròng 30 triệu
Ngân hàng B: 100 -  70 = +30 triệu → được nhận ròng 30 triệu
```

Khi xét đầy đủ các bên trong cùng phạm vi và cùng tiền tệ, tổng vị thế ròng phải bằng 0. Quy tắc về phí hoặc các nghĩa vụ bổ sung phải được xác định rõ để không làm sai phạm vi tính toán.

### “Kỳ bù trừ” có phải một transaction không?

Không. Một transaction là một lần chuyển tiền; một kỳ bù trừ xác định phạm vi tập hợp các giao dịch để tính nghĩa vụ. Một kỳ có thể chứa một hoặc nhiều giao dịch, thường là nhiều giao dịch trong mô hình xử lý theo lô.

Thời điểm chốt kỳ phụ thuộc quy tắc thiết kế và vận hành:

- **Theo lịch:** chốt vào các thời điểm định trước.
- **Theo ngưỡng:** chốt khi đạt số lượng hoặc giá trị giao dịch quy định.
- **Kết hợp:** sử dụng cả lịch và ngưỡng, với điều kiện kích hoạt được xác định trước.

Không mặc định kỳ luôn dài đúng một khoảng thời gian cố định. Các lựa chọn trên là mô hình phân tích, không phải xác nhận lịch bù trừ thực tế của NAPAS.

### Kết quả đầu ra

Kết quả bù trừ gồm chi tiết giao dịch thuộc kỳ, nghĩa vụ phải thu/phải trả và vị thế ròng của từng ngân hàng để đưa sang quyết toán.

**Đã tính ra A phải trả B 30 triệu chưa có nghĩa A đã thanh toán khoản đó.** TX1 và TX2 vẫn được giữ riêng để phục vụ lịch sử khách hàng, đối soát và tra soát.

## 4. Bước 3 — Quyết toán (settlement)

### Mục tiêu

Hoàn thành nghĩa vụ thanh toán giữa các ngân hàng bằng việc chuyển tiền trên tài khoản quyết toán theo cơ chế của hệ thống.

Tài khoản quyết toán của ngân hàng khác với tài khoản của khách hàng An hoặc Bình. Tùy mô hình, việc quyết toán có thể thực hiện bằng tiền ngân hàng trung ương hoặc qua cơ chế quyết toán được quy định.

### Các công việc nghiệp vụ

1. Tiếp nhận nghĩa vụ đã được xác định từ bước bù trừ, hoặc từng nghĩa vụ giao dịch nếu hệ thống quyết toán từng món.
2. Kiểm tra điều kiện quyết toán, bao gồm khả năng đáp ứng nghĩa vụ của các thành viên theo quy tắc áp dụng.
3. Gửi lệnh hoặc kết quả quyết toán tới hệ thống quyết toán.
4. Theo dõi việc tiếp nhận và thực hiện; xử lý trường hợp chờ, thiếu nguồn tiền, bị từ chối hoặc chưa rõ kết quả.
5. Nhận xác nhận, đối chiếu và cập nhật trạng thái quyết toán.

Trong ví dụ bù trừ ròng, nghĩa vụ A phải trả B 30 triệu được thanh toán trên tài khoản quyết toán. Việc này không tạo thêm một giao dịch chuyển 30 triệu giữa An và Bình, vì số dư khách hàng đã được ghi nhận qua TX1 và TX2.

### Kết quả đầu ra

- Trạng thái quyết toán của nghĩa vụ: đang chờ, chưa rõ kết quả, bị từ chối hoặc hoàn tất.
- Tham chiếu và bằng chứng xác nhận phục vụ đối chiếu.
- Nghĩa vụ đã hoàn thành hoặc còn tồn đọng cần tiếp tục xử lý.

Hết thời gian chờ xác nhận không được tự coi là quyết toán hoàn tất. Thời điểm thanh toán trở thành cuối cùng (settlement finality) phải được xác định theo cơ sở pháp lý và quy tắc của hệ thống.

## 5. Hai mô hình cần phân biệt

| Nội dung | Quyết toán ròng theo kỳ | Quyết toán từng món |
| --- | --- | --- |
| Đơn vị nghĩa vụ đưa đi quyết toán | Nghĩa vụ ròng của thành viên trong kỳ | Nghĩa vụ của từng giao dịch |
| Với TX1 và TX2 | Bù trừ ra A phải trả B ròng 30 triệu | Quyết toán riêng A → B 100 triệu và B → A 70 triệu |
| Có cần gom nhiều giao dịch để tính ròng? | Có cơ chế tập hợp theo kỳ; kỳ thực tế có thể có ít hoặc nhiều giao dịch | Không cần gom để tính ròng |
| Quan hệ với thời gian thực | Giao dịch khách hàng có thể được xử lý nhanh trước khi quyết toán liên ngân hàng, nếu cơ chế cho phép | Khi quyết toán tổng từng món theo thời gian thực, gọi là RTGS |

Vì vậy, “chuyển tiền 24/7” hoặc “khách nhận tiền ngay” chưa đủ để kết luận hệ thống quyết toán từng giao dịch ngay lập tức. Nếu cho phép ghi có khách hàng trước quyết toán liên ngân hàng, cần cơ chế kiểm soát hạn mức, thanh khoản và rủi ro nghĩa vụ chưa được thanh toán.

## 6. Ranh giới trách nhiệm của ba bước

| Bước | Câu hỏi phải trả lời | Đơn vị theo dõi chính |
| --- | --- | --- |
| Xử lý và chuyển mạch | Lệnh của ai, gửi tới đâu, được xử lý như thế nào? | Từng giao dịch |
| Bù trừ | Mỗi ngân hàng phải trả và được nhận bao nhiêu? | Nghĩa vụ của thành viên trong phạm vi bù trừ |
| Quyết toán | Nghĩa vụ đó đã được thanh toán và xác nhận hoàn tất chưa? | Lệnh/kết quả quyết toán và nghĩa vụ liên quan |

Ba bước phải liên kết được với nhau để truy vết: từ giao dịch khách hàng đến nghĩa vụ bù trừ và kết quả quyết toán. Trạng thái xử lý giao dịch, trạng thái bù trừ và trạng thái quyết toán cần được phân biệt rõ.

## Nguồn tham khảo

- [BIS/CPMI-IOSCO — Principles for Financial Market Infrastructures](https://www.bis.org/committees/cpmi/pfmi/overview): khung tham khảo về quản lý rủi ro, thanh khoản và tính cuối cùng của quyết toán; đặc biệt các nguyên tắc 7, 8 và 9. Tài liệu này không được dùng để khẳng định lịch hay cơ chế vận hành chi tiết của NAPAS.
- [CMA — NAPAS launched a new ACH system](https://www.cma.se/news/the-national-payment-corporation-of-vietnam-napas-launched-a-new-ach-system): công bố triển khai ACH dựa trên IPS, có NRT và DNS. Nguồn cung cấp bối cảnh về NAPAS; các số tiền và thời điểm trong ví dụ ở trên chỉ dùng để minh họa nghiệp vụ.
