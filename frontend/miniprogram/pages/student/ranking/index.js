const learningArchiveService = require("../../../services/learning-archive");
const session = require("../../../core/session");

Page({
  data: {
    list: [],
    currentUserId: null
  },
  onShow() {
    const user = session.getUser() || null;
    if (user) this.setData({ currentUserId: user.user_id });
    this.loadData();
  },
  async loadData() {
    const res = await learningArchiveService.fetchRanking(50);
    this.setData({ list: res.data || [] });
  },
  viewFeedback(e) {
    const questionId = e.currentTarget.dataset.questionId;
    if (!questionId) return;
    const user = session.getUser() || null;
    const currentUserId = user ? user.user_id : null;
    const item = this.data.list.find((entry) => entry.question_id === questionId && entry.user_id === currentUserId);
    if (item && item.teacher_comment) {
      wx.showModal({
        title: "老师评语",
        content: item.teacher_comment,
        showCancel: false,
        confirmText: "知道了"
      });
    }
  }
});
