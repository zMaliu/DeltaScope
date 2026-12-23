const knowledgeCommonsService = require("../../../services/knowledge-commons");
const learningContentService = require("../../../services/learning-content");
const session = require("../../../core/session");
const { CHANNEL_LABELS, ROUTES } = require("../../../core/constants");
const { formatDate } = require("../../../utils/date");

Page({
  data: {
    kind: "post",
    detail: null,
    detailAuthor: "",
    detailAvatar: "观",
    channelLabel: "",
    dateText: "",
    loading: true,
    loadError: "",
    isOwner: false,
    replies: [],
    replyText: "",
    replySubmitting: false,
    organizing: false,
    organizationError: "",
    card: null
  },
  onLoad(options) {
    this.setData({ kind: options.kind === "resource" ? "resource" : "post" });
    this._id = options.id;
    this.loadDetail(options.id);
  },
  async loadDetail(id) {
    if (!this.data.detail) this.setData({ loading: true });
    this.setData({ loadError: "", organizationError: "" });
    const isResource = this.data.kind === "resource";
    try {
      const res = isResource
        ? await learningContentService.fetchResourceDetail(id)
        : await knowledgeCommonsService.fetchForumPost(id);
      const detail = res.data || null;
      const currentUser = session.getUser() || {};
      const author =
        detail && detail.author_name
          ? detail.author_name
          : detail && detail.author_id
            ? "同学 " + detail.author_id
            : "观微元";
      const replies =
        detail && detail.replies
          ? detail.replies.map((item) => ({
              ...item,
              initial: (item.author_name || "同").slice(0, 1),
              dateText: formatDate(item.created_at)
            }))
          : [];
      this.setData({
        detail,
        detailAuthor: author,
        detailAvatar: author.slice(0, 1),
        channelLabel: detail ? detail.course || CHANNEL_LABELS[detail.channel] || "课程资料" : "",
        dateText: detail && detail.created_at ? formatDate(detail.created_at) : "观微元资料库",
        isOwner: !!(detail && detail.author_id && Number(detail.author_id) === Number(currentUser.user_id)),
        replies,
        card: detail && detail.knowledge_card ? detail.knowledge_card : null
      });
    } catch (error) {
      this.setData({ loadError: error.message || "内容暂时无法加载" });
    } finally {
      this.setData({ loading: false });
    }
  },
  retry() {
    this.loadDetail(this._id);
  },
  compose() {
    wx.navigateTo({ url: ROUTES.STUDENT_COMPOSE });
  },
  backToFeed() {
    wx.navigateBack();
  },
  onReplyInput(e) {
    this.setData({ replyText: e.detail.value });
  },
  async submitReply() {
    const content = this.data.replyText.trim();
    if (!content) {
      wx.showToast({ title: "写下你的回复", icon: "none" });
      return;
    }
    if (this.data.replySubmitting) return;
    this.setData({ replySubmitting: true, organizationError: "" });
    try {
      await knowledgeCommonsService.replyPost(this.data.detail.id, content);
      this.setData({ replyText: "" });
      await this.loadDetail(this._id);
      wx.showToast({ title: "回复成功", icon: "success" });
    } catch (error) {
      this.setData({ organizationError: error.message || "回复失败，请稍后重试" });
    } finally {
      this.setData({ replySubmitting: false });
    }
  },
  async organize() {
    if (this.data.organizing || this.data.kind !== "post") return;
    this.setData({ organizing: true, organizationError: "" });
    try {
      const res = await knowledgeCommonsService.organizePost(this.data.detail.id);
      const card = res.data || {};
      wx.navigateTo({ url: ROUTES.STUDENT_CARD + "?id=" + card.id });
    } catch (error) {
      this.setData({ organizationError: error.message || "AI 整理暂时不可用，讨论内容不会丢失，可稍后重试" });
    } finally {
      this.setData({ organizing: false });
    }
  },
  openCard() {
    if (this.data.card) wx.navigateTo({ url: ROUTES.STUDENT_CARD + "?id=" + this.data.card.id });
  },
  goCards() {
    wx.navigateTo({ url: ROUTES.STUDENT_CARDS });
  }
});
