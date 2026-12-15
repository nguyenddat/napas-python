import assert from "node:assert/strict";
import test from "node:test";
import { reconciliationSummary } from "../lib/reconciliation.ts";

test("Đối soát phân biệt sổ trống, cân bằng, sai lệch và phản hồi lỗi", () => {
  const empty = { mode: "LOCAL_DEMO", balanced: true, issues: [], checked_entries: 0, checked_accounts: 0, checked_attempts: 0 };
  assert.match(reconciliationSummary(empty).notice, /Chưa có/);
  const ledger = { ...empty, checked_entries: 4, checked_accounts: 2, checked_attempts: 1 };
  assert.match(reconciliationSummary(ledger).notice, /Sổ cân bằng · 4 bút toán · 2 tài khoản · 1 lần thử quyết toán/);
  assert.match(reconciliationSummary({ ...ledger, balanced: false, issues: ["ACCOUNT_BALANCE_MISMATCH"] }).error, /ACCOUNT_BALANCE_MISMATCH/);
  assert.throws(() => reconciliationSummary({ ...ledger, checked_entries: null }));
  assert.throws(() => reconciliationSummary({ ...ledger, checked_attempts: undefined }));
});
