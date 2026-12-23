const identityService = require("../../../services/identity-access");
const session = require("../../../core/session");
const CONFIG = require("../../../core/config");
const { ROUTES } = require("../../../core/constants");

Page({
  data: {
    logoUrl: CONFIG.LOGO_URL,
    phone: "",
    password: "",
    loading: false
  },
  onPhoneInput(e) {
    this.setData({ phone: e.detail.value });
  },
  onPasswordInput(e) {
    this.setData({ password: e.detail.value });
  },
  async handleRegister() {
    if (this.data.loading) return;
    const { phone, password } = this.data;
    if (!phone || phone.length !== 11) {
      wx.showToast({ title: "请输入11位手机号", icon: "none" });
      return;
    }
    if (!password || password.length < 8) {
      wx.showToast({ title: "密码至少需要8个字符", icon: "none" });
      return;
    }
    this.setData({ loading: true });
    try {
      const res = await identityService.register({ phone, password, role: "student" });
      session.activate(res.data);
      wx.showToast({ title: "账号创建成功", icon: "success" });
      wx.reLaunch({ url: ROUTES.PROFILE });
    } catch (error) {
      wx.showToast({ title: error.message || "注册失败", icon: "none" });
    } finally {
      this.setData({ loading: false });
    }
  },
  goLogin() {
    wx.navigateBack();
  }
});
