const interactiveStudyService = require("../../../services/interactive-study");
const learningContentService = require("../../../services/learning-content");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");
const { formatDate } = require("../../../utils/date");

const PHASE_INDEX = { understand: 1, solve: 2, verify: 3 };
const KIND_LABELS = {
  opening: "开场引导",
  feedback: "步骤反馈",
  hint: "分层提示",
  transition: "阶段推进",
  summary: "研习总结",
  attempt: "你的尝试",
  hint_request: "请求提示",
  advance: "阶段确认"
};
const EVIDENCE_LABELS = { personal_mistake: "个人错题库", knowledge_card: "公共知识卡", weekly_question: "关联周题" };

Page({
  data: {
    landingLoading: true,
    landingError: "",
    nodes: [],
    history: [],
    creating: false,
    loading: false,
    submitting: false,
    error: "",
    sessionId: 0,
    session: null,
    steps: [],
    summarySteps: [],
    evidence: [],
    recommendations: [],
    phaseIndex: 1,
    phaseLabel: "理解问题",
    statusLabel: "",
    statusKey: "",
    draft: "",
    lastHintLevel: 0,
    showFull: false,
    canAdvance: false,
    canFinish: false,
    canAbort: false,
    phaseTabs: [
      { key: "understand", num: "1", label: "理解问题" },
      { key: "solve", num: "2", label: "尝试求解" },
      { key: "verify", num: "3", label: "完成验证" }
    ]
  },
  onLoad(options) {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    const sessionId = Number((options && options.id) || 0);
    const knowledgePointId = Number((options && options.knowledgePointId) || 0);
    if (sessionId) {
      this.setData({ sessionId });
      this.loadSession();
    } else if (knowledgePointId) {
      this.createFromTopic(knowledgePointId);
    } else {
      this.loadLanding();
    }
  },
  async loadLanding() {
    this.setData({ landingLoading: true, landingError: "" });
    try {
      const [graphRes, sessionsRes] = await Promise.all([
        learningContentService.fetchKnowledgeGraph(""),
        interactiveStudyService.fetchSessions()
      ]);
      const nodes = ((graphRes.data && graphRes.data.nodes) || []).map((item) => ({
        ...item,
        statusLabel: item.status === "available" ? "可研习" : "规划中"
      }));
      const history = (sessionsRes.data || []).map((item) => ({
        ...item,
        phaseLabel: item.phase === "understand" ? "理解问题" : item.phase === "solve" ? "尝试求解" : "完成验证",
        statusLabel: item.status === "completed" ? "已完成" : item.status === "aborted" ? "已中止" : "进行中",
        updatedText: formatDate(item.updated_at)
      }));
      this.setData({ nodes, history });
    } catch (error) {
      this.setData({ landingError: error.message || "研习入口加载失败" });
    } finally {
      this.setData({ landingLoading: false });
    }
  },
  startSession(e) {
    this.createFromTopic(Number(e.currentTarget.dataset.id));
  },
  async createFromTopic(knowledgePointId) {
    if (this.data.creating) return;
    this.setData({ creating: true, error: "", landingError: "", session: null, sessionId: 0 });
    try {
      const res = await interactiveStudyService.createSession({ knowledge_point_id: knowledgePointId });
      this.setData({ sessionId: res.data.session_id });
      await this.loadSession();
    } catch (error) {
      this.setData({ error: error.message || "无法开启研习，请稍后重试" });
      await this.loadLanding();
    } finally {
      this.setData({ creating: false });
    }
  },
  async loadSession(showLoading = true) {
    if (!this.data.sessionId) return;
    if (showLoading) this.setData({ loading: true, error: "" });
    try {
      const res = await interactiveStudyService.fetchSession(this.data.sessionId);
      this.applySession(res.data || {});
    } catch (error) {
      this.setData({ error: error.message || "研习记录加载失败" });
    } finally {
      if (showLoading) this.setData({ loading: false });
    }
  },
  applySession(session) {
    const rawSteps = session.steps || [];
    const mapStep = (step) => ({
      ...step,
      isStudent: step.role === "student",
      kindLabel: KIND_LABELS[step.kind] || "对话",
      statusLabel: step.role === "ai" ? "AI 生成 · 未验证" : "",
      timeLabel: formatDate(step.created_at)
    });
    const steps = rawSteps.filter((item) => item.kind !== "summary").map(mapStep);
    const summarySteps = rawSteps.filter((item) => item.kind === "summary").map(mapStep);
    const lastHint = rawSteps.reduce(
      (max, item) => (item.kind === "hint" ? Math.max(max, Number(item.hint_level) || 0) : max),
      0
    );
    const active = session.status === "active";
    const phase = session.phase || "understand";
    this.setData(
      {
        session,
        steps,
        summarySteps,
        phaseIndex: PHASE_INDEX[phase] || 1,
        phaseLabel: phase === "understand" ? "理解问题" : phase === "solve" ? "尝试求解" : "完成验证",
        statusLabel:
          session.status === "completed"
            ? "本次研习已完成"
            : session.status === "aborted"
              ? "本次研习已中止"
              : "进行中",
        statusKey: session.status,
        lastHintLevel: lastHint,
        showFull: active && !!session.can_request_full_solution,
        canAdvance: active && (phase === "understand" || phase === "solve"),
        canFinish: active && phase === "verify",
        canAbort: active && phase !== "verify",
        evidence: (session.evidence || []).map((item) => ({
          ...item,
          typeLabel: EVIDENCE_LABELS[item.type] || "学习上下文"
        })),
        recommendations: (session.recommendations || []).map((item) => ({
          ...item,
          typeLabel: item.type === "knowledge_card" ? "知识卡" : item.type === "mistake" ? "个人错题" : "下一步"
        }))
      },
      () => {
        if (steps.length) wx.pageScrollTo({ scrollTop: 100000, duration: 120 });
      }
    );
  },
  onDraftInput(e) {
    this.setData({ draft: e.detail.value, error: "" });
  },
  async sendStep(action, extra) {
    if (this.data.submitting) return;
    if (action === "attempt" && !this.data.draft.trim()) {
      wx.showToast({ title: "先写下你的这一步", icon: "none" });
      return;
    }
    this.setData({ submitting: true, error: "" });
    try {
      await interactiveStudyService.submitStep(this.data.sessionId, {
        action,
        content: this.data.draft.trim(),
        ...(extra || {})
      });
      if (action === "attempt") this.setData({ draft: "" });
      await this.loadSession(false);
    } catch (error) {
      this.setData({ error: error.message || "AI 暂时无法回应，请稍后重试" });
    } finally {
      this.setData({ submitting: false });
    }
  },
  submitAttempt() {
    this.sendStep("attempt");
  },
  requestHint() {
    if (this.data.lastHintLevel >= 4) return;
    this.sendStep("hint", { request_full_solution: false });
  },
  requestFullSolution() {
    this.sendStep("hint", { request_full_solution: true });
  },
  advancePhase() {
    this.sendStep("advance");
  },
  async finishSession() {
    if (this.data.submitting) return;
    this.setData({ submitting: true, error: "" });
    try {
      const res = await interactiveStudyService.finishSession(this.data.sessionId, { confirm: true, aborted: false });
      await this.loadSession(false);
      wx.showToast({
        title: res.data.status === "completed" ? "研习已完成" : "已记录中止",
        icon: res.data.status === "completed" ? "success" : "none"
      });
    } catch (error) {
      this.setData({ error: error.message || "暂时无法生成总结，请稍后重试" });
    } finally {
      this.setData({ submitting: false });
    }
  },
  async retryOpening() {
    if (this.data.submitting) return;
    this.setData({ submitting: true, error: "" });
    try {
      await interactiveStudyService.retryOpening(this.data.sessionId);
      await this.loadSession(false);
    } catch (error) {
      this.setData({ error: error.message || "开场引导生成失败，请稍后重试" });
    } finally {
      this.setData({ submitting: false });
    }
  },
  backToLanding() {
    this.setData({ sessionId: 0, session: null, steps: [], summarySteps: [], error: "", draft: "" });
    this.loadLanding();
  },
  resume(e) {
    this.setData({ sessionId: Number(e.currentTarget.dataset.id), error: "" });
    this.loadSession();
  },
  goHub() {
    wx.redirectTo({ url: ROUTES.STUDENT_SUPERMATH });
  },
  openRecommendation(e) {
    const { type, id } = e.currentTarget.dataset;
    if (type === "knowledge_card" && id) wx.navigateTo({ url: `${ROUTES.STUDENT_CARD}?id=${id}` });
    else if (type === "mistake") wx.switchTab({ url: ROUTES.STUDENT_LEARNING });
  },
  openEvidence(e) {
    const { type, id } = e.currentTarget.dataset;
    if (type === "knowledge_card" && id) wx.navigateTo({ url: `${ROUTES.STUDENT_CARD}?id=${id}` });
  }
});
