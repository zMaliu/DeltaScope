# 前端测试目录（frontend/tests/）

> 前端开发总说明见 [frontend/README.md](../README.md)；测试策略见 [docs/testing.md](../../docs/testing.md)。

## 1. 运行方式（仓库根目录，Node 22）

```bash
npm ci
npm run test:frontend          # node --test frontend/tests/*.test.js
npm run lint:frontend          # 需先 npm ci
npm run format:frontend:check
```

## 2. 测试文件分工

| 文件 | 覆盖内容 | 维护提示 |
|---|---|---|
| `session.test.js` | 会话激活、token 从用户对象剥离并分开存储、更新/清理、守卫与会话关系 | 变更 `core/session.js` 或 `core/constants.js` 时同步 |
| `request.test.js` | Bearer 注入、成功/失败响应处理、错误归一化、401 并发只跳转一次、重新登录复位 | 变更 `core/request.js` 时同步 |
| `services.test.js` | 各 `services/*.js` 的请求 URL、HTTP 方法、请求体字段（snake_case）与上传契约（读取 `data.url`、Bearer/上传头） | 新增/修改接口先改 service 再补断言 |
| `presenters.test.js` | 帖子/资源卡片字段、瀑布流两列分配、关键词匹配 | 变更 `presenters/feed.js` 时同步；当前 `openCard` 依赖 `wx.navigateTo` 桩 |
| `architecture.test.js` | 静态扫描 `pages/**/*.js`：不得直接 `wx.request/wx.uploadFile`、不得硬编码 `/api/`、不得直接访问 `authToken/STORAGE_KEYS/LOGIN_USER/AUTH_TOKEN`；旧 Veritas/visual 页面已移除；`app.json` 页面数为 17 | 新增页面/路由/页面数变化时同步断言与本 README；仅正则检查，不是全面静态分析 |

## 3. 测试编写方式

- 使用 Node 内置 `node:test` + `node:assert/strict`，不引入额外测试运行时；每个测试文件自行注入 `global.wx` 桩（`getStorageSync/setStorageSync/removeStorageSync/request/uploadFile/reLaunch/navigateTo` 等）。
- 纯逻辑模块（`core/session`、`core/request`、`core/page-guard`、`services/*`、`presenters/feed`、`utils/date`）优先单测；页面 JS/WXML/WXSS 体验在微信开发者工具/真机冒烟。
- 测试不得依赖真实后端或真实微信环境；需要验证接口契约时断言请求参数与响应处理逻辑。
