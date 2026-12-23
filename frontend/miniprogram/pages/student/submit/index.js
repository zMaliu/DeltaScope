const weeklyPracticeService = require("../../../services/weekly-practice");
const { chooseAndCompressImages, uploadImages } = require("../../../services/media-upload");
const { ROLES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

Page({
  data: {
    questionId: 0,
    images: []
  },
  onLoad(options) {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.setData({ questionId: Number(options.questionId || 0) });
  },
  async addImages() {
    const current = this.data.images;
    const rest = Math.max(9 - current.length, 0);
    if (rest <= 0) return;
    const selected = await chooseAndCompressImages(rest);
    this.setData({ images: current.concat(selected) });
  },
  removeImage(e) {
    const index = Number(e.currentTarget.dataset.index);
    this.setData({ images: this.data.images.filter((_, i) => i !== index) });
  },
  preview(e) {
    const index = Number(e.currentTarget.dataset.index);
    wx.previewImage({ current: this.data.images[index], urls: this.data.images });
  },
  async submitAnswer() {
    if (!this.data.questionId || this.data.images.length === 0) {
      wx.showToast({ title: "请先上传图片", icon: "none" });
      return;
    }
    wx.showLoading({ title: "提交中...", mask: true });
    try {
      const imageUrls = await uploadImages(this.data.images);
      await weeklyPracticeService.submitAnswer(this.data.questionId, imageUrls);
      wx.hideLoading();
      wx.showToast({ title: "提交成功", icon: "success" });
      setTimeout(() => {
        wx.navigateBack();
      }, 1500);
    } catch (error) {
      wx.hideLoading();
      wx.showToast({ title: error.message || "提交失败", icon: "none" });
    }
  }
});
