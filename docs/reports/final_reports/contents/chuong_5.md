# 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ

Phần này kiểm chứng thiết kế ở Phần 4 bằng bốn kịch bản KB-01 đến KB-04 (Bảng 2.11). Mỗi kịch bản trình bày mục tiêu và tình huống thực tế, điều kiện ban đầu, cách thực hiện hoặc cách gây lỗi, tiêu chí đạt, kết quả, bằng chứng và nhận xét. Mục 5.6 đối chiếu kết quả với tiêu chí đánh giá giải pháp (Bảng 3.1) và yêu cầu YC1–YC12 (Bảng 1.5).

## 5.1. Môi trường và cách đối chiếu

Các thử nghiệm sử dụng tài khoản giả. Mô hình dùng đồng Việt Nam, dữ liệu giả và các ngân hàng mô phỏng có kho riêng. Với chuyển tiền và phục hồi giao dịch, số dư, khoản giữ và lịch sử được đọc trước và sau khi thực hiện. Mỗi lần gửi lại phải truy được về cùng lệnh gốc. Các phép đối chiếu dùng mã lệnh và mã tham chiếu, sau đó kiểm tra sổ ngân hàng gửi, sổ ngân hàng nhận và trạng thái chuyển mạch.

Kết quả ở cổng vào chỉ cho biết lệnh đã được tiếp nhận. Kiểm tra kết quả cuối cần chờ chuyển mạch và đối chiếu sổ của hai ngân hàng. Vì vậy, mỗi phép đo ghi rõ điểm dừng: tại cổng tiếp nhận hay đến kết quả cuối ở hai ngân hàng. Tiêu chí đạt cho xử lý lỗi là tính đúng của dữ liệu và khả năng tiếp tục xử lý sau khi phục hồi. Các chỉ số thông lượng và độ trễ chỉ mô tả từng lần đo.

Các phép đo trên môi trường phát triển phụ thuộc số ngân hàng, cấu hình tài nguyên, số bản sao và cách tạo tải. Khi đánh giá chịu lỗi, cần phân biệt sự cố một bản sao ứng dụng, sự cố bản chính của cơ sở dữ liệu và sự cố cả máy chủ. Các kết quả đo trước đây được ghi kèm môi trường để phân biệt với lần thực nghiệm hiện tại. Bảng 5.1 tóm tắt môi trường và cách tạo tình huống của từng kịch bản.

*Bảng 5.1. Môi trường và cách tạo tình huống trong các kịch bản*

| Kịch bản | Môi trường | Cách tạo tình huống hoặc sự cố | Điểm dừng của phép đo |
| --- | --- | --- | --- |
| KB-01 | Các tiến trình Linux trong Docker; trung tâm và hai ngân hàng, mỗi bên một kho PostgreSQL tạm riêng | Gọi API phục vụ giao diện ngân hàng, xác nhận bằng OTP, lệnh ký Ed25519, bàn giao tự động | Sau chuyển mạch và đối chiếu hai sổ khách hàng |
| KB-02 | Như KB-01 | Proxy lỗi đóng kết nối sau khi B đã cam kết ghi có; khởi động lại tiến trình chuyển mạch trên cùng kho dữ liệu | Sau thử lại và đối chiếu hai sổ khách hàng |
| KB-03 | Cụm k3s một nút chạy bằng k3d trên Docker Desktop; bốn cặp ngân hàng thử tải | Bộ phát tải ký từng lệnh, tối đa 96 yêu cầu chờ phản hồi trong 180 giây; cưỡng bức dừng một pod API chuyển mạch khi còn tải | Tiếp nhận và bàn giao; ngân hàng nhận của các cặp thử tải không có bộ kết nối ghi có |
| KB-04 | (a) PostgreSQL thật, thay phản hồi của ngân hàng nhận; (b) hai ngân hàng mô phỏng qua HTTP | (a) Gửi đồng thời tám lệnh khác mã của cùng một tài khoản; (b) gửi lệnh vượt tần suất, vượt hạn mức và gửi lại lệnh bị chặn | (a) Số lần gọi ghi có; (b) khoản giữ, số dư và số bản ghi tiền đến |

<!-- KB-03/S1, KB-03/S2: thêm dòng môi trường và cách tạo sự cố của S1, S2 vào Bảng 5.1 khi có kết quả thực nghiệm -->

Bảng 5.2 nêu điều phải kiểm tra trong từng kịch bản. Tiêu chí chi tiết được trình bày trong mục của kịch bản tương ứng.

*Bảng 5.2. Tiêu chí kiểm chứng theo kịch bản*

| Mã | Tình huống | Điều phải kiểm tra |
| --- | --- | --- |
| KB-01 | Đạt chuyển 500.000 đồng từ A sang Hiếu tại B | Lệnh hợp lệ đến đúng ngân hàng. Số dư A giảm và B tăng 500.000 đồng, mỗi bên có đúng một bút toán tương ứng |
| KB-02 | Ngân hàng B hết thời gian phản hồi | A giữ tiền khi kết quả chưa rõ. Gửi lại cùng lệnh chỉ tạo một lần ghi có. Sau khi đối chiếu, A ghi nợ nếu lệnh được chấp nhận hoặc giải phóng khoản giữ nếu bị từ chối |
| KB-03 | Tăng tải đồng thời từ nhiều ngân hàng và dừng một bản sao chuyển mạch | Ghi nhận số yêu cầu đồng thời, số bản sao, thông lượng, độ trễ P95 và tỷ lệ thành công trước, trong và sau sự cố. Kiểm tra hồ sơ đã tiếp nhận cùng kết quả cuối |
| KB-04 | Một tài khoản gửi liên tiếp hoặc vượt hạn mức một lệnh | Lệnh bình thường qua bước kiểm tra. Lệnh vi phạm bị chặn trước khi gọi ghi có. Gửi lại cùng lệnh không chiếm thêm lượt, kể cả khi chuyển mạch chạy nhiều bản sao |

Với phép thử trên Kubernetes, nhóm ghi thời điểm bắt đầu và kết thúc tạo tải, số bản sao mong muốn và sẵn sàng, cùng trạng thái của các pod. Nhóm dùng lệnh quan sát HPA liên tục trong khi phát tải và chụp trạng thái triển khai tại các mốc so sánh.

```text
kubectl -n napas get hpa -w
kubectl -n napas get deployments,pods
```

## 5.2. KB-01 – Chuyển tiền liên ngân hàng thành công

### 5.2.1. Thiết kế kịch bản

**Mục tiêu và tình huống.** Đạt tại ngân hàng A chuyển 500.000 đồng cho Hiếu tại ngân hàng B. Kịch bản xác nhận đường đi bình thường của lệnh qua luồng 1 và luồng 2, đồng thời làm mốc so sánh cho các kịch bản lỗi. A xác thực khách hàng, giữ tiền và ghi nợ. B kiểm tra tài khoản và ghi có. Trung tâm xác thực ngân hàng gửi, định tuyến và lưu kết quả.

**Điều kiện ban đầu.** Hai ngân hàng đang hoạt động, tuyến đến B đã được cấu hình và phép thử không tính phí. Bộ dữ liệu thử đặt số dư ban đầu của Đạt là 1.200.000 đồng và của Hiếu là 400.000 đồng.

**Cách thực hiện.** Đạt đăng nhập, tra cứu người nhận và xác nhận bằng OTP gắn với nội dung lệnh. A kiểm tra quyền sử dụng tài khoản, số dư khả dụng rồi giữ 500.000 đồng. Trung tâm có thể áp dụng ngưỡng theo lệnh và tần suất theo tài khoản tại bước chuyển mạch, như mô tả ở mục 5.5. B kiểm tra tài khoản nhận và trần số dư trước khi ghi có.

A ký lệnh và gửi trung tâm. Trung tâm kiểm tra chữ ký, tư cách thành viên, thông điệp và chống trùng trước khi lưu biên nhận. Sau đó, trung tâm định tuyến theo mã B. B ghi có cùng kết quả xử lý trong một giao dịch dữ liệu. Khi tra cứu được kết quả chấp nhận, A ghi nợ và kết thúc khoản giữ.

**Tiêu chí đạt.** Số dư tại các mốc phải khớp Bảng 5.3. Nhật ký nối lệnh gốc, biên nhận, kết quả và ghi sổ hai bên. Điều kiện thành công là một lần ghi nợ và một lần ghi có cùng 500.000 đồng, không còn tiền giữ. Biên nhận tiếp nhận chưa đủ để kết luận điều này.

*Bảng 5.3. Số dư dự kiến của KB-01, đơn vị đồng*

| Thời điểm | Sổ Đạt | Tiền giữ | Khả dụng Đạt | Sổ Hiếu |
| --- | ---: | ---: | ---: | ---: |
| Ban đầu | 1.200.000 | 0 | 1.200.000 | 400.000 |
| A giữ tiền | 1.200.000 | 500.000 | 700.000 | 400.000 |
| Hai bên hoàn tất | 700.000 | 0 | 700.000 | 900.000 |

### 5.2.2. Kết quả

Ngày 15/12/2026, nhóm thực hiện khoản chuyển 500.000 đồng từ Đạt tại ngân hàng A đến Hiếu tại ngân hàng B. Các tiến trình Linux chạy trong Docker và trao đổi qua HTTP. Trung tâm và hai ngân hàng đều dùng PostgreSQL với kho thử tạm riêng. Phép thử gọi API phục vụ giao diện, dùng OTP, lệnh ký Ed25519 và bàn giao tự động.

*Bảng 5.4. Số dư và khoản giữ quan sát được ở KB-01, đơn vị đồng*

| Thời điểm | Số dư sổ tại A | Tiền giữ tại A | Số dư sổ tại B |
| --- | ---: | ---: | ---: |
| Trước khi gửi | 1.200.000 | 0 | 400.000 |
| Sau khi A giữ tiền | 1.200.000 | 500.000 | |
| Sau khi hai bên hoàn tất | 700.000 | 0 | 900.000 |

Ở mốc giữ tiền, phép thử đọc tài khoản A và thấy số dư khả dụng 700.000 đồng. Sau khi A đọc được kết quả chấp nhận qua yêu cầu tra cứu có chữ ký, lịch sử tại A ghi đúng giao dịch đi 500.000 đồng và chỉ có một kết quả cuối. Tại B, kho tiền đến có đúng một khoản ghi có 500.000 đồng. Mã giao dịch của bản ghi tại B trùng với mã mà trung tâm trả về. Phép đo kết thúc sau chuyển mạch và đối chiếu hai sổ khách hàng.

![Trích nhật ký chuyển 500.000 đồng, số dư và mã thanh toán ở hai ngân hàng](../assets/figures/kb-01-nhat-ky.png)

*Hình 5.1. Nhật ký thực nghiệm chuyển 500.000 đồng và đối chiếu hai sổ*

### 5.2.3. Nhận xét

KB-01 đạt tiêu chí. Số dư quan sát được khớp với số dự kiến ở cả ba mốc. Mỗi sổ có đúng một bút toán, và một mã giao dịch nối được bản ghi ở A, trung tâm và B. Phép đo dừng ở luồng 2, chưa đi tiếp tới chốt kỳ bù trừ và quyết toán.

## 5.3. KB-02 – Ngân hàng nhận hết thời gian chờ

### 5.3.1. Thiết kế kịch bản

**Mục tiêu và tình huống.** Đạt tại ngân hàng A chuyển tiền cho Hiếu tại ngân hàng B nhưng B không trả lời trong thời gian cho phép. Ngoài đời, Đạt có thể đang trả tiền tại quầy và thấy ứng dụng báo đang xử lý, trong khi người bán chưa thấy tiền vào (mục 1.2). Lỗi này có hai khả năng: B chưa ghi có, hoặc B đã ghi có nhưng phản hồi đến muộn. Vì vậy, hết thời gian chờ chỉ cho biết bên gọi chưa nhận được kết quả, không chứng minh giao dịch thất bại.

**Điều kiện ban đầu.** Kịch bản dùng cùng bộ số dư ban đầu và khoản chuyển 500.000 đồng như KB-01.

**Cách gây lỗi và cơ chế được kiểm chứng.** Proxy lỗi đặt giữa trung tâm và B, đóng kết nối sau khi B đã cam kết ghi có. Sau đó, tiến trình chuyển mạch được khởi động lại trên cùng kho dữ liệu.

A giữ khoản tiền trước khi gửi và tiếp tục giữ khi chưa rõ kết quả. Trung tâm lưu ý định xử lý trước khi gọi B. Khi hết thời gian chờ, trung tâm ghi nhận giao dịch đang xác minh. B chịu trách nhiệm ghi có và lưu bằng chứng trong cùng giao dịch cơ sở dữ liệu. Những lệnh chưa rõ kết quả chưa được đưa vào danh sách bù trừ.

Tiến trình nền gửi lại cùng lệnh, giữ nguyên mã giao dịch và khóa chống trùng. Nếu B chưa ghi, B xử lý lần đầu. Nếu đã ghi, B trả lại bằng chứng cũ. Cùng khóa nhưng khác nội dung phải bị từ chối. Đổi khóa cũng không được tạo khoản chuyển thứ hai cho cùng định danh nghiệp vụ.

**Tiêu chí đạt.** A giữ tiền suốt thời gian kết quả chưa rõ. Gửi lại cùng lệnh chỉ tạo một lần ghi có. A tra cứu kết quả bằng yêu cầu có chữ ký và chỉ chốt sau khi xác minh: chấp nhận thì trừ sổ một lần và kết thúc khoản giữ; từ chối cuối cùng thì giải phóng khoản giữ mà không trừ sổ. Hết lượt thử tự động chỉ chuyển sang xử lý vận hành, không phải căn cứ hoàn tiền. Nhật ký lưu số lần bàn giao, lỗi gần nhất, mã giao dịch và kết quả cuối để đối chiếu với sổ hai ngân hàng.

### 5.3.2. Kết quả mất phản hồi sau khi ghi có

Lần chạy ngày 15/12/2026 dùng cùng bộ số dư ban đầu và khoản chuyển 500.000 đồng như KB-01. Proxy lỗi đóng kết nối sau khi ngân hàng B đã cam kết ghi có. Trung tâm ghi trạng thái chưa rõ kết quả. Lúc này, B đã tăng lên 900.000 đồng và có một bản ghi tiền đến. A còn 1.200.000 đồng trong sổ và giữ 500.000 đồng, với số dư khả dụng 700.000 đồng.

Tiến trình chuyển mạch được khởi động lại trên cùng kho dữ liệu. Mục bàn giao hoàn tất ở lượt thứ hai và giữ nguyên mã thanh toán. B trả lại kết quả đã lưu. Sau đối chiếu, A có số dư 700.000 đồng, một kết quả cuối và hết khoản giữ. B vẫn có số dư 900.000 đồng và đúng một bản ghi tiền đến. Bảng 5.5 tóm tắt các mốc quan sát.

*Bảng 5.5. Các mốc quan sát ở KB-02, đơn vị đồng*

| Mốc | Trạng thái tại trung tâm | Sổ A | Tiền giữ tại A | Sổ B | Bản ghi tiền đến tại B |
| --- | --- | ---: | ---: | ---: | ---: |
| Trước khi gửi | Chưa có lệnh | 1.200.000 | 0 | 400.000 | 0 |
| Mất phản hồi sau khi B ghi có | Chưa rõ kết quả | 1.200.000 | 500.000 | 900.000 | 1 |
| Sau thử lại và đối chiếu | Chấp nhận, cùng mã thanh toán | 700.000 | 0 | 900.000 | 1 |

![Trích nhật ký mất phản hồi sau ghi có, kết quả chưa rõ và kết quả sau thử lại](../assets/figures/kb-02-nhat-ky.png)

*Hình 5.2. Nhật ký giữ tiền tại A, mất phản hồi sau ghi có tại B và thử lại cùng mã thanh toán*

Các phép thử đã lưu trên k3s một nút còn bao gồm dừng B trước khi B xử lý, trì hoãn phản hồi 8 giây sau khi B ghi có và chuyển vào tài khoản không tồn tại. Khi B ngừng phục vụ, A giữ tiền cho tới khi B hoạt động lại và việc chuyển tiền hoàn tất. Với tài khoản nhận không tồn tại, A đọc được kết quả từ chối qua yêu cầu tra cứu có chữ ký, giải phóng khoản giữ và giữ nguyên số dư sổ. Phân vùng mạng dài và kết quả mâu thuẫn từ ngân hàng nhận vẫn chưa được kiểm chứng.

### 5.3.3. Minh họa trên giao diện ngân hàng và trang vận hành

Phần này lặp lại tình huống B trả lời trễ, quan sát từ phía người dùng thay cho nhật ký. Các mốc cần quan sát gồm: màn hình của Đạt dừng ở trạng thái “đang xử lý”; Đạt thoát ra rồi đăng nhập lại vẫn thấy lệnh đang xử lý; trang vận hành của trung tâm thấy lệnh chưa rõ kết quả; sau khi B phục hồi, tài khoản của Hiếu chỉ được cộng một lần.

Ngân hàng B được đặt ở chế độ lỗi: B vẫn ghi có cho khách hàng nhưng trả lời trung tâm sau 8 giây, quá thời hạn chờ 5 giây của trung tâm. Các lần trung tâm gửi lại cũng bị trả lời chậm như vậy cho tới khi B khắc phục. Đây là trường hợp khó nhất cho người gửi: tiền đã vào tài khoản người nhận nhưng ngân hàng gửi và trung tâm chưa biết. Trước lần chạy, Đạt có số dư 99.000.000 đồng và không có khoản giữ; Hiếu có 101.000.000 đồng. Lệnh bật và tắt chế độ lỗi của B như sau.

```bash
# Bật lỗi: B ghi có rồi trả lời chậm 8 giây, kể cả các lần gửi lại
BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY=8 BANK_DEMO_FAULT_DELAY_REPLAYS=true \
  docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-b.env up -d --no-build --wait bank
# Tắt lỗi sau khi quan sát xong
BANK_DEMO_FAULT_CREDIT_RESPONSE_DELAY=0 BANK_DEMO_FAULT_DELAY_REPLAYS=false \
  docker compose -f deploy/bank/compose.yaml --env-file deploy/bank/bank-b.env up -d --no-build --wait bank
```

Đạt chuyển 500.000 đồng cho Hiếu và xác nhận bằng OTP. Khoảng 5 giây sau, B đã ghi có và Hiếu nhận tin nhắn biến động số dư. Cùng lúc, màn hình của Đạt bị khóa ở “Đang chờ xác nhận”. Màn hình không có nút quay lại, nhập lại OTP hay gửi lại; nút duy nhất là “Thoát”. Cách hành xử này giống ứng dụng ngân hàng thật: khi chưa rõ kết quả, khách hàng không được thao tác lại trên lệnh cũ.

![Màn hình của Đạt khóa ở trạng thái chờ xác nhận, Hiếu đã nhận tiền](../assets/figures/thuc-nghiem/kb02-demo-03-dat-khoa-hieu-nhan-tien.png)

*Hình 5.D1. Màn hình của Đạt khóa ở “Đang chờ xác nhận”, chỉ còn nút Thoát; Hiếu đã nhận tiền và tin nhắn biến động số dư*

Đạt thoát rồi đăng nhập lại. Lệnh vẫn ở “Đang xử lý”. Số dư sổ chưa đổi, còn số dư khả dụng giảm 500.000 đồng do khoản giữ. Đạt vẫn có thể tạo lệnh mới, nhưng không có cách gửi lại lệnh cũ.

![Đạt đăng nhập lại, giao dịch vẫn đang xử lý](../assets/figures/thuc-nghiem/kb02-demo-06-dat-vao-lai.png)

*Hình 5.D2. Sau khi thoát và đăng nhập lại, số dư khả dụng của Đạt đã trừ khoản giữ 500.000 đồng, giao dịch vẫn “Đang xử lý”*

Trên trang vận hành của trung tâm, lệnh ở trạng thái “Chưa rõ kết quả”. Trong khoảng một phút giữ lỗi, trung tâm gửi lại lượt 2, 3, 4 và 5 với cùng mã lệnh và cùng khóa chống trùng. B nhận ra lệnh đã ghi có nên không cộng tiền lần nữa. Tuy nhiên B vẫn trả lời chậm, nên lệnh tiếp tục ở trạng thái chưa rõ. Hệ thống không tự coi lệnh là thất bại và không hoàn tiền cho Đạt.

![Trang vận hành thấy lệnh chưa rõ kết quả](../assets/figures/thuc-nghiem/kb02-demo-04-van-hanh-chua-ro.png)

*Hình 5.D3. Trang vận hành của trung tâm: lệnh 500.000 đồng từ A sang B ở trạng thái “Chưa rõ kết quả”*

Sau khi B được khôi phục, lần gửi lại thứ 6 nhận ngay kết quả cũ của B. Trung tâm chuyển lệnh sang “chấp nhận”. Tiến trình đối soát của A đọc kết quả qua yêu cầu tra cứu có chữ ký, trừ sổ và mở khóa màn hình. Từ lúc tắt lỗi đến lúc Đạt thấy kết quả là 11 giây; tổng thời gian từ lúc gửi là 90 giây.

![Đạt nhận kết quả thành công](../assets/figures/thuc-nghiem/kb02-demo-09-dat-thanh-cong.png)

*Hình 5.D4. Đạt nhận tin nhắn trừ 500.000 đồng, số dư sổ bằng số dư khả dụng; Hiếu chỉ có một lần cộng tiền cho lệnh này*

*Bảng 5.DT. Kết quả KB-02 trên giao diện (lần chạy chính)*

| Phép kiểm tra | Kết quả | Bằng chứng |
| --- | --- | --- |
| Hiếu nhận tiền ngay khi B ghi có | Đạt; tiền vào 5 giây sau OTP, có tin nhắn biến động | Hình 5.D1; bản ghi tiền đến của B |
| Màn hình Đạt khóa khi chưa có kết quả | Đạt; chỉ còn nút “Thoát”, không nhập lại OTP, không gửi lại | Hình 5.D1 |
| Thoát rồi vào lại vẫn đang xử lý, tiền vẫn giữ | Đạt; số dư sổ 99.000.000, giữ 500.000, khả dụng 98.500.000 | Hình 5.D2; sổ của A |
| Không hoàn nhầm khi chưa rõ | Đạt; trong 90 giây chưa rõ, khoản giữ không bị giải phóng | Nhật ký thực nghiệm |
| Vận hành thấy lệnh chưa rõ kết quả | Đạt; trạng thái “Chưa rõ kết quả” | Hình 5.D3 |
| Trung tâm tự gửi lại cùng lệnh | Đạt; 6 lượt bàn giao cho cùng mã lệnh, lượt 6 thành công | Lịch sử bàn giao tại trung tâm |
| Hiếu chỉ được cộng một lần | Đạt; 1 bản ghi tiền đến, số dư Hiếu tăng đúng 500.000 | Sổ của B theo mã lệnh |
| A trừ sổ đúng một lần, không còn khoản giữ | Đạt; số dư 98.500.000, khoản giữ 0 | Hình 5.D4; sổ của A |

Kịch bản được chạy ba lần. Cả ba lệnh đều kết thúc “chấp nhận”, mỗi lệnh có đúng một lần ghi có tại B, đúng một lần trừ sổ tại A và 6 lượt bàn giao tại trung tâm.

Trong lúc thực nghiệm, nhóm phát hiện và sửa hai điểm thiếu. Thứ nhất, chế độ lỗi có sẵn của ngân hàng mô phỏng chỉ làm chậm lần trả lời đầu tiên. Lần gửi lại sau 2 giây nhận kết quả ngay, nên trạng thái chưa rõ chỉ kéo dài khoảng 2 giây, không đủ để khách hàng thoát ra hay để vận hành nhìn thấy. Nhóm bổ sung tùy chọn “trả lời chậm cả khi gửi lại” (mặc định tắt). Kiểm thử mới xác nhận khi bật tùy chọn, các lần gửi lại vẫn chậm nhưng không ghi có lần hai; khi tắt, lần gửi lại trả ngay kết quả cũ; nội dung khác với lệnh đã lưu vẫn bị từ chối. Thứ hai, giao diện ngân hàng mô phỏng trước đó cho phép nhập lại OTP khi lỗi. Nhóm sửa giao diện để khóa màn hình như mô tả ở trên. Nếu B không phục hồi trong khoảng 4–5 phút, việc bàn giao chuyển “thất bại” và cần vận hành đối soát; trường hợp này không chạy trong lần thực nghiệm.

### 5.3.4. Nhận xét

KB-02 đạt tiêu chí với tình huống mất phản hồi sau khi B đã ghi có. Trong khoảng chưa rõ kết quả, tổng số dư sổ của hai khách hàng tạm thời tăng nhưng khoản giữ tại A giữ nguyên tổng số tiền có thể sử dụng (Bảng 2.6). Thử lại cùng mã thanh toán chỉ dẫn tới một lần ghi có. Đây là bảo đảm tác động tiền không lặp, không phải bảo đảm thông điệp chỉ được truyền một lần. Cái giá là khoản giữ của Đạt kéo dài khi B chậm hoặc ngừng.

## 5.4. KB-03 – Tải đồng thời và dừng bản sao chuyển mạch

### 5.4.1. Thiết kế kịch bản

**Mục tiêu và tình huống.** KB-03 đánh giá xử lý khi tăng tải hoặc một thành phần ngừng hoạt động. Các ngân hàng gửi lệnh độc lập, còn ghi có phụ thuộc mạng và ngân hàng nhận. Hệ thống phân tán xử lý trên nhiều bản sao, lưu lệnh chờ bền vững và phục hồi công việc gián đoạn.

**Cơ chế được kiểm chứng.** Tầng tiếp nhận dùng nginx chọn bản sao ít kết nối. Dịch vụ HTTP tăng bản sao theo CPU, tiến trình nền tăng theo số lệnh chờ (mục 4.4.7). Công việc được nhận có thời hạn thuê; hết hạn, bản sao khác được nhận lại. Cơ chế chống trùng bảo vệ tác động nghiệp vụ khi gửi lại. PostgreSQL chỉ có một bản chính nhận ghi, đồng bộ bền vững với ít nhất một bản dự phòng trước khi xác nhận (mục 4.4.6). Đánh đổi là gián đoạn ghi khi chuyển bản chính và chặn ghi nếu cả hai bản dự phòng mất liên lạc.

**Điều kiện ban đầu.** Cụm k3s một nút chạy bằng k3d trên Docker Desktop, với bốn cặp ngân hàng thử tải. Trước khi phát tải, ảnh chụp trạng thái ghi nhận 7 bản sao cổng vào, 6 bản sao chuyển mạch, 1 tiến trình bàn giao và 2 bản nginx.

**Cách thực hiện.** Phương pháp kiểm thử tách ba phép đo: tải bình thường; dừng thành phần khi còn lệnh; đối chiếu dữ liệu sau phục hồi. Bộ phát tải ký từng lệnh, duy trì tối đa 96 yêu cầu chờ phản hồi và dừng phát yêu cầu mới sau 180 giây. Trong khi còn tải, nhóm cưỡng bức dừng một pod API chuyển mạch.

**Tiêu chí đạt.** Thông lượng tiếp nhận tính bằng yêu cầu mỗi giây. TPS chuyển tiền phải tính theo giao dịch hoàn tất đầu-cuối. P95 là độ trễ mà 95% yêu cầu không vượt quá. Tiêu chí gồm tỷ lệ tiếp nhận thành công, hàng đợi được xử lý hết, không mất lệnh đã xác nhận và không ghi tiền trùng.

### 5.4.2. Tải 96 yêu cầu đồng thời và dừng pod chuyển mạch

Ngày 15/12/2026, nhóm dựng cụm k3s một nút bằng k3d trên Docker Desktop và dùng bốn cặp ngân hàng thử tải. Ngân hàng nhận của các cặp thử tải không có bộ kết nối ghi có, nên phép thử đo đến mốc tiếp nhận và bàn giao.

*Bảng 5.6. Kết quả phép thử tải và dừng pod chuyển mạch trên k3d*

| Chỉ số | Giá trị quan sát |
| --- | --- |
| Tổng yêu cầu và thời gian kể cả chờ phản hồi cuối | 2.206 yêu cầu trong 191,6 giây |
| Số yêu cầu chờ phản hồi cao nhất phía phát tải | 96 |
| Thông lượng tiếp nhận quan sát ở phía phát tải | 11,5 yêu cầu/giây, gồm cả yêu cầu lỗi |
| Độ trễ P95 của các yêu cầu | 19.090 ms |
| Kết quả HTTP | 1.183 phản hồi 201 (53,63%), 1.021 phản hồi 503 và 2 phản hồi 504 |

Các lỗi 503 đã xuất hiện trước khi dừng pod chuyển mạch. Trong lần đo, số bản sao mong muốn của cổng vào tăng từ 7 lên 10 và số tiến trình bàn giao mong muốn tăng từ 1 lên 10. Các trạng thái sẵn sàng được quan sát riêng. Tỷ lệ 201 cho thấy hệ thống vẫn tiếp nhận được một phần lưu lượng, nhưng chưa duy trì được tiếp nhận ổn định ở mức tải này. Sau đợt tải, bộ điều hành cơ sở dữ liệu báo đang chuyển bản chính và chờ các kết nối nhận nhật ký của bản dự phòng dừng trước khi bầu bản chính mới. Phép thử có nhiều biến cố chồng nhau, vì vậy số lỗi chỉ phản ánh cả đợt.

Sau sự cố, cụm bầu được bản chính mới và cả ba bản PostgreSQL trở lại sẵn sàng. Đối chiếu 1.183 mã lệnh đã nhận HTTP 201 cho thấy mỗi mã tồn tại đúng một lần. Pod chuyển mạch cũ đã biến mất. Pod thay thế được tạo nhưng bị thu hồi khi HPA giảm số bản sao, trước khi quan sát được nó sẵn sàng. Các bản sao chuyển mạch còn lại tiếp tục phục vụ: trước khi dừng pod có 6 bản, sau đợt tải còn 3 bản sẵn sàng theo số bản mong muốn mới của HPA.

![Trích lệnh quản lý bản sao, phép dừng pod và kết quả phát tải trên k3s](../assets/figures/kb-03-k3d-tai-96.png)

*Hình 5.7. Nhật ký số bản sao, thao tác dừng pod chuyển mạch và phép tải với 96 yêu cầu đồng thời*

### 5.4.3. Chẩn đoán lỗi 503 và sửa điểm kiểm tra sức khỏe

Lần đo ở mục 5.4.2 có gần một nửa yêu cầu bị từ chối và lỗi 503 xuất hiện trước khi dừng pod chuyển mạch. Ảnh chụp trạng thái sau đợt tải cho thấy dịch vụ tra cứu thành viên chỉ còn 1/6 bản sẵn sàng. Các lần đo trước đó trên cụm k3s đạt 170–206 yêu cầu/giây (Bảng 5.9). Vì vậy nhóm tái hiện cùng mức tải trên cụm k3s của máy phát triển để tìm nguyên nhân trước khi chạy S1.

```bash
# Phát tải trong cụm: 4 cặp ngân hàng thử tải, tối đa 96 yêu cầu chờ phản hồi, 180 giây
kubectl -n napas delete job loadtest --ignore-not-found
kubectl apply -f job-96.yaml   # Job chạy công cụ phát tải của nhóm: 96 đồng thời, 180 giây, 4 cặp
kubectl -n napas logs -f job/loadtest
# Quan sát song song
kubectl -n napas get hpa -w
kubectl -n napas get events --field-selector reason=Unhealthy
kubectl top pods -n napas
```

Nhóm xác định ba nguyên nhân:

- Máy đo bị tranh chấp CPU. Máy phát triển dùng chung với người khác, tải trung bình 64–69 trên 24 CPU, nên các pod của trung tâm chỉ dùng được khoảng 9 CPU ở đỉnh tải. Cụm k3d của nhóm còn bị giới hạn trong máy ảo Docker Desktop.
- Điểm kiểm tra sức khỏe đi chung hàng đợi với xử lý nghiệp vụ. Đây là lỗi của hệ thống. Ở dịch vụ tra cứu thành viên, chuyển mạch và bù trừ, điểm kiểm tra sức khỏe phải chờ cùng nhóm luồng với các yêu cầu đang đợi cơ sở dữ liệu. Khi tải cao và thiếu CPU, phản hồi quá hạn 3 giây. Kubernetes gỡ pod khỏi danh sách nhận tải rồi khởi động lại pod. Các pod còn lại phải gánh phần tải dồn sang, chậm thêm và lần lượt bị gỡ, tạo thành vòng sụp đổ dây chuyền. Khi tra cứu thành viên quá hạn, cổng vào từ chối lệnh bằng 503.
- Mức tải vượt khả năng CPU còn lại. Ngay cả khi không còn vòng sụp đổ, yêu cầu vẫn bị từ chối khi dịch vụ tra cứu thành viên thiếu CPU. Đây là từ chối an toàn: cổng vào không ghi biên nhận nên không mất dữ liệu.

Nhóm sửa điểm kiểm tra sức khỏe của ba dịch vụ cho chạy riêng, không xếp hàng sau các yêu cầu đang chờ cơ sở dữ liệu. Ngưỡng kiểm tra, hạn chờ tra cứu và các bước kiểm tra an toàn giữ nguyên. Mỗi dịch vụ có thêm một kiểm thử: chiếm hết luồng xử lý, điểm kiểm tra sức khỏe vẫn phải trả lời trong 2 giây. Trước khi sửa, cả ba kiểm thử đều thất bại; sau khi sửa đều đạt, cùng toàn bộ kiểm thử sẵn có của ba dịch vụ. Để tái hiện máy thiếu CPU có kiểm soát, nhóm tạm giới hạn mỗi pod tra cứu thành viên 0,1 CPU, đo trước và sau khi sửa, rồi gỡ giới hạn.

```bash
# Tạm giới hạn CPU để tái hiện máy thiếu CPU, gỡ sau khi đo
kubectl -n napas patch deploy participants --type=json \
  -p '[{"op":"add","path":"/spec/template/spec/containers/0/resources/limits/cpu","value":"100m"}]'
kubectl -n napas patch deploy participants --type=json \
  -p '[{"op":"remove","path":"/spec/template/spec/containers/0/resources/limits/cpu"}]'
```

*Bảng 5.CT. So sánh trước và sau khi sửa điểm kiểm tra sức khỏe, tải 96 yêu cầu đồng thời*

| Lần đo | Số yêu cầu | Yêu cầu/giây | HTTP 201 | Lỗi | P95 | Sự kiện kiểm tra sức khỏe thất bại |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| k3d của nhóm (tham chiếu) | 2.206 | 11,5 | 53,6% | 1.021 × 503, 2 × 504 | 19.090 ms | 1/6 bản sẵn sàng |
| k3s, cấu hình chuẩn, trước sửa | 31.194 | 173,0 | 100% | 0 | 913 ms | 0 |
| k3s, giới hạn 0,1 CPU, trước sửa | 6.346 | 34,3 | 38,0% | 3.933 × 503 | 4.806 ms | 53 lần gỡ khỏi tải, 18 lần khởi động lại |
| k3s, giới hạn 0,1 CPU, sau sửa | 8.943 | 48,9 | 55,0% | 4.028 × 503 | 3.455 ms | 6 lần gỡ khỏi tải, 1 lần khởi động lại |
| k3s, cấu hình chuẩn, sau sửa | 32.221 | 178,3 | 100% | 0 | 873 ms | 0 |

Mọi lỗi 503 trong các lần đo trên k3s đều là từ chối trước khi ghi. Với cấu hình chuẩn, mọi mã lệnh đã nhận HTTP 201 đều có đúng một biên nhận và đúng một lệnh chuyển mạch: 31.194/31.194 trước khi sửa và 32.221/32.221 sau khi sửa. Trên máy đủ CPU, cùng mức tải đạt 173–178 yêu cầu/giây và 100% tiếp nhận, khớp các lần đo trước. Kết quả kém của lần đo k3d chủ yếu do môi trường thiếu CPU, bị khuếch đại bởi vòng sụp đổ của điểm kiểm tra sức khỏe. Sau khi sửa, số sự kiện kiểm tra sức khỏe thất bại giảm khoảng 9 lần và tỷ lệ tiếp nhận khi thiếu CPU tăng từ 38% lên 55%. Phần 503 còn lại do giới hạn CPU đặt nhân tạo: hệ thống từ chối an toàn thay vì nhận lệnh rồi làm mất.

Việc bản chính PostgreSQL tự chuyển sau đợt tải trên k3d không tái hiện được trên k3s; trong mọi lần đo, bản chính không đổi. Giả thuyết hợp lý nhất là máy ảo Docker Desktop thiếu CPU và bộ nhớ làm phép kiểm tra của bộ quản lý cơ sở dữ liệu quá hạn, nhưng nhóm chưa có bằng chứng để khẳng định. Mỗi lệnh cần hai lần tra cứu thành viên (bên gửi và bên nhận) và không dùng bộ nhớ đệm, nên dịch vụ này là điểm tiêu tốn CPU lớn thứ hai sau cổng vào. Bộ nhớ đệm làm chậm hiệu lực đình chỉ thành viên nên vẫn **chưa quyết định**.

### 5.4.4. S1 – 500 khách hàng gửi lệnh gần như cùng lúc

Phép thử S1 mở rộng KB-03 theo hướng tải từ phía khách hàng: 500 khách hàng gửi lệnh gần như cùng lúc. Mục tiêu là quan sát số bản sao của các dịch vụ trung tâm tăng theo tải rồi giảm sau đỉnh tải, bằng ảnh chụp từ Headlamp, và đối chiếu sổ sau khi chạy.

<!-- KB-03/S1: chờ kết quả thực nghiệm. Đã giữ chỗ Bảng 5.7 (kết quả S1: số khách hàng, số yêu cầu, thông lượng, P95, tỷ lệ thành công, số bản sao trước/đỉnh/sau, kết quả đối soát) và Hình 5.8–5.9 (ảnh Headlamp lúc tăng và lúc giảm số bản sao). Ghi rõ điểm dừng của phép đo (tiếp nhận hay hoàn tất đầu-cuối). -->

### 5.4.5. S2 – Tắt bản chính cơ sở dữ liệu khi đang tải

Phép thử S2 tắt pod đang giữ vai trò bản chính PostgreSQL trong khi bộ phát tải vẫn gửi lệnh. Mục tiêu là xác định bản dự phòng nào được nâng lên làm bản chính, thời gian gián đoạn ghi, số yêu cầu lỗi và kiểm tra mọi lệnh đã nhận biên nhận vẫn còn sau chuyển đổi.

<!-- KB-03/S2: chờ kết quả thực nghiệm. Đã giữ chỗ Bảng 5.8 (diễn biến S2: thời điểm tắt, bản chính cũ/mới, thời gian gián đoạn ghi, số lỗi, số mã đã nhận HTTP 201 còn tồn tại) và Hình 5.10 (nhật ký hoặc ảnh trạng thái cụm trước/sau chuyển đổi). Đưa lệnh tắt pod vào khối lệnh, ví dụ kubectl delete pod ... --force --grace-period=0, và nêu bản nào lên làm primary. -->

### 5.4.6. Đối chiếu với các lần đo trước

Để đối chiếu, nhóm dùng các lần đo đã lưu trên cụm kind bốn nút dùng chung một máy 24 CPU và phép thử chuyển bản chính PostgreSQL trên k3s. Phép tải kind dùng 48 luồng trong 240 giây, một cặp thành viên thử nghiệm và tuyến qua nginx.

*Bảng 5.9. Các phép đo tải và chịu lỗi đã ghi nhận trước đợt k3d*

| Phép thử | Kết quả |
| --- | --- |
| Tải sau tối ưu tiến trình nền | 41.224 yêu cầu; 171,8 yêu cầu/giây; P95 716 ms; 100% HTTP 201 |
| Xử lý hàng đợi trong cùng đợt | Tồn tối đa 1.610 lệnh rồi về 0 khi vẫn đang phát tải |
| Dừng một node ứng dụng trên kind | 214 lỗi/34.784 yêu cầu, khoảng 0,62%; bản thay thế sẵn sàng sau khoảng 53 giây |
| Khởi động lại cuốn chiếu dưới tải | 37.291 yêu cầu, không ghi nhận lỗi |
| Xóa cưỡng bức pod PostgreSQL chính trên k3s | Gián đoạn ghi khoảng 23 giây; 307 lỗi 503/33.217 yêu cầu; không mất lệnh nào trong 32.910 lệnh đã nhận HTTP 201 |

HTTP 201 chỉ xác nhận tiếp nhận. Tỷ lệ này đạt 100% ở đợt tải bình thường và khoảng 99,08% ở đợt chuyển đổi dự phòng PostgreSQL. Chưa có TPS hoặc P95 chuyển tiền hoàn tất đầu-cuối trong các đợt này. Cân bằng tải được kiểm tra riêng với ba đích giả, mỗi đích nhận 10 yêu cầu. Kết quả này xác nhận cơ chế phân phối trong phép thử nhỏ.

Node ứng dụng bị dừng trên kind chứa bốn tiến trình nền chuyển mạch, cùng các bản sao cổng vào và tra cứu thành viên. Với PostgreSQL, mỗi mã lệnh đã nhận HTTP 201 được đối chiếu trên bản chính mới để kiểm tra mất dữ liệu.

### 5.4.7. Nhận xét

Ở mức 96 yêu cầu đồng thời, cơ chế giữ đúng dữ liệu đạt: mọi lệnh đã nhận biên nhận đều tồn tại đúng một lần sau khi dừng pod chuyển mạch và chuyển bản chính cơ sở dữ liệu. Khả năng tiếp nhận chưa đạt mức ổn định: gần một nửa yêu cầu nhận lỗi 503. Số bản sao có tăng theo tải, nhưng chưa đủ nhanh hoặc chưa đủ tài nguyên trên một nút để giữ tỷ lệ tiếp nhận.

Mục tiêu hàng nghìn giao dịch đồng thời từ nhiều ngân hàng và cưỡng bức dừng riêng một bản sao chuyển mạch cần phép thử riêng. Tổng hàng chục nghìn yêu cầu trong một đợt không chứng minh mức đồng thời ấy. Dừng tiến trình nền cũng khác dừng dịch vụ API chuyển mạch. Các phép thử trên chạy trên một máy phát triển. Tải từ bốn cặp thành viên và dừng pod đã được thực hiện. Mức hàng nghìn yêu cầu đồng thời, sự cố mất máy vật lý và TPS chuyển tiền hoàn tất đầu-cuối vẫn cần kiểm chứng riêng.

<!-- KB-03/S1, S2: bổ sung nhận xét về tự co giãn (S1) và chuyển đổi bản chính khi đang tải (S2) khi có kết quả -->

## 5.5. KB-04 – Vượt ngưỡng hạn mức và tần suất

### 5.5.1. Thiết kế kịch bản

**Mục tiêu và tình huống.** Đạt tại ngân hàng A chuyển tiền cho Hiếu tại ngân hàng B với số tiền quá lớn hoặc gửi nhiều lệnh liên tiếp. Mục tiêu là ngăn lệnh vượt quy tắc trước khi B ghi có, đồng thời tránh coi việc gửi lại một yêu cầu là hành vi chuyển tiền mới. Hệ thống đã bổ sung hai quy tắc mô phỏng: hạn mức mỗi lệnh và số lệnh tối đa trong một cửa sổ thời gian theo ngân hàng gửi kết hợp tài khoản gửi.

**Cơ chế được kiểm chứng.** Trung tâm kiểm tra lệnh trùng trước, sau đó kiểm tra số tiền và tần suất trong cùng giao dịch cơ sở dữ liệu tạo hồ sơ thanh toán (mục 4.4.2). Khi kiểm tra tần suất, trung tâm khóa theo tài khoản đến khi hoàn tất ghi dữ liệu; các tiến trình xử lý cùng tài khoản phải lần lượt đếm và ghi. Lệnh được phép xử lý nhưng chưa rõ kết quả vẫn chiếm lượt, kể cả lệnh đã tới B rồi bị B từ chối. Lệnh bị từ chối ngay tại trung tâm không chiếm lượt. Các tài khoản hoặc ngân hàng gửi khác có bộ đếm độc lập.

**Điều kiện ban đầu.** Phép thử đồng thời đặt hạn mức 100 đồng và giới hạn một lệnh trong 60 giây. Phép thử đầu-cuối đặt hạn mức 500.000 đồng, một lệnh trong 60 giây cho cùng tài khoản gửi, và dùng bộ số dư như KB-01.

**Cách thực hiện.** Kiểm thử đồng thời dùng PostgreSQL thật và thay phản hồi từ ngân hàng nhận để đếm chính xác số lần gọi ghi có. Phép thử đầu-cuối dùng hai ngân hàng mô phỏng qua HTTP để đối chiếu khoản giữ và số dư khi lệnh bị từ chối.

**Tiêu chí đạt.** Lệnh vượt ngưỡng bị từ chối cuối cùng, lưu lý do và không gửi sang B. A chỉ giải phóng khoản giữ sau khi xác minh kết quả cuối qua yêu cầu tra cứu có chữ ký; không trừ sổ khách hàng. Quy tắc áp dụng chung cho xử lý tự động và thao tác vận hành, không có quyền bỏ qua hoặc hàng chờ phê duyệt. Gửi lại cùng lệnh không chiếm thêm lượt.

### 5.5.2. Kết quả

KB-04 được kiểm tra ngày 15/12/2026 theo hai cách nêu trên. Bảng 5.10 tóm tắt kết quả.

*Bảng 5.10. Kết quả kịch bản KB-04*

| Phép thử | Diễn biến | Kết quả | Đánh giá |
| --- | --- | --- | --- |
| Hạn mức, đồng thời | Hạn mức 100 đồng; gửi lệnh 100 đồng và 101 đồng | Lệnh 100 đồng được chấp nhận, lệnh 101 đồng bị từ chối do vượt hạn mức | Đạt |
| Tần suất, đồng thời | Giới hạn một lệnh trong 60 giây; tám lệnh khác mã cùng tài khoản gửi đồng thời | Một lệnh được chấp nhận, bảy lệnh bị từ chối do tần suất, chỉ một lần gọi bộ tiếp nhận ngân hàng | Đạt |
| Gửi lại | Gửi lại một hồ sơ đã xử lý | Trả đúng giao dịch cũ, không tạo lượt chuyển mới | Đạt |
| Đầu-cuối qua hai ngân hàng | Hạn mức 500.000 đồng, một lệnh trong 60 giây; Đạt chuyển 500.000 đồng, rồi 100.000 đồng, rồi 500.001 đồng | Lệnh đầu thành công; lệnh 100.000 đồng bị từ chối vì vượt tần suất; lệnh 500.001 đồng bị từ chối vì vượt hạn mức. A vẫn có 700.000 đồng, B có 900.000 đồng và chỉ một bản ghi ghi có | Đạt |

Nhật ký thực nghiệm lưu mã, trạng thái và lý do của từng giao dịch để đối chiếu. Nhật ký phép thử đồng thời ghi nhận các giá trị sau. Hai bộ đếm phản ánh kết quả xử lý, còn số lần gọi ghi có được đo riêng tại bộ thay thế ngân hàng nhận.

```json
{
  "concurrent_distinct_receipts": 8,
  "velocity_limit": 1,
  "window_seconds": 60,
  "counts": {"ACCEPTED": 1, "REJECTED": 7},
  "adapter_calls": 1,
  "retry_same_payment": true
}
```

Trong phép thử đầu-cuối, A lần lượt giữ tiền rồi giải phóng từng khoản sau khi xác minh kết quả. Sau cả hai lần từ chối, A vẫn có 700.000 đồng, B có 900.000 đồng và B chỉ có một bản ghi ghi có. Khi gửi lại hồ sơ bị chặn, trung tâm trả cùng mã thanh toán và cùng kết quả.

Năm kiểm thử bổ sung xác nhận việc tắt quy tắc, hết cửa sổ thời gian, tách phạm vi theo tài khoản và ngân hàng gửi, không đếm lại lệnh trùng và giữ lượt cho giao dịch chưa rõ kết quả. Cả đường gọi vận hành và tiến trình tự động đều áp dụng cùng kiểm soát. Bộ kiểm thử chuyển mạch đạt 27/27, trong đó nhóm thanh toán đạt 19/19.

### 5.5.3. Nhận xét

Phép thử đồng thời xác nhận tác dụng của khóa trên cơ sở dữ liệu dùng chung: tám lệnh đến cùng lúc chỉ có một lệnh được cho qua và chỉ một lần gọi ghi có. Chi phí truy vấn trên dữ liệu lớn và thử nghiệm nhiều bản sao dưới tải vẫn cần được đo riêng. Phiên bản hiện tại ghi lý do từ chối từng lệnh và chưa có quy trình điều tra giao dịch đáng ngờ.

## 5.6. Đánh giá tổng hợp

### 5.6.1. Theo tiêu chí đánh giá giải pháp

Bảng 5.11 đối chiếu kết quả với các tiêu chí TĐ1–TĐ8 dùng để chọn giải pháp ở Phần 3.

*Bảng 5.11. Đối chiếu kết quả với tiêu chí đánh giá giải pháp*

| Tiêu chí | Bằng chứng | Đánh giá |
| --- | --- | --- |
| TĐ1 Ngân hàng tự chủ sổ tài khoản | KB-01, KB-02, KB-04: A và B tự ghi nợ, ghi có trên sổ của mình; trung tâm chỉ lưu biên nhận và kết quả | Đạt |
| TĐ2 Đúng tiền khi gửi lại, mất phản hồi | KB-02: một lần ghi có sau mất phản hồi và thử lại; KB-04: gửi lại lệnh bị chặn trả cùng kết quả, không giải phóng hay trừ sổ thêm | Đạt với các tình huống đã thử |
| TĐ3 Không bị chặn bởi bên đang ngừng | KB-02 và các phép thử đã lưu: khi B ngừng, A giữ tiền và tiếp tục hoạt động, lệnh hoàn tất khi B phục hồi | Đạt một phần: chưa đo ảnh hưởng tới lệnh gửi các ngân hàng khác trong lúc B ngừng |
| TĐ4 Đúng vai trò các bên | Thiết kế ở Phần 3, Phần 4; không cần phép đo | Đạt theo thiết kế |
| TĐ5 Nghĩa vụ đúng kỳ, truy vết được | KB-01, KB-02 nối được biên nhận, kết quả chuyển mạch và sổ hai ngân hàng | Chưa đo phần bù trừ, quyết toán trong Phần 5 |
| TĐ6 Xác thực và phạm vi quyền | KB-01, KB-02, KB-03 và phép thử đầu-cuối của KB-04 dùng lệnh ký Ed25519 của thành viên đang hoạt động | Một phần: chưa đo các nhánh từ chối trong Phần 5 |
| TĐ7 Sẵn sàng và mở rộng tại trung tâm | KB-03: số bản sao tăng theo tải, không mất mã lệnh đã nhận sau khi dừng pod và chuyển bản chính; tỷ lệ HTTP 201 chỉ 53,63% ở 96 yêu cầu đồng thời. KB-04: khóa giữ đúng ngưỡng khi xử lý đồng thời | Một phần: đúng dữ liệu nhưng chưa ổn định về tiếp nhận ở mức tải đã thử |
| TĐ8 Độ phức tạp, chi phí | Toàn hệ thống chạy trên một máy: k3s một nút và năm bản triển khai Docker | Chấp nhận được cho thực nghiệm |

<!-- KB-03/S1, S2: cập nhật dòng TĐ7 khi có kết quả S1 (tự co giãn) và S2 (tắt bản chính khi đang tải) -->

### 5.6.2. Theo yêu cầu đối với phần phân tán

*Bảng 5.12. Đối chiếu kết quả với yêu cầu YC1–YC12*

| Mã | Yêu cầu | Bằng chứng | Đánh giá |
| --- | --- | --- | --- |
| YC1 | Chỉ thành viên hợp lệ được gửi lệnh | KB-01: lệnh ký của thành viên đang hoạt động được tiếp nhận | Một phần: chưa đo nhánh từ chối trong Phần 5 |
| YC2 | Toàn vẹn và chống phát lại | Không có kịch bản riêng | Chưa đo trong Phần 5 |
| YC3 | Gửi lại không tạo tác động thứ hai | KB-02: gửi lại cùng mã thanh toán, B có một bản ghi tiền đến; KB-04: gửi lại không tạo lượt mới | Đạt với các tình huống đã thử |
| YC4 | Mất phản hồi không dẫn tới kết luận sai | KB-02: trung tâm ghi chưa rõ, A giữ tiền, sau thử lại chỉ một lần ghi có | Đạt |
| YC5 | Lệnh đã nhận không bị mất | KB-02: khởi động lại tiến trình chuyển mạch, lệnh hoàn tất ở lượt thứ hai; KB-03: 1.183 mã đã nhận HTTP 201 đều tồn tại đúng một lần | Đạt với các sự cố đã thử |
| YC6 | Mỗi giao dịch thuộc đúng một kỳ | Không có kịch bản riêng | Chưa đo trong Phần 5 |
| YC7 | Quyết toán đúng thứ tự, đủ nguồn, đúng một lần | Không có kịch bản riêng | Chưa đo trong Phần 5 |
| YC8 | Phân tách quyền và phạm vi dữ liệu | Không có kịch bản riêng | Chưa đo trong Phần 5 |
| YC9 | Chịu lỗi cơ sở dữ liệu trung tâm | KB-03: chuyển bản chính sau đợt tải, cả ba bản trở lại sẵn sàng, không mất mã đã nhận; lần đo trước: gián đoạn ghi khoảng 23 giây, không mất lệnh nào trong 32.910 lệnh đã nhận HTTP 201 | Đạt với lỗi một pod cơ sở dữ liệu trên một nút |
| YC10 | Mở rộng ngang mà không xử lý trùng | KB-03: cổng vào 7 lên 10 bản, tiến trình bàn giao 1 lên 10 bản, mỗi mã lệnh tồn tại một lần | Một phần: chưa duy trì được tiếp nhận ổn định ở 96 yêu cầu đồng thời |
| YC11 | Truy vết và đối soát | KB-01, KB-02: một mã giao dịch nối bản ghi ở A, trung tâm và B | Một phần: chưa truy tới kỳ bù trừ và bút toán quyết toán |
| YC12 | Kiểm soát hạn mức và tần suất nhất quán giữa các bản sao | KB-04: tám lệnh đồng thời chỉ một lệnh qua, một lần gọi ghi có; lệnh vượt bị chặn trước khi gọi B | Đạt trên cơ sở dữ liệu dùng chung; chưa đo nhiều bản sao dưới tải |

<!-- KB-03/S1, S2: cập nhật dòng YC9 (S2) và YC10 (S1) khi có kết quả -->

Trong các kịch bản đã chạy, ràng buộc 1, 2 và 4 ở mục 1.4.2 được giữ: số dư khả dụng không âm, chỉ ngân hàng quản lý tài khoản thay đổi số dư; mỗi lệnh có tối đa một lần ghi có và một lần ghi nợ; A chỉ ghi nợ khi lệnh được chấp nhận và chỉ giải phóng khoản giữ khi lệnh bị từ chối. Ràng buộc 3 được kiểm tra gián tiếp qua đối chiếu mã lệnh sau sự cố ở KB-03. Ràng buộc 5 và 6 thuộc bù trừ và quyết toán, chưa được kiểm chứng trong Phần 5.

### 5.6.3. Giới hạn của thực nghiệm

Kết quả phải được đọc cùng cấu hình và phạm vi của từng phép thử. Toàn bộ thực nghiệm chạy trên một máy phát triển, mỗi kịch bản chạy một lượt. HTTP 201 đo việc tiếp nhận lệnh. Để đánh giá năng lực xử lý chuyển tiền hoàn chỉnh, cần đo đến khi hai ngân hàng đều cập nhật sổ, qua nhiều cặp ngân hàng và dưới các mức đồng thời khác nhau. Kiểm chứng chịu lỗi trên nhiều máy vật lý cần tách riêng ảnh hưởng của tiến trình chuyển mạch, cơ sở dữ liệu và đường truyền. Bốn kịch bản chưa bao gồm bù trừ, quyết toán và các nhánh từ chối của xác thực. Kết quả đủ để khẳng định các hành vi phân tán đã thiết kế trong những tình huống đã thử, nhưng chưa đủ để cam kết chỉ số khi vận hành thật.
