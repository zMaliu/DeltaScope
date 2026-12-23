const learningArchiveService = require("../../../services/learning-archive");
const { ROUTES } = require("../../../core/constants");

Page({
  data: {
    dimensions: [],
    suggestions: [],
    loading: true,
    loadError: "",
    stats: [
      { label: "累计作答", value: "—" },
      { label: "批改反馈", value: "—" },
      { label: "学习分享", value: "—" }
    ]
  },
  onShow() {
    const tab = this.getTabBar && this.getTabBar();
    if (tab) tab.setData({ active: "learning" });
    this.loadDashboard();
  },
  async loadDashboard() {
    this.setData({ loading: true, loadError: "" });
    try {
      const res = await learningArchiveService.fetchLearningDashboard();
      const data = res.data || {};
      const stats = data.stats || {};
      this.setData({
        dimensions: data.dimensions || [],
        stats: [
          { label: "累计作答", value: Number(stats.submitted) || 0 },
          { label: "批改反馈", value: Number(stats.graded) || 0 },
          { label: "学习分享", value: Number(stats.forum_posts) || 0 }
        ],
        suggestions: data.suggestions || []
      });
    } catch (error) {
      this.setData({ loadError: error.message || "学习记录暂时无法加载" });
    } finally {
      this.setData({ loading: false });
    }
  },
  goWeekly() {
    wx.switchTab({ url: ROUTES.STUDENT_HALL });
  },
  goResources() {
    wx.navigateTo({ url: ROUTES.STUDENT_RESOURCES });
  },
  goGraph() {
    wx.navigateTo({ url: ROUTES.STUDENT_GRAPH });
  }
});
