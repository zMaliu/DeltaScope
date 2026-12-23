const identityService = require("../../../services/identity-access");
const learningArchiveService = require("../../../services/learning-archive");
const session = require("../../../core/session");
const CONFIG = require("../../../core/config");
const { ROUTES } = require("../../../core/constants");
const { homeForRole } = require("../../../core/page-guard");

Page({
  data: {
    userInfo: {},
    detailsOpen: false,
    maskedPhone: "",
    certOpen: false,
    certCode: "",
    certError: "",
    certifying: false,
    stats: [
      { label: "累计作答", value: "—" },
      { label: "批改反馈", value: "—" },
      { label: "学习分享", value: "—" }
    ],
    logoUrl: CONFIG.LOGO_URL
  },
  onShow() {
    const tab = this.getTabBar && this.getTabBar();
    if (tab) tab.setData({ active: "me", hidden: false });
    this.loadProfile();
  },
  onHide() {
    this.setData({ certOpen: false, certCode: "" });
    this.setNavHidden(false);
  },
  setNavHidden(hidden) {
    const tab = this.getTabBar && this.getTabBar();
    if (tab) tab.setData({ hidden });
  },
  async loadProfile() {
    try {
      const res = await identityService.getProfile();
      const profile = res.data || {};
      const phone = profile.phone || "";
      this.setData({
        userInfo: profile,
        maskedPhone: /^\d{11}$/.test(phone) ? phone.slice(0, 3) + "****" + phone.slice(-4) : phone
      });
      if (profile.role === "student") this.loadStats();
      session.updateUser(profile);
    } catch {
      wx.showToast({ title: "加载信息失败", icon: "none" });
    }
  },
  async loadStats() {
    try {
      const res = await learningArchiveService.fetchLearningDashboard();
      const stats = (res.data && res.data.stats) || {};
      this.setData({
        stats: [
          { label: "累计作答", value: Number(stats.submitted) || 0 },
          { label: "批改反馈", value: Number(stats.graded) || 0 },
          { label: "学习分享", value: Number(stats.forum_posts) || 0 }
        ]
      });
    } catch {
      /* Keep unavailable counters distinct from zero. */
    }
  },
  toggleDetails() {
    this.setData({ detailsOpen: !this.data.detailsOpen });
  },
  goLearning() {
    wx.switchTab({ url: ROUTES.STUDENT_LEARNING });
  },
  goResources() {
    wx.navigateTo({ url: ROUTES.STUDENT_RESOURCES });
  },
  goHome() {
    const role = this.data.userInfo.role;
    if (role === "teacher" || role === "admin") wx.reLaunch({ url: homeForRole(role) });
    else wx.switchTab({ url: ROUTES.STUDENT_HALL });
  },
  goEditProfile() {
    wx.navigateTo({ url: `${ROUTES.PROFILE}?edit=1` });
  },
  goAiSettings() {
    wx.navigateTo({ url: ROUTES.USER_AI_SETTINGS });
  },
  certifyTeacher() {
    this.setNavHidden(true);
    this.setData({ certOpen: true, certCode: "", certError: "" });
  },
  closeCertification() {
    if (this.data.certifying) return;
    this.setData({ certOpen: false, certCode: "" });
    this.setNavHidden(false);
  },
  stopPropagation() {},
  onCertInput(e) {
    this.setData({ certCode: e.detail.value, certError: "" });
  },
  async submitCertification() {
    if (this.data.certifying) return;
    const teacherAuthCode = this.data.certCode.trim();
    if (!teacherAuthCode) {
      this.setData({ certError: "请填写教师认证码" });
      return;
    }
    this.setData({ certifying: true, certError: "" });
    try {
      const res = await identityService.selectRole("teacher", teacherAuthCode);
      const authData = res.data || {};
      const merged = { ...(session.getUser() || {}), ...this.data.userInfo, ...authData };
      delete merged.token;
      session.activate({ ...merged, token: authData.token || "" });
      this.setData({ userInfo: { ...this.data.userInfo, role: "teacher" }, certOpen: false, certCode: "" });
      this.setNavHidden(false);
      wx.showToast({ title: "教师认证成功", icon: "success" });
      wx.reLaunch({ url: ROUTES.TEACHER_LIST });
    } catch (error) {
      this.setData({ certError: error.message || "认证暂未完成，请稍后重试" });
    } finally {
      this.setData({ certifying: false });
    }
  },
  handleLogout() {
    wx.showModal({
      title: "退出登录",
      content: "确定要退出当前账号吗？",
      success: (res) => {
        if (res.confirm) {
          session.clear();
          wx.reLaunch({ url: ROUTES.LOGIN });
        }
      }
    });
  }
});
