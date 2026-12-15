export type Shortfall = { bank: string; required: number; available: number; shortfall: number };
type QueueEntry = { id: string; business_date: string; cycle_number: number };
type Rejection = { code?: string; shortfalls?: Shortfall[]; blocking_batch?: QueueEntry };

const vnd = (value: number) => value.toLocaleString("vi-VN");

export function shortfallText(shortfalls: Shortfall[]) {
  return shortfalls.map((item) => `${item.bank} phải trả ${vnd(item.required)}, có ${vnd(item.available)}, thiếu ${vnd(item.shortfall)} VND`).join("; ");
}

// Diễn giải lỗi 409 của quyết toán: thiếu nguồn kèm thiếu hụt từng ngân hàng, hoặc kỳ cũ hơn đang chặn theo FIFO.
export function settlementRejection(detail: Rejection | undefined) {
  if (detail?.code === "SETTLEMENT_FUNDS_UNAVAILABLE" && Array.isArray(detail.shortfalls) && detail.shortfalls.length) {
    return `Chưa quyết toán được, kỳ vẫn chờ. Thiếu nguồn: ${shortfallText(detail.shortfalls)}. Nạp thêm rồi thử lại.`;
  }
  if (detail?.code === "SETTLEMENT_ORDER_BLOCKED" && detail.blocking_batch) {
    const { business_date: date, cycle_number: cycle } = detail.blocking_batch;
    return `Phải quyết toán kỳ ${date} phiên ${cycle} trước (thứ tự FIFO).`;
  }
  if (detail?.code === "NETTING_INVARIANT_FAILED") return "Vị thế kỳ không cân bằng; dừng để đối soát, không quyết toán.";
  return "Chưa quyết toán được. Tải lại hàng đợi để xem lý do.";
}
