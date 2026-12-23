# 观微元 DeltaScope 架构设计

> 版本：2.0（模块化单体，按产品模块对齐）
> 产品目标与业务规则见 [产品设计与业务规则](../product/product-design.md)；本文描述当前代码架构与演进边界。
> 决策记录见 [ADR-0001](adr/ADR-0001-modular-monolith.md) ～ [ADR-0004](adr/ADR-0004-frontend-core-services-session.md)。
>
> **2026-12-23 实现更新**：SuperMath AI 编排/审计与三场景联动、个人错题库、交互研习会话已落地（迁移 0004）。本文较早章节中“interactive_study 501 骨架”“暂无 public.py”等表述为历史基线；当前以 [AI 联动实现说明](supermath-ai-integration.md) 与各模块 README 为准。

## 1. 架构目标与约束

- **规模约束**：首批上线约 100 DAU，单团队约 5 人；不引入微服务、消息队列、分布式缓存或 Kubernetes。
- **质量目标**：业务边界清晰、模块可独立演进；数据所有权与事务边界明确；配置与依赖可测试、可替换；接口契约显式；架构规则由测试与 CI 自动守护。
- **技术栈**：后端 Python 3.9+（容器 3.11）、Flask 2.3、Pydantic 1.10、PyMySQL、Alembic；前端微信小程序原生 JavaScript/WXML/WXSS + Node 工程工具链；数据库 MySQL 8.0。

## 2. 总体结构

```text
┌──────────────────────────── 微信小程序 ────────────────────────────┐
│ pages（页面状态、事件、WXML/WXSS）                                  │
│    ↓ 只调用                                                         │
│ services（identity-access / weekly-practice / knowledge-commons /   │
│           interactive-study / learning-archive / learning-content / │
│           media-upload / supermath-ai，与产品模块一一对应）          │
│    ↓                                                               │
│ core：config / constants / request / session / page-guard          │
│ presenters：feed 卡片展示模型；utils：date 等纯工具                 │
└───────────────────────────────┬────────────────────────────────────┘
                                │ HTTP/JSON + Bearer Token + DTO
┌───────────────────────────────▼────────────────────────────────────┐
│ Flask 模块化单体（backend/app）                                     │
│                                                                    │
│  app/__init__.py   create_app(settings, container) 应用工厂         │
│  app/container.py  Container 组合根：装配依赖与注册路由             │
│                                                                    │
│  modules/                                                          │
│   ├─ identity_access   路由 → IdentityAccessService → repository           │
│   ├─ weekly_practice   路由 → WeeklyPracticeService → repository           │
│   ├─ knowledge_commons 路由 → KnowledgeCommonsService → repository         │
│   ├─ learning_content  路由 → LearningContentService → repository          │
│   ├─ learning_archive  路由 → LearningArchiveService → repository          │
│   ├─ media_upload      路由 → MediaUploadService（文件系统存储）           │
│   ├─ supermath_ai      AI API 驱动入口（Provider 配置/加密/Chat）；编排/OCR/ │
│   │                    RAG/Lean/验证状态为目标                             │
│   └─ interactive_study 接口骨架（501，规划中的交互研习）                   │
│                                                                    │
│  core/：Settings、Database/UnitOfWork、errors、http、auth、clock、  │
│         security（passwords/tokens）                               │
└───────────────────────────────┬────────────────────────────────────┘
                                │ PyMySQL（参数化 SQL）
                        ┌───────▼────────┐
                        │   MySQL 8.0    │
                        │  Alembic 迁移  │
                        └────────────────┘
```

**这是一个单一部署单元的模块化单体**：模块在进程内通过公开接口协作，不进行网络拆分。

## 3. 后端目录与职责

```text
backend/
├── main.py                      # 开发启动入口（端口占用检测 + APP.run）
├── manage.py                    # 管理 CLI：migrate / bootstrap-admin / setup
├── alembic.ini
├── migrations/
│   ├── env.py
│   └── versions/
│       ├── 0001_initial_schema.py
│       └── 0002_seed_content.py
├── app/
│   ├── __init__.py              # create_app 应用工厂、全局错误处理、健康检查
│   ├── container.py             # 组合根 Container
│   ├── core/
│   │   ├── config.py            # frozen Settings、环境读取、生产校验
│   │   ├── database.py          # Database.connect / connection / transaction
│   │   ├── errors.py            # ApiError 及认证/权限/冲突错误
│   │   ├── http.py              # json_object / validated_json / ok 响应包
│   │   ├── clock.py             # Clock 类型与 system_clock
│   │   ├── auth.py              # auth_required 装饰器（Bearer Token）
│   │   └── security/
│   │       ├── passwords.py     # PBKDF2 哈希/校验（兼容已有 SHA-256）
│   │       └── tokens.py        # TokenService 签发/校验 HMAC Token
│   └── modules/<name>/
│       ├── router.py            # 路由工厂 create_blueprint(s)，HTTP 适配与 DTO 包装
│       ├── schemas.py           # Pydantic 请求模型与响应 DTO
│       ├── service.py           # 用例编排、业务规则、事务边界、跨模块 public 调用
│       ├── repository.py        # 参数化 SQL、行映射；接收 conn，不 commit
│       ├── models.py            # 领域数据对象（仅 weekly_practice 需要）
│       ├── public.py            # 对其他模块公开的 Protocol / 跨模块查询契约
│       └── README.md            # 模块职责、接口、数据所有权、测试提示
└── tests/                       # pytest：单元、HTTP 契约、架构守护、MySQL 集成
```

### 3.1 core 技术基座

| 组件 | 职责 | 关键约束 |
|---|---|---|
| `Settings` | 一次性从环境变量构建不可变配置；提供 `db_config` 与 `validate_production_config` | 不在业务模块读取环境变量；生产强制 DB 密码、≥32 位 TOKEN_SECRET、ADMIN_PASSWORD、TEACHER_AUTH_CODE、非 debug、非 root 数据库账号；生产缺少 TOKEN_SECRET 时不会随机补值 |
| `Database` | 每次创建 PyMySQL DictCursor 连接；`connection()` 只读关闭；`transaction()` 成功 commit、异常 rollback、最终 close | 作为 UnitOfWork 边界由 service 使用，repository 只接收 `conn` |
| `TokenService` | HMAC-SHA256 签名、过期校验、常量时间比较 | 由组合根注入 IdentityAccessService 与 `app.extensions["token_service"]` |
| `auth_required(role)` | 从 `Authorization: Bearer` 解析令牌，写入 `g.user_id/g.user_role/g.auth_payload` | 仅校验令牌声明；已不存在 Header 身份回退 |
| 错误与响应 | `ApiError` 子类映射 HTTP 状态；`ValueError→400`、Pydantic→400 带明细、HTTPException→JSON、未知异常→500 隐藏细节并记录 request_id | 成功统一 `ok(data) → {"code":0,"data":data}` |

### 3.2 组合根与依赖注入

`Container(settings)` 手工装配全部对象：`Database`、`TokenService`、六个业务模块 service（`identity_access / weekly_practice / knowledge_commons / learning_content / learning_archive / media_upload`）、已实现 AI 驱动入口的 `SuperMathAiService(db, settings)` 与仍为骨架的 `InteractiveStudyService`，并通过 `blueprints()` 为每个 service 构造路由闭包（仅交互研习骨架路由返回 501）。`create_app(settings=None, container=None)` 只负责注册蓝图、请求钩子、错误处理器和健康检查；测试可以传入自定义 `Settings` 与 `Container`，或直接替换容器内 service 方法。不引入 DI 框架。

## 4. 业务模块与数据所有权

| 模块 | 用例职责 | 拥有的表 | 对外公开能力（`public.py`） | 路由前缀 |
|---|---|---|---|---|
| `identity_access` | 注册、登录、角色切换/教师认证、管理员用户搜索与角色授予/撤销、个人资料、bootstrap 管理员 | `users` | `IdentityAccessPublicApi.list_student_basics()` | `/api/identity-access` |
| `weekly_practice` | 出题、当前题、提交、结果、待批改/详情、批改与重批、分数投影维护 | `questions`、`submissions`、`student_scores` | `WeeklyPracticePublicApi`：学生提交统计、周批改汇总、总分映射 | `/api/weekly-practice/student`、`/api/weekly-practice/teacher` |
| `knowledge_commons` | 论坛频道、帖子列表/详情/发布；发布时调用 learning_archive 记录活动 | `forum_posts` | 无跨模块读取 | `/api/knowledge-commons` |
| `learning_content` | 资源中心/详情、知识图谱 | `learning_resources`、`knowledge_nodes` | 无 | `/api/learning-content` |
| `learning_archive` | 学习事件写入与计数、学情看板、排行榜读模型组合 | `learning_events` | `LearningArchivePublicApi.record_activity(..., conn=None)` | `/api/learning-archive` |
| `media_upload` | 上传校验/保存、文件访问 | 无（文件系统 `UPLOADS_DIR`） | 无 | `/api/media-upload`、`/uploads/<path>` |
| `supermath_ai` | **已实现**用户/官方双通道 AI Provider 配置、密钥加密/掩码、连接测试与 OpenAI 兼容 Chat 调用入口；目标：任务路由/OCR/RAG/Lean/逐步骤验证状态/学习记忆回写 | `user_ai_settings` | 暂无（后续按需增加） | `/api/supermath-ai`（`/provider*`、`/chat`） |
| `interactive_study` | 目标：三阶段交互研习会话/步骤/完成；**当前仅接口骨架（501）** | 目标表未建 | 暂无 | `/api/interactive-study` |

### 4.1 依赖方向

```text
                 ┌────────────┐
                 │   core     │◀──── 所有模块只依赖 core 的机制
                 └────────────┘
identity_access ◀── weekly_practice ◀── learning_archive ◀── knowledge_commons
       ▲                                ▲
       └────────────────────────────────┘

learning_content：仅依赖 core（无跨模块依赖）
media_upload：仅依赖 core（Settings/文件系统）
supermath_ai：内部依赖 core/Database/Settings 与自有 client/crypto/repository（已实现 AI 驱动入口）；目标编排能力经 public Protocol 读取其他模块
interactive_study：接口骨架，无运行时依赖；目标实现时只通过各模块 public Protocol 协作
```

- `learning_archive` 通过 `weekly_practice.public.WeeklyPracticePublicApi` 与 `identity_access.public.IdentityAccessPublicApi` **在应用层组合读模型**，不跨模块 JOIN 业务表。
- `knowledge_commons` 发帖事务内调用 `learning_archive.record_activity(..., conn=conn)`，复用同一连接保持原子性。
- 依赖必须无环。

### 4.2 强制依赖规则（由 `backend/tests/test_architecture.py` 检查）

1. `core` 不允许导入 `app.modules`。
2. 模块导入其他模块时，**只能导入 `app.modules.<other>.public`**；禁止导入其他模块的 service/repository/router/schemas/models。
3. 跨模块同步调用公开 Protocol；不引入事件总线（决策见 ADR-0001）。
4. 路由只做 HTTP 解析、权限、DTO 响应；禁止 SQL/文件写入业务。
5. Service 拥有事务边界；Repository 只接收 `conn` 并执行 SQL，不提交事务、不写业务规则。
6. 一个业务概念只能有一个模块写入；派生分数由 `weekly_practice` 维护在 `student_scores` 投影，身份模块 `users` 不存储 `total_score`。
7. 新的外部依赖应放在 `core` 能力或对应模块的适配层；不提前预留未使用接口。`supermath_ai` 已实现 AI Provider 配置与 OpenAI 兼容 Chat 入口（用户 API 优先/官方兜底、Key 加密）；`interactive_study` 仍为已评审的目标模块接口骨架：路由经认证/校验后返回 501，不伪造业务结果。
8. 后端模块名 = 产品模块 slug 的 snake_case；API 前缀 `/api/<产品模块 slug>`；前端 `services/<产品模块 slug>.js` 一一对应。

## 5. 请求处理流程

以“教师批改”为例：

```text
HTTP POST /api/weekly-practice/teacher/submission/grade (Bearer teacher token)
  → Flask before_request 生成 g.request_id
  → weekly_practice.router.grade_submission
      验证角色 teacher（core.auth）
      validated_json(GradeSubmitRequest) 做入参校验
  → WeeklyPracticeService.grade_student_answer
      db.transaction() 开启连接与事务边界
      repo.get_submission_with_question(conn)
      repo.lock_submission_score(conn)  SELECT ... FOR UPDATE
      repo.update_submission_grade(conn)
      repo.apply_score_delta(conn)     UPSERT student_scores
      commit（异常 rollback）
  → GradeResultResponse DTO → {"code":0,"data":{...}}
  → after_request 附加 X-Request-ID / X-Content-Type-Options
  → 全局错误处理器保证所有失败返回统一 JSON 包
```

## 6. 数据架构

### 6.1 表与归属

| 表 | 所属模块 | 说明 |
|---|---|---|
| `users` | identity_access | 账号、PBKDF2 密码、昵称头像、ENUM(teacher/student/admin)、学籍资料；无 openid、无 total_score |
| `questions` | weekly_practice | 题干 JSON 图片、满分 DECIMAL(10,2)、deadline、status；FK teacher_id→users.id |
| `submissions` | weekly_practice | 作答图片 JSON、分数、评语、状态、时间；唯一键(question_id,student_id)；FK→questions/users |
| `student_scores` | weekly_practice | 分数投影：user_id PK、total_score DECIMAL(10,2)、updated_at；FK→users ON DELETE CASCADE |
| `learning_resources` | learning_content | 资源内容与状态/排序 |
| `knowledge_nodes` | learning_content | 自引用 parent_id 外键、课程、难度、状态 |
| `forum_posts` | knowledge_commons | 作者可空（官方示例帖为 NULL）、频道、内容、状态、reply_count；FK author_id→users ON DELETE SET NULL |
| `learning_events` | learning_archive | 行为事件：user_id、event_type、target_type、target_id、metadata JSON、created_at；FK→users ON DELETE CASCADE |
| `user_ai_settings` | supermath_ai | 用户个人 AI 驱动配置：user_id PK、base_url、api_key_encrypted、api_key_hint、model、enabled、时间戳；FK→users ON DELETE CASCADE（迁移 0003） |

### 6.2 迁移与约束

- Schema 唯一来源为 [backend/migrations](../backend/migrations)；Alembic 版本表为 `alembic_version`。
- `0001_initial_schema` 创建基础表、外键与索引；`0002_seed_content` 幂等写入 3 条资源、2 条示例帖、5 个知识节点；`0003_user_ai_settings` 创建用户 AI 驱动配置表（API Key 加密存储）。
- 可重复执行 `python manage.py migrate`；新增表结构变更必须创建新 revision，不修改已发布迁移历史。
- Schema 定义仅保存在 Alembic revision 中，命令说明见 [database/README.md](../database/README.md)。

## 7. 前端架构

```text
frontend/miniprogram/
├── app.js / app.json / app.wxss
├── core/
│   ├── config.js        # BASE_URL、LOGO_URL 唯一来源
│   ├── constants.js     # ROLES、STORAGE_KEYS、CHANNELS、CHANNEL_LABELS、ROUTES
│   ├── request.js       # Promise 化 wx.request；注入 Bearer；错误归一化；401 单次清理跳转
│   ├── session.js       # 登录态唯一读写出口：getUser/getToken/activate/updateUser/clear
│   └── page-guard.js    # requireRole、homeForRole、landingAfterLogin
├── services/
│   ├── identity-access.js  weekly-practice.js  knowledge-commons.js
│   ├── learning-content.js  learning-archive.js  media-upload.js
│   ├── supermath-ai.js  interactive-study.js（目标接口封装，暂未接入页面）
├── presenters/feed.js   # 帖子/资源卡片、瀑布流分列、搜索匹配、打开详情
├── utils/date.js        # RFC1123/ISO 日期解析与格式化
├── components/app-nav/  # 角色导航（依赖 core/session、constants）
├── custom-tab-bar/
├── templates/feed.wxml
└── pages/               # 路由路径与 UI 保持不变：auth/user/admin/student/teacher
```

### 7.1 前端分层职责

| 层 | 负责 | 禁止 |
|---|---|---|
| `pages` | 页面数据、事件处理、调用领域 service、WXML 展示 | 直接 `wx.request/wx.uploadFile`、硬编码 `/api/` URL、直接读写 `loginUser/authToken`、重复解析中文统计 |
| `services` | 封装每个后端模块的接口 URL、HTTP 方法、请求/响应字段映射 | 操作页面 `this.data`、直接改会话存储（upload 读取 token 除外） |
| `core/request` | 统一前缀、JSON 请求、Bearer 注入、HTTP 错误归一化、401 只跳转一次 | 业务字段解释 |
| `core/session` | 存储登录用户（不含 token）与独立 token；activate/updateUser/clear；重置 401 状态 | 直接调用后端接口 |
| `core/page-guard` | 按 `ROLES` 守卫页面并跳转；角色首页映射 | 代替后端鉴权 |
| `presenters` | 纯展示模型转换（卡片字段、布局分列、搜索匹配） | 访问会话或直接请求 |
| `core/constants` | 角色、存储键、四频道、页面路由唯一常量来源 | 散落字符串 |

### 7.2 会话与请求协作

- `session.activate(authData)` 将 `token` 从用户对象剥离，分别写入 `AUTH_TOKEN` 与 `LOGIN_USER`，并重置 401 跳转锁。
- `request` 从存储读 token 附加 `Authorization: Bearer <token>`；不发送任何身份 Header。
- 并发请求同时遇到 401 时，通过模块级 `unauthorizedRedirecting` 标记只清理存储并 `wx.reLaunch(ROUTES.LOGIN)` 一次；重新登录激活会话时复位。
- 登录成功后仅学生/教师进入资料完善页，管理员进入权限管理页；角色页面由 `requireRole` 守卫。
- 学习看板统计卡片、首页进度、我的页统计全部读取 `data.stats` 数值字段，不解析中文展示字符串。

## 8. 可扩展性指南

| 演进场景 | 扩展点 |
|---|---|
| 新增业务领域 | 在 `app/modules/<new>` 新建模块（router/schemas/service/repository/public/README），在 Container 注册；补充架构测试与文档 |
| 既有模块新增用例 | 在所属模块增加请求/响应 DTO、service 用例、repository SQL、路由与测试，不改其他模块内部 |
| 论坛回复/知识卡/内容审核 | 在 `knowledge_commons` 模块新增表与用例，新增适配器封装内容安全服务 |
| 资源附件/视频 | `learning_content` 扩展模型，`media_upload` 增加存储方法或适配器 |
| SuperMath AI 后续能力 | 在 `supermath_ai` 内扩展编排、OCR/RAG/Lean、验证状态与学习记忆；通过 `public.py` Protocol 读取其他模块，不跨模块写表；新增外部供应商经适配器注入 |
| 交互研习实现 | 按 `product/modules/interactive-study.md` 将 `interactive_study` 骨架中的 501 占位替换为真实 Service/Repository/会话表；复用 `supermath_ai` 的 AI 调用入口或独立模型适配器 |
| 外部第三方（短信/对象存储/通知等） | 在 core 或所属模块通过显式适配器注入 Container；不提前预留未使用接口 |
| 数据模型变更 | 新增 Alembic revision，更新模块 repository/模型与集成测试 |
| 前端新页面 | 页面仅调用对应 `services/*`，路由/角色/频道常量集中在 `core/constants` |

## 9. 架构护栏与质量属性

- **可维护性**：模块内高内聚、跨模块仅 public；统一 DTO 与错误包；配置显式注入；仓储无隐式提交；无遗留死代码。
- **可测试性**：`create_app(settings, container)` 支持注入假 service；pytest 单元/契约/架构测试不依赖数据库，MySQL 集成测试覆盖迁移与主流程；前端 Node 测试覆盖 session/request/services/presenters/架构约束。
- **规范性**：ruff + black + mypy（后端），ESLint + Prettier（前端），pre-commit 与 GitHub Actions CI 强制；PR 模板与 ADR 固化评审标准。
- **演进节奏**：先完成模块化基座，后续在所属模块内迭代；只有在真实容量或团队边界出现时才拆服务或引入缓存/消息。

## 10. 已知架构边界与持续改进方向

以下为当前版本已有的产品与技术边界，详见产品设计文档：令牌角色不回查数据库、教师共享批改池未做归属校验、排行榜公开评语字段、无时区原始时间、分数小数位、并发重复提交错误码、`resource_view` 未上报等。这些将作为后续功能与安全迭代的输入，不影响当前模块边界划分。
