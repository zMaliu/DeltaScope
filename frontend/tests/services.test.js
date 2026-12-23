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

test("product module services call module-prefixed endpoint contracts", async () => {
  const { calls } = createWx();
  const identity = require("../miniprogram/services/identity-access");
  const weeklyPractice = require("../miniprogram/services/weekly-practice");
  const knowledgeCommons = require("../miniprogram/services/knowledge-commons");
  const learningContent = require("../miniprogram/services/learning-content");
  const learningArchive = require("../miniprogram/services/learning-archive");
  const supermathAi = require("../miniprogram/services/supermath-ai");
  const interactiveStudy = require("../miniprogram/services/interactive-study");
  await weeklyPractice.gradeSubmission({ submissionId: 5, score: 7, teacherComment: "好" });
  await weeklyPractice.submitAnswer(2, ["/uploads/a.jpg"]);
  await knowledgeCommons.fetchForum("qa");
  await knowledgeCommons.publishForumPost({ title: "标题内容", content: "正文内容", channel: "qa", course: "" });
  await learningArchive.fetchRanking(20);
  await learningArchive.fetchLearningDashboard();
  await identity.updateProfile({ real_name: "张三" });
  await identity.searchUsers("139");
  await identity.grantTeacher("13900000000");
  await identity.selectRole("teacher", "code");
  await learningContent.fetchKnowledgeGraph("数学分析");
  await supermathAi.fetchProvider();
  await supermathAi.saveProvider({
    base_url: "https://api.example.com/v1",
    api_key: "sk-test-12345678",
    model: "demo-model",
    enabled: true
  });
  await supermathAi.testProvider();
  await supermathAi.chat({ scene: "general", prompt: "解释极限定义" });
  await interactiveStudy.createSession({ knowledge_point_id: 3 });
  await interactiveStudy.submitStep(4, { content: "r dr dθ" });
  await interactiveStudy.finishSession(4);
  assert.deepEqual(
    calls.map((item) => [item.url.replace("http://127.0.0.1:5051", ""), item.method]),
    [
      ["/api/weekly-practice/teacher/submission/grade", "POST"],
      ["/api/weekly-practice/student/answer/submit", "POST"],
      ["/api/knowledge-commons/forum?channel=qa", "GET"],
      ["/api/knowledge-commons/forum/post", "POST"],
      ["/api/learning-archive/ranking?limit=20", "GET"],
      ["/api/learning-archive/dashboard", "GET"],
      ["/api/identity-access/profile/update", "POST"],
      ["/api/identity-access/admin/users/search?keyword=139", "GET"],
      ["/api/identity-access/admin/role/teacher/grant", "POST"],
      ["/api/identity-access/auth/select-role", "POST"],
      ["/api/learning-content/knowledge-graph?course=%E6%95%B0%E5%AD%A6%E5%88%86%E6%9E%90", "GET"],
      ["/api/supermath-ai/provider", "GET"],
      ["/api/supermath-ai/provider", "PUT"],
      ["/api/supermath-ai/provider/test", "POST"],
      ["/api/supermath-ai/chat", "POST"],
      ["/api/interactive-study/sessions", "POST"],
      ["/api/interactive-study/sessions/4/steps", "POST"],
      ["/api/interactive-study/sessions/4/finish", "POST"]
    ]
  );
  assert.deepEqual(calls[0].data, { submission_id: 5, score: 7, teacher_comment: "好" });
  assert.deepEqual(calls[1].data, { question_id: 2, image_urls: ["/uploads/a.jpg"] });
  assert.deepEqual(calls[9].data, { target_role: "teacher", teacher_auth_code: "code" });
  assert.deepEqual(calls[12].data, {
    base_url: "https://api.example.com/v1",
    api_key: "sk-test-12345678",
    model: "demo-model",
    enabled: true
  });
  assert.deepEqual(calls[14].data, { scene: "general", prompt: "解释极限定义" });
  assert.deepEqual(calls[17].data, { confirm: true });
});

test("media upload service reads nested data envelope and sends bearer token", async () => {
  const { calls } = createWx();
  const session = require("../miniprogram/core/session");
  session.activate({ user_id: 1, role: "student", token: "upload-token" });
  const mediaUpload = require("../miniprogram/services/media-upload");
  assert.deepEqual(await mediaUpload.uploadFile("/tmp/a.png"), { url: "/uploads/new.png" });
  assert.equal(calls.length, 1);
  const upload = calls[0];
  assert.equal(upload.url, "http://127.0.0.1:5051/api/media-upload/upload");
  assert.equal(upload.header.Authorization, "Bearer upload-token");
  assert.equal(upload.name, "file");
});
