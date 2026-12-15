import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createPrivateKey, createPublicKey, sign, verify } from "node:crypto";
import test from "node:test";

test("member proxy: real authentication, CSRF, isolation, one-time delivery and logout", async () => {
  const state = JSON.parse(
    await readFile(process.env.NAPAS_TEST_STATE, "utf8"),
  );
  const base = state.origin;
  let cookie = "";
  async function request(
    action,
    { method = "POST", body, origin = base } = {},
  ) {
    const headers = {
      Origin: origin,
      "Content-Type": "application/json",
      Cookie: cookie,
    };
    // Mỗi thao tác ghi là một yêu cầu mới với Idempotency-Key riêng.
    if (method === "POST") headers["Idempotency-Key"] = crypto.randomUUID();
    return fetch(`${base}/api/member/${action}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  }
  assert.equal((await request("me", { method: "GET" })).status, 401);
  assert.equal(
    (
      await request("login", {
        body: { code: "TEST-B", password: state.password },
        origin: "https://evil.test",
      })
    ).status,
    403,
  );
  assert.equal(
    (await request("login", { body: { code: "TEST-B", password: "wrong" } }))
      .status,
    401,
  );
  const login = await request("login", {
    body: { code: "TEST-B", password: state.password },
  });
  assert.equal(login.status, 200);
  assert.equal(login.headers.get("cache-control"), "no-store");
  assert.match(login.headers.get("set-cookie"), /HttpOnly/);
  cookie = login.headers.get("set-cookie").split(";")[0];
  const profileResponse = await request("me", { method: "GET" });
  assert.equal(profileResponse.status, 200);
  const profile = await profileResponse.json();
  assert.equal(profile.code, "TEST-B");
  assert.equal(profile.key_status, "AVAILABLE");
  assert.equal(
    (await request("credentials", { body: { password: state.password } }))
      .status,
    404,
  );
  assert.equal((await request("private-key/TEST-A")).status, 404);
  assert.equal(
    (await request("private-key", { body: { code: "TEST-A" } })).status,
    422,
  );
  assert.equal(
    (await request("private-key", { origin: "https://evil.test" })).status,
    403,
  );
  const download = await request("private-key");
  assert.equal(download.status, 200);
  assert.equal(download.headers.get("cache-control"), "no-store");
  assert.match(download.headers.get("content-disposition"), /attachment/);
  const pem = await download.text();
  const privateKey = createPrivateKey(pem);
  const publicKey = createPublicKey(profile.public_key);
  assert(
    verify(
      null,
      Buffer.from("integration"),
      publicKey,
      sign(null, Buffer.from("integration"), privateKey),
    ),
  );
  assert.equal((await request("private-key")).status, 409);
  assert.equal(
    (await (await request("me", { method: "GET" })).json()).key_status,
    "CLAIMED",
  );
  // Chứng minh sở hữu khóa qua proxy: không nhận dữ liệu đích, kiểm tra Origin, ký đúng byte challenge.
  assert.equal(
    (await request("key-challenge", { body: { code: "TEST-A" } })).status,
    422,
  );
  assert.equal(
    (await request("key-challenge", { origin: "https://evil.test" })).status,
    403,
  );
  assert.equal((await request("key-registration/challenge")).status, 404);
  const challengeResponse = await request("key-challenge");
  assert.equal(challengeResponse.status, 200);
  assert.equal(challengeResponse.headers.get("cache-control"), "no-store");
  const { challenge } = await challengeResponse.json();
  const proof = {
    challenge,
    signature: sign(null, Buffer.from(challenge, "ascii"), privateKey).toString(
      "base64",
    ),
  };
  assert.equal(
    (
      await request("key-registration", {
        body: proof,
        origin: "https://evil.test",
      })
    ).status,
    403,
  );
  assert.equal(
    (await request("key-registration", { body: proof })).status,
    200,
  );
  assert.equal(
    (await request("key-registration", { body: proof })).status,
    409,
  );
  assert.notEqual(
    (await (await request("me", { method: "GET" })).json()).key_registered_at,
    null,
  );
  assert.equal((await request("logout")).status, 200);
  assert.equal((await request("me", { method: "GET" })).status, 401);
  const legacyLogin = await request("login", {
    body: { code: "TEST-LEGACY", password: state.password },
  });
  assert.equal(legacyLogin.status, 200);
  cookie = legacyLogin.headers.get("set-cookie").split(";")[0];
  const legacy = await (await request("me", { method: "GET" })).json();
  assert.equal(legacy.key_status, "UNAVAILABLE");
  assert.equal((await request("private-key")).status, 409);
  assert.equal((await request("logout")).status, 200);
});
