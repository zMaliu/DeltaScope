const { request } = require("../core/request");

function fetchForum(channel) {
  const query = channel ? `?channel=${encodeURIComponent(channel)}` : "";
  return request({ url: `/api/student/forum${query}` });
}

function fetchForumPost(postId) {
  return request({ url: `/api/student/forum/post/${postId}` });
}

function publishForumPost(payload) {
  return request({ url: "/api/student/forum/post", method: "POST", data: payload });
}

module.exports = { fetchForum, fetchForumPost, publishForumPost };
