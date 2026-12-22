const { request } = require("../core/request");

function fetchLearningDashboard() {
  return request({ url: "/api/student/learning-dashboard" });
}

function fetchRanking(limit = 50) {
  return request({ url: `/api/common/ranking?limit=${limit}` });
}

module.exports = { fetchLearningDashboard, fetchRanking };
