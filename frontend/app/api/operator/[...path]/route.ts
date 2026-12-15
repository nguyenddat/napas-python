import { NextRequest } from "next/server";
import { forwardedKey } from "@/lib/idempotency";

const uuid = "[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}";
const read = new RegExp(`^(?:me|payments(?:/${uuid})?|clearing/batches(?:/${uuid})?|clearing/payments/${uuid}|settlement/(?:accounts|entries|reconciliation|queue|attempts))$`);
const write = new RegExp(`^(?:login|logout|payments|payments/${uuid}/reconcile|clearing/batches|clearing/batches/${uuid}/settle-local|settlement/fundings)$`);
const cookie = "napas_operator_session";
const noStore = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };

async function forward(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const path = (await context.params).path.join("/");
  const post = request.method === "POST";
  const fail = (status: number) => new Response(null, { status, headers: noStore });
  if (!(post ? write : read).test(path)) return fail(404);
  const origin = process.env.OPERATOR_ORIGIN ?? "http://localhost:3000";
  if (post && (request.headers.get("origin") !== origin || request.headers.get("sec-fetch-site") === "cross-site")) return fail(403);
  const session = request.cookies.get(cookie);
  if (!session && path !== "login" && path !== "logout") return fail(401);
  const headers = new Headers({ Origin: origin, "Content-Type": "application/json" });
  if (session) headers.set("Cookie", `${cookie}=${encodeURIComponent(session.value)}`);
  // API ghi nghiệp vụ bắt buộc Idempotency-Key; proxy chuyển tiếp nguyên khóa của trình duyệt, backend kiểm tra thiếu khóa.
  const key = forwardedKey(request.headers.get("idempotency-key"));
  if (key === undefined) return fail(400);
  if (post && key) headers.set("Idempotency-Key", key);
  const body = post ? await request.text() : "";
  if (body.length > 4096) return fail(413);
  const auth = ["login", "logout", "me"].includes(path);
  // Bù trừ/quyết toán thuộc service settlement; settlement tự xác minh phiên operator với switching.
  const base = /^(?:clearing|settlement)\//.test(path)
    ? process.env.SETTLEMENT_URL ?? "http://127.0.0.1:8003"
    : process.env.SWITCHING_URL ?? "http://127.0.0.1:8002";
  const url = new URL(`/v1/${auth ? "operator/" : ""}${path}`, base);
  if (!post && !auth) {
    for (const key of ["limit", "offset"]) {
      const value = request.nextUrl.searchParams.get(key);
      if (value !== null) url.searchParams.set(key, value);
    }
    const batch = request.nextUrl.searchParams.get("batch_id");
    if (batch !== null) {
      if (path !== "settlement/attempts" || !new RegExp(`^${uuid}$`).test(batch)) return fail(400);
      url.searchParams.set("batch_id", batch);
    }
  }
  try {
    const response = await fetch(url, {
      method: request.method, headers, body: body || undefined,
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(15000),
    });
    const outgoing = new Headers(noStore);
    outgoing.set("Content-Type", "application/json");
    const replayed = response.headers.get("idempotent-replayed");
    if (replayed) outgoing.set("Idempotent-Replayed", replayed);
    const value = response.headers.get("set-cookie");
    if (auth && value?.startsWith(cookie + "=")) outgoing.set("Set-Cookie", value);
    return new Response(response.body, { status: response.status, headers: outgoing });
  } catch {
    return fail(502);
  }
}

export const GET = forward;
export const POST = forward;
