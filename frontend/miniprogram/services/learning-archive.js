const { request } = require("../core/request");

function fetchLearningDashboard() {
  return request({ url: "/api/learning-archive/dashboard" });
}

function fetchRanking(limit = 50) {
  return request({ url: `/api/learning-archive/ranking?limit=${limit}` });
}

module.exports = { fetchLearningDashboard, fetchRanking };
