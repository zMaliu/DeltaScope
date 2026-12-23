const weeklyPracticeService = require("../../../services/weekly-practice");
const learningArchiveService = require("../../../services/learning-archive");
const knowledgeCommonsService = require("../../../services/knowledge-commons");
const learningContentService = require("../../../services/learning-content");
const CONFIG = require("../../../core/config");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");
const { timestamp } = require("../../../utils/date");
const { postCard, resourceCard, columns, matches, openCard } = require("../../../presenters/feed");

Page({
  data: {
    question: null,
    result: null,
    status: "",
    statusText: "待发布",
    countdownText: "--:--:--",
    nickname: "",
    greeting: "你好",
    avatarText: "我",
    submittedCount: 0,
    feedbackCount: 0,
    expired: false,
    baseUrl: CONFIG.BASE_URL,
    logoUrl: CONFIG.LOGO_URL,
    keyword: "",
    activeFilter: "all",
    loading: true,
    loadError: "",
    feedError: "",
    feedColumns: [[], []],
    filters: [
      { value: "all", label: "为你推荐" },
      { value: "post", label: "学习笔记" },
      { value: "resource", label: "精选资料" }
    ]
  },
  onShow() {
    const tab = this.getTabBar && this.getTabBar();
    if (tab) tab.setData({ active: "home" });
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    const nickname = user.nickname && user.nickname !== "未设置昵称" ? user.nickname : user.real_name || "同学";
    const hour = new Date().getHours();
    const greeting = hour < 11 ? "早上好" : hour < 14 ? "中午好" : hour < 18 ? "下午好" : "晚上好";
    this.setData({
      nickname,
      greeting,
      avatarText: nickname.slice(0, 1),
      baseUrl: CONFIG.BASE_URL,
      logoUrl: CONFIG.LOGO_URL
    });
    this.loadPage();
  },
  onHide() {
    this.clearTimer();
  },
  onUnload() {
    this.clearTimer();
  },
  async onPullDownRefresh() {
    try {
      await this.loadPage();
    } finally {
      wx.stopPullDownRefresh();
    }
  },
  async loadPage() {
    this.setData({ loading: true, loadError: "", feedError: "" });
    await Promise.all([this.loadQuestion(), this.loadFeed(), this.loadLearning()]);
    this.setData({ loading: false });
  },
  async loadLearning() {
    try {
      const res = await learningArchiveService.fetchLearningDashboard();
      const stats = (res.data && res.data.stats) || {};
      this.setData({
        submittedCount: Number(stats.submitted) || 0,
        feedbackCount: Number(stats.graded) || 0
      });
    } catch {
      this.setData({ submittedCount: 0, feedbackCount: 0 });
    }
  },
  async loadQuestion() {
    try {
      const res = await weeklyPracticeService.fetchCurrentQuestion();
      const question = res.data
        ? {
            ...res.data,
            display_image_urls: (res.data.image_urls || []).map((url) =>
              /^https?:\/\//.test(url) ? url : this.data.baseUrl + url
            )
          }
        : null;
      this.setData({ question, result: null, expired: false, status: "", statusText: question ? "待完成" : "待发布" });
      if (question) {
        const result = await weeklyPracticeService.fetchAnswerResult(question.id);
        const status = result.data ? result.data.status : "";
        this.setData({
          result: result.data,
          status,
          statusText: status === "graded" ? "已批改" : status === "submitted" ? "待批改" : "待完成"
        });
      }
      this.startTimer();
    } catch (error) {
      this.clearTimer();
      this.setData({ loadError: error.message || "本周题目暂时无法加载" });
    }
  },
  async loadFeed() {
    const results = await Promise.all([
      knowledgeCommonsService
        .fetchForum()
        .then((res) => ({ posts: res.data.posts || [] }))
        .catch(() => ({ failed: true, posts: [] })),
      learningContentService
        .fetchResources("")
        .then((res) => ({ resources: res.data.resources || [] }))
        .catch(() => ({ failed: true, resources: [] }))
    ]);
    this._feed = [...results[0].posts.map(postCard), ...results[1].resources.map(resourceCard)];
    this.setData({ feedError: results.some((result) => result.failed) ? "部分内容加载失败，下拉可重试" : "" });
    this.applyFilter();
  },
  onSearch(e) {
    this.setData({ keyword: e.detail.value });
    this.applyFilter();
  },
  clearSearch() {
    this.setData({ keyword: "" });
    this.applyFilter();
  },
  switchFilter(e) {
    this.setData({ activeFilter: e.currentTarget.dataset.value });
    this.applyFilter();
  },
  applyFilter() {
    this.setData({
      feedColumns: columns(
        (this._feed || []).filter(
          (card) =>
            (this.data.activeFilter === "all" || card.kind === this.data.activeFilter) &&
            matches(card, this.data.keyword)
        )
      )
    });
  },
  openCard(e) {
    const card = (this._feed || []).find((entry) => entry.id === e.currentTarget.dataset.id);
    if (card) openCard(card);
  },
  goSubmit() {
    if (this.data.status === "graded") {
      const result = this.data.result || {};
      wx.showModal({
        title: `本次得分 ${result.score == null ? "—" : result.score}`,
        content: result.teacher_comment || "老师已完成批改，继续保持思考。",
        showCancel: false
      });
      return;
    }
    if (this.data.question && !this.data.expired && this.data.status !== "submitted") {
      wx.navigateTo({ url: `${ROUTES.STUDENT_SUBMIT}?questionId=${this.data.question.id}` });
    }
  },
  goRanking() {
    wx.navigateTo({ url: ROUTES.STUDENT_RANKING });
  },
  goSearch() {
    getApp().globalData.communitySearch = true;
    wx.switchTab({ url: ROUTES.STUDENT_FORUM });
  },
  goForum() {
    wx.switchTab({ url: ROUTES.STUDENT_FORUM });
  },
  goCompose() {
    wx.navigateTo({ url: ROUTES.STUDENT_COMPOSE });
  },
  goLearning() {
    wx.switchTab({ url: ROUTES.STUDENT_LEARNING });
  },
  goResources() {
    wx.navigateTo({ url: ROUTES.STUDENT_RESOURCES });
  },
  goProfile() {
    wx.switchTab({ url: ROUTES.USER_INFO });
  },
  clearTimer() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
  },
  startTimer() {
    this.clearTimer();
    const tick = () => {
      const q = this.data.question;
      if (!q || !q.deadline) {
        this.setData({ countdownText: "--:--:--" });
        return;
      }
      const deadline = timestamp(q.deadline);
      if (!Number.isFinite(deadline)) {
        this.setData({ countdownText: "--:--:--" });
        return;
      }
      const seconds = Math.floor(Math.max(deadline - Date.now(), 0) / 1000);
      const pad = (n) => String(n).padStart(2, "0");
      this.setData({
        expired: seconds <= 0,
        countdownText:
          seconds <= 0
            ? "本期已截止"
            : `${Math.floor(seconds / 86400)}天 ${pad(Math.floor((seconds % 86400) / 3600))}:${pad(Math.floor((seconds % 3600) / 60))}:${pad(seconds % 60)}`
      });
    };
    tick();
    this._timer = setInterval(tick, 1000);
  },
  previewQuestion(e) {
    const urls = (this.data.question.image_urls || []).map((url) =>
      /^https?:\/\//.test(url) ? url : this.data.baseUrl + url
    );
    wx.previewImage({ current: urls[e.currentTarget.dataset.index], urls });
  }
});
