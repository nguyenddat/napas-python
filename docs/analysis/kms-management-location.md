# Phân loại quản lý khóa theo nơi quản lý và cấu trúc khóa

**Ghi chú phân tích nền, 13/12/2026, trước quyết định OpenBao.** Các mô tả “hiện tại/chưa có KMS” bên dưới
là baseline AES tại thời điểm phân tích; không phải trạng thái runtime sau triển khai Transit. Hai trục dưới đây độc lập và có thể kết hợp.
Các ví dụ ngân hàng/NAPAS tương lai là giả định thiết kế, không mô tả hệ thống NAPAS thực tế.

**Quyết định kiến trúc tiếp nối:** xem [ADR OpenBao Transit cho escrow khóa chờ giao](../architecture/adr-key-management.md).
Thiết kế đã review và được bàn giao; implementation dev và acceptance đã chạy, đang chờ review implementation độc lập.
Trạng thái hiện hành nằm ở [runbook](../services/participants/handbook/kms-local.md); phần phân loại bên dưới giữ vai trò phân tích nền.

## 1. Nơi quản lý: phân loại theo thẩm quyền và quyền giữ khóa

Ở đây “nơi” gồm **ai quyết định** sinh/cấp quyền/thu hồi và **ai giữ hoặc có thể sử dụng vật liệu khóa** (custody).
Địa chỉ máy chủ, số container, vùng cloud hoặc số bản sao chỉ là bố trí vật lý.
Một KMS có nhiều replica ở nhiều trung tâm dữ liệu nhưng chung quyền quản trị và chính sách vẫn **tập trung về logic**.
Ngược lại, hai kho cùng đặt trong một datacenter có thể thuộc hai miền quản trị độc lập.

Ba nhóm là khung phân tích của tài liệu này, không tuyên bố một phân loại chuẩn đầy đủ do NIST quy định.
Nền tham khảo về vai trò và trách nhiệm tổ chức là
[NIST SP 800-57 Part 2 Rev.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt2r1.pdf);
khung mô tả thiết kế CKMS là [NIST SP 800-130](https://csrc.nist.gov/pubs/sp/800/130/final).

| Mô hình | Sinh và giữ khóa | Sử dụng và quản trị | Ranh giới sự cố, đánh đổi |
| --- | --- | --- | --- |
| Tập trung | Một cơ quan quản lý chung điều phối sinh/nhập và giữ khóa trong miền của mình | Ứng dụng được cấp quyền dùng khóa; cơ quan chung quản lý chính sách, cấp quyền và vòng đời. Quyền quản trị không nhất thiết đồng nghĩa được xuất plaintext | Dễ thống nhất audit/chính sách; phụ thuộc miền trung tâm. Chiếm quyền quản trị rộng có thể ảnh hưởng nhiều tổ chức; replica tăng sẵn sàng nhưng không tự tách miền tin cậy |
| Phân tán tự chủ theo tổ chức | Mỗi ngân hàng tự sinh/nhập và giữ khóa trong miền riêng | Nhân sự/ứng dụng của ngân hàng chịu quyền ngân hàng; bên ngoài chỉ có quyền đã thỏa thuận | Có thể giới hạn sự cố trong một tổ chức; phải tự vận hành, khôi phục và bảo đảm chất lượng. Không tự có chính sách hoặc khả năng tương tác chung |
| Liên kết nhiều miền tự chủ (federated) | Các bên giữ bộ quản lý và khóa riêng; có cơ chế phối hợp giữa các miền | Mỗi bên giữ quyền quản trị nội bộ; quan hệ liên miền quy định chấp nhận danh tính/public key, cấp quyền, trạng thái và sự cố | Giữ tự chủ nhưng tăng độ phức tạp phối hợp. Sự cố khóa riêng có thể cục bộ; sự cố cơ quan tin cậy/quyền dùng chung vẫn có thể lan rộng. Liên kết không tự cho bên điều phối đọc mọi private key |

**Ví dụ tập trung, phương án tương lai:** NAPAS vận hành dịch vụ khóa chung, cấp quyền cho ứng dụng từng ngân hàng gọi ký.
Khóa có thể không xuất được; phải phân biệt người được gọi ký với người quản trị chính sách. Trung tâm ngừng phục vụ có thể chặn thao tác cần dịch vụ đó.

**Ví dụ phân tán tự chủ, phương án tương lai:** ngân hàng A và B tự sinh khóa ký trong HSM của mình, giữ private key tại đó;
NAPAS nhận public key qua onboarding. HSM A lỗi không trực tiếp làm mất khóa B; việc chỉ đăng ký public key chưa tạo một cơ chế liên kết KMS đầy đủ.

**Ví dụ federated, phương án tương lai:** các ngân hàng tiếp tục giữ khóa riêng, NAPAS và các bên thống nhất xác thực nguồn public key,
quy tắc cập nhật/thu hồi, đối soát trạng thái và xử lý sự cố liên miền. Cần xác định ai có thể thay liên kết danh tính–public key;
nếu miền tin cậy chung bị chiếm, kẻ tấn công có thể giả mạo liên kết dù không lấy được private key ngân hàng.

**Biến thể hỗn hợp** kết hợp các lựa chọn theo loại khóa hoặc giai đoạn vòng đời: ví dụ trung tâm quản lý khóa mã hóa lưu trữ,
ngân hàng quản lý khóa ký. Có giao thức tương tác cũng chưa đủ để kết luận federated: KMIP mô tả giao tiếp giữa ứng dụng và hệ thống quản lý khóa,
không tự quyết định phân quyền giữa các tổ chức. Xem [OASIS KMIP TC](https://www.oasis-open.org/tc-kmip/).

## 2. Cấu trúc khóa: độc lập, bảo vệ bằng khóa khác, dẫn xuất

Trục này hỏi quan hệ mật mã giữa các khóa, không hỏi server nằm ở đâu. Khóa được sinh độc lập vẫn có thể được bọc chung bởi một khóa cha.
“Phẳng” và “phân cấp” là cách mô tả; wrapping và derivation có thể cùng xuất hiện, không phải hai nhóm loại trừ nhau hoặc một taxonomy đầy đủ.

### 2.1. Khóa độc lập, cấu trúc phẳng theo nguồn sinh

Mỗi khóa/cặp khóa sinh ngẫu nhiên độc lập, không tính ra từ một root chung. Ví dụ mỗi ngân hàng sinh một cặp Ed25519 riêng.
Lộ private key A không tự suy ra private key B nếu nguồn ngẫu nhiên và thuật toán an toàn; nhưng cùng runtime bị chiếm có thể lấy cả hai.
Đánh đổi: quản lý nhiều đối tượng, phiên bản, backup và quyền riêng; “độc lập về toán học” không bảo đảm độc lập về vận hành.

### 2.2. Phân cấp bảo vệ: wrapping/encryption

Khóa con sinh độc lập, rồi được mã hóa bằng khóa bảo vệ KEK. Có thể có nhiều tầng: root bảo vệ KEK,
KEK bảo vệ DEK, DEK mã hóa dữ liệu. DEK là khóa mã hóa dữ liệu; KEK bảo vệ khóa khác.
Đây là ví dụ envelope encryption, không có nghĩa mọi hệ thống bắt buộc đủ số tầng này.
Xem [Google Cloud KMS: Envelope encryption](https://docs.cloud.google.com/kms/docs/envelope-encryption).

```text
Root --bọc--> KEK --bọc--> DEK --mã hóa--> dữ liệu
```

**Phân tích ranh giới:** lộ KEK **cùng bản mã khóa con** có thể mở các khóa được KEK bảo vệ; chỉ biết KEK không tái tạo được
khóa con ngẫu nhiên đã mất mọi bản mã/bản sao. Lộ một khóa con không tự khôi phục KEK hoặc khóa anh em với cơ chế an toàn.
Nếu khóa con cũng là KEK của một nhánh, phạm vi ảnh hưởng có thể gồm cả nhánh đó. Khi cấp quyền unwrap quá rộng,
người gọi có thể lấy nhiều khóa dù không biết giá trị KEK. Wrapping hỗ trợ thay khóa bảo vệ mà không nhất thiết đổi khóa ký bên trong;
việc đã bị lộ khóa ký cần quy trình khác, không được giải quyết chỉ bằng bọc lại.

### 2.3. Phân cấp dẫn xuất: KDF/HKDF

Khóa con được tính từ vật liệu gốc và ngữ cảnh, thay vì chỉ sinh độc lập rồi bọc.
HKDF dùng bước extract/expand; trường `info` gắn kết đầu ra với ngữ cảnh ứng dụng.
Ví dụ khái niệm: `HKDF(root, info="bank:A|purpose:storage|version:1")`;
phải phân tách miền theo tổ chức, mục đích, phiên bản bằng encoding không nhập nhằng.
Xem [RFC 5869, §2 và §3.2](https://www.rfc-editor.org/rfc/rfc5869.html#section-3.2).

**Phân tích ranh giới:** biết đủ root và tham số/context thì có thể tính lại các hậu duệ tương ứng, không cần bản mã lưu trữ.
Lộ khóa lá không nên làm lộ root hoặc nhánh anh em với KDF/thiết kế an toàn; lộ nút trung gian có thể lộ hậu duệ của nó.
Khả năng khôi phục từ root giảm nhu cầu lưu từng khóa nhưng làm root thành điểm ảnh hưởng rộng.
Đây không tự có forward secrecy; không coi xóa một khóa con là không thể khôi phục nếu root còn tồn tại.

Có thể dẫn xuất KEK theo miền rồi dùng KEK đó bọc các khóa con ngẫu nhiên. Đây chỉ là ví dụ kết hợp,
không đề xuất tự dẫn xuất seed Ed25519 hoặc thay cơ chế đang chạy trong tác vụ này.

### 2.4. Không nhầm với cây chứng thư PKI

Chuỗi CA → intermediate CA → chứng thư ngân hàng biểu diễn ràng buộc tin cậy được ký/xác minh.
CA ký chứng thư không có nghĩa CA đã mã hóa private key ngân hàng hoặc dẫn xuất nó từ private key CA.
Quy trình kiểm tra chuỗi xác nhận liên kết chủ thể–public key theo chính sách, khác cây bảo vệ hoặc dẫn xuất khóa.
Xem [RFC 5280, §6](https://www.rfc-editor.org/rfc/rfc5280.html#section-6).

## 3. Ánh xạ đúng code NAPAS hiện tại

**Đã triển khai trong bài tập**, đối chiếu `membership.py`, `member_security.py`, `member_access.py` và repository cùng module:

1. Participants trung tâm sinh **cặp Ed25519 độc lập theo thành viên** khi quản trị phê duyệt. Private key dùng ký,
   public key dùng xác minh; đây không phải cặp khóa mã hóa dữ liệu. Chưa tích hợp chữ ký này vào gateway hoặc thanh toán.
2. `NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET` là secret base64 của đúng 32 byte, dùng **trực tiếp AES-256-GCM** mã hóa PEM private key.
   Mỗi lần mã hóa có nonce ngẫu nhiên 12 byte; AAD là UUID thành viên, ràng buộc bản mã với chủ sở hữu.
   Base64 chỉ là biểu diễn; nonce và UUID không phải secret, cũng không tạo khóa con.
3. Bản mã chờ giao nằm ở `participants.key_envelope`; public key ở `participants.public_key`.
   Không có DEK riêng theo thành viên, không KDF/HKDF trong quan hệ bảo vệ các khóa này, không KMS/HSM.
   Scrypt dùng cho **hash mật khẩu đăng nhập**, không phải cây dẫn xuất khóa ký/giao khóa.
4. Phiên thành viên xác định người được claim; endpoint không nhận tổ chức đích. Sau xác minh AEAD, UPDATE có điều kiện
   xóa ciphertext và đặt `key_claimed_at`; chỉ trả PEM sau commit thành công. Public key giữ nguyên.
   Lỗi crypto/commit giữ bản mã; không tự sinh lại khóa legacy hoặc đã claim.

```mermaid
flowchart LR
    S[Secret AES giao khóa chung] -->|mã hóa trực tiếp| A[Bản mã private Ed25519 A chờ giao]
    S -->|mã hóa trực tiếp| B[Bản mã private Ed25519 B chờ giao]
    A -->|claim một lần sau commit| MA[Thành viên A nhận PEM]
    B -->|claim một lần sau commit| MB[Thành viên B nhận PEM]
```

Hai cặp Ed25519 độc lập về nguồn sinh, **đồng thời có quan hệ bảo vệ một tầng**: AES secret chung → các private key chờ giao.
Gọi là “không có phân cấp” sẽ thiếu chính xác; hiện **chưa có phân cấp nhiều tầng đầy đủ**, nhưng đã có quan hệ khóa cha/khóa được bảo vệ giới hạn.
“Bọc” ở đây chỉ việc mã hóa khóa bằng AES-GCM, không tuyên bố dùng thuật toán AES Key Wrap của RFC 3394.
Khác ví dụ envelope nhiều tầng ở trên, khóa được bảo vệ là khóa ký, không phải DEK mã hóa dữ liệu.

Theo **nơi quản lý**, đây là sinh khóa tập trung và giữ hộ tạm thời ở trung tâm, sau đó giao PEM cho thành viên tự giữ.
API admin không được trả private key khi bật cấu hình giao khóa; điều đó không biến runtime trung tâm thành nơi không thể thấy plaintext:
runtime sinh/giải mã vẫn xử lý private key và người chiếm được secret cùng ciphertext có thể mở mọi khóa còn chờ được bảo vệ bởi secret đó.
Chỉ có cookie thành viên không thay thế được quyền quản trị phê duyệt/cấp tài khoản.

Sau claim, bản ghi hiện hành không giữ ciphertext; bên nhận chịu trách nhiệm lưu PEM, nhưng server không chứng minh được họ đã lưu an toàn.
Mất HTTP response sau commit không tải lại được. Backup cũ có thể còn ciphertext và trung tâm từng xử lý plaintext,
vì vậy không thể suy ra độc quyền giữ khóa hoặc xóa sạch mọi bản sao từ sự kiện download.
Đây là **vòng đời kết hợp/chuyển giao custody**, chưa phải federated KMS/PKI hoàn chỉnh: chưa có bộ quản lý khóa tự chủ liên kết,
chứng thư/CA liên miền, chính sách tin cậy và quy trình thu hồi khóa đồng bộ.

Nhánh tương thích khi chưa cấu hình secret vẫn trả PEM một lần qua API quản trị và không lưu bản mã chờ portal;
đừng gộp nhánh này với luồng giao cho thành viên đã cấu hình. Hợp đồng API chi tiết nằm ở
[cổng thành viên](../services/participants/handbook/modules/membership/api-cong-thanh-vien.md).

## 4. Các điểm còn mở để chủ bài toán thảo luận

- NAPAS có cần giữ khả năng sử dụng/khôi phục private key sau giao, hay ngân hàng phải tự sinh và giữ khóa từ đầu?
- Quyền ký, quyền quản trị và quyền xuất khóa thuộc ai; sự cố trung tâm được phép ảnh hưởng đến bao nhiêu tổ chức?
- Nếu chọn nhiều miền tự chủ, ai xác nhận public key, cập nhật/thu hồi liên miền và xử lý khi một miền bị chiếm?
- Cần wrapping trực tiếp, nhiều tầng, derivation hoặc kết hợp ở mục đích nào; chi phí vòng đời/backup có phù hợp không?

Các câu hỏi này chưa có quyết định được phê duyệt. Tài liệu ghi lại phân loại để tiếp tục tranh luận, không chọn sản phẩm hoặc triển khai thêm cơ chế.

## 5. Quyền kiểm soát: đơn phương, đồng phê duyệt và phối hợp mật mã

**Bổ sung ngày 13/12/2026.** Ngoài hai trục đã phân tích ở trên, trục này hỏi **ai có thể tự hoàn tất một hành động**,
và sự phối hợp được bắt buộc ở bước nào. Các cơ chế dưới đây có thể cùng tồn tại; đây không phải danh sách đầy đủ
hoặc thang trưởng thành bắt buộc từ thấp lên cao. Một kho tập trung vẫn có thể cần nhiều bên đồng ý;
nhiều máy chủ do một tài khoản kiểm soát vẫn có thể chỉ có quyền quyết định đơn phương.

### 5.1. Đơn phương và đồng phê duyệt

**Kiểm soát đơn phương:** một cá nhân, tài khoản dịch vụ hoặc miền bị chiếm đủ quyền có thể tự thực hiện hành động đang xét.
Phải nêu rõ hành động: cấp khóa, xuất khóa, thu hồi, thay chính sách hay ký/giải mã. Một người không đọc được khóa
nhưng có thể tự gọi ký vẫn có quyền sử dụng khóa đơn phương trong phạm vi API đó.

**Đồng phê duyệt:** cần các chủ thể độc lập cùng cho phép hành động. Kiểm soát kép cần hai bên;
quy tắc nhiều người có thể là **2 trong 3 (2-of-3)**. Đây là ngưỡng phê duyệt, chưa nói khóa được chia bằng mật mã.
Hai lần bấm bằng cùng danh tính hoặc một quản trị viên có thể tự tạo cả hai danh tính không bảo đảm độc lập.
Theo [thuật ngữ PCI SSC: Dual Control](https://www.pcisecuritystandards.org/glossary/), các bên cùng bảo vệ thao tác/vật liệu nhạy cảm,
không để một người tự truy cập hay sử dụng; với xử lý khóa thủ công, còn cần phân chia kiến thức khóa.
Vì vậy không gọi mọi quy trình có hai vai trò là đã đáp ứng kiểm soát kép theo PCI hoặc đã tuân thủ PCI.

**Phân tách nhiệm vụ là trục độc lập:** quản trị viên quản lý cấu hình/chính sách, người dùng mật mã gọi ký/giải mã,
kiểm toán viên đọc nhật ký. Ba vai trò này không đồng nghĩa ba người phải duyệt mỗi yêu cầu.
Cần xét quyền kiêm nhiệm, quyền đổi chính sách và quyền cấp tài khoản: quản trị viên tự cấp quyền ký cho mình
có thể vượt qua sự phân tách trên danh nghĩa. Ngược lại, một thao tác có thể cần hai người cùng vai trò đồng ý.

### 5.2. Chia bí mật để khôi phục khác tính toán mật mã theo ngưỡng

| Cơ chế | Cần phối hợp để làm gì? | Khóa đầy đủ xuất hiện ở đâu? |
| --- | --- | --- |
| Phân chia kiến thức/chia sẻ bí mật phục vụ khôi phục | Đủ thành phần hoặc đủ phần chia để dựng lại bí mật, chẳng hạn 2 trong 3 người giữ phần chia | Khi tái lập, bí mật đầy đủ xuất hiện tại thành phần khôi phục; nếu bí mật đó mở một kho thì chưa chắc nó chính là khóa ký |
| Mật mã theo ngưỡng, dùng tính toán nhiều bên (MPC) | Đủ bên tham gia giao thức ký/giải mã bằng phần chia của mình | Có thể tính kết quả mà không ghép lại toàn bộ khóa tại một nơi trong thao tác đó |

[PCI SSC: Split knowledge](https://www.pcisecuritystandards.org/glossary/) nhấn mạnh mỗi thành phần riêng lẻ không tiết lộ khóa kết quả.
Không phải cứ cắt đôi chuỗi PEM là có tính chất này. Chia sẻ bí mật là công cụ phân phối bí mật;
nếu dùng để dựng lại khóa rồi ký theo cách thông thường, điểm tái lập vẫn là nơi phải tin cậy.
Không suy ra rằng mọi cơ chế chia sẻ bí mật đều bắt buộc tái lập để sử dụng: mật mã theo ngưỡng có thể dùng phần chia trực tiếp.
[Dự án NIST về mật mã theo ngưỡng](https://csrc.nist.gov/Projects/Threshold-Cryptography) mô tả phân phối niềm tin bằng MPC;
[minh họa chính thức của NIST](https://pages.nist.gov/NLPER/Module-14-threshold.html) phân biệt rõ tái lập bí mật với thực hiện phép toán mà không tái lập khóa.

**Phần chia mở niêm phong (unseal) không tự bắt buộc nhiều người ở mọi lần ký/giải mã sau đó.**
Ví dụ giả định: hai người mở kho lúc khởi động; khi kho đã mở, một tài khoản dịch vụ vẫn có thể gọi ký theo chính sách hiện hành.
Muốn mỗi yêu cầu cần đồng ý riêng phải có cơ chế ràng buộc đúng yêu cầu và nội dung cần xử lý.
Các bên của giao thức theo ngưỡng cũng có thể là máy tự động; đủ máy tham gia không tự chứng minh đủ người đã đọc và phê duyệt nghiệp vụ.

### 5.3. Ánh xạ NAPAS và ví dụ chưa triển khai

- **Hiện tại:** backend giữ hộ tạm thời bản mã private key, có thể tự giải mã bằng secret máy chủ chung
  `NAPAS_PARTICIPANTS_KEY_DELIVERY_SECRET`. Các bước xác thực/quyền API giới hạn người gọi,
  nhưng không chia quyền giải mã bằng mật mã giữa nhiều bên độc lập. Chiếm runtime hoặc có secret cùng bản mã chờ giao
  có thể vượt ranh giới giữ hộ; một cookie thành viên riêng lẻ không có các quyền đó.
- **Hiện tại:** quản trị phê duyệt hồ sơ, rồi thành viên tải PEM một lần là hai bước vòng đời và chuyển giao quyền giữ khóa.
  Đây **không phải kiểm soát kép bằng mật mã**: hai bên không phối hợp tạo từng chữ ký hoặc từng lần giải mã.
  Code hiện tại chưa có cơ chế hai người quản trị đồng phê duyệt độc lập.
- **Phương án thảo luận:** người lập và người duyệt (maker–checker) cho cấp khóa, thu hồi, luân chuyển khóa
  có thể giảm quyền quyết định đơn phương ở vòng đời. Phê duyệt phải gắn với đúng thành viên, thao tác và phiên bản khóa;
  đổi nội dung sau duyệt phải được xem xét lại. Điều này không tự biến mọi lần ký tiếp theo thành thao tác hai người.
  Quy trình vòng đời khóa này chưa được triển khai đầy đủ hoặc được phê duyệt triển khai trong tác vụ này.
- **Tùy chọn chưa triển khai:** ký theo ngưỡng, ví dụ hai trong ba miền độc lập cùng tạo chữ ký cho ngân hàng,
  là một lựa chọn khác nếu bài toán cần phân phối quyền sử dụng khóa. Không bắt buộc chọn cơ chế này cho NAPAS;
  không suy ra hỗ trợ từ việc hiện đã sinh cặp Ed25519. Chưa có ký theo ngưỡng, MPC hoặc tích hợp HSM/KMS.

### 5.4. Rủi ro phải xét cùng quyền kiểm soát

Chiếm một tài khoản hoặc runtime có thể đủ trong mô hình đơn phương. Đồng phê duyệt giảm rủi ro đó chỉ khi
không có đường bỏ qua qua quản trị, khôi phục hoặc dịch vụ thực thi chung; hai người duyệt vẫn có thể thông đồng.
Với ngưỡng 2 trong 3, hai bên thông đồng hoặc bị chiếm có thể đạt ngưỡng; ba phần chia cùng nằm dưới một tài khoản
không tạo ba miền độc lập. Bảo đảm cụ thể còn phụ thuộc giao thức và giả định số bên bị chiếm.

Về sẵn sàng, 2 trong 3 có thể chịu một bên vắng mặt nếu hai bên còn lại hoạt động đúng và liên lạc được;
mất hai bên sẽ chặn thao tác. Không chỉ đếm số máy đang chạy: bên từ chối hợp tác hoặc gửi dữ liệu sai có thể gây gián đoạn,
tùy khả năng của giao thức. Mất phần chia mà không có đường phục hồi phù hợp có thể gây mất khả năng dùng khóa vĩnh viễn.

Khôi phục khẩn cấp phải xét ai được phục hồi, giữ bản sao ở đâu và có còn cần ngưỡng hay không.
Một tài khoản cứu hộ giữ cả khóa/phần chia có thể vô hiệu hóa mục tiêu nhiều bên; backup tập trung hoặc tái lập bí mật
tạo lại điểm tin cậy tập trung. Nếu không có đường cứu hộ, thiếu đủ bên có thể kéo dài gián đoạn.
Cần cân bằng khả năng phục hồi, bằng chứng kiểm toán và giới hạn quyền khẩn cấp; chưa có phương án nào được chọn tại đây.

## 6. Khả năng xuất khóa: bản rõ, bản bọc và sử dụng trong ranh giới bảo vệ

**Bổ sung ngày 13/12/2026.** Trục này hỏi vật liệu khóa nào được phép rời ranh giới dịch vụ/thiết bị và dưới dạng gì.
Đây là các phân biệt chính sách hữu ích, không phải các nhóm sản phẩm luôn loại trừ nhau.
Khả năng backup/chuyển khóa phụ thuộc triển khai, loại khóa, cấu hình và quyền của người gọi.
Tải public key để xác minh **không phải** xuất private key.

| Chính sách | Ý nghĩa và đánh đổi vận hành |
| --- | --- |
| Cho xuất khóa bản rõ | Bên nhận có private/secret key sử dụng được ở ngoài. Dễ ký cục bộ, chuyển hệ thống và tự backup; khó kiểm soát bản sao, việc sử dụng tiếp theo và xóa khóa ở mọi nơi |
| Cho xuất bản bọc/mã hóa theo quyền | Chuyển vật liệu khóa được bảo vệ để backup hoặc chuyển sang hệ thống được phép. Cần quản lý khóa mở bọc, quyền nhận/khôi phục và tương thích; niềm tin chuyển thêm sang hệ thống nhận/mở bọc |
| Không cho xuất private/secret key qua giao diện sử dụng | Bên gọi dùng API ký/giải mã phù hợp loại khóa trong ranh giới dịch vụ/thiết bị, nhận kết quả thay vì khóa. Giảm phát tán vật liệu khóa; phụ thuộc khả năng phục vụ, quyền gọi API và phương án phục hồi được hỗ trợ |

Không xuất bản rõ vẫn có thể cho backup hoặc chuyển bản bọc theo cơ chế riêng; phải nói rõ cấm dạng xuất nào và đối với ai.
Ví dụ nguồn tham chiếu, **không phải lựa chọn sản phẩm**:
[API Transit của OpenBao](https://openbao.org/docs/next/api/secret/transit/) có các cờ riêng `exportable`
và `allow_plaintext_backup`; tài liệu này là bản phát triển, cần đối chiếu phiên bản khi áp dụng.
[AWS KMS với khóa bất đối xứng](https://docs.aws.amazon.com/kms/latest/developerguide/symmetric-asymmetric.html)
mô tả private key không rời AWS KMS ở dạng không mã hóa, phải gọi dịch vụ để dùng private key, còn public key có thể tải xuống.
Không suy rộng thành “mọi KMS đều không cho xuất khóa”.

**Ranh giới thực thi cần nêu rõ:** API phần mềm từ chối export là một chính sách ở ranh giới dịch vụ;
không tự có bảo đảm chống trích xuất khi runtime/hệ điều hành bị chiếm như cơ chế không cho trích xuất được thực thi trong phần cứng.
Ngay cả HSM cũng có thể chứa các khóa mang chính sách xuất khác nhau; nhãn HSM không đủ để kết luận mọi khóa đều không xuất được.
Không xuất khóa cũng không ngăn kẻ chiếm quyền API yêu cầu ký/giải mã trái phép trong phạm vi được cấp.

**NAPAS hiện tại cho xuất private PEM bản rõ một lần**, qua luồng giao cho thành viên đã xác thực ở mục 3.
PEM không được mã hóa ở mức tệp; kênh HTTPS bảo vệ đường truyền khi vận hành không đổi tính chất xuất bản rõ ở hai đầu.
Kiểm tra loopback HTTP hiện được cho phép bằng cấu hình riêng, không được diễn giải là TLS đã được backend tự bảo đảm.
Nhánh tương thích trả PEM qua API quản trị cũng là xuất khóa. Hệ thống hiện chưa có KMS/HSM hoặc chính sách khóa không xuất được.

“Một lần” chỉ giới hạn lần giao ở API: người nhận vẫn có thể sao chép PEM sau đó.
Claim xóa ciphertext của bản ghi hiện hành, không chứng minh khóa đã bị xóa khỏi backup, bộ nhớ từng xử lý hay máy thành viên.
Mã hóa/bọc lại PEM đã xuất giúp bảo vệ bản sao đó, **không hồi tố biến khóa thành chưa từng xuất được**.
Thu hồi quyền tải không thu hồi được mọi bản PEM đã giao; việc bên xác minh ngừng chấp nhận khóa là vấn đề vòng đời khác.

Chuyển sang khóa không xuất được sẽ phải đổi quy trình ký của thành viên: thay vì nhận PEM để ký bên ngoài,
thành viên cần gọi dịch vụ/thiết bị giữ khóa với cơ chế xác thực, phân quyền và xử lý gián đoạn tương ứng.
Điều đó chưa được lựa chọn hoặc cho phép triển khai. Hai phần bổ sung chỉ mở rộng phân tích quyền kiểm soát và khả năng xuất khóa,
giữ nguyên các phân tích trước và không thay hợp đồng API, kiến trúc hay mã đang chạy.
