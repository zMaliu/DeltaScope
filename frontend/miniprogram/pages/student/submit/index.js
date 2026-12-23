const weeklyPracticeService = require("../../../services/weekly-practice");
const { chooseAndCompressImages, uploadImages } = require("../../../services/media-upload");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

Page({
  data: {
    questionId: 0,
    images: [],
    answerText: "",
    hint: null,
    hintLoading: false,
    submitting: false,
    error: ""
  },
  onLoad(options) {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.setData({ questionId: Number(options.questionId || 0) });
  },
  onAnswerInput(e) {
    this.setData({ answerText: e.detail.value, error: "" });
  },
  async addImages() {
    const current = this.data.images;
    const rest = Math.max(9 - current.length, 0);
    if (rest <= 0) return;
    try {
      const selected = await chooseAndCompressImages(rest);
      this.setData({ images: current.concat(selected) });
    } catch (error) {
      if (error && error.errMsg && !/cancel/.test(error.errMsg))
        this.setData({ error: error.message || "图片选择失败" });
    }
  },
  removeImage(e) {
    const index = Number(e.currentTarget.dataset.index);
    this.setData({ images: this.data.images.filter((_, i) => i !== index) });
  },
  preview(e) {
    const index = Number(e.currentTarget.dataset.index);
    wx.previewImage({ current: this.data.images[index], urls: this.data.images });
  },
  async requestHint() {
    if (this.data.hintLoading || this.data.submitting) return;
    this.setData({ hintLoading: true, error: "" });
    try {
      const res = await weeklyPracticeService.requestHint(this.data.questionId, this.data.answerText.trim());
      this.setData({ hint: res.data || null });
    } catch (error) {
      this.setData({ error: error.message || "AI 提示暂时不可用，不影响你继续作答和提交" });
    } finally {
      this.setData({ hintLoading: false });
    }
  },
  async submitAnswer() {
    const answerText = this.data.answerText.trim();
    if (!this.data.questionId || (this.data.images.length === 0 && !answerText)) {
      this.setData({ error: "请写下文字步骤，或至少添加一张作答图片" });
      return;
    }
    if (this.data.submitting) return;
    this.setData({ submitting: true, error: "" });
    wx.showLoading({ title: "提交中...", mask: true });
    try {
      const imageUrls = this.data.images.length ? await uploadImages(this.data.images) : [];
      const res = await weeklyPracticeService.submitAnswer(this.data.questionId, imageUrls, answerText);
      wx.hideLoading();
      const submissionId = res.data && res.data.submission_id;
      if (submissionId) {
        wx.redirectTo({ url: ROUTES.STUDENT_REVIEW + "?id=" + submissionId + "&auto=" + (answerText ? "1" : "0") });
      } else {
        wx.showToast({ title: "提交成功", icon: "success" });
      }
    } catch (error) {
      wx.hideLoading();
      this.setData({ error: error.message || "提交失败，请稍后重试" });
    } finally {
      this.setData({ submitting: false });
    }
  }
});
