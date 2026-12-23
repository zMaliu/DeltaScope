const supermathAiService = require("../../../services/supermath-ai");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");
const { formatDate } = require("../../../utils/date");

function providerLabel(source) {
  if (source === "user") return "我的 API";
  if (source === "official") return "官方 DeepSeek";
  return "未配置 AI";
}

Page({
  data: {
    loading: true,
    error: "",
    providerLabel: "未配置 AI",
    provider: {},
    stats: [],
    mistakes: [],
    sessions: [],
    cards: [],
    weekly: null
  },
  onShow() {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.loadOverview();
  },
  async onPullDownRefresh() {
    try {
      await this.loadOverview();
    } finally {
      wx.stopPullDownRefresh();
    }
  },
  async loadOverview() {
    const hadData = !!this.data.provider.effective_source;
    this.setData({ loading: !hadData, error: "" });
    try {
      const res = await supermathAiService.fetchOverview();
      const data = res.data || {};
      const provider = data.provider || {};
      const weekly = data.weekly || {};
      const stats = data.stats || {};
      const question = weekly.question;
      const submission = weekly.submission;
      this.setData({
        provider,
        providerLabel: providerLabel(provider.effective_source),
        stats: [
          { label: "错题记忆", value: Number(stats.mistakes_total) || 0 },
          { label: "反复错点", value: Number(stats.repeated_mistakes) || 0 },
          { label: "完成研习", value: Number(stats.sessions_completed) || 0 },
          { label: "公共知识卡", value: Number(stats.cards_published) || 0 }
        ],
        mistakes: (data.mistakes || []).map((item) => ({
          ...item,
          confidenceLabel: item.confidence === "low" ? "低置信" : item.confidence === "high" ? "高置信" : "中置信",
          statusLabel:
            item.confirmation_status === "confirmed"
              ? "已确认"
              : item.confirmation_status === "corrected"
                ? "已校正"
                : "待确认",
          updatedText: formatDate(item.updated_at)
        })),
        sessions: (data.sessions || []).map((item) => ({
          ...item,
          phaseLabel: item.phase === "understand" ? "理解问题" : item.phase === "solve" ? "尝试求解" : "完成验证",
          statusLabel: item.status === "completed" ? "已完成" : item.status === "aborted" ? "已中止" : "进行中",
          updatedText: formatDate(item.updated_at)
        })),
        cards: (data.cards || []).map((item) => ({ ...item, updatedText: formatDate(item.updated_at) })),
        weekly: question
          ? {
              ...question,
              submission,
              statusLabel: !submission
                ? "待完成"
                : submission.status === "graded"
                  ? `已批改 · ${submission.score} 分`
                  : "已提交 · 待批改"
            }
          : null
      });
    } catch (error) {
      this.setData({ error: error.message || "SuperMath AI 中枢暂时无法加载" });
    } finally {
      this.setData({ loading: false });
    }
  },
  goWeekly() {
    wx.switchTab({ url: ROUTES.STUDENT_HALL });
  },
  goForum() {
    wx.switchTab({ url: ROUTES.STUDENT_FORUM });
  },
  goLearning() {
    wx.switchTab({ url: ROUTES.STUDENT_LEARNING });
  },
  goStudy(e) {
    const dataset = (e && e.currentTarget && e.currentTarget.dataset) || {};
    const kp =
      Number(dataset.kp) ||
      Number((this.data.mistakes.find((item) => item.knowledge_point_id) || {}).knowledge_point_id) ||
      0;
    wx.navigateTo({ url: kp ? `${ROUTES.STUDENT_STUDY}?knowledgePointId=${kp}` : ROUTES.STUDENT_STUDY });
  },
  resumeStudy(e) {
    wx.navigateTo({ url: `${ROUTES.STUDENT_STUDY}?id=${e.currentTarget.dataset.id}` });
  },
  openCard(e) {
    wx.navigateTo({ url: `${ROUTES.STUDENT_CARD}?id=${e.currentTarget.dataset.id}` });
  },
  goCards() {
    wx.navigateTo({ url: ROUTES.STUDENT_CARDS });
  },
  goSettings() {
    wx.navigateTo({ url: ROUTES.USER_AI_SETTINGS });
  },
  openWeeklyAction() {
    const weekly = this.data.weekly;
    if (!weekly) return this.goWeekly();
    if (weekly.submission && weekly.submission.id) {
      wx.navigateTo({ url: `${ROUTES.STUDENT_REVIEW}?id=${weekly.submission.id}` });
      return;
    }
    this.goWeekly();
  }
});
