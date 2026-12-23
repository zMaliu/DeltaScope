const learningArchiveService = require("../../../services/learning-archive");
const { ROUTES } = require("../../../core/constants");
const { formatDate } = require("../../../utils/date");

const CONFIDENCE_LABELS = { high: "高置信", medium: "中置信", low: "低置信" };
const STATUS_LABELS = { pending: "待确认", confirmed: "已确认", corrected: "已校正" };

Page({
  data: {
    dimensions: [],
    suggestions: [],
    loading: true,
    loadError: "",
    mistakes: [],
    mistakeError: "",
    correctingId: 0,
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
    this.setData({ loading: true, loadError: "", mistakeError: "" });
    const results = await Promise.allSettled([
      learningArchiveService.fetchLearningDashboard(),
      learningArchiveService.fetchMistakes(50)
    ]);
    const dashboardResult = results[0];
    const mistakesResult = results[1];
    if (dashboardResult.status === "fulfilled") {
      const data = dashboardResult.value.data || {};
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
    } else {
      this.setData({ loadError: (dashboardResult.reason && dashboardResult.reason.message) || "学习记录暂时无法加载" });
    }
    if (mistakesResult.status === "fulfilled") {
      const mistakes = (mistakesResult.value.data || []).map((item) => ({
        ...item,
        confidenceLabel: CONFIDENCE_LABELS[item.confidence] || "中置信",
        statusLabel: STATUS_LABELS[item.confirmation_status] || "待确认",
        updatedText: formatDate(item.updated_at),
        sourceLabel: item.source_scene === "weekly_practice" ? "周题复盘" : "交互研习"
      }));
      this.setData({ mistakes });
    } else {
      this.setData({
        mistakes: [],
        mistakeError: (mistakesResult.reason && mistakesResult.reason.message) || "错题记忆暂时无法加载"
      });
    }
    this.setData({ loading: false });
  },
  async confirmMistake(e) {
    if (this.data.correctingId) return;
    const id = Number(e.currentTarget.dataset.id);
    this.setData({ correctingId: id, mistakeError: "" });
    try {
      await learningArchiveService.correctMistake(id, { status: "confirmed" });
      wx.showToast({ title: "已确认归档", icon: "success" });
      await this.loadDashboard();
    } catch (error) {
      this.setData({ mistakeError: error.message || "确认失败，请稍后重试" });
    } finally {
      this.setData({ correctingId: 0 });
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
  },
  goSupermath() {
    wx.navigateTo({ url: ROUTES.STUDENT_SUPERMATH });
  },
  goStudy(e) {
    const kp = Number(e.currentTarget.dataset.kp || 0);
    wx.navigateTo({ url: kp ? ROUTES.STUDENT_STUDY + "?knowledgePointId=" + kp : ROUTES.STUDENT_STUDY });
  },
  goCards() {
    wx.navigateTo({ url: ROUTES.STUDENT_CARDS });
  }
});
