const test = require("node:test");
const assert = require("node:assert/strict");

function setupWx(handler) {
  const storage = new Map();
  const calls = { reLaunch: [], request: [] };
  global.wx = {
    getStorageSync(key) {
      return storage.has(key) ? storage.get(key) : "";
    },
    setStorageSync(key, value) {
      storage.set(key, value);
    },
    removeStorageSync(key) {
      storage.delete(key);
    },
    reLaunch(options) {
      calls.reLaunch.push(options.url);
    },
    request(options) {
      calls.request.push(options);
      handler(options);
    }
  };
  return { storage, calls };
}

test("request injects bearer token and never sends identity headers", async () => {
  const { calls } = setupWx((options) => options.success({ statusCode: 200, data: { code: 0, data: { ok: true } } }));
  const session = require("../miniprogram/core/session");
  const { request } = require("../miniprogram/core/request");
  session.activate({ user_id: 3, role: "teacher", token: "abc" });
  const result = await request({ url: "/api/weekly-practice/teacher/submissions/pending" });
  assert.deepEqual(result, { code: 0, data: { ok: true } });
  const options = calls.request[0];
  assert.equal(options.url, "http://127.0.0.1:5051/api/weekly-practice/teacher/submissions/pending");
  assert.equal(options.header.Authorization, "Bearer abc");
  assert.equal(options.header["X-User-Id"], undefined);
  assert.equal(options.header["X-User-Role"], undefined);
  assert.equal(options.header["Content-Type"], "application/json");
});

test("concurrent 401 responses clear session and redirect only once", async () => {
  const { calls, storage } = setupWx((options) =>
    options.success({ statusCode: 401, data: { code: 401, message: "未登录" } })
  );
  const session = require("../miniprogram/core/session");
  const { request } = require("../miniprogram/core/request");
  session.activate({ user_id: 3, role: "student", token: "expired" });
  const results = await Promise.allSettled([request({ url: "/a" }), request({ url: "/b" })]);
  assert.equal(
    results.every((item) => item.status === "rejected"),
    true
  );
  assert.equal(results[0].reason.statusCode, 401);
  assert.equal(results[0].reason.message, "未登录");
  assert.deepEqual(calls.reLaunch, ["/pages/auth/login/index"]);
  assert.equal(storage.has("authToken"), false);
  assert.equal(storage.has("loginUser"), false);
  session.activate({ user_id: 3, role: "student", token: "fresh" });
  await Promise.allSettled([request({ url: "/c" })]);
  assert.equal(calls.reLaunch.length, 2);
});

test("network failures reject with a normalized message", async () => {
  setupWx((options) => options.fail({ errMsg: "request:fail timeout" }));
  const { request } = require("../miniprogram/core/request");
  await assert.rejects(request({ url: "/any" }), (error) => error.message === "网络异常");
});
