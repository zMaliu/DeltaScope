const { request } = require("../core/request");

function fetchForum(channel) {
  const query = channel ? `?channel=${encodeURIComponent(channel)}` : "";
  return request({ url: `/api/knowledge-commons/forum${query}` });
}

function fetchForumPost(postId) {
  return request({ url: `/api/knowledge-commons/forum/post/${postId}` });
}

function publishForumPost(payload) {
  return request({ url: "/api/knowledge-commons/forum/post", method: "POST", data: payload });
}

function replyPost(postId, content) {
  return request({
    url: `/api/knowledge-commons/forum/post/${postId}/reply`,
    method: "POST",
    data: { content }
  });
}

function organizePost(postId) {
  return request({
    url: `/api/knowledge-commons/forum/post/${postId}/organize`,
    method: "POST",
    data: {}
  });
}

function fetchCards(scope = "public", keyword = "", course = "") {
  const params = [`scope=${encodeURIComponent(scope)}`];
  if (keyword) params.push(`keyword=${encodeURIComponent(keyword)}`);
  if (course) params.push(`course=${encodeURIComponent(course)}`);
  return request({ url: `/api/knowledge-commons/cards?${params.join("&")}` });
}

function fetchCard(cardId) {
  return request({ url: `/api/knowledge-commons/cards/${cardId}` });
}

function updateCard(cardId, payload) {
  return request({ url: `/api/knowledge-commons/cards/${cardId}`, method: "PUT", data: payload });
}

function confirmCard(cardId) {
  return request({ url: `/api/knowledge-commons/cards/${cardId}/confirm`, method: "POST", data: {} });
}

function rejectCard(cardId) {
  return request({ url: `/api/knowledge-commons/cards/${cardId}/reject`, method: "POST", data: {} });
}

module.exports = {
  fetchForum,
  fetchForumPost,
  publishForumPost,
  replyPost,
  organizePost,
  fetchCards,
  fetchCard,
  updateCard,
  confirmCard,
  rejectCard
};
