const test = require("node:test");
const assert = require("node:assert/strict");

function createWx() {
  const storage = new Map();
  return {
    storage,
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
      this.lastReLaunch = options.url;
    }
  };
}

test("session activation keeps token out of the stored user and clears on logout", () => {
  global.wx = createWx();
  const session = require("../miniprogram/core/session");
  const user = session.activate({ user_id: 7, role: "student", nickname: "同学", token: "signed-token" });
  assert.equal(user.token, undefined);
  assert.equal(session.getToken(), "signed-token");
  assert.deepEqual(session.getUser(), { user_id: 7, role: "student", nickname: "同学" });
  assert.equal(session.isAuthenticated(), true);
  session.updateUser({ nickname: "小李" });
  assert.equal(session.getUser().nickname, "小李");
  assert.equal(session.getToken(), "signed-token");
  session.clear();
  assert.equal(session.getUser(), null);
  assert.equal(session.getToken(), "");
  assert.equal(session.isAuthenticated(), false);
});

test("role guard redirects unauthorized users and allows permitted roles", () => {
  global.wx = createWx();
  const session = require("../miniprogram/core/session");
  const guard = require("../miniprogram/core/page-guard");
  session.activate({ user_id: 1, role: "student", token: "t" });
  assert.equal(guard.requireRole(["student"]).user_id, 1);
  assert.equal(guard.requireRole("teacher"), null);
  assert.equal(global.wx.lastReLaunch, "/pages/auth/login/index");
  assert.equal(guard.homeForRole("teacher"), "/pages/teacher/list/index");
  assert.equal(guard.landingAfterLogin("admin"), "/pages/admin/permission/index");
});

test("role guard rejects a stored user without a token", () => {
  global.wx = createWx();
  global.wx.setStorageSync("loginUser", { user_id: 1, role: "admin" });
  const guard = require("../miniprogram/core/page-guard");
  assert.equal(guard.requireRole("admin"), null);
  assert.equal(global.wx.lastReLaunch, "/pages/auth/login/index");
});
