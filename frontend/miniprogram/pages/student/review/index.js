const weeklyPracticeService = require("../../../services/weekly-practice");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

const ASSESSMENT_LABELS = { correct: "正确", partial: "部分正确", wrong: "有误", unclear: "需核对" };
const CONFIDENCE_LABELS = { high: "高置信", medium: "中置信", low: "低置信" };
const STATUS_LABELS = { pending: "待确认", confirmed: "已确认", corrected: "已校正" };

Page({
  data: {
    id: 0,
    auto: false,
    loading: true,
    generating: false,
    error: "",
    data: null,
    review: null,
    task: null,
    mistakes: [],
    steps: [],
    statusLabel: "",
    scoreText: "",
    answerText: "",
    hasAnswer: false,
    errorText: ""
  },
  onLoad(options) {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.setData({ id: Number((options && options.id) || 0), auto: !!(options && options.auto) });
    this.loadReview();
  },
  async loadReview() {
    if (!this.data.id) {
      this.setData({ loading: false, error: "作答编号无效" });
      return;
    }
    this.setData({ loading: true, error: "" });
    try {
      const res = await weeklyPracticeService.fetchSubmissionReview(this.data.id);
      this.applyData(res.data || {});
      if (this.data.auto && !this.data.review && this.data.hasAnswer) {
        this.setData({ auto: false });
        await this.generateReview();
      }
    } catch (error) {
      this.setData({ error: error.message || "答题复盘加载失败" });
    } finally {
      this.setData({ loading: false });
    }
  },
  applyData(data) {
    const submission = data.submission || {};
    const review = data.review || null;
    const steps = review
      ? (review.steps || []).map((item) => ({
          ...item,
          assessmentLabel: ASSESSMENT_LABELS[item.assessment] || "需核对"
        }))
      : [];
    const mistakes = (data.mistakes || []).map((item) => ({
      ...item,
      confidenceLabel: CONFIDENCE_LABELS[item.confidence] || "中置信",
      statusLabel: STATUS_LABELS[item.confirmation_status] || "待确认"
    }));
    this.setData({
      data,
      review,
      task: data.task || null,
      steps,
      mistakes,
      statusLabel: submission.status === "graded" ? "教师已批改" : "已提交 · 待教师批改",
      scoreText: submission.score == null ? "待评分" : `${submission.score} 分`,
      answerText: submission.answer_text || "",
      hasAnswer: !!(submission.answer_text && submission.answer_text.trim())
    });
  },
  async generateReview() {
    if (this.data.generating) return;
    this.setData({ generating: true, error: "" });
    try {
      const res = await weeklyPracticeService.generateSubmissionReview(this.data.id);
      this.applyData(res.data || {});
      wx.showToast({ title: "复盘已生成", icon: "success" });
    } catch (error) {
      this.setData({ error: error.message || "AI 复盘暂时不可用，请稍后重试" });
    } finally {
      this.setData({ generating: false });
    }
  },
  retry() {
    this.loadReview();
  },
  goStudy(e) {
    const kp = Number(e.currentTarget.dataset.kp || 0);
    wx.navigateTo({ url: kp ? `${ROUTES.STUDENT_STUDY}?knowledgePointId=${kp}` : ROUTES.STUDENT_STUDY });
  },
  goHub() {
    wx.redirectTo({ url: ROUTES.STUDENT_SUPERMATH });
  },
  goHall() {
    wx.switchTab({ url: ROUTES.STUDENT_HALL });
  },
  goLearning() {
    wx.switchTab({ url: ROUTES.STUDENT_LEARNING });
  }
});
