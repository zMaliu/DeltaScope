const supermathAiService = require("../../../services/supermath-ai");
const { ROLES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

function sourceLabel(source) {
  if (source === "user") return "我的 API";
  if (source === "official") return "官方 API";
  return "未配置";
}

Page({
  data: {
    loading: true,
    saving: false,
    testing: false,
    error: "",
    status: {
      effective_source: "none",
      user_configured: false,
      user_enabled: false,
      base_url: "",
      model: "",
      api_key_masked: "",
      official_available: false,
      official_model: ""
    },
    effectiveLabel: "未配置",
    baseUrl: "",
    apiKey: "",
    model: "",
    enabled: true,
    showKey: false,
    testResult: null,
    testSourceLabel: ""
  },
  onLoad() {
    const user = requireRole([ROLES.STUDENT, ROLES.TEACHER, ROLES.ADMIN]);
    if (!user) return;
    this.loadProvider();
  },
  async loadProvider() {
    this.setData({ loading: true, error: "" });
    try {
      const res = await supermathAiService.fetchProvider();
      this.applyStatus(res.data || {});
    } catch (error) {
      this.setData({ error: error.message || "AI 服务配置加载失败" });
    } finally {
      this.setData({ loading: false });
    }
  },
  applyStatus(status) {
    this.setData({
      status,
      effectiveLabel: sourceLabel(status.effective_source),
      baseUrl: status.base_url || "",
      model: status.model || "",
      enabled: status.user_configured ? !!status.user_enabled : true,
      apiKey: "",
      showKey: false
    });
  },
  onBaseUrlInput(e) {
    this.setData({ baseUrl: e.detail.value, error: "" });
  },
  onApiKeyInput(e) {
    this.setData({ apiKey: e.detail.value, error: "" });
  },
  onModelInput(e) {
    this.setData({ model: e.detail.value, error: "" });
  },
  onEnabledChange(e) {
    this.setData({ enabled: !!e.detail.value });
  },
  toggleShowKey() {
    this.setData({ showKey: !this.data.showKey });
  },
  async saveProvider() {
    if (this.data.saving) return;
    const baseUrl = this.data.baseUrl.trim();
    const model = this.data.model.trim();
    const apiKey = this.data.apiKey.trim();
    if (!baseUrl || !model) {
      this.setData({ error: "请填写 API Base URL 与模型名称" });
      return;
    }
    if (!this.data.status.user_configured && !apiKey) {
      this.setData({ error: "请填写 API Key" });
      return;
    }
    this.setData({ saving: true, error: "" });
    try {
      const res = await supermathAiService.saveProvider({
        base_url: baseUrl,
        api_key: apiKey,
        model,
        enabled: this.data.enabled
      });
      this.applyStatus(res.data || {});
      wx.showToast({ title: "配置已保存", icon: "success" });
    } catch (error) {
      this.setData({ error: error.message || "保存失败，请检查配置" });
    } finally {
      this.setData({ saving: false });
    }
  },
  clearProvider() {
    if (this.data.saving || this.data.testing) return;
    wx.showModal({
      title: "清除我的 API 配置",
      content: "清除后将回退使用官方 API（若已配置）。确定继续吗？",
      success: async (res) => {
        if (!res.confirm) return;
        this.setData({ saving: true, error: "", testResult: null });
        try {
          const result = await supermathAiService.deleteProvider();
          this.applyStatus(result.data || {});
          wx.showToast({ title: "已清除", icon: "success" });
        } catch (error) {
          this.setData({ error: error.message || "清除失败，请稍后重试" });
        } finally {
          this.setData({ saving: false });
        }
      }
    });
  },
  async testProvider() {
    if (this.data.testing) return;
    this.setData({ testing: true, error: "", testResult: null });
    try {
      const res = await supermathAiService.testProvider();
      const result = res.data || {};
      this.setData({ testResult: result, testSourceLabel: sourceLabel(result.provider_source) });
      wx.showToast({ title: "连接成功", icon: "success" });
    } catch (error) {
      this.setData({ error: error.message || "连接测试失败，请检查 API 配置" });
    } finally {
      this.setData({ testing: false });
    }
  }
});
