const knowledgeCommonsService = require("../../../services/knowledge-commons");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");
const { formatDate } = require("../../../utils/date");

function presentCard(card) {
  return {
    ...card,
    statusLabel: card.status === "published" ? "已发布" : card.status === "draft" ? "AI 草稿 · 待确认" : "已退回",
    verificationLabel: card.verification_status === "AUTHOR_CONFIRMED" ? "作者已确认" : "AI 生成 · 未验证",
    updatedText: formatDate(card.updated_at),
    initial: (card.author_name || "同").slice(0, 1)
  };
}

Page({
  data: { scope: "public", keyword: "", cards: [], loading: true, error: "" },
  onLoad() {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.loadCards();
  },
  async loadCards() {
    const requestId = (this._requestId || 0) + 1;
    this._requestId = requestId;
    this.setData({ loading: true, error: "" });
    try {
      const res = await knowledgeCommonsService.fetchCards(this.data.scope, this.data.keyword.trim());
      if (requestId !== this._requestId) return;
      this.setData({ cards: (res.data || []).map(presentCard) });
    } catch (error) {
      if (requestId === this._requestId) this.setData({ error: error.message || "知识卡库加载失败" });
    } finally {
      if (requestId === this._requestId) this.setData({ loading: false });
    }
  },
  switchScope(e) {
    const scope = e.currentTarget.dataset.scope;
    if (scope === this.data.scope) return;
    this.setData({ scope }, () => this.loadCards());
  },
  onSearchInput(e) {
    this.setData({ keyword: e.detail.value });
  },
  onSearchConfirm() {
    this.loadCards();
  },
  clearSearch() {
    this.setData({ keyword: "" }, () => this.loadCards());
  },
  openCard(e) {
    wx.navigateTo({ url: `${ROUTES.STUDENT_CARD}?id=${e.currentTarget.dataset.id}` });
  },
  goForum() {
    wx.switchTab({ url: ROUTES.STUDENT_FORUM });
  },
  goHub() {
    wx.redirectTo({ url: ROUTES.STUDENT_SUPERMATH });
  }
});
