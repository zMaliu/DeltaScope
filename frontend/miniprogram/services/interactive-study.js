const { request } = require("../core/request");

// 目标模块接口封装（后端当前为骨架，调用返回 501；暂未接入页面）。
function createSession(payload) {
  return request({ url: "/api/interactive-study/sessions", method: "POST", data: payload });
}

function fetchSession(sessionId) {
  return request({ url: `/api/interactive-study/sessions/${sessionId}` });
}

function submitStep(sessionId, payload) {
  return request({ url: `/api/interactive-study/sessions/${sessionId}/steps`, method: "POST", data: payload });
}

function finishSession(sessionId, payload = { confirm: true }) {
  return request({
    url: `/api/interactive-study/sessions/${sessionId}/finish`,
    method: "POST",
    data: payload
  });
}

module.exports = { createSession, fetchSession, submitStep, finishSession };
