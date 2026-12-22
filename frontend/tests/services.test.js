const test = require("node:test");
const assert = require("node:assert/strict");

function createWx() {
  const storage = new Map();
  const calls = [];
  global.wx = {
    calls,
    getStorageSync(key) {
      return storage.has(key) ? storage.get(key) : "";
    },
    setStorageSync(key, value) {
      storage.set(key, value);
    },
    removeStorageSync(key) {
      storage.delete(key);
    },
    reLaunch() {},
    request(options) {
      calls.push(options);
      options.success({ statusCode: 200, data: { code: 0, data: { ok: true } } });
    },
    uploadFile(options) {
      calls.push(options);
      options.success({ statusCode: 200, data: JSON.stringify({ code: 0, data: { url: "/uploads/new.png" } }) });
    }
  };
  return { calls };
}

test("domain services call stable endpoint contracts", async () => {
  const { calls } = createWx();
  const assessment = require("../miniprogram/services/assessment");
  const community = require("../miniprogram/services/community");
  const insight = require("../miniprogram/services/insight");
  const profile = require("../miniprogram/services/profile");
  const admin = require("../miniprogram/services/admin");
  const auth = require("../miniprogram/services/auth");
  await assessment.gradeSubmission({ submissionId: 5, score: 7, teacherComment: "好" });
  await assessment.submitAnswer(2, ["/uploads/a.jpg"]);
  await community.fetchForum("qa");
  await community.publishForumPost({ title: "标题内容", content: "正文内容", channel: "qa", course: "" });
  await insight.fetchRanking(20);
  await insight.fetchLearningDashboard();
  await profile.updateProfile({ real_name: "张三" });
  await admin.searchUsers("139");
  await admin.grantTeacher("13900000000");
  await auth.selectRole("teacher", "code");
  assert.deepEqual(
    calls.map((item) => [item.url.replace("http://127.0.0.1:5051", ""), item.method]),
    [
      ["/api/teacher/submission/grade", "POST"],
      ["/api/student/answer/submit", "POST"],
      ["/api/student/forum?channel=qa", "GET"],
      ["/api/student/forum/post", "POST"],
      ["/api/common/ranking?limit=20", "GET"],
      ["/api/student/learning-dashboard", "GET"],
      ["/api/common/profile/update", "POST"],
      ["/api/common/admin/users/search?keyword=139", "GET"],
      ["/api/common/admin/role/teacher/grant", "POST"],
      ["/api/common/auth/select-role", "POST"]
    ]
  );
  assert.deepEqual(calls[0].data, { submission_id: 5, score: 7, teacher_comment: "好" });
  assert.deepEqual(calls[1].data, { question_id: 2, image_urls: ["/uploads/a.jpg"] });
  assert.deepEqual(calls[9].data, { target_role: "teacher", teacher_auth_code: "code" });
});

test("upload service reads nested data envelope and sends bearer token", async () => {
  const { calls } = createWx();
  const session = require("../miniprogram/core/session");
  session.activate({ user_id: 1, role: "student", token: "upload-token" });
  const upload = require("../miniprogram/services/upload");
  assert.deepEqual(await upload.uploadFile("/tmp/a.png"), { url: "/uploads/new.png" });
  assert.equal(calls[0].url, "http://127.0.0.1:5051/api/common/upload");
  assert.equal(calls[0].header.Authorization, "Bearer upload-token");
  assert.equal(calls[0].name, "file");
});
