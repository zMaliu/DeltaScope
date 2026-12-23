const weeklyPracticeService = require("../../../services/weekly-practice");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

Page({
  data: {
    list: [],
    loading: true,
    loadError: ""
  },
  onShow() {
    const user = requireRole(ROLES.TEACHER);
    if (!user) return;
    this.loadData();
  },
  async loadData() {
    this.setData({ loading: true, loadError: "" });
    try {
      const res = await weeklyPracticeService.fetchPendingSubmissions();
      this.setData({ list: res.data || [] });
    } catch (error) {
      this.setData({ loadError: error.message || "答卷加载失败，请重试" });
    } finally {
      this.setData({ loading: false });
    }
  },
  openDetail(e) {
    wx.navigateTo({ url: `${ROUTES.TEACHER_DETAIL}?submissionId=${e.currentTarget.dataset.id}` });
  },
  goPublish() {
    wx.navigateTo({ url: ROUTES.TEACHER_PUBLISH });
  },
  goProfile() {
    wx.switchTab({ url: ROUTES.USER_INFO });
  }
});
