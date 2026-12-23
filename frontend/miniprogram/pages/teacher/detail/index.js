const weeklyPracticeService = require("../../../services/weekly-practice");
const CONFIG = require("../../../core/config");
const { ROLES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

Page({
  data: {
    submissionId: 0,
    submission: null,
    score: "",
    teacherComment: "",
    baseUrl: CONFIG.BASE_URL
  },
  onLoad(options) {
    const user = requireRole(ROLES.TEACHER);
    if (!user) return;
    this.setData({ submissionId: Number(options.submissionId || 0) });
    this.loadSubmission();
  },
  async loadSubmission() {
    const res = await weeklyPracticeService.fetchSubmissionDetail(this.data.submissionId);
    this.setData({
      submission: res.data || null,
      score: res.data ? res.data.score || "" : "",
      teacherComment: res.data ? res.data.teacher_comment || "" : ""
    });
  },
  preview(e) {
    const index = Number(e.currentTarget.dataset.index);
    const rawUrls = (this.data.submission && this.data.submission.answer_image_urls) || [];
    const urls = rawUrls.map((url) => this.data.baseUrl + url);
    wx.previewImage({ current: urls[index], urls });
  },
  onScoreInput(e) {
    this.setData({ score: e.detail.value });
  },
  onCommentInput(e) {
    this.setData({ teacherComment: e.detail.value });
  },
  async submitGrade() {
    if (!this.data.submission) return;
    await weeklyPracticeService.gradeSubmission({
      submissionId: this.data.submission.id,
      score: Number(this.data.score),
      teacherComment: this.data.teacherComment
    });
    wx.showToast({ title: "批改完成", icon: "success" });
    wx.navigateBack();
  }
});
