const { request } = require("../core/request");

function createSession(payload) {
  return request({ url: "/api/interactive-study/sessions", method: "POST", data: payload });
}

function fetchSessions() {
  return request({ url: "/api/interactive-study/sessions" });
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

function retryOpening(sessionId) {
  return request({
    url: `/api/interactive-study/sessions/${sessionId}/opening/retry`,
    method: "POST",
    data: {}
  });
}

module.exports = { createSession, fetchSessions, fetchSession, submitStep, finishSession, retryOpening };
