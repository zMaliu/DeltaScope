const identityService = require("../../../services/identity-access");
const session = require("../../../core/session");
const CONFIG = require("../../../core/config");
const { ROUTES } = require("../../../core/constants");
const { landingAfterLogin } = require("../../../core/page-guard");

Page({
  data: {
    logoUrl: CONFIG.LOGO_URL,
    account: "",
    password: "",
    loading: false,
    error: "",
    showPassword: false
  },
  onLoad() {
    if (session.isAuthenticated()) {
      wx.reLaunch({ url: landingAfterLogin(session.getUser().role) });
    }
  },
  onAccountInput(e) {
    this.setData({ account: e.detail.value, error: "" });
  },
  onPasswordInput(e) {
    this.setData({ password: e.detail.value, error: "" });
  },
  togglePassword() {
    this.setData({ showPassword: !this.data.showPassword });
  },
  goRegister() {
    wx.navigateTo({ url: ROUTES.REGISTER });
  },
  async handleLogin() {
    if (this.data.loading) return;
    const { password } = this.data;
    const account = this.data.account.trim();
    if (!account) {
      this.setData({ error: "请输入手机号或账号" });
      return;
    }
    if (/^\d+$/.test(account) && account.length !== 11) {
      this.setData({ error: "请输入 11 位手机号" });
      return;
    }
    if (!password) {
      this.setData({ error: "请输入登录密码" });
      return;
    }
    this.setData({ loading: true });
    try {
      const res = await identityService.login({ account, password });
      const user = session.activate(res.data);
      wx.reLaunch({ url: landingAfterLogin(user.role) });
    } catch (error) {
      this.setData({ error: error.message || "暂时无法登录，请检查网络后重试" });
    } finally {
      this.setData({ loading: false });
    }
  }
});
