const session = require("../../core/session");
const { ROLES, ROUTES } = require("../../core/constants");

Component({
  properties: { active: { type: String, value: "home" } },
  data: { items: [] },
  lifetimes: {
    attached() {
      this.updateItems();
    }
  },
  pageLifetimes: {
    show() {
      this.updateItems();
    }
  },
  methods: {
    updateItems() {
      const user = session.getUser() || {};
      let items;
      if (user.role === ROLES.TEACHER) {
        items = [
          { key: "home", label: "工作台", icon: "home", url: ROUTES.TEACHER_LIST },
          { key: "publish", label: "发布题目", icon: "plus", url: ROUTES.TEACHER_PUBLISH },
          { key: "me", label: "我的", icon: "me", url: ROUTES.USER_INFO }
        ];
      } else if (user.role === ROLES.ADMIN) {
        items = [
          { key: "home", label: "权限管理", icon: "home", url: ROUTES.ADMIN_PERMISSION },
          { key: "me", label: "我的", icon: "me", url: ROUTES.USER_INFO }
        ];
      } else {
        items = [
          { key: "home", label: "发现", icon: "home", url: ROUTES.STUDENT_HALL },
          { key: "learning", label: "学习", icon: "book", url: ROUTES.STUDENT_LEARNING },
          { key: "publish", label: "发布", icon: "plus", url: ROUTES.STUDENT_COMPOSE },
          { key: "community", label: "社区", icon: "community", url: ROUTES.STUDENT_FORUM },
          { key: "me", label: "我的", icon: "me", url: ROUTES.USER_INFO }
        ];
      }
      this.setData({ items });
    },
    go(e) {
      const item = this.data.items.find((entry) => entry.key === e.currentTarget.dataset.key);
      if (!item || item.key === this.data.active) return;
      if (item.url === ROUTES.STUDENT_COMPOSE || item.url === ROUTES.TEACHER_PUBLISH) {
        wx.navigateTo({ url: item.url });
        return;
      }
      const tabs = [ROUTES.STUDENT_HALL, ROUTES.STUDENT_LEARNING, ROUTES.STUDENT_FORUM, ROUTES.USER_INFO];
      if (tabs.includes(item.url)) wx.switchTab({ url: item.url });
      else wx.reLaunch({ url: item.url });
    }
  }
});
