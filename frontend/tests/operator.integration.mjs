import assert from "node:assert/strict";
import test from "node:test";

test("Phiên thành viên không cấp quyền vận hành", async () => {
  const origin = process.env.OPERATOR_ORIGIN ?? "http://localhost:3000";
  for (const [path, method, status] of [
    ["payments", "GET", 401],
    ["settlement/reconciliation", "GET", 401],
    ["settlement/reconciliation", "POST", 404],
    ["login", "POST", 403],
    ["admin", "GET", 404],
  ]) {
    const response = await fetch(`${origin}/api/operator/${path}`, {
      method,
      headers: { Cookie: "napas_member_session=test" },
    });
    assert.equal(response.status, status, path);
    assert.equal(response.headers.get("cache-control"), "no-store");
    assert.equal(response.headers.get("set-cookie"), null);
  }
});
