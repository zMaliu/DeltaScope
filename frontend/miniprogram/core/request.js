const CONFIG = require("./config");
const { STORAGE_KEYS, ROUTES } = require("./constants");

let unauthorizedRedirecting = false;

function resetUnauthorizedRedirect() {
  unauthorizedRedirecting = false;
}

function clearStoredSession() {
  wx.removeStorageSync(STORAGE_KEYS.LOGIN_USER);
  wx.removeStorageSync(STORAGE_KEYS.AUTH_TOKEN);
}

function handleUnauthorized() {
  if (unauthorizedRedirecting) return;
  unauthorizedRedirecting = true;
  clearStoredSession();
  wx.reLaunch({ url: ROUTES.LOGIN });
}

function errorPayload(data, statusCode) {
  if (data && typeof data === "object") return { ...data, statusCode };
  return { code: statusCode, message: data || "请求失败", statusCode };
}

function request({ url, method = "GET", data = {}, header = {} }) {
  const token = wx.getStorageSync(STORAGE_KEYS.AUTH_TOKEN) || "";
  const authHeader = token ? { Authorization: `Bearer ${token}` } : {};
  return new Promise((resolve, reject) => {
    wx.request({
      url: `${CONFIG.BASE_URL}${url}`,
      method,
      data,
      header: {
        "Content-Type": "application/json",
        ...authHeader,
        ...header
      },
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data);
          return;
        }
        if (res.statusCode === 401) handleUnauthorized();
        reject(errorPayload(res.data, res.statusCode));
      },
      fail: (error) => {
        reject(error && error.errMsg ? { ...error, message: error.message || "网络异常" } : { message: "网络异常" });
      }
    });
  });
}

module.exports = { request, resetUnauthorizedRedirect, clearStoredSession };
