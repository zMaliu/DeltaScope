const { request } = require("../core/request");

function fetchLearningDashboard() {
  return request({ url: "/api/learning-archive/dashboard" });
}

function fetchRanking(limit = 50) {
  return request({ url: `/api/learning-archive/ranking?limit=${limit}` });
}

function fetchMistakes(limit = 50) {
  return request({ url: `/api/learning-archive/mistakes?limit=${limit}` });
}

function correctMistake(mistakeId, payload) {
  return request({
    url: `/api/learning-archive/mistakes/${mistakeId}/correct`,
    method: "POST",
    data: payload
  });
}

module.exports = { fetchLearningDashboard, fetchRanking, fetchMistakes, correctMistake };
