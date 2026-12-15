"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PaymentConsole, type RecentPayment } from "@/components/payment-console";
import type { Payment } from "@/components/payment-status";
import { Settlement } from "@/components/settlement";
import { Button } from "@/components/ui/button";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { idempotencyKey, settleIdempotency } from "@/lib/idempotency";

export default function OperatorPage() {
  const [signedIn, setSignedIn] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  const expired = useCallback(() => {
    setSignedIn(false);
    setError("Phiên vận hành đã hết hạn. Hãy đăng nhập lại.");
  }, []);

  // Đọc 10 lệnh mới nhất qua proxy operator; hết phiên thì quay về màn hình đăng nhập.
  const loadRecent = useCallback(async (): Promise<RecentPayment[] | null> => {
    const response = await fetch("/api/operator/payments?limit=10", { cache: "no-store" });
    if (response.status === 401) expired();
    return response.ok ? response.json() : null;
  }, [expired]);

  async function submit(action: "login" | "logout", data?: FormData) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/operator/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: data && JSON.stringify(Object.fromEntries(data)),
        cache: "no-store",
      });
      if (response.status === 401) {
        setSignedIn(false);
        if (action === "login") setError("Tài khoản hoặc mật khẩu không đúng.");
      } else if (response.ok) {
        setSignedIn((await response.json()).authenticated === true);
      } else throw new Error();
    } catch {
      setError(action === "logout" ? "Chưa xác nhận đăng xuất. Hãy thử lại." : "Không thể kiểm tra phiên vận hành. Hãy thử lại.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/operator/me", { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        if (response.status === 401) return;
        if (!response.ok) throw new Error();
        setSignedIn((await response.json()).authenticated === true);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError("Không thể kiểm tra phiên vận hành.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(false);
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="portal-shell">
      <header className="portal-topbar">
        <Link href="/" className="brand">
          <span className="brand-mark">napas</span>
          <span className="brand-caption">Cổng thành viên</span>
        </Link>
        {signedIn && <Button variant="outline" disabled={busy} onClick={() => submit("logout")}>Đăng xuất</Button>}
      </header>
      {error && <p className="mx-auto w-[89%] py-4 text-destructive" role="alert">{error}</p>}
      {!signedIn ? (
        <main className="portal-main">
          <div className="eyebrow">VẬN HÀNH / MÔ PHỎNG CỤC BỘ</div>
          <div className="login-grid">
            <section className="login-story">
              <h1>Chuyển mạch thanh toán</h1>
              <p className="intro">Dùng tài khoản vận hành riêng để xử lý và đối soát lệnh thử nghiệm.</p>
            </section>
            <form className="border-t-2 border-primary py-6" onSubmit={(event) => {
              event.preventDefault();
              submit("login", new FormData(event.currentTarget));
            }}>
              <FieldGroup>
                <Field>
                  <FieldLabel htmlFor="username">Tài khoản vận hành</FieldLabel>
                  <Input id="username" name="username" autoComplete="username" maxLength={64} required />
                </Field>
                <Field>
                  <FieldLabel htmlFor="password">Mật khẩu</FieldLabel>
                  <Input id="password" name="password" type="password" autoComplete="current-password" maxLength={128} required />
                </Field>
                <Button type="submit" disabled={busy}>{busy ? "Đang xác thực…" : "Đăng nhập"}</Button>
              </FieldGroup>
            </form>
          </div>
        </main>
      ) : (
        <>
        <PaymentConsole loadRecent={loadRecent} paymentAction={async (action, id) => {
          if (!/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(id)) return { error: "Nhập đúng mã UUID." };
          const path = action === "process" ? "" : "/" + id.toLowerCase() + (action === "reconcile" ? "/reconcile" : "");
          // Xử lý/đối soát gửi Idempotency-Key theo thao tác và mã lệnh; thử lại sau mất phản hồi nhận lại đúng kết quả lần trước.
          const operation = `payments:${action}:${id.toLowerCase()}`;
          const headers: Record<string, string> = { "Content-Type": "application/json" };
          if (action !== "lookup") headers["Idempotency-Key"] = idempotencyKey(operation);
          const response = await fetch("/api/operator/payments" + path, {
            method: action === "lookup" ? "GET" : "POST",
            headers,
            body: action === "process" ? JSON.stringify({ receipt_id: id, local_demo_authorized: true }) : undefined,
            cache: "no-store",
          });
          if (action !== "lookup") settleIdempotency(operation, response.status);
          if (response.status === 401) expired();
          if (response.status === 404) return { error: "Không tìm thấy hồ sơ hoặc lệnh tương ứng." };
          if (response.status === 409) return { error: "Kiểm tra trạng thái thành viên và thông điệp trùng trước khi xử lý tiếp." };
          if (response.status === 422) return { error: "Dữ liệu không phù hợp với hồ sơ mô phỏng." };
          if (response.status >= 500) throw new Error("Chưa xác nhận phản hồi từ dịch vụ.");
          if (!response.ok) return { error: "Chưa xác nhận kết quả. Hãy tra cứu trước khi gửi lại." };
          // Trạng thái bù trừ thuộc service settlement; lỗi settlement không che kết quả xử lý của switching.
          const payment = await response.json();
          let clearing: Pick<Payment, "settlement_state" | "batch_id"> = { settlement_state: "NOT_ELIGIBLE", batch_id: null };
          if (payment.processing_state === "ACCEPTED") {
            const reply = await fetch(`/api/operator/clearing/payments/${payment.id}`, { cache: "no-store" }).catch(() => undefined);
            if (reply?.status === 404) clearing = { settlement_state: "PENDING", batch_id: null };
            else if (reply?.ok) clearing = await reply.json();
            else clearing = { settlement_state: "UNAVAILABLE", batch_id: null };
          }
          return { payment: { ...payment, ...clearing } };
        }} />
        <Settlement onExpired={expired} />
        </>
      )}
    </div>
  );
}
