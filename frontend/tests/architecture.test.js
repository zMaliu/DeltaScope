const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const MINI_PROGRAM = path.resolve(__dirname, "../miniprogram");

function walk(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(directory, entry.name);
    return entry.isDirectory() ? walk(full) : [full];
  });
}

test("pages never call wx.request/wx.uploadFile or embed API URLs", () => {
  const offenders = [];
  for (const file of walk(path.join(MINI_PROGRAM, "pages")).filter((item) => item.endsWith(".js"))) {
    const source = fs.readFileSync(file, "utf8");
    if (/wx\.(request|uploadFile)\s*\(/.test(source) || /["'`]\/api\//.test(source)) {
      offenders.push(path.relative(MINI_PROGRAM, file));
    }
  }
  assert.deepEqual(offenders, []);
});

test("pages never handle auth storage keys directly", () => {
  const offenders = [];
  for (const file of walk(path.join(MINI_PROGRAM, "pages")).filter((item) => item.endsWith(".js"))) {
    const source = fs.readFileSync(file, "utf8");
    if (/authToken|STORAGE_KEYS|LOGIN_USER|AUTH_TOKEN/.test(source)) offenders.push(path.relative(MINI_PROGRAM, file));
  }
  assert.deepEqual(offenders, []);
});

test("removed Veritas and visual pages stay removed", () => {
  assert.equal(fs.existsSync(path.join(MINI_PROGRAM, "pages/student/veritas")), false);
  assert.equal(fs.existsSync(path.join(MINI_PROGRAM, "pages/student/visual")), false);
  const appJson = JSON.parse(fs.readFileSync(path.join(MINI_PROGRAM, "app.json"), "utf8"));
  assert.equal(appJson.pages.length, 18);
  const learning = fs.readFileSync(path.join(MINI_PROGRAM, "pages/student/learning/index.wxml"), "utf8");
  assert.equal(/Veritas|goVisual|goVeritas/.test(learning), false);
});
