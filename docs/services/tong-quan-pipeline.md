# Tổng quan pipeline và cách chia service

**Trạng thái:** **dự kiến**, cập nhật 11/12/2026. Chỉ `gateway` và `participants` đã có code; các service còn lại chưa có member uv, mã nguồn hoặc migration.

Nhóm đã chốt hệ thống gồm 3 pipeline nghiệp vụ: gateway – switching, bù trừ và quyết toán.
Cách chia mỗi pipeline thành các service nhỏ dưới đây là đề xuất để nhóm thảo luận, chưa phải thiết kế đã duyệt.

## 1. Ba pipeline

| Pipeline | Nhịp xử lý | Nội dung |
| --- | --- | --- |
| 1. Gateway – switching | Theo từng giao dịch, gần thời gian thực | Nhận lệnh, xác nhận bên gửi và bên nhận, chuyển lệnh tới ngân hàng nhận, ghi sổ kết quả |
| 2. Bù trừ | Theo kỳ | Gom các giao dịch thành công trong kỳ, tính số phải thu/phải trả ròng của từng thành viên |
| 3. Quyết toán | Theo kết quả bù trừ | Chuyển tiền theo nghĩa vụ ròng, theo dõi kết quả và đối chiếu |

Trong pipeline 1, `gateway` và `switch` vẫn là hai service riêng: gateway lo kết nối và kiểm tra thông điệp, switch lo vòng đời và định tuyến lệnh.
Bảng nghiệp vụ switching không đặt trong gateway.

```text
Ngân hàng gửi
   │ ISO 20022 pacs.008
   ▼
┌──────────── Pipeline 1: Gateway – switching (từng giao dịch) ──────────────────────────────┐
│ gateway ──► auth ──► switch ──► [simulator: ngân hàng nhận] ──► switch ──► ledger           │
│   │          │  ▲       │                                                                   │
│   │          ▼  │       └── tra participants (thành viên ACTIVE, ngân hàng đích)            │
│   │         hsm─┘                                                                           │
│   └── trả kết quả cho ngân hàng gửi                                                         │
└────────────────────────────────────────────────────────────┬────────────────────────────────┘
                                                             │ mỗi giao dịch thành công
                                                             ▼
┌──────────── Pipeline 2: Bù trừ (theo kỳ) ─────────────┐
│ clearing: cộng dồn vị thế, chốt kỳ, tính số ròng      │
└──────────────────────────┬────────────────────────────┘
                           │ nghĩa vụ ròng của từng thành viên
                           ▼
┌──────────── Pipeline 3: Quyết toán ───────────────────┐
│ settlement ──► [simulator: hệ thống quyết toán/RTGS]  │
│ theo dõi kết quả, đối chiếu                           │
└───────────────────────────────────────────────────────┘
```

## 2. Danh sách service

| Service | Pipeline | Trách nhiệm chính | Trạng thái | Tài liệu |
| --- | --- | --- | --- | --- |
| `gateway` | 1 | Nhận XML, kiểm tra header/XSD, lưu hồ sơ tiếp nhận, trả phản hồi | **Đã triển khai** một phần | [Handbook](gateway/handbook/README.md) |
| `participants` | 1 | Hồ sơ đăng ký, phê duyệt, trạng thái thành viên | **Đã triển khai** | [Handbook](participants/handbook/README.md) |
| `hsm` | 1 | Quản lý khóa thành viên, ký và kiểm tra chữ ký | Dự kiến | [Handbook](hsm/handbook/README.md) |
| `auth` | 1 | Xác thực bên gửi, kiểm tra hạn mức | Dự kiến | [Handbook](auth/handbook/README.md) |
| `switch` | 1 | Chống trùng, vòng đời giao dịch, định tuyến, gửi lệnh và nhận phản hồi | Dự kiến | [Handbook](switch/handbook/README.md) |
| `ledger` | 1 | Ghi sổ kép cho giao dịch thành công, báo sang bù trừ | Dự kiến | [Handbook](ledger/handbook/README.md) |
| `clearing` | 2 | Cộng dồn vị thế, chốt kỳ, tính nghĩa vụ ròng | Dự kiến | [Handbook](clearing/handbook/README.md) |
| `settlement` | 3 | Quyết toán theo nghĩa vụ ròng, theo dõi và đối chiếu | Dự kiến | [Handbook](settlement/handbook/README.md) |
| `simulator` | Hỗ trợ | Đóng vai ngân hàng nhận và hệ thống quyết toán khi chạy thử | Dự kiến | [Handbook](simulator/handbook/README.md) |

## 3. Luồng một giao dịch (dự kiến)

1. `gateway` nhận pacs.008, kiểm tra cấu trúc và lưu hồ sơ tiếp nhận. Bước này **đã triển khai**.
2. `auth` kiểm tra chữ ký qua `hsm` và kiểm tra hạn mức; `participants` xác nhận ngân hàng gửi và nhận đang `ACTIVE`.
3. `switch` chống trùng, tạo giao dịch, gửi lệnh tới ngân hàng nhận (`simulator`) và chờ phản hồi.
4. Khi ngân hàng nhận chấp nhận, `ledger` ghi sổ và báo giao dịch sang `clearing`; `gateway` trả kết quả cho ngân hàng gửi.
5. Cuối kỳ, `clearing` chốt kỳ và tính số ròng của từng thành viên.
6. `settlement` quyết toán theo số ròng qua `simulator` và đối chiếu kết quả.

Trạng thái được theo dõi theo các chiều độc lập (xử lý lệnh, bù trừ, quyết toán), không dùng một cờ "thành công" chung.
Xem [phân tích toàn cục](../business/global-interbank-payment-analysis.md#6-theo-dõi-trạng-thái-theo-các-chiều-độc-lập).

## 4. Nguồn của cách chia

Cách chia được ghép từ ba nguồn; phần không có nguồn được ghi rõ là đề xuất.

| Service | Nguồn |
| --- | --- |
| `gateway` | Code hiện có; tương ứng `edge-gateway` của repo tham khảo |
| `participants` | Code hiện có; repo tham khảo đặt danh bạ thành viên trong `core-switch` |
| `hsm` | `go-hsm` của repo tham khảo |
| `auth` | `auth-service` của repo tham khảo; việc gọi hsm để kiểm tra chữ ký chuyển từ orchestrator sang |
| `switch` | Đề xuất gộp `core-switch` và `elixir-orchestrator` của repo tham khảo |
| `ledger` | `go-ledger` của repo tham khảo |
| `clearing`, `settlement` | Tách từ `go-settlement` theo 3 pipeline của nhóm; repo tham khảo làm cả hai trong một service |
| `simulator` | Đề xuất bổ sung; repo tham khảo dùng Kafka cho phía ngân hàng nhận và giả lập RTGS ngay trong `go-settlement` |

Repo tham khảo: [iamkanishka/payment-switch](https://github.com/iamkanishka/payment-switch), cũng là nguồn của `napas-clone`.
Không coi kiến trúc, JSON envelope hoặc lựa chọn hạ tầng (Kafka, Redis, NestJS, Elixir) của repo này là đặc tả của dự án.

## 5. Chưa quyết định

| Câu hỏi | Ghi chú |
| --- | --- |
| Có gộp bớt service không? | Phương án gọn: gộp `auth` và `hsm` vào gateway, `ledger` vào `switch`, `clearing` và `settlement` làm một; còn khoảng 4–5 service |
| Có cần service chấm điểm rủi ro không? | Repo tham khảo có `risk-service`; đề xuất hiện tại chưa đưa vào |
| Giao tiếp giữa các service | HTTP đồng bộ cho pipeline 1; giữa ledger, clearing và settlement dùng HTTP hoặc bảng outbox trong DB chung. Broker chưa chọn |
| Quyết toán ròng theo kỳ hay từng món | Xem [hai mô hình](../business/interbank-transfer-three-stages.md#5-hai-mô-hình-cần-phân-biệt) |
| Kỳ bù trừ chốt theo lịch hay gọi tay | Repo tham khảo gọi tay qua API |
| Tên bảng, cổng chạy, tên member uv | Các tên trong handbook từng service chỉ là gợi ý |

Database vẫn dùng chung theo quyết định hiện tại; mỗi service chỉ ghi bảng của mình và migration nối vào head chung.
Xem [dữ liệu và migration](../handbook/du-lieu-va-migration.md).
