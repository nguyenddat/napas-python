import assert from "node:assert/strict";
import test from "node:test";
import { settlementRejection } from "../lib/settlement.ts";

test("Lỗi quyết toán nêu thiếu hụt từng ngân hàng hoặc kỳ chặn theo FIFO", () => {
  const funds = settlementRejection({
    code: "SETTLEMENT_FUNDS_UNAVAILABLE",
    shortfalls: [{ bank: "BANK_A", required: 100000, available: 60000, shortfall: 40000 }],
  });
  assert.match(funds, /BANK_A phải trả 100\.000, có 60\.000, thiếu 40\.000 VND/);
  const blocked = settlementRejection({ code: "SETTLEMENT_ORDER_BLOCKED", blocking_batch: { id: "x", business_date: "2026-12-15", cycle_number: 3 } });
  assert.match(blocked, /kỳ 2026-12-15 phiên 3 trước/);
  assert.match(settlementRejection(undefined), /Tải lại hàng đợi/);
});
