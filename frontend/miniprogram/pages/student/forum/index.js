const knowledgeCommonsService = require("../../../services/knowledge-commons");
const { CHANNELS, ROUTES } = require("../../../core/constants");
const { postCard, columns, matches, openCard } = require("../../../presenters/feed");

Page({
  data: {
    filters: [{ label: "推荐", value: "" }].concat(CHANNELS.map((item) => ({ label: item.label, value: item.value }))),
    activeFilter: "",
    keyword: "",
    searchFocus: false,
    feedColumns: [[], []],
    count: 0,
    loading: false,
    loadError: ""
  },
  onShow() {
    const tab = this.getTabBar && this.getTabBar();
    if (tab) tab.setData({ active: "community" });
    const app = getApp();
    this.setData({ searchFocus: !!app.globalData.communitySearch });
    app.globalData.communitySearch = false;
    this.loadForum();
  },
  async onPullDownRefresh() {
    try {
      await this.loadForum();
    } finally {
      wx.stopPullDownRefresh();
    }
  },
  async loadForum() {
    const requestId = (this._requestId || 0) + 1;
    this._requestId = requestId;
    this.setData({ loading: true, loadError: "" });
    try {
      const res = await knowledgeCommonsService.fetchForum(this.data.activeFilter);
      if (requestId !== this._requestId) return;
      this._posts = (res.data.posts || []).map(postCard);
      this.applyFilter();
    } catch (error) {
      if (requestId === this._requestId) this.setData({ loadError: error.message || "社区内容加载失败" });
    } finally {
      if (requestId === this._requestId) this.setData({ loading: false });
    }
  },
  switchChannel(e) {
    const activeFilter = e.currentTarget.dataset.value || "";
    this.setData({ activeFilter }, () => this.loadForum());
  },
  onSearch(e) {
    this.setData({ keyword: e.detail.value }, () => this.applyFilter());
  },
  clearSearch() {
    this.setData({ keyword: "" }, () => this.applyFilter());
  },
  applyFilter() {
    const posts = (this._posts || []).filter((post) => matches(post, this.data.keyword));
    this.setData({ feedColumns: columns(posts), count: posts.length });
  },
  compose() {
    wx.navigateTo({ url: ROUTES.STUDENT_COMPOSE });
  },
  openCards() {
    wx.navigateTo({ url: ROUTES.STUDENT_CARDS });
  },
  openCard(e) {
    const card = (this._posts || []).find((post) => post.id === e.currentTarget.dataset.id);
    if (card) openCard(card);
  }
});
