"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { reconciliationSummary } from "@/lib/reconciliation";
import { Field, FieldLabel } from "@/components/ui/field";
import { idempotencyKey, settleIdempotency } from "@/lib/idempotency";
import { type Shortfall, settlementRejection, shortfallText } from "@/lib/settlement";

type Total = { count: number; amount: number };
type Obligation = { payable: number; receivable: number; net: number; sent_count: number; received_count: number };
type Batch = {
  id: string;
  business_date: string;
  cycle_number: number;
  cutoff_at: string;
  cutoff_trigger: "MANUAL" | "AUTO" | "LEGACY";
  state: "CLEARED" | "SETTLED_LOCAL";
  transaction_count: number;
  gross_amount: number;
  obligations: Record<string, Obligation>;
  carry_over: { processing: Total; unknown: Total; accepted_remaining: Total } | null;
};
type Attempt = {
  id: string;
  batch_id: string;
  trigger: "MANUAL" | "AUTO" | "LEGACY";
  outcome: "SETTLED" | "REJECTED";
  reason: string | null;
  shortfalls: Shortfall[];
  actor: string | null;
  attempted_at: string;
};
type Queue = {
  size: number;
  batches: { id: string; business_date: string; cycle_number: number; transaction_count: number; gross_amount: number }[];
  head_last_attempt: Attempt | null;
};
const vnd = (value: number) => value.toLocaleString("vi-VN");
const triggers = { MANUAL: "Chốt thủ công", AUTO: "Chốt tự động", LEGACY: "Kỳ trước khi tách service" };
const attemptTriggers = { MANUAL: "Operator", AUTO: "Worker tự động", LEGACY: "Trước khi có lịch sử" };

export function Settlement({ onExpired }: { onExpired: () => void }) {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [accounts, setAccounts] = useState<{ bank: string; balance: number }[]>([]);
  const [queue, setQueue] = useState<Queue | null>(null);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function request(path: string, data?: object, key?: string) {
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (data) headers["Idempotency-Key"] = key ?? idempotencyKey(path);
    // Chốt kỳ và quyết toán không có body: mã yêu cầu nằm ở Idempotency-Key.
    const body = data && path === "settlement/fundings" ? JSON.stringify(data) : undefined;
    const response = await fetch("/api/operator/" + path, { method: data ? "POST" : "GET", headers, body, cache: "no-store" });
    if (data && !key) settleIdempotency(path, response.status);
    if (response.status === 401) onExpired();
    if (response.status === 409) {
      if (path.endsWith("settle-local")) setError(settlementRejection((await response.json().catch(() => ({}))).detail));
      else setError("Không có giao dịch ACCEPTED mới trước điểm chốt, hoặc feed switching lệch dữ liệu đã nhận. Kiểm tra lại trước khi thử lại.");
    }
    if (response.status === 503 && path === "clearing/batches") {
      setError("Chưa kéo được feed giao dịch từ switching; phiên chưa được chốt. Thử lại cùng yêu cầu.");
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
        // Giữ Idempotency-Key trên biểu mẫu để thử lại khi mất phản hồi; khóa cũng là mã yêu cầu chốt kỳ/nạp tiền.
        if (form) form.dataset.id ??= crypto.randomUUID();
        const result = await request(path, data.amount ? { ...data, amount: Number(data.amount) } : data, form?.dataset.id);
        if (form) {
          delete form.dataset.id;
          form.reset();
        }
        setNotice(path === "settlement/fundings"
          ? `Đã nạp ${result.amount.toLocaleString("vi-VN")} VND cho ${result.bank}. Mã nạp ${result.id}`
          : `Kỳ ${result.business_date} phiên ${result.cycle_number} · ${result.transaction_count} lệnh · ${result.state === "SETTLED_LOCAL" ? "Đã quyết toán mô phỏng" : "Đã bù trừ"}`);
      }
      const [list, balances, waiting, history] = await Promise.all([
        request("clearing/batches"), request("settlement/accounts"), request("settlement/queue"), request("settlement/attempts?limit=20"),
      ]);
      setBatches(list);
      setAccounts(balances);
      setQueue(waiting);
      setAttempts(history);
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
          <p className="text-sm text-muted-foreground">
            Hệ thống chụp điểm chốt từ feed switching, tự gán ngày làm việc (giờ Việt Nam) và số phiên trong ngày. Mỗi phiên tối đa
            1.000 lệnh ACCEPTED; phần vượt và lệnh PROCESSING/UNKNOWN được ghi nhận, chuyển sang phiên sau.
          </p>
          <Button disabled={busy} type="submit">Chốt phiên bù trừ</Button>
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
      {queue && <div className="mt-6 grid gap-2 text-sm" aria-labelledby="queue-heading">
        <h3 className="font-semibold" id="queue-heading">Hàng đợi quyết toán (FIFO)</h3>
        {queue.batches[0]
          ? <p>{queue.size} kỳ chờ. Đến lượt: {queue.batches[0].business_date} · Phiên {queue.batches[0].cycle_number} ·{" "}
              {queue.batches[0].transaction_count} lệnh · Tổng gộp {vnd(queue.batches[0].gross_amount)} VND</p>
          : <p>Không có kỳ chờ quyết toán.</p>}
        {queue.head_last_attempt?.outcome === "REJECTED" && <p role="note" className="wrap-anywhere text-amber-700">
          Lần thử gần nhất ({attemptTriggers[queue.head_last_attempt.trigger]}, {new Date(queue.head_last_attempt.attempted_at).toLocaleString("vi-VN")})
          bị từ chối: {queue.head_last_attempt.shortfalls.length ? shortfallText(queue.head_last_attempt.shortfalls) : queue.head_last_attempt.reason}
        </p>}
      </div>}
      {accounts.length > 0 && <dl className="mt-6 divide-y text-sm">
        {accounts.map(({ bank, balance }) => <div className="flex flex-wrap justify-between gap-2 py-3" key={bank}>
          <dt className="wrap-anywhere">Số dư {bank}</dt><dd className="tabular-nums">{balance.toLocaleString("vi-VN")} VND</dd>
        </div>)}
      </dl>}
      {batches.length > 0 && <h3 className="mt-6 font-semibold">50 kỳ gần nhất · Nghĩa vụ từng ngân hàng (VND)</h3>}
      {batches.map((batch) => (
        <article key={batch.id} className="grid gap-3 border-b py-4 text-sm">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-medium">{batch.business_date} · Phiên {batch.cycle_number} · {triggers[batch.cutoff_trigger]}</p>
              <p className="text-muted-foreground">
                Chốt lúc {new Date(batch.cutoff_at).toLocaleString("vi-VN")} · {batch.transaction_count} lệnh · Tổng gộp {vnd(batch.gross_amount)}
              </p>
              <p className="wrap-anywhere text-muted-foreground">{batch.id}</p>
            </div>
            <div>{batch.state === "SETTLED_LOCAL"
              ? "Đã quyết toán mô phỏng"
              : batch.id === queue?.batches[0]?.id
                ? <Button disabled={busy} onClick={() => run(`clearing/batches/${batch.id}/settle-local`)}>Quyết toán mô phỏng</Button>
                : "Chờ kỳ trước quyết toán"}</div>
          </div>
          <table className="w-full text-left tabular-nums">
            <thead className="text-muted-foreground"><tr><th>Ngân hàng</th><th>Phải trả</th><th>Phải nhận</th><th>Ròng</th></tr></thead>
            <tbody>{Object.entries(batch.obligations).map(([bank, item]) => (
              <tr key={bank}>
                <td className="wrap-anywhere">{bank}</td>
                <td>{vnd(item.payable)} ({item.sent_count})</td>
                <td>{vnd(item.receivable)} ({item.received_count})</td>
                <td>{item.net > 0 ? "+" : ""}{vnd(item.net)}</td>
              </tr>
            ))}</tbody>
          </table>
          {batch.carry_over && (batch.carry_over.processing.count + batch.carry_over.unknown.count + batch.carry_over.accepted_remaining.count > 0) && (
            <p role="note" className="text-amber-700">
              Chuyển phiên sau: {batch.carry_over.processing.count} PROCESSING, {batch.carry_over.unknown.count} UNKNOWN
              ({vnd(batch.carry_over.unknown.amount)} VND chờ đối soát), {batch.carry_over.accepted_remaining.count} ACCEPTED vượt giới hạn phiên.
            </p>
          )}
        </article>
      ))}
      {attempts.length > 0 && <>
        <h3 className="mt-6 font-semibold">20 lần thử quyết toán gần nhất</h3>
        <table className="w-full text-left text-sm tabular-nums">
          <thead className="text-muted-foreground"><tr><th>Thời điểm</th><th>Kỳ</th><th>Bên thực hiện</th><th>Kết quả</th></tr></thead>
          <tbody>{attempts.map((attempt) => (
            <tr key={attempt.id} className="border-b align-top">
              <td>{new Date(attempt.attempted_at).toLocaleString("vi-VN")}</td>
              <td className="wrap-anywhere">{attempt.batch_id}</td>
              <td className="wrap-anywhere">{attemptTriggers[attempt.trigger]} · {attempt.actor ?? "—"}</td>
              <td className="wrap-anywhere">{attempt.outcome === "SETTLED"
                ? "Đã quyết toán"
                : `Từ chối · ${attempt.shortfalls.length ? shortfallText(attempt.shortfalls) : attempt.reason}`}</td>
            </tr>
          ))}</tbody>
        </table>
      </>}
    </section>
  );
}
