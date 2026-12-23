const identityService = require("../../../services/identity-access");
const session = require("../../../core/session");
const { ROLES, ROUTES } = require("../../../core/constants");
const { requireRole, homeForRole } = require("../../../core/page-guard");

Page({
  data: {
    nickname: "",
    avatarUrl: "",
    school: "",
    college: "",
    major: "",
    grade: "",
    className: "",
    realName: "",
    role: "student",
    saving: false,
    isEdit: false
  },
  async onLoad(options) {
    const user = requireRole([ROLES.STUDENT, ROLES.TEACHER, ROLES.ADMIN]);
    if (!user) return;
    this.setData({ role: user.role, isEdit: options.edit === "1" });
    try {
      const res = await identityService.getProfile();
      const isEdit = options.edit === "1";
      if (!isEdit) {
        const hasRequired = res.data.real_name && res.data.college && (user.role === "teacher" || res.data.major);
        if (hasRequired) {
          wx.reLaunch({ url: homeForRole(user.role) });
          return;
        }
      }
      this.setData({
        nickname: res.data.nickname || "",
        avatarUrl: res.data.avatar_url || "",
        school: res.data.school || "",
        college: res.data.college || "",
        major: res.data.major || "",
        grade: res.data.grade || "",
        className: res.data.class_name || "",
        realName: res.data.real_name || ""
      });
    } catch {
      /* Keep the current form state if loading the profile fails. */
    }
  },
  onNicknameInput(e) {
    this.setData({ nickname: e.detail.value });
  },
  onAvatarInput(e) {
    this.setData({ avatarUrl: e.detail.value });
  },
  onSchoolInput(e) {
    this.setData({ school: e.detail.value });
  },
  onCollegeInput(e) {
    this.setData({ college: e.detail.value });
  },
  onMajorInput(e) {
    this.setData({ major: e.detail.value });
  },
  onGradeInput(e) {
    this.setData({ grade: e.detail.value });
  },
  onClassNameInput(e) {
    this.setData({ className: e.detail.value });
  },
  onRealNameInput(e) {
    this.setData({ realName: e.detail.value });
  },
  async saveProfile() {
    if (this.data.saving) return;
    if (!this.data.realName || !this.data.college) {
      wx.showToast({ title: "真实姓名和学院为必填项", icon: "none" });
      return;
    }
    if (this.data.role === "student" && !this.data.major) {
      wx.showToast({ title: "学生必须填写专业", icon: "none" });
      return;
    }
    this.setData({ saving: true });
    try {
      const res = await identityService.updateProfile({
        nickname: this.data.nickname,
        avatar_url: this.data.avatarUrl,
        school: this.data.school,
        college: this.data.college,
        major: this.data.major,
        grade: this.data.grade,
        class_name: this.data.className,
        real_name: this.data.realName
      });
      session.updateUser({ nickname: res.data.nickname, real_name: res.data.real_name });
      wx.showToast({ title: "保存成功", icon: "success" });
      setTimeout(() => {
        const pages = getCurrentPages();
        if (pages.length > 1) {
          wx.navigateBack();
        } else {
          wx.reLaunch({ url: this.data.role === "teacher" ? ROUTES.TEACHER_LIST : ROUTES.STUDENT_HALL });
        }
      }, 1000);
    } catch (error) {
      wx.showToast({ title: error.message || "保存失败", icon: "none" });
    } finally {
      this.setData({ saving: false });
    }
  }
});
