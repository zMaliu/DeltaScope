# 前端工作区（frontend/）开发说明

> 面向小程序前端、交互实现、前端测试与联调人员。产品规则见 [产品设计与业务规则](../product/product-design.md)，接口字段见 [接口契约](../docs/api-contract.md)。

## 1. 技术形态

- 原生微信小程序（JavaScript/WXML/WXSS，CommonJS），不引入 TypeScript 构建、跨端框架或第三方 UI 运行时。
- Node 22 仅用于根目录工具链（ESLint、Prettier、`node:test`），不打包进小程序。
- `frontend/miniprogram/` 是微信开发者工具导入目录；当前 18 页对应 MVP+AI 服务配置；产品 v2.0 的 SuperMath AI 首页/知识卡/交互研习/错题库等仍为目标界面（原型见 `product/reference/presentation/media/`）。

## 2. 目录与分层

```text
frontend/
├── README.md                     # 本文件：前端开发总入口
├── miniprogram/                  # 微信开发者工具导入目录
│   ├── README.md                 # 导入说明与目录速查
│   ├── app.js / app.json / app.wxss / sitemap.json / project.config.json（private 配置不入库）
│   ├── core/                     # config.js（BASE_URL/LOGO_URL）、constants.js（ROLES/STORAGE_KEYS/CHANNELS/ROUTES）、request.js、session.js、page-guard.js
│   ├── services/                 # 与 8 个产品模块一一对应（见下方服务表）
│   ├── presenters/feed.js        # 卡片、瀑布流分列、搜索、打开详情
│   ├── pages/                    # auth/user/admin/student/teacher 共 18 页（含 user/ai-settings）
│   ├── components/app-nav/ · custom-tab-bar/ · templates/feed.wxml · styles/ · utils/date.js · assets/
└── tests/README.md               # session/request/services/presenters/architecture Node 测试
```

```text
pages → services → core/request → 后端 REST API
pages ⇄ core/session（用户与 token 分开存储）
pages → core/page-guard（角色守卫） · presenters（展示模型） · utils（纯工具）
```

| 层 | 职责 | 约束 |
|---|---|---|
| `pages` | 页面数据、生命周期、事件、调用 service/session/guard | 不直接 `wx.request/wx.uploadFile`、不写死 `/api/` URL、不直接读写 `loginUser/authToken` 存储键 |
| `services` | 封装各后端模块的 URL、HTTP 方法、请求字段 | 不操作页面 `this.data`、不改会话存储（`media-upload.js` 读取 token 为历史例外）；多数直接返回 `{code,data}` 信封 |
| `core/request.js` | 统一前缀、JSON 请求、Bearer 注入、错误归一化、401 单次清理并跳登录 | 不解释业务字段；`unauthorizedRedirecting` 锁在 `session.activate()` 时复位 |
| `core/session.js` | 登录态唯一读写口：`activate` 剥离 token 分存、`updateUser` 合并、`clear` 清理 | 不调用后端接口 |
| `core/page-guard.js` / `constants.js` | 角色守卫、首页/登录落地映射；角色/存储键/频道/路由唯一常量源 | 前端守卫只做体验，权限校验在后端；新增常量集中登记 |
| `presenters/`、`utils/`、`components/` | 展示模型、日期工具、导航组件 | `presenters/feed.js::openCard` 当前含 `wx.navigateTo` 副作用；组件可依赖 core，不反向依赖 pages |

### 服务与后端模块对应

| service | 后端接口 | 主要页面 |
|---|---|---|
| `identity-access.js` | 注册/登录/角色/资料/管理员：`/api/identity-access/*` | `auth/login`、`auth/register`、`user/profile`、`user/info`、`admin/permission` |
| `weekly-practice.js` | 学生：当前题/文字或图片提交/结果/开放期提示/提交后 AI 复盘；教师：发布/待批改/详情/批改 | `student/{hall,submit,review}`、`teacher/{list,detail,publish}` |
| `knowledge-commons.js` | 帖子/回复、AI 整理、知识卡读取/编辑/确认/退回、公共/个人知识卡库 | `student/{forum,compose,note,card,cards}` |
| `learning-content.js` | `GET /api/learning-content/resources*`、`/knowledge-graph` | `student/{resources,graph,note}` |
| `learning-archive.js` | 看板/排行、个人错题列表与确认/纠正 | `student/{learning,ranking}`、`student/hall`、`user/info` |
| `media-upload.js` | `POST /api/media-upload/upload`（`wx.uploadFile`） | `student/submit`、`teacher/publish` |
| `supermath-ai.js` | Provider 配置/测试、Chat、`GET /overview` | `user/ai-settings`、`student/supermath`（AI 中枢）、`student/hall` |
| `interactive-study.js` | 会话创建/历史/详情、步骤提交、开场重试、结束总结 | `student/study`、`student/supermath`、`student/learning` |

服务文件与后端模块/产品模块 slug 一一对应：`identity-access`、`weekly-practice`、`knowledge-commons`、`learning-content`、`learning-archive`、`media-upload`、`supermath-ai`、`interactive-study`。

### 页面地图（`app.json` 注册 23 页；路由常量在 `core/constants.js::ROUTES`）

| 目录 | 角色 | 职责 |
|---|---|---|
| `pages/auth/login/`、`register/` | 公开 | 登录（已登录按角色落地）、学生注册并激活会话 |
| `pages/user/profile/`、`info/`、`ai-settings/` | 学生/教师/管理员 | 资料完善/编辑；我的 Tab（资料、统计、教师认证、退出、AI 服务配置入口）；AI 服务配置页（我的 API/官方 API 双通道，Key 加密不回显，保存/清除/测试） |
| `pages/admin/permission/` | 管理员 | 用户搜索、授予/撤销教师角色 |
| `pages/student/hall/` | 学生 | 发现 Tab：SuperMath AI 入口、当前周题、倒计时、作答状态、帖子/资源信息流、统计入口 |
| `pages/student/submit/` | 学生 | 填写作答步骤（可选图片），提交前获取 AI 引导提示，提交后进入复盘 |
| `pages/student/review/` | 学生 | 教师反馈、AI 逐步骤复盘、错因归档结果与交互研习入口 |
| `pages/student/supermath/` | 学生 | SuperMath AI 中枢：驱动状态、三场景入口、错题记忆、最近研习、公共知识卡 |
| `pages/student/study/` | 学生 | 交互研习三阶段会话、真实证据、分级提示、完整讲解门槛、总结推荐与历史 |
| `pages/student/card/`、`cards/` | 学生 | 知识卡草稿编辑/作者确认/退回/版本来源；公共与个人知识卡库 |
| `pages/student/ranking/` | 登录可见 | 排行榜与本人教师评语弹窗 |
| `pages/student/forum/`、`compose/`、`note/` | 学生 | 社区 Tab：频道/搜索/瀑布流；发帖（含草稿）；帖子详情含回复、AI 整理入口与知识卡状态 |
| `pages/student/learning/`、`resources/`、`graph/` | 学生 | 学习 Tab：学情看板、SuperMath AI 中枢入口、个人错题记忆与确认/研习入口；资源列表；知识目录 |
| `pages/teacher/list/`、`detail/`、`publish/` | 教师 | 待批改列表；答卷详情与评分/评语；发布周题（标题/正文由前端占位） |

## 3. 导入、联调与测试

1. 微信开发者工具导入 **`frontend/miniprogram`**（不要选仓库根或 `frontend/`）。
2. 本地设置勾选“不校验合法域名、web-view、TLS 版本以及 HTTPS 证书”（仅本地联调）；后端默认 `http://127.0.0.1:5051`，地址唯一配置点在 `core/config.js::BASE_URL`。
3. 学生注册需 11 位手机号、密码 ≥8 位；教师认证码开发默认 `gdutmath`；管理员本地默认 `admin / admin12345`；真机调试改 `BASE_URL` 为局域网 IP，发布改 HTTPS 域名。
4. 工具链命令（仓库根目录）：`npm ci`、`npm run lint:frontend`、`npm run format:frontend:check`、`npm run format:frontend`、`npm run test:frontend`（13 个 Node 测试，使用 `global.wx` 桩，不依赖微信环境）。
5. 测试分工见 [tests/README.md](tests/README.md) 与 [docs/testing.md](../docs/testing.md)；页面 UI/交互需在微信开发者工具/真机冒烟。

## 4. 开发约定与已知边界

- 新增页面：在 `pages/<角色>/<页面>/` 建 `index.{js,json,wxml,wxss}` → 在 `app.json` 注册 → 在 `ROUTES` 登记 → 经 `services/*` 访问后端 → 在 `onLoad/onShow` 调用 `requireRole` 并处理 `null` → 同步更新本 README 页面地图与 `architecture.test.js`（当前断言页面数为 18）。
- 新增接口：先改对应 `services/*.js` 并补 `services.test.js`（URL/方法/snake_case 请求体/上传契约），页面只消费 service；登录态变更只经 `session.activate/updateUser/clear`；常量集中到 `core/constants.js`；设计变量在 `styles/tokens.wxss`。
- 已知边界：① `services/media-upload.js` 直调 `wx.uploadFile`，未走 `core/request.js` 的 401 处理与统一错误对象；② `presenters/feed.js::openCard` 含导航副作用；③ services 多数返回完整 `{code,data}` 信封，解包/图片 URL 拼接仍在页面；④ `architecture.test.js` 仅做部分正则检查；⑤ 当前 18 页含 AI 服务配置页（`user/ai-settings`），但仍不含产品 v2.0 的 SuperMath AI 首页、知识卡、交互研习、错题库、课程等目标页面；`services/supermath-ai.js` 的 `chat()` 已封装但尚未接入学习场景 UI。

## 5. 相关入口

- [小程序目录说明](miniprogram/README.md) · [前端测试目录](tests/README.md) · [前端测试策略](../docs/testing.md)
- [产品设计与业务规则](../product/product-design.md) · [产品模块详细设计（8 份工作稿）](../product/modules/README.md) · [产品工作区](../product/README.md) · [接口契约](../docs/api-contract.md) · [根 README](../README.md)
