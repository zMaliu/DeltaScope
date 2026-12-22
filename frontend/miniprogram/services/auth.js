const { request } = require("../core/request");

function register(payload) {
  return request({ url: "/api/common/auth/register", method: "POST", data: payload });
}

function login(credentials) {
  return request({ url: "/api/common/auth/login", method: "POST", data: credentials });
}

function selectRole(targetRole, teacherAuthCode) {
  return request({
    url: "/api/common/auth/select-role",
    method: "POST",
    data: { target_role: targetRole, teacher_auth_code: teacherAuthCode }
  });
}

module.exports = { register, login, selectRole };
