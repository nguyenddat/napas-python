# Schema pacs.008.001.08

**Trạng thái:** đã có XSD, ví dụ XML và validation tại API ingress.
**Ngày cập nhật:** 10/12/2026.

## Vị trí và phạm vi

Schema nằm tại [pacs.008.001.08.xsd](../../../../../../services/gateway/modules/ingress/schemas/pacs.008.001.08.xsd).
Đây là schema XML đầy đủ của FIToFICustomerCreditTransferV08, không phải JSON schema hoặc model ORM.
Body HTTP là XML trực tiếp; [schemas/messages.py](../../../../../../services/gateway/modules/ingress/schemas/messages.py) dùng Pydantic cho header và response JSON.

Namespace bắt buộc của nội dung XML:

```text
urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08
```

| Thành phần | Ràng buộc cơ sở trong XSD |
| --- | --- |
| `Document` | Root chứa `FIToFICstmrCdtTrf` |
| `GrpHdr` | Một header chung; có `MsgId`, `CreDtTm`, `NbOfTxs`, `SttlmInf` |
| `CdtTrfTxInf` | Một hoặc nhiều giao dịch, theo thứ tự phần tử mà XSD quy định |
| `PmtId` | Có `EndToEndId`; `InstrId`, `TxId`, `UETR` có thể không xuất hiện ở schema cơ sở |
| `IntrBkSttlmAmt` | Decimal, tối đa 18 chữ số tổng và 5 chữ số thập phân, không âm; thuộc tính `Ccy` bắt buộc |
| `Dbtr`, `DbtrAgt`, `CdtrAgt`, `Cdtr`, `ChrgBr` | Các phần tử bắt buộc của mỗi giao dịch; trường con theo XSD |
| Tài khoản | `IBAN` hoặc `Othr` theo cấu trúc choice; tài khoản bên gửi/nhận là tùy chọn ở schema cơ sở |

Tên khách hàng, tài khoản, mã ngân hàng và tiền tệ trong ví dụ là dữ liệu mô phỏng.
Không tự làm chặt XSD gốc để biến quy tắc profile chưa chốt thành yêu cầu của ISO.

## Nguồn và tính toàn vẹn

- [Danh mục ISO lưu trữ V08](https://www.iso20022.org/catalogue-messages/iso-20022-messages-archive?search=pacs.008).
- Link XSD do danh mục ISO cung cấp: [message/14191/download](https://www.iso20022.org/message/14191/download).
- Endpoint tải trực tiếp trả HTTP 403 trong môi trường làm việc ngày 10/12/2026.
- Bản đã tải lấy từ [mirror moov-io/fedwire20022 tại commit cố định](https://raw.githubusercontent.com/moov-io/fedwire20022/2f018b72aa036482dbc7267ccccce414f88e92c8/xsd/iso/pacs.008.001.08.xsd).
- SHA-256 dữ liệu tải từ mirror: `cf048155f70cacd03f1f1dfadf66cba8752be93c249c267351782fd6adb023f7`.
- SHA-256 tệp trong repository sau chuẩn hóa xuống dòng LF: `9bb360555d1981be8635aa3ed295abfe8b2d221d316193434114ad722107dcde`.

Chỉ chuẩn hóa ký tự xuống dòng; giữ nguyên khai báo kiểu, ràng buộc, namespace và comment nguồn.
XSD có 87 complex type và 64 simple type, không cần import/include schema ngoài.
Đây là bản mirror của schema ISO cơ sở; chưa đối chiếu byte trực tiếp với endpoint ISO bị chặn.

## Ví dụ và kiểm chứng

Có [message XML mô phỏng](examples/pacs.008.001.08.xml) để kiểm tra schema.
Từ gốc workspace, dùng lxml tạm thời để biên dịch XSD và kiểm tra ví dụ:

```powershell
uv run --no-project --with lxml python -c "from lxml import etree; s=etree.XMLSchema(etree.parse('services/gateway/modules/ingress/schemas/pacs.008.001.08.xsd')); s.assertValid(etree.parse('docs/services/gateway/handbook/modules/ingress/examples/pacs.008.001.08.xml')); print('OK')"
```

Lệnh trên phục vụ kiểm tra XSD riêng. Gateway đã dùng lxml trong dependency chạy;
parser tại validation service tắt entity resolution, tải DTD và mạng, rồi từ chối DOCTYPE.
Xem [luồng API ingress](api-nhan-message.md).
Đã biên dịch XSD và kiểm tra ví dụ một giao dịch, biến thể hai giao dịch đều hợp lệ.
Các biến thể sai namespace/phiên bản, thiếu `EndToEndId`, số tiền âm, vượt 5 chữ số thập phân,
currency sai dạng, phần tử lạ và khai báo đồng thời hai lựa chọn tài khoản đều bị từ chối.
Đã kiểm tra SHA-256 của tệp local; `.gitattributes` giữ xuống dòng LF để checksum ổn định khi checkout.

## Giới hạn và lớp validation tiếp theo

XSD kiểm tra cấu trúc, thứ tự, namespace, kiểu dữ liệu, độ dài và lựa chọn trường.
Các quy tắc như số tiền phải dương, VND không có phần lẻ, số giao dịch khớp `NbOfTxs`,
kiểm tra danh mục mã có hiệu lực, một lệnh mỗi message, quyền thành viên và chữ ký cần profile/lớp nghiệp vụ riêng.
`head.001` (Business Application Header) không nằm trong schema `pacs.008`; chưa hỗ trợ BAH; body HTTP hiện nhận `Document` trực tiếp.
Một XML hợp XSD chưa xác nhận đủ điều kiện tiếp nhận hoặc thực hiện chuyển tiền.
