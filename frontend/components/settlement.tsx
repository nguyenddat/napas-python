"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { reconciliationSummary } from "@/lib/reconciliation";
import { Field, FieldLabel } from "@/components/ui/field";

type Batch = {
  id: string;
  business_date: string;
  state: "CLEARED" | "SETTLED_LOCAL";
  positions: Record<string, number>;
};

export function Settlement({ onExpired }: { onExpired: () => void }) {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [accounts, setAccounts] = useState<{ bank: string; balance: number }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function request(path: string, data?: object) {
    const response = await fetch("/api/operator/" + path, {
      method: data ? "POST" : "GET",
      headers: { "Content-Type": "application/json" },
      body: data && !path.endsWith("settle-local") ? JSON.stringify(data) : undefined,
      cache: "no-store",
    });
    if (response.status === 401) onExpired();
    if (response.status === 409) {
      if (path.endsWith("settle-local")) setError("Chưa quyết toán được. Kiểm tra nguồn tiền của từng ngân hàng.");
      else setError("Yêu cầu xung đột hoặc không có lệnh đủ điều kiện. Kiểm tra lại trước khi thử lại.");
    }
    if (!response.ok) throw new Error();
    return response.json();
  }

  async function run(path?: string, form?: HTMLFormElement) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (path === "settlement/reconciliation") {
        const summary = reconciliationSummary(await request(path));
        setError(summary.error ?? "");
        setNotice(summary.notice ?? "");
        return;
      }
      if (path) {
        const data = form ? Object.fromEntries(new FormData(form)) : {};
        // Giữ mã yêu cầu trên biểu mẫu để thử lại khi mất phản hồi.
        if (form) {
          form.dataset.id ??= crypto.randomUUID();
          data.request_id = form.dataset.id;
        }
        const result = await request(path, data.amount ? { ...data, amount: Number(data.amount) } : data);
        if (form) {
          delete form.dataset.id;
          form.reset();
        }
        setNotice(path === "settlement/fundings"
          ? `Đã nạp ${result.amount.toLocaleString("vi-VN")} VND cho ${result.bank}. Mã nạp ${result.id}`
          : `Kỳ ${result.id} · ${result.state === "SETTLED_LOCAL" ? "Đã quyết toán mô phỏng" : "Đã bù trừ"}`);
      }
      const [list, balances] = await Promise.all([request("clearing/batches"), request("settlement/accounts")]);
      setBatches(list);
      setAccounts(balances);
      if (!path && !list.length && !balances.length) setNotice("Chưa có kỳ hoặc số dư.");
    } catch {
      setError((current) => current || "Chưa cập nhật được dữ liệu. Kiểm tra lại trạng thái trước khi gửi tiếp.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="portal-main border-t" aria-labelledby="settlement-heading">
      <div className="page-heading">
        <h2 className="text-2xl font-semibold" id="settlement-heading">Bù trừ và quyết toán</h2>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={busy} onClick={() => run()}>Tải kỳ và số dư</Button>
          <Button variant="outline" disabled={busy} onClick={() => run("settlement/reconciliation")}>Đối soát sổ</Button>
        </div>
      </div>
      {busy && <p className="mb-4" role="status">Đang xử lý…</p>}
      {notice && <p className="mb-4 wrap-anywhere" role="status">{notice}</p>}
      {error && <p className="mb-4 wrap-anywhere text-destructive" role="alert">{error}</p>}
      <div className="dashboard-grid">
        <form className="grid content-start gap-4" onSubmit={(e) => {
          e.preventDefault();
          void run("clearing/batches", e.currentTarget);
        }}>
          <Field>
            <FieldLabel htmlFor="date">Ngày nghiệp vụ</FieldLabel>
            <Input id="date" name="business_date" type="date" required />
          </Field>
          <p className="text-sm text-muted-foreground">Chốt tối đa 1.000 lệnh đủ điều kiện cũ nhất, không lọc theo ngày.</p>
          <Button disabled={busy} type="submit">Chốt kỳ bù trừ</Button>
        </form>
        <form className="grid gap-4" onSubmit={(e) => {
          e.preventDefault();
          void run("settlement/fundings", e.currentTarget);
        }}>
          <Field>
            <FieldLabel htmlFor="bank">Mã ngân hàng</FieldLabel>
            <Input id="bank" name="bank" required pattern="[A-Z0-9][A-Z0-9_\-]{0,63}" />
          </Field>
          <Field>
            <FieldLabel htmlFor="amount">Số tiền mô phỏng (VND)</FieldLabel>
            <Input id="amount" name="amount" type="number" required min={1} max={999999999999} step={1} />
          </Field>
          <Button disabled={busy} type="submit">Nạp tiền mô phỏng</Button>
        </form>
      </div>
      {accounts.length > 0 && <dl className="mt-6 divide-y text-sm">
        {accounts.map(({ bank, balance }) => <div className="flex flex-wrap justify-between gap-2 py-3" key={bank}>
          <dt className="wrap-anywhere">Số dư {bank}</dt><dd className="tabular-nums">{balance.toLocaleString("vi-VN")} VND</dd>
        </div>)}
      </dl>}
      {batches.length > 0 && <h3 className="mt-6 font-semibold">50 kỳ gần nhất · Vị thế ròng (VND)</h3>}
      {batches.map((batch) => (
        <article key={batch.id} className="grid gap-3 border-b py-4 text-sm sm:grid-cols-3">
          <div>{batch.business_date}<p className="wrap-anywhere text-muted-foreground">{batch.id}</p></div>
          <dl>{Object.entries(batch.positions).map(([bank, value]) => (
            <div key={bank} className="flex flex-wrap justify-between gap-2">
              <dt className="wrap-anywhere">{bank}</dt><dd className="tabular-nums">{value.toLocaleString("vi-VN")}</dd>
            </div>
          ))}</dl>
          <div className="sm:text-right">{batch.state === "CLEARED"
            ? <Button disabled={busy} onClick={() => run(`clearing/batches/${batch.id}/settle-local`)}>Quyết toán mô phỏng</Button>
            : "Đã quyết toán mô phỏng"}</div>
        </article>
      ))}
    </section>
  );
}
