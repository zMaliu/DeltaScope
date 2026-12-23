const knowledgeCommonsService = require("../../../services/knowledge-commons");
const session = require("../../../core/session");
const { CHANNELS, ROUTES } = require("../../../core/constants");

Page({
  data: {
    channels: CHANNELS.map((item) => ({ label: item.label, value: item.value })),
    channel: "share",
    course: "",
    title: "",
    content: "",
    publishing: false,
    canPublish: false,
    draftRestored: false
  },
  onLoad() {
    const user = session.getUser() || {};
    this._draftKey = `learningDraft:${user.user_id}`;
    const draft = wx.getStorageSync(this._draftKey);
    if (draft) {
      this.setData(
        {
          title: draft.title || "",
          content: draft.content || "",
          course: draft.course || "",
          channel: draft.channel || "share",
          draftRestored: true
        },
        () => this.updateReadiness()
      );
    }
  },
  onHide() {
    this.saveDraft();
  },
  onUnload() {
    this.saveDraft();
  },
  saveDraft() {
    if (!this._draftKey || this._published) return;
    const { title, content, course, channel } = this.data;
    if (title || content || course) wx.setStorageSync(this._draftKey, { title, content, course, channel });
    else wx.removeStorageSync(this._draftKey);
  },
  updateReadiness() {
    this.setData({ canPublish: this.data.title.trim().length >= 4 && this.data.content.trim().length >= 4 });
  },
  onCourseInput(e) {
    this.setData({ course: e.detail.value });
  },
  onTitleInput(e) {
    this.setData({ title: e.detail.value }, () => this.updateReadiness());
  },
  onContentInput(e) {
    this.setData({ content: e.detail.value }, () => this.updateReadiness());
  },
  selectChannel(e) {
    this.setData({ channel: e.currentTarget.dataset.value });
  },
  async publish() {
    if (this.data.publishing) return;
    const { title, content, course, channel } = this.data;
    if (title.trim().length < 4 || content.trim().length < 4) {
      wx.showToast({ title: "标题和正文至少填写 4 个字", icon: "none" });
      return;
    }
    this.setData({ publishing: true });
    try {
      const res = await knowledgeCommonsService.publishForumPost({
        title: title.trim(),
        content: content.trim(),
        course: course.trim(),
        channel
      });
      this._published = true;
      wx.removeStorageSync(this._draftKey);
      wx.showToast({ title: "发布成功", icon: "success" });
      const postId = res.data && res.data.post_id;
      if (postId) wx.redirectTo({ url: ROUTES.STUDENT_NOTE + "?kind=post&id=" + postId });
      else wx.switchTab({ url: ROUTES.STUDENT_FORUM });
    } catch (error) {
      wx.showToast({ title: error.message || "发布失败，请稍后重试", icon: "none" });
    } finally {
      this.setData({ publishing: false });
    }
  }
});
