const knowledgeCommonsService = require("../../../services/knowledge-commons");
const { ROLES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");
const { formatDate } = require("../../../utils/date");

function presentCard(card) {
  let statusLabel = "AI 整理 · 待作者确认";
  let statusCopy = "这是基于讨论生成的草稿，需原作者核对、编辑并确认后才会进入公共知识库。";
  if (card.status === "published") {
    statusLabel = "作者已确认 · 已发布";
    statusCopy = "作者已确认内容责任；数学内容未接入 Lean 形式化检查，不代表已证明。";
  } else if (card.status === "rejected") {
    statusLabel = "作者已退回";
    statusCopy = "该版本不会进入公共知识库，作者可重新编辑、确认或回到讨论重新整理。";
  }
  return {
    ...card,
    statusLabel,
    statusCopy,
    verificationLabel: card.verification_status === "AUTHOR_CONFIRMED" ? "作者已确认" : "AI 生成 · 未验证",
    authorInitial: (card.author_name || "同").slice(0, 1),
    updatedText: formatDate(card.updated_at),
    sourceRefs: (card.source_refs || []).map((item) => ({
      ...item,
      typeLabel: item.type === "forum_post" ? "原帖" : "回复"
    })),
    revisionList: (card.revisions || []).map((item) => ({
      ...item,
      changeLabel:
        item.change_type === "ai_draft"
          ? "AI 整理草稿"
          : item.change_type === "author_edit"
            ? "作者编辑"
            : item.change_type === "author_confirm"
              ? "作者确认发布"
              : "作者退回",
      dateText: formatDate(item.created_at)
    }))
  };
}

Page({
  data: {
    id: 0,
    loading: true,
    error: "",
    saving: false,
    card: null,
    editing: false,
    form: { title: "", summary: "", content: "", course: "", knowledgePoint: "", tagsText: "" }
  },
  onLoad(options) {
    const user = requireRole(ROLES.STUDENT);
    if (!user) return;
    this.setData({ id: Number((options && options.id) || 0) });
    this.loadCard();
  },
  async loadCard() {
    if (!this.data.id) {
      this.setData({ loading: false, error: "知识卡编号无效" });
      return;
    }
    this.setData({ loading: true, error: "" });
    try {
      const res = await knowledgeCommonsService.fetchCard(this.data.id);
      this.applyCard(res.data || {});
    } catch (error) {
      this.setData({ error: error.message || "知识卡暂时无法加载" });
    } finally {
      this.setData({ loading: false });
    }
  },
  applyCard(card) {
    this.setData({ card: presentCard(card), editing: false });
  },
  startEdit() {
    const card = this.data.card;
    if (!card || !card.is_owner) return;
    this.setData({
      editing: true,
      form: {
        title: card.title || "",
        summary: card.summary || "",
        content: card.content || "",
        course: card.course || "",
        knowledgePoint: card.knowledge_point || "",
        tagsText: (card.tags || []).join(" ")
      },
      error: ""
    });
  },
  cancelEdit() {
    this.setData({ editing: false, error: "" });
  },
  onFieldInput(e) {
    const field = e.currentTarget.dataset.field;
    this.setData({ [`form.${field}`]: e.detail.value, error: "" });
  },
  async saveEdit() {
    if (this.data.saving) return;
    const form = this.data.form;
    const tags = Array.from(
      new Set(
        form.tagsText
          .split(/[\s,，]+/)
          .map((x) => x.trim())
          .filter(Boolean)
      )
    ).slice(0, 12);
    this.setData({ saving: true, error: "" });
    try {
      const res = await knowledgeCommonsService.updateCard(this.data.id, {
        title: form.title.trim(),
        summary: form.summary.trim(),
        content: form.content.trim(),
        course: form.course.trim(),
        knowledge_point: form.knowledgePoint.trim(),
        tags
      });
      this.applyCard(res.data || {});
      wx.showToast({ title: "修订已保存", icon: "success" });
    } catch (error) {
      this.setData({ error: error.message || "保存失败，请稍后重试" });
    } finally {
      this.setData({ saving: false });
    }
  },
  confirmCard() {
    if (this.data.saving) return;
    wx.showModal({
      title: "确认发布知识卡",
      content: "确认后将对内容负责并发布到公共知识库。AI 整理内容不因此获得形式化证明；后续仍可修订或退回。",
      confirmText: "确认发布",
      success: async (result) => {
        if (!result.confirm) return;
        this.setData({ saving: true, error: "" });
        try {
          const res = await knowledgeCommonsService.confirmCard(this.data.id);
          this.applyCard(res.data || {});
          wx.showToast({ title: "已确认发布", icon: "success" });
        } catch (error) {
          this.setData({ error: error.message || "发布失败，请稍后重试" });
        } finally {
          this.setData({ saving: false });
        }
      }
    });
  },
  rejectCard() {
    if (this.data.saving) return;
    wx.showModal({
      title: "退回这份知识卡",
      content: "退回后不会出现在公共知识库。你仍可重新编辑、确认或回到讨论重新整理。",
      confirmText: "确认退回",
      success: async (result) => {
        if (!result.confirm) return;
        this.setData({ saving: true, error: "" });
        try {
          const res = await knowledgeCommonsService.rejectCard(this.data.id);
          this.applyCard(res.data || {});
          wx.showToast({ title: "已退回", icon: "none" });
        } catch (error) {
          this.setData({ error: error.message || "退回失败，请稍后重试" });
        } finally {
          this.setData({ saving: false });
        }
      }
    });
  },
  retry() {
    this.loadCard();
  },
  back() {
    wx.navigateBack();
  },
  openPost(e) {
    wx.redirectTo({ url: `/pages/student/note/index?kind=post&id=${e.currentTarget.dataset.id}` });
  },
  goCards() {
    wx.redirectTo({ url: "/pages/student/cards/index" });
  },
  goStudy() {
    wx.navigateTo({ url: "/pages/student/study/index" });
  }
});
