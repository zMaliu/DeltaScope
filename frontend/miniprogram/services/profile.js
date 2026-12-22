const { request } = require("../core/request");

function getProfile() {
  return request({ url: "/api/common/profile/me" });
}

function updateProfile(payload) {
  return request({ url: "/api/common/profile/update", method: "POST", data: payload });
}

module.exports = { getProfile, updateProfile };
