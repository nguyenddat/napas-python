"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/badge";
import { PaymentStatus, type Payment } from "@/components/payment-status";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

type Action = "process" | "lookup" | "reconcile";
type Result = { payment: Payment } | { error: string };
export type RecentPayment = Omit<Payment, "settlement_state" | "batch_id"> & { created_at: string };

const states = {
  PROCESSING: { label: "Đang xử lý", tone: "warning" },
  ACCEPTED: { label: "Đã chấp nhận", tone: "success" },
  REJECTED: { label: "Bị từ chối", tone: "danger" },
  UNKNOWN: { label: "Chưa rõ kết quả", tone: "danger" },
} as const;

export function PaymentConsole({
  paymentAction,
  loadRecent,
}: {
  paymentAction: (action: Action, id: string) => Promise<Result>;
  loadRecent: () => Promise<RecentPayment[] | null>;
}) {
  const [payment, setPayment] = useState<Payment>();
  const [busy, setBusy] = useState<Action>();
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<RecentPayment[] | null>(null);

  const [reloading, setReloading] = useState(false);

  // Danh sách lệnh mới nhất chỉ đọc, tự làm mới mỗi 3 giây để vận hành theo dõi lệnh UNKNOWN được worker gửi lại.
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      const items = await loadRecent().catch(() => null);
      if (stopped) return;
      if (items) setRecent(items);
      timer = setTimeout(refresh, 3000);
    }
    void refresh();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [loadRecent]);

  async function reloadRecent() {
    setReloading(true);
    const items = await loadRecent().catch(() => null);
    if (items) setRecent(items);
    setReloading(false);
  }

  async function run(action: Action, id: string) {
    setBusy(action);
    setError("");
    if (id !== (action === "process" ? payment?.receipt_id : payment?.id)) setPayment(undefined);
    try {
      const result = await paymentAction(action, id);
      if ("error" in result) setError(result.error);
      else setPayment(result.payment);
    } catch {
      setError(action === "process"
        ? `Chưa xác nhận kết quả. Giữ mã tiếp nhận ${id}. Chỉ thử lại với cùng mã để tránh tạo lệnh khác.`
        : `Chưa xác nhận kết quả. Tra cứu lại lệnh ${id} trước khi đối soát.`);
    } finally {
      setBusy(undefined);
    }
  }

  return (
    <main className="portal-main">
      <div className="eyebrow">MÔ PHỎNG CỤC BỘ</div>
      <header className="page-heading">
        <div>
          <h1>Chuyển mạch thanh toán</h1>
          <p className="intro">Chỉ dùng dữ liệu thử nghiệm. Tiếp nhận thông điệp chưa xác nhận chuyển tiền.</p>
        </div>
      </header>
      <div className="dashboard-grid">
        <Card>
          <CardHeader>
            <CardTitle>Thao tác với lệnh</CardTitle>
            <CardDescription>Nhập mã tiếp nhận từ gateway hoặc mã lệnh đã tạo.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-6">
            {(["process", "lookup"] as const).map((action) => (
              <form key={action} onSubmit={(event) => {
                event.preventDefault();
                const data = new FormData(event.currentTarget);
                void run(action, String(data.get("id")).trim());
              }}>
                <FieldGroup>
                  <Field>
                    <FieldLabel htmlFor={action}>
                      {action === "process" ? "Mã tiếp nhận" : "Mã lệnh"}
                    </FieldLabel>
                    <Input id={action} name="id" placeholder="UUID" required maxLength={36} />
                  </Field>
                  <Button type="submit" disabled={!!busy} variant={action === "process" ? "default" : "outline"}>
                    {busy === action ? "Đang xử lý…" : action === "process" ? "Xử lý lệnh mô phỏng" : "Tra cứu lệnh"}
                  </Button>
                </FieldGroup>
              </form>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Trạng thái lệnh</CardTitle>
            {!payment && !error && <CardDescription role="status">
              {busy ? "Đang lấy kết quả…" : "Chưa chọn lệnh."}
            </CardDescription>}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {error && <Alert variant="destructive"><AlertDescription className="wrap-anywhere">
              {error} {payment && "Thông tin bên dưới là lần cập nhật gần nhất."}
            </AlertDescription></Alert>}
            {payment && <>
              <PaymentStatus payment={payment} refreshing={!!busy} onRefresh={() => run("lookup", payment.id)} />
              {["UNKNOWN", "PROCESSING"].includes(payment.processing_state) && (
                <Button disabled={!!busy} onClick={() => run("reconcile", payment.id)}>
                  {busy === "reconcile" ? "Đang đối soát…" : "Đối soát lại với ngân hàng"}
                </Button>
              )}
            </>}
          </CardContent>
        </Card>
      </div>
      <section className="mt-8 grid gap-3" aria-labelledby="recent-heading">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold" id="recent-heading">Lệnh gần đây</h2>
          <Button variant="outline" disabled={reloading} onClick={() => void reloadRecent()}>{reloading ? "Đang tải…" : "Làm mới"}</Button>
        </div>
        <p className="text-sm text-muted-foreground">
          10 lệnh mới nhất, tự cập nhật mỗi 3 giây. “Chưa rõ kết quả” là chưa nhận được trả lời của ngân hàng nhận; hệ thống tự gửi lại cùng khóa.
        </p>
        {recent === null ? <p className="text-sm text-muted-foreground" role="status">Đang tải danh sách lệnh…</p>
          : recent.length === 0 ? <p className="text-sm text-muted-foreground">Chưa có lệnh.</p>
          : <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left text-sm tabular-nums">
              <thead className="text-muted-foreground">
                <tr><th className="py-2">Thời điểm</th><th>Gửi → Nhận</th><th className="text-right">Số tiền (VND)</th><th className="pl-4">Trạng thái</th><th>Lý do</th><th /></tr>
              </thead>
              <tbody>{recent.map((item) => (
                <tr key={item.id} className="border-t align-middle">
                  <td className="py-2">{new Date(item.created_at).toLocaleString("vi-VN")}</td>
                  <td>{item.source_bank} → {item.destination_bank}</td>
                  <td className="text-right">{item.amount.toLocaleString("vi-VN")}</td>
                  <td className="pl-4"><Badge tone={states[item.processing_state].tone}>{states[item.processing_state].label}</Badge></td>
                  <td className="wrap-anywhere text-muted-foreground">{item.reason ?? "—"}</td>
                  <td className="text-right">
                    <Button variant="outline" size="sm" disabled={!!busy} onClick={() => run("lookup", item.id)}>Xem</Button>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>}
      </section>
    </main>
  );
}
