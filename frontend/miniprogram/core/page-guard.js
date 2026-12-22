const session = require("./session");
const { ROLES, ROUTES } = require("./constants");

function requireRole(roles) {
  const allowed = Array.isArray(roles) ? roles : [roles];
  const user = session.getUser();
  if (!user || !session.getToken() || allowed.indexOf(user.role) < 0) {
    wx.reLaunch({ url: ROUTES.LOGIN });
    return null;
  }
  return user;
}

function homeForRole(role) {
  if (role === ROLES.TEACHER) return ROUTES.TEACHER_LIST;
  if (role === ROLES.ADMIN) return ROUTES.ADMIN_PERMISSION;
  return ROUTES.STUDENT_HALL;
}

function landingAfterLogin(role) {
  return role === ROLES.ADMIN ? ROUTES.ADMIN_PERMISSION : ROUTES.PROFILE;
}

module.exports = { requireRole, homeForRole, landingAfterLogin };
