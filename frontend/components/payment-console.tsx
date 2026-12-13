"use client";

import { useState } from "react";
import { PaymentStatus, type Payment } from "@/components/payment-status";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

type Action = "process" | "lookup" | "reconcile";
type Result = { payment: Payment } | { error: string };

export function PaymentConsole({
  paymentAction,
}: {
  paymentAction: (action: Action, id: string) => Promise<Result>;
}) {
  const [payment, setPayment] = useState<Payment>();
  const [busy, setBusy] = useState<Action>();
  const [error, setError] = useState("");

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
    </main>
  );
}
