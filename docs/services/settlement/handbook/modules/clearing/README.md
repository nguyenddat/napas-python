# Module clearing (luồng 3)

**Đã triển khai, 13/12/2026.**

- [Chốt phiên bù trừ](api-chot-phien-bu-tru.md) — thủ công qua operator hoặc tự động opt-in;
  [sequence](sequence-chot-phien.puml), [SVG](sequence-chot-phien.svg).
- [Báo cáo bù trừ thành viên qua gateway](../../../../gateway/handbook/modules/ingress/api-bao-cao-bu-tru.md).
- [Feed giao dịch ACCEPTED của switching](../../../../switching/handbook/modules/payments/api-feed-bu-tru.md).
- [Dữ liệu](du-lieu.md).
- Luồng sau: [quyết toán kỳ CLEARED theo FIFO](../settlement/api-quyet-toan.md) (luồng 4, đã duyệt gate 15/12/2026).

Quyết định người dùng (13/12/2026): ngày làm việc/số phiên do hệ thống gán khi chốt; PROCESSING/UNKNOWN được ghi nhận và chuyển kỳ sau;
báo cáo thành viên qua API ký ở gateway; chốt tự động là opt-in; bù trừ/quyết toán là service riêng, kéo feed HTTP.
