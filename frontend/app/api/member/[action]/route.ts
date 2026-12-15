import { NextRequest } from "next/server";
import { forwardedKey } from "@/lib/idempotency";

// Action công khai của proxy -> đường dẫn participants; chỉ các mục này được chuyển tiếp.
const postActions: Record<string, string> = {
  login: "login",
  logout: "logout",
  "private-key": "private-key",
  "key-challenge": "key-registration/challenge",
  "key-registration": "key-registration",
};
const noStore = {
  "Cache-Control": "no-store",
  Pragma: "no-cache",
  "X-Content-Type-Options": "nosniff",
};

async function forward(
  request: NextRequest,
  context: { params: Promise<{ action: string }> },
) {
  const { action } = await context.params;
  if (
    !(request.method === "GET" && action === "me") &&
    !(request.method === "POST" && Object.hasOwn(postActions, action))
  ) {
    return Response.json(
      { detail: { message: "Không tìm thấy yêu cầu." } },
      { status: 404, headers: noStore },
    );
  }
  const origin = process.env.MEMBER_ORIGIN ?? "http://localhost:3000";
  if (
    request.method === "POST" &&
    (request.headers.get("origin") !== origin ||
      request.headers.get("sec-fetch-site") === "cross-site")
  ) {
    return Response.json(
      { detail: { message: "Nguồn yêu cầu không hợp lệ." } },
      { status: 403, headers: noStore },
    );
  }
  const headers = new Headers({
    "Content-Type": "application/json",
    Origin: origin,
  });
  // Nhận khóa, xin challenge và đăng ký khóa bắt buộc Idempotency-Key; proxy chỉ chuyển tiếp khóa UUID hợp lệ.
  const key = forwardedKey(request.headers.get("idempotency-key"));
  if (key === undefined) {
    return Response.json(
      { detail: { message: "Idempotency-Key không hợp lệ." } },
      { status: 400, headers: noStore },
    );
  }
  if (request.method === "POST" && key) headers.set("Idempotency-Key", key);
  const session = request.cookies.get("napas_member_session");
  if (session)
    headers.set(
      "Cookie",
      `napas_member_session=${encodeURIComponent(session.value)}`,
    );
  const body = request.method === "POST" ? await request.text() : undefined;
  if (body && body.length > 4096) {
    return Response.json(
      { detail: { message: "Yêu cầu quá lớn." } },
      { status: 413, headers: noStore },
    );
  }
  if (
    (action === "private-key" || action === "key-challenge") &&
    (body || request.nextUrl.search)
  ) {
    return Response.json(
      {
        detail: { message: "Yêu cầu này không nhận mã thành viên đích." },
      },
      { status: 422, headers: noStore },
    );
  }
  const target = action === "me" ? "me" : postActions[action];
  try {
    const response = await fetch(
      `${process.env.PARTICIPANTS_URL ?? "http://127.0.0.1:8001"}/v1/member/${target}`,
      {
        method: request.method,
        headers,
        body: body || undefined,
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(15000),
      },
    );
    const outgoing = new Headers(noStore);
    for (const name of [
      "content-type",
      "content-disposition",
      "set-cookie",
      "idempotent-replayed",
    ]) {
      const value = response.headers.get(name);
      if (value) outgoing.set(name, value);
    }
    return new Response(response.body, {
      status: response.status,
      headers: outgoing,
    });
  } catch {
    return Response.json(
      {
        detail: {
          message:
            "Chưa kết nối được dịch vụ. Nếu đang nhận khóa, hãy kiểm tra trạng thái trước khi thử lại.",
        },
      },
      { status: 502, headers: noStore },
    );
  }
}

export const GET = forward;
export const POST = forward;
