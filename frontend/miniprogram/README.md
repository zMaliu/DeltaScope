# 微信小程序运行目录（frontend/miniprogram/）

> 微信开发者工具导入本项目时选择 **本目录**，不要选仓库根或 `frontend/`。完整前端开发说明见 [../README.md](../README.md)。

## 快速定位

| 要改什么 | 文件 |
|---|---|
| 启动/页面注册/TabBar | `app.json`、`app.js`、`app.wxss`、`custom-tab-bar/` |
| 后端地址/Logo | `core/config.js`（`BASE_URL` 默认 `http://127.0.0.1:5051`） |
| 角色/存储键/频道/路由常量 | `core/constants.js` |
| 请求/Bearer/错误/401 | `core/request.js` |
| 登录态/角色守卫 | `core/session.js`、`core/page-guard.js` |
| 接口封装 | `services/*.js`（identity-access / weekly-practice / knowledge-commons / learning-content / learning-archive / media-upload / supermath-ai / interactive-study） |
| 页面 | `pages/{auth,user,admin,student,teacher}/.../index.{js,json,wxml,wxss}`（23 页，含 AI 中枢 `student/supermath`、复盘 `student/review`、交互研习 `student/study`、知识卡 `student/{card,cards}` 与 `user/ai-settings`） |
| 卡片/分列/搜索/模板 | `presenters/feed.js`、`templates/feed.wxml` |
| 样式/日期/静态资源 | `styles/`、`utils/date.js`、`assets/` |

## 目录速查

```text
miniprogram/
├── app.js / app.json / app.wxss / sitemap.json / project.config.json（private 配置不入库）
├── core/ · services/ · presenters/ · utils/
├── pages/ auth/{login,register} user/{profile,info,ai-settings} admin/permission
│          student/{hall,submit,review,ranking,forum,compose,note,card,cards,supermath,study,graph,resources,learning} teacher/{list,detail,publish}
├── components/app-nav/（全局角色导航组件，custom-tab-bar 复用）
├── custom-tab-bar/ · templates/feed.wxml · styles/ · assets/
└── README.md（本文件）
```

## 联调检查单

- [ ] 导入目录为 `frontend/miniprogram`；本地设置勾选“不校验合法域名、web-view、TLS 版本以及 HTTPS 证书”（仅本地）。
- [ ] 后端已启动且 `http://127.0.0.1:5051/health/live` 返回正常；真机调试把 `core/config.js::BASE_URL` 改为局域网地址，发布改 HTTPS 域名。
- [ ] 学生注册/登录、教师认证/管理员授权、周题提交/批改、AI 提示/复盘、社区回复/知识卡、交互研习与资源/知识目录主流程可用。
- [ ] 页面不直接调用 `wx.request/wx.uploadFile`、不写死 `/api/`、不直接读写登录存储键（`architecture.test.js` 检查）。
- [ ] 当前 `services/media-upload.js` 直调 `wx.uploadFile` 并读取 token，属历史例外；新增功能优先走 `core/request.js`。
