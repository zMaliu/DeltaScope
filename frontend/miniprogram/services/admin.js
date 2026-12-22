const { request } = require("../core/request");

function searchUsers(keyword) {
  return request({ url: `/api/common/admin/users/search?keyword=${encodeURIComponent(keyword || "")}` });
}

function grantTeacher(account) {
  return request({ url: "/api/common/admin/role/teacher/grant", method: "POST", data: { account } });
}

function revokeTeacher(account) {
  return request({ url: "/api/common/admin/role/teacher/revoke", method: "POST", data: { account } });
}

module.exports = { searchUsers, grantTeacher, revokeTeacher };
