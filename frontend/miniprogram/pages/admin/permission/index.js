const identityService = require("../../../services/identity-access");
const { ROLES } = require("../../../core/constants");
const { requireRole } = require("../../../core/page-guard");

Page({
  data: {
    keyword: "",
    users: []
  },
  onShow() {
    requireRole(ROLES.ADMIN);
  },
  onKeywordInput(e) {
    this.setData({ keyword: e.detail.value });
  },
  async searchUsers() {
    try {
      const res = await identityService.searchUsers(this.data.keyword);
      this.setData({ users: res.data || [] });
    } catch (error) {
      wx.showToast({ title: error.message || "查询失败", icon: "none" });
    }
  },
  async grantTeacher(e) {
    await this.changeRole("grant", e.currentTarget.dataset.account);
  },
  async revokeTeacher(e) {
    await this.changeRole("revoke", e.currentTarget.dataset.account);
  },
  async changeRole(action, account) {
    try {
      if (action === "grant") await identityService.grantTeacher(account);
      else await identityService.revokeTeacher(account);
      wx.showToast({ title: "操作成功", icon: "success" });
      this.searchUsers();
    } catch (error) {
      wx.showToast({ title: error.message || "操作失败", icon: "none" });
    }
  }
});
