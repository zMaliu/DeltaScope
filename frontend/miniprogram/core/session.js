const { STORAGE_KEYS } = require("./constants");
const { resetUnauthorizedRedirect, clearStoredSession } = require("./request");

function getUser() {
  return wx.getStorageSync(STORAGE_KEYS.LOGIN_USER) || null;
}

function getToken() {
  return wx.getStorageSync(STORAGE_KEYS.AUTH_TOKEN) || "";
}

function isAuthenticated() {
  return !!(getUser() && getToken());
}

function activate(authData) {
  const data = authData || {};
  const token = data.token || "";
  const user = { ...data };
  delete user.token;
  wx.setStorageSync(STORAGE_KEYS.LOGIN_USER, user);
  wx.setStorageSync(STORAGE_KEYS.AUTH_TOKEN, token);
  resetUnauthorizedRedirect();
  return user;
}

function updateUser(patch) {
  const merged = { ...(getUser() || {}), ...(patch || {}) };
  wx.setStorageSync(STORAGE_KEYS.LOGIN_USER, merged);
  return merged;
}

function clear() {
  clearStoredSession();
}

module.exports = { getUser, getToken, isAuthenticated, activate, updateUser, clear };
