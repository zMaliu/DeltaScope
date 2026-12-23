const knowledgeCommonsService = require("../../../services/knowledge-commons");
const learningContentService = require("../../../services/learning-content");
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
    loadError: ""
  },
  onLoad(options) {
    this.setData({ kind: options.kind === "resource" ? "resource" : "post" });
    this._id = options.id;
    this.loadDetail(options.id);
  },
  async loadDetail(id) {
    this.setData({ loading: true, loadError: "" });
    const isResource = this.data.kind === "resource";
    try {
      const res = isResource
        ? await learningContentService.fetchResourceDetail(id)
        : await knowledgeCommonsService.fetchForumPost(id);
      const detail = res.data || null;
      const author =
        detail && detail.author_name
          ? detail.author_name
          : detail && detail.author_id
            ? `同学 ${detail.author_id}`
            : "观微元";
      this.setData({
        detail,
        detailAuthor: author,
        detailAvatar: author.slice(0, 1),
        channelLabel: detail ? detail.course || CHANNEL_LABELS[detail.channel] || "课程资料" : "",
        dateText: detail && detail.created_at ? formatDate(detail.created_at) : "观微元资料库"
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
  }
});
