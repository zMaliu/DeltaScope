# ADR-0004：小程序 core/services/presenters 分层

- 状态：已采纳
- 日期：2026-12-22
- 相关：`frontend/miniprogram/core`、`services`、`presenters`、`pages`

## 背景

小程序需要统一的网络请求、会话管理、角色守卫与接口契约层，页面路由和视觉交互需要保持稳定，同时便于对纯逻辑进行 Node 侧自动化测试。

## 决策

- 采用原生微信小程序（JavaScript/WXML/WXSS）与现有页面路由/UI，不引入 TypeScript 构建或跨端框架。
- 建立 `core/config|constants|request|session|page-guard`、与后端模块对应的 `services/*`、`presenters/feed.js`。
- 会话唯一数据源 `core/session.js`：token 与用户对象分开存储、`activate/updateUser/clear` 统一变更；`request` 仅使用 Bearer Token，401 并发只跳转一次。
- 页面只编排状态与事件；常量、路由、频道统一到 constants；统计使用后端结构化 `stats` 字段。
- 引入 Node 内置测试、ESLint、Prettier 对前端逻辑与架构约束做自动化守护；不把这些 Node 依赖打包进小程序运行时。

## 后果

- 正面：接口变化集中在 services；会话/错误处理一致可测；页面与 UI 稳定；后续迭代成本低。
- 约束：运行时代码为 CommonJS，测试需自建 wx 桩；UI 真机体验需在微信开发者工具中验证。
