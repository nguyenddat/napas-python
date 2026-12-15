# 6. KẾT LUẬN

## 6.1. Kết quả đạt được theo tiêu chí hệ phân tán

Đề tài đã xây dựng mô hình chuyển tiền liên ngân hàng trong đó mỗi ngân hàng giữ sổ tài khoản riêng và trung tâm điều phối qua thông điệp có chữ ký. Bốn luồng xác thực thành viên, chuyển mạch, bù trừ và quyết toán đã được cài đặt theo giải pháp đã chọn ở Phần 3 và thiết kế ở Phần 4. Mục này đánh giá kết quả theo các tiêu chí kinh điển của một hệ phân tán [22], [23]: tính trong suốt, khả năng mở rộng, tính sẵn sàng và chịu lỗi, tính nhất quán, xử lý đồng thời, bảo mật, tính mở và tính không đồng nhất.

Với mỗi tiêu chí, mục này nêu ý nghĩa của tiêu chí trong giao dịch của Đạt (ngân hàng A) và Hiếu (ngân hàng B), cơ chế **đã triển khai**, bằng chứng và mức đạt. Mức đạt dùng ba giá trị. **Đạt** khi Phần 5 có bằng chứng cho tình huống chính. **Đạt một phần** khi cơ chế đã cài đặt nhưng bằng chứng chỉ bao phủ một số nhánh hoặc chỉ số đo chưa đạt mong muốn. **Chưa đo** khi Phần 5 chưa có kịch bản tương ứng. Đánh giá theo tiêu chí chọn giải pháp TĐ1–TĐ8 và yêu cầu YC1–YC12 đã có ở Bảng 5.13 và Bảng 5.14, mục này chỉ dẫn chiếu. Mọi số liệu được đo trên một máy phát triển.

### 6.1.1. Tính trong suốt

**Ý nghĩa.** Đạt chỉ dùng ứng dụng của ngân hàng A. Đạt không cần biết lệnh đi qua bao nhiêu dịch vụ, bản sao nào xử lý hay bản cơ sở dữ liệu nào đang nhận ghi. Với ngân hàng A, trung tâm là một đầu mối duy nhất.

**Cơ chế đã triển khai.**

- **Trong suốt truy cập.** Mọi thao tác của ngân hàng dùng cùng một cách gọi: HTTP, thông điệp pacs.008 hoặc yêu cầu tra cứu có chữ ký, kèm khóa chống trùng. Gửi lệnh, tra trạng thái, đồng bộ danh bạ và đọc báo cáo bù trừ đều đi qua cổng vào (Bảng 4.3, Bảng 4.15).
- **Trong suốt vị trí.** Ngân hàng chỉ biết hai cổng công bố của trung tâm, còn trung tâm chỉ biết một địa chỉ đã khai báo của mỗi ngân hàng. A nhận diện B bằng mã trong danh bạ. Bên trong trung tâm, nginx chọn pod theo số kết nối và ứng dụng ghi qua một địa chỉ luôn trỏ tới bản chính hiện tại (mục 4.1, Bảng 4.11, Bảng 4.17).
- **Trong suốt nhân bản.** Các dịch vụ chạy nhiều bản sao không giữ trạng thái. Cơ sở dữ liệu trung tâm có hai bản dự phòng do PostgreSQL tự nhân bản (mục 4.2.1, mục 4.4.6). Ngân hàng không biết bản sao nào phục vụ mình.
- **Trong suốt lỗi.** Lỗi tạm thời được che bằng cách gửi lại cùng nội dung và cùng khóa. Lần gửi sau nhận lại biên nhận cũ. Tiến trình bàn giao thử lại cùng mã lệnh (mục 4.3, mục 4.4.5). Thiết kế cố ý không che hoàn toàn: khi kết quả chưa rõ, A và Đạt thấy trạng thái “đang xử lý” thay vì một kết quả đoán trước. Trong lúc chuyển bản chính, cổng vào trả lỗi 503 để ngân hàng gửi lại.
- **Trong suốt đồng thời.** Nhiều ngân hàng và nhiều khách hàng gửi lệnh cùng lúc mà không cần phối hợp với nhau. Khóa ghi hẹp trên cơ sở dữ liệu dùng chung chỉ tuần tự hóa các thao tác chạm cùng một lệnh, một tài khoản hoặc một kỳ (Bảng 4.12).

**Bằng chứng.** Ở KB-01, Đạt chỉ thao tác với ngân hàng A. Lệnh đi qua cổng vào, tiến trình bàn giao và chuyển mạch rồi đến B, và một mã giao dịch nối được bản ghi ở ba nơi. Ở KB-02, tiến trình chuyển mạch khởi động lại giữa chừng. A chỉ thấy lệnh chưa rõ kết quả rồi chấp nhận, với cùng mã thanh toán. Ở KB-03, sau khi dừng một pod chuyển mạch và chuyển bản chính cơ sở dữ liệu, ngân hàng vẫn gửi tới cùng cổng và các bản sao còn lại tiếp tục phục vụ. Phần minh họa giao diện của KB-02 (mục 5.3.3) quan sát cùng tình huống từ phía Đạt và người vận hành.

Trên giao diện (mục 5.3.3), khi B trả lời trễ, màn hình của Đạt khóa ở “Đang chờ xác nhận”. Đạt thoát ra rồi đăng nhập lại vẫn thấy lệnh “Đang xử lý” với khoản giữ 500.000 đồng. Trang vận hành thấy lệnh “Chưa rõ kết quả” trong khi trung tâm tự gửi lại cùng mã lệnh tới lượt thứ 6; Hiếu chỉ được cộng tiền một lần (Bảng 5.6). Ở S2, khi bản chính cơ sở dữ liệu bị tắt, các ngân hàng vẫn gửi tới cùng cổng; 506 lệnh chưa rõ kết quả được ngân hàng tự gửi lại cùng khóa và có đúng một kết quả, khách hàng không phải thao tác lại (Bảng 5.10).

**Mức đạt.** Đạt với trong suốt truy cập, vị trí và nhân bản. Đạt một phần với trong suốt lỗi và đồng thời. Lỗi vẫn lộ ra dưới dạng phản hồi 503 hoặc trạng thái chưa rõ. Ở 96 yêu cầu đồng thời, gần một nửa số yêu cầu nhận lỗi 503 (Bảng 5.7).

### 6.1.2. Khả năng mở rộng

**Ý nghĩa.** Khi nhiều khách hàng của A và của các ngân hàng khác cùng chuyển tiền, trung tâm phải tăng năng lực xử lý mà vẫn không xử lý trùng lệnh của Đạt. Thêm một ngân hàng thành viên không được buộc các ngân hàng cũ thay đổi.

**Cơ chế đã triển khai.** Dịch vụ HTTP không giữ trạng thái và co giãn theo CPU bằng HPA. Tiến trình bàn giao co giãn theo độ dài hàng đợi bằng KEDA (mục 4.4.7, Bảng 4.13). Nhiều tiến trình nhận việc song song nhờ khóa dòng bỏ qua dòng đang bị khóa (mục 4.3.3). Khóa được đặt theo lệnh, không theo ngân hàng, nên hai lệnh khác nhau của A ghi song song (Bảng 4.12). Dữ liệu khách hàng phân mảnh ngang theo ngân hàng (mục 4.2.2). Liên kết hình sao giúp thêm ngân hàng chỉ cần một bản triển khai mới, thủ tục gia nhập tại dịch vụ thành viên và một địa chỉ nhận lệnh khai báo tại trung tâm (mục 4.1, mục 4.4.1). Ngân hàng cũ nhận ngân hàng mới qua danh bạ.

**Bằng chứng.** Ở KB-03, số bản sao mong muốn của cổng vào tăng từ 7 lên 10, của tiến trình bàn giao từ 1 lên 10. Mỗi mã trong 1.183 mã lệnh đã nhận HTTP 201 tồn tại đúng một lần. Tỷ lệ HTTP 201 chỉ đạt 53,63% ở 96 yêu cầu đồng thời (Bảng 5.7). Lần đo trước trên cụm kind bốn nút đạt 171,8 yêu cầu/giây với 100% HTTP 201, hàng đợi tồn tối đa 1.610 lệnh rồi về 0 khi vẫn phát tải (Bảng 5.11). Ở S1, 501 khách hàng của năm ngân hàng tạo 3.349 lệnh trong khoảng 8 phút 40 giây, trung bình 6,4 và cao nhất 12,2 lệnh hoàn tất mỗi giây. Cổng vào tăng từ 3 lên 10 bản, tra cứu thành viên từ 2 lên 6, chuyển mạch từ 2 lên 5, tiến trình bàn giao từ 1 lên 10, rồi tất cả trở về mức tối thiểu khoảng 9 phút sau khi ngừng tải (Hình 5.8). Cả 3.349 lệnh được chấp nhận, mỗi lệnh có đúng một lần ghi nợ, một lần ghi có và nằm trong đúng một kỳ bù trừ. Đổi lại, 1.196 lần gửi thông điệp và 11.721 lần tra cứu tên người nhận bị từ chối 503. Độ trễ tới kết quả cuối có P95 486 giây (Bảng 5.9).

**Mức đạt.** Đạt một phần. Cơ chế co giãn hoạt động và giữ đúng dữ liệu: ở S1, số bản sao tăng theo tải, giảm sau tải và không lệnh nào bị xử lý trùng hay mất. Tuy vậy, chưa giữ được tỷ lệ tiếp nhận ổn định ở 96 yêu cầu đồng thời trên một nút. Ở S1, cổng vào và tra cứu thành viên chạm mức trần số bản sao trong khi cả cụm chỉ có CPU của một máy, nên phần tải vượt khả năng bị từ chối 503 và kết quả cuối đến chậm. Mọi lệnh ghi vẫn đi qua một bản chính cơ sở dữ liệu. Cấp số thứ tự bù trừ là một điểm tuần tự. Số kết nối tối đa 351 đã gần giới hạn 400 của bản chính và bộ gom kết nối mới ở mức dự kiến (mục 4.4.7). Chưa đo theo số ngân hàng tăng dần và chưa có TPS chuyển tiền hoàn tất đầu-cuối.

### 6.1.3. Tính sẵn sàng và chịu lỗi

**Ý nghĩa.** Khi một bản sao dịch vụ, một tiến trình nền hoặc bản chính cơ sở dữ liệu của trung tâm hỏng, A vẫn gửi được lệnh và lệnh đã có biên nhận không bị mất. Khi B ngừng, A vẫn phục vụ Đạt, còn khoản giữ chờ B phục hồi.

**Cơ chế đã triển khai.** Chuỗi giao dịch cục bộ giữ tiền trước thay cho cam kết hai pha, nên không bên nào giữ khóa qua mạng (mục 3.4.1). Biên nhận và việc bàn giao được ghi trong cùng một giao dịch theo mẫu hộp thư đi. Việc có thời hạn giữ, token rào chắn và thử lại lùi dần (mục 4.3.3). Chuyển mạch ghi ý định trước khi gọi B (mục 4.4.2). Cơ sở dữ liệu trung tâm nhân bản đồng bộ theo số đông và tự chuyển bản chính (mục 4.4.6). Khi đang chạy, kiểm tra sẵn sàng của pod chỉ xét chính tiến trình. Các dịch vụ cập nhật cuốn chiếu và giới hạn số pod gián đoạn tự nguyện (Bảng 4.11, Bảng 4.17).

**Bằng chứng.** Ở KB-02, tiến trình chuyển mạch khởi động lại và lệnh hoàn tất ở lượt thứ hai với đúng một bản ghi tiền đến tại B. Các phép thử đã lưu cho thấy khi B ngừng, A giữ tiền cho tới khi B hoạt động lại và việc chuyển tiền hoàn tất (mục 5.3.2). Ở KB-03, sau khi dừng pod chuyển mạch, các bản sao còn lại tiếp tục phục vụ, cụm bầu được bản chính mới và 1.183 mã lệnh đã nhận đều còn. Lần đo trước với pod PostgreSQL chính bị xóa cưỡng bức cho thời gian gián đoạn ghi khoảng 23 giây, 307 lỗi 503 trên 33.217 yêu cầu và không mất lệnh nào trong 32.910 lệnh đã nhận HTTP 201 (Bảng 5.11).

Ở S2, bản chính napas-db-1 bị xóa cưỡng bức khi đang tải. napas-db-2 được nâng lên sau 23,8 giây, napas-db-1 trở lại làm bản dự phòng sau 64,7 giây và cụm khỏe lại đủ ba bản. Khoảng không ghi được kéo dài khoảng 27 giây; trong 30 giây đầu có 54 phản hồi 503. Cả 1.935 biên nhận mà ngân hàng giữ đều còn trong cơ sở dữ liệu trung tâm, mỗi biên nhận ứng với đúng một lệnh chuyển mạch, và 1.935 lệnh được chấp nhận đều khớp sổ hai bên (Bảng 5.10, Hình 5.10).

**Mức đạt.** Đạt với lỗi một tiến trình và lỗi một pod cơ sở dữ liệu. Chưa đo với mất cả máy và phân vùng mạng kéo dài. Ba bản PostgreSQL nằm chung một node, nên mất máy làm dừng cả trung tâm. Do liên kết hình sao, trung tâm là điểm hỏng đơn ở cấp site: khi trung tâm dừng, không ngân hàng nào chuyển được tiền liên ngân hàng. Sao lưu và khôi phục về thời điểm bất kỳ mới ở mức dự kiến.

### 6.1.4. Tính nhất quán

**Ý nghĩa.** Ba sổ tại A, trung tâm và B phải khớp nhau. Đạt bị trừ 500.000 đồng đúng một lần khi và chỉ khi Hiếu được cộng 500.000 đồng đúng một lần, kể cả khi phản hồi bị mất. Mỗi giao dịch thuộc đúng một kỳ bù trừ và mỗi kỳ được quyết toán đúng một lần.

**Cơ chế đã triển khai.** Mức nhất quán được chọn theo nhóm thao tác (Bảng 1.6). Tại trung tâm, nhất quán mạnh dựa vào một nơi ghi, ràng buộc duy nhất và lệnh commit chờ ít nhất một bản dự phòng (mục 4.2.1, mục 4.4.6). Giữa các site, sổ đạt nhất quán cuối cùng qua chống trùng tại nơi ghi và đối soát theo cùng mã lệnh (mục 4.3). Khoản giữ ngăn Đạt chi vượt trong khoảng chưa rõ. Bù trừ dùng danh sách có thứ tự và ảnh chụp tại điểm chốt (mục 4.3.4). Quyết toán ghi tuần tự dưới một khóa ghi (mục 4.4.4).

**Bằng chứng.** KB-01 cho số dư khớp ở cả ba mốc (Bảng 5.4). Ở KB-02, trong khoảng chưa rõ, B đã có 900.000 đồng trong khi A vẫn giữ 500.000 đồng. Sau đối soát, A còn 700.000 đồng, B có 900.000 đồng và đúng một bản ghi tiền đến (Bảng 5.5). Ở KB-04, sau hai lệnh bị chặn, số dư hai bên giữ nguyên và B chỉ có một bản ghi ghi có (Bảng 5.12). Ở S1 và S2, 3.349 và 1.935 lệnh khớp ở ngân hàng gửi, trung tâm và ngân hàng nhận; mỗi lệnh thuộc đúng một kỳ bù trừ và vị thế ròng mỗi kỳ bằng 0 (Bảng 5.9, Bảng 5.10). Ràng buộc 1, 2, 4 và 5 ở mục 1.4.2 được giữ, ràng buộc 3 được kiểm tra gián tiếp (mục 5.6.2).

**Mức đạt.** Đạt với luồng chuyển mạch trong các tình huống đã thử. Bù trừ được đối chiếu ở mức mỗi lệnh thuộc đúng một kỳ trong S1, S2. Quyết toán, tức ràng buộc 6, chưa được đo vì Phần 5 chưa có kịch bản riêng. Thay đổi trạng thái thành viên xảy ra đúng lúc ghi biên nhận chưa được chặn nguyên tử (mục 4.4.1). Kết quả mâu thuẫn từ ngân hàng nhận chưa được kiểm chứng.

### 6.1.5. Xử lý đồng thời

**Ý nghĩa.** Nhiều bản sao cổng vào, nhiều tiến trình bàn giao và nhiều người vận hành có thể cùng chạm một lệnh hoặc một kỳ. Lệnh của Đạt vẫn chỉ có một biên nhận và một lần gọi ghi có. Một kỳ chỉ được quyết toán một lần.

**Cơ chế đã triển khai.** Các khóa tư vấn theo khóa chống trùng, nonce, MsgId và UETR được lấy theo thứ tự cố định nên không gây bế tắc (mục 4.3.1). Hàng đợi bàn giao dùng khóa dòng bỏ qua dòng đang bị khóa và token rào chắn. Kết quả một lệnh được khóa theo mã lệnh. Bước cấp số thứ tự có khóa riêng giữ tới commit. Dịch vụ bù trừ và quyết toán dùng một khóa ghi chung. Kiểm soát tần suất khóa theo tài khoản gửi (Bảng 4.12, mục 4.4.2).

**Bằng chứng.** Ở KB-04, tám lệnh khác mã của cùng một tài khoản gửi được gửi đồng thời. Kết quả có một lệnh chấp nhận, bảy lệnh bị từ chối và chỉ một lần gọi ghi có (Bảng 5.12). Ở KB-03, mỗi mã lệnh đã nhận HTTP 201 tồn tại đúng một lần dù có 96 yêu cầu chờ phản hồi cùng lúc.

**Mức đạt.** Đạt với tiếp nhận và chuyển mạch. Chưa đo với chốt kỳ và quyết toán đồng thời. Thời gian chờ khóa khi tải lớn và khi chuyển mạch chạy nhiều bản sao dưới tải chưa được đo riêng.

### 6.1.6. Bảo mật

**Ý nghĩa.** Trung tâm phải biết chắc lệnh 500.000 đồng do A lập, nội dung không bị sửa và không bị phát lại. B chỉ ghi có theo yêu cầu của trung tâm. Mỗi ngân hàng chỉ đọc được dữ liệu của mình, và khóa ký của A không bị lộ.

**Cơ chế đã triển khai.** Chữ ký Ed25519 được tính trên nội dung gồm giá trị băm SHA-256 của nguyên bản XML, nonce, thời điểm và khóa chống trùng (mục 4.4.1). Cổng vào tra cứu tư cách thành viên ở mỗi lệnh. Thành viên chỉ được kích hoạt sau khi chứng minh sở hữu khóa. Mỗi cặp thành phần có khóa riêng. Phiên cổng thành viên, chữ ký ngân hàng và phiên vận hành là ba loại quyền tách biệt (Bảng 4.15, Bảng 4.16). Khóa riêng chờ giao được mã hóa AES-GCM và chỉ giao một lần. nginx giới hạn tần suất yêu cầu (Bảng 4.14).

**Bằng chứng.** Cả bốn kịch bản đều dùng lệnh ký Ed25519 của thành viên đang hoạt động, và A chỉ chốt sổ theo trạng thái đọc qua yêu cầu có chữ ký. Các nhánh từ chối như ký sai khóa, sửa nội dung, phát lại thông điệp và dùng sai loại thông tin xác thực chưa có kịch bản trong Phần 5 (YC1, YC2, YC8 trong Bảng 5.14).

**Mức đạt.** Đạt một phần. Đường truyền vẫn dùng HTTP, TLS hoặc mTLS mới ở mức dự kiến. Khóa ký trong môi trường phát triển là dữ liệu giả. OpenBao chưa được gắn vào cụm thực nghiệm và hệ thống không dùng HSM.

### 6.1.7. Tính mở và tính không đồng nhất

**Ý nghĩa.** Ngân hàng A và B có thể dùng phần mềm lõi khác nhau. Để nối vào trung tâm, mỗi ngân hàng chỉ cần tuân theo hợp đồng giao tiếp đã công bố, không phụ thuộc cách cài đặt bên trong của bên kia. Thành phần trong trung tâm cũng phải thay được riêng lẻ.

**Cơ chế đã triển khai.** Giao tiếp dùng các chuẩn mở: HTTP, ISO 20022 pacs.008.001.08 [4], chữ ký Ed25519 [20], UUID [12] và trường khóa chống trùng theo bản nháp IETF [7]. Hợp đồng giữa ngân hàng và trung tâm gồm gửi lệnh, tra trạng thái, đồng bộ danh bạ, đọc báo cáo bù trừ và điểm nhận yêu cầu ghi có tại ngân hàng (Bảng 4.3). Các dịch vụ trung tâm chỉ gọi nhau qua HTTP, không nạp mã nguồn của nhau (mục 4.1). Hệ thống chạy trên hai nền khác nhau: trung tâm trên k3s với CloudNativePG, ngân hàng trên Docker Compose với PostgreSQL riêng (mục 4.6, Bảng 3.20).

**Bằng chứng.** KB-01, KB-02 và phép thử đầu-cuối của KB-04 dùng hai ngân hàng mô phỏng, mỗi bên một kho PostgreSQL riêng, chỉ trao đổi với trung tâm qua HTTP theo hợp đồng trên.

**Mức đạt.** Đạt một phần. Năm ngân hàng dùng chung một cài đặt, nên chưa thử một ngân hàng có phần mềm khác. Hệ thống chỉ nhận một phiên bản thông điệp. Kết quả tra cứu trạng thái trả về dạng JSON, chưa dùng thông điệp báo trạng thái của ISO 20022. Cách ký là quy ước riêng của đề tài.

### 6.1.8. Tổng hợp

Bảng 6.1 tóm tắt mức đạt của từng tiêu chí.

*Bảng 6.1. Tổng hợp kết quả theo tiêu chí hệ phân tán*

| Tiêu chí | Cơ chế chính đã triển khai | Bằng chứng | Mức đạt |
| --- | --- | --- | --- |
| Trong suốt truy cập, vị trí, nhân bản | Một cổng vào với giao thức ký thống nhất; nginx; địa chỉ ghi trỏ tới bản chính hiện tại (mục 4.1, 4.4.6) | KB-01, KB-03 | Đạt |
| Trong suốt lỗi, đồng thời | Gửi lại cùng khóa nhận kết quả cũ; thử lại cùng mã lệnh; khóa ghi hẹp (mục 4.3, Bảng 4.12) | KB-02 (cả giao diện), KB-03, S2 | Đạt một phần: lỗi lộ ra dưới dạng 503 và trạng thái chưa rõ; ngân hàng tự gửi lại, khách hàng không thao tác lại |
| Khả năng mở rộng | Dịch vụ không giữ trạng thái; HPA, KEDA; phân mảnh sổ theo ngân hàng (mục 4.2.2, 4.4.7) | KB-03, S1, Bảng 5.11 | Đạt một phần: số bản sao tăng tới mức trần rồi giảm, 3.349 lệnh đúng một lần; tiếp nhận chưa ổn định khi vượt CPU một máy; một bản chính nhận ghi |
| Tính sẵn sàng và chịu lỗi | Saga giữ tiền trước; hộp thư đi; token rào chắn; nhân bản đồng bộ, tự chuyển bản chính (mục 3.4.1, 4.3.3, 4.4.6) | KB-02, KB-03, S2, Bảng 5.11 | Đạt với lỗi một tiến trình, một pod cơ sở dữ liệu (S2: khoảng 27 giây không ghi được, không mất biên nhận); chưa đo khi mất máy |
| Tính nhất quán | Nhất quán mạnh tại trung tâm; nhất quán cuối cùng giữa các site; khoản giữ (Bảng 1.6, mục 4.3) | KB-01, KB-02, KB-04, S1, S2 | Đạt với chuyển mạch và phân kỳ bù trừ; chưa đo quyết toán |
| Xử lý đồng thời | Khóa tư vấn theo thứ tự cố định; bỏ qua dòng đang khóa; khóa ghi quyết toán (Bảng 4.12) | KB-04, KB-03 | Đạt với tiếp nhận, chuyển mạch; chưa đo với chốt kỳ, quyết toán |
| Bảo mật | Ed25519, nonce, cửa sổ thời gian; chứng minh sở hữu khóa; khóa theo cặp thành phần (mục 4.5) | KB-01 đến KB-04, nhánh hợp lệ | Đạt một phần: chưa đo nhánh từ chối; chưa có TLS |
| Tính mở và tính không đồng nhất | Chuẩn mở; hợp đồng HTTP giữa các site và giữa dịch vụ; hai nền triển khai (mục 4.1, 4.6) | KB-01, KB-02, KB-04 | Đạt một phần: các ngân hàng dùng chung một cài đặt |



### 6.1.9. Đối chiếu với mục tiêu học tập

Các mục tiêu học tập nêu ở mục 1.2 được đáp ứng như sau.

- **Nắm vững nghiệp vụ chuyển tiền liên ngân hàng.** Phần 2 mô tả đường đi của lệnh qua bốn luồng, phân biệt chuyển mạch, bù trừ và quyết toán (Hình 2.2, Bảng 2.12). Đạt.
- **Phân tích kiến trúc phân tán.** Dữ liệu của mỗi bên và thông tin cần trao đổi được xác định ở Bảng 1.1, Bảng 1.3, Bảng 4.1 và Bảng 4.5, với nguyên tắc mỗi dữ liệu có đúng một nơi ghi. Đạt.
- **Nhận diện khó khăn và đề xuất giải pháp.** Các sự cố ở Bảng 1.2 được xử lý bằng các kỹ thuật chọn ở Phần 3 và thiết kế ở Phần 4. Kết quả đối với mất phản hồi, gửi lại và xử lý đồng thời được đánh giá ở mục 6.1.3 đến 6.1.5. Đạt với luồng chuyển mạch.
- **Vận dụng các phương pháp bảo mật.** Xác thực thành viên, bảo vệ khóa, kiểm tra toàn vẹn và chống phát lại được thiết kế ở mục 4.5 và đánh giá ở mục 6.1.6. Đạt một phần do chưa có thực nghiệm cho các nhánh từ chối.
- **Đánh giá giải pháp bằng thực nghiệm.** Bốn kịch bản ở Phần 5 có tình huống gây lỗi, kết quả dự đoán và kết quả đo. Mục 6.1.1 đến 6.1.8 đối chiếu kết quả với từng tiêu chí hệ phân tán và nêu giới hạn. Đạt một phần do chưa có kịch bản cho bù trừ, quyết toán và toàn bộ thực nghiệm chạy trên một máy.

## 6.2. Hạn chế

Kết quả phải được đọc cùng cấu hình và phạm vi của từng phép thử. HTTP 201 đo việc tiếp nhận lệnh. Ở 96 yêu cầu đồng thời, hệ thống giữ đúng dữ liệu nhưng chưa duy trì được tiếp nhận ổn định. Chưa có TPS hoặc độ trễ chuyển tiền hoàn tất đầu-cuối.

Toàn bộ hệ thống chạy trên một máy. Ba bản PostgreSQL trung tâm nằm chung một node, nên cơ chế chuyển đổi dự phòng không bảo vệ khi mất cả máy. Liên kết hình sao làm trung tâm trở thành điểm hỏng đơn ở cấp site. Bốn kịch bản chưa bao gồm bù trừ, quyết toán và các nhánh từ chối của xác thực, nên tính nhất quán của bù trừ, quyết toán và phần bảo mật ở nhánh từ chối mới được bảo đảm bằng thiết kế (mục 6.1.4, mục 6.1.6).

Tính trong suốt lỗi chỉ đạt một phần: ngân hàng gửi vẫn thấy lỗi 503 khi chuyển bản chính và thấy trạng thái chưa rõ khi ngân hàng nhận chậm. Năm ngân hàng dùng chung một cài đặt, nên tính không đồng nhất của các ngân hàng thành viên chưa được kiểm chứng.

Một số cơ chế mới ở mức dự kiến: mã hóa đường truyền bằng TLS hoặc mTLS, sao lưu và khôi phục về thời điểm bất kỳ, bộ gom kết nối cơ sở dữ liệu và gắn OpenBao vào cụm thực nghiệm. Kiểm soát giao dịch bất thường chỉ dựa trên hai ngưỡng cấu hình. Sổ quyết toán vẫn thuộc mô hình mô phỏng và dữ liệu thử nghiệm là dữ liệu giả.

## 6.3. Hướng phát triển

Để đánh giá năng lực xử lý chuyển tiền hoàn chỉnh, cần đo đến khi hai ngân hàng đều cập nhật sổ, qua nhiều cặp ngân hàng và dưới các mức đồng thời khác nhau. Kiểm chứng chịu lỗi trên nhiều máy vật lý cần tách riêng ảnh hưởng của tiến trình chuyển mạch, cơ sở dữ liệu và đường truyền. Cần bổ sung kịch bản cho chốt kỳ khi còn lệnh chưa rõ, quyết toán thiếu nguồn, quyết toán đồng thời và các nhánh từ chối của xác thực để đo các tiêu chí còn ở mức chưa đo. Một ngân hàng cài đặt độc lập, chỉ dựa trên hợp đồng giao tiếp đã công bố, sẽ kiểm chứng tính mở và tính không đồng nhất.

Kiểm soát giao dịch bất thường cần thêm quản lý phiên bản chính sách, xem xét cảnh báo và đối chiếu quyết định với dữ liệu lịch sử để trở thành quy trình nghiệp vụ. Về hạ tầng, nhóm dự kiến bổ sung mã hóa đường truyền, sao lưu định kỳ, bộ gom kết nối và kho khóa tập trung trong cụm. Về thông điệp, có thể trả kết quả theo thông điệp báo trạng thái của ISO 20022 thay cho dạng JSON hiện tại.
