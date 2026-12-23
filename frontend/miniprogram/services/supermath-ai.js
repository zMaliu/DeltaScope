const { request } = require("../core/request");

function fetchProvider() {
  return request({ url: "/api/supermath-ai/provider" });
}

function saveProvider(payload) {
  return request({ url: "/api/supermath-ai/provider", method: "PUT", data: payload });
}

function deleteProvider() {
  return request({ url: "/api/supermath-ai/provider", method: "DELETE" });
}

function testProvider() {
  return request({ url: "/api/supermath-ai/provider/test", method: "POST", data: {} });
}

function chat(payload) {
  return request({ url: "/api/supermath-ai/chat", method: "POST", data: payload });
}

function fetchOverview() {
  return request({ url: "/api/supermath-ai/overview" });
}

module.exports = { fetchProvider, saveProvider, deleteProvider, testProvider, chat, fetchOverview };
