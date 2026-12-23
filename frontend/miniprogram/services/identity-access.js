const { request } = require("../core/request");

function register(payload) {
  return request({ url: "/api/identity-access/auth/register", method: "POST", data: payload });
}

function login(credentials) {
  return request({ url: "/api/identity-access/auth/login", method: "POST", data: credentials });
}

function selectRole(targetRole, teacherAuthCode) {
  return request({
    url: "/api/identity-access/auth/select-role",
    method: "POST",
    data: { target_role: targetRole, teacher_auth_code: teacherAuthCode }
  });
}

function getProfile() {
  return request({ url: "/api/identity-access/profile/me" });
}

function updateProfile(payload) {
  return request({ url: "/api/identity-access/profile/update", method: "POST", data: payload });
}

function searchUsers(keyword) {
  return request({ url: `/api/identity-access/admin/users/search?keyword=${encodeURIComponent(keyword || "")}` });
}

function grantTeacher(account) {
  return request({ url: "/api/identity-access/admin/role/teacher/grant", method: "POST", data: { account } });
}

function revokeTeacher(account) {
  return request({ url: "/api/identity-access/admin/role/teacher/revoke", method: "POST", data: { account } });
}

module.exports = {
  register,
  login,
  selectRole,
  getProfile,
  updateProfile,
  searchUsers,
  grantTeacher,
  revokeTeacher
};
