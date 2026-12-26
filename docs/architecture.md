# 观微元 DeltaScope 架构设计

> 版本：2.0（模块化单体，按产品模块对齐）
> 产品目标与业务规则见 [产品设计与业务规则](../product/product-design.md)；本文描述当前代码架构与演进边界。
> 决策记录见 [ADR-0001](adr/ADR-0001-modular-monolith.md) ～ [ADR-0004](adr/ADR-0004-frontend-core-services-session.md)。
>
> **2026-12-23 实现更新**：SuperMath AI 编排/审计与三场景联动、个人错题库、交互研习会话已落地（迁移 0004）。本文较早章节中“interactive_study 501 骨架”“暂无 public.py”等表述为历史基线；当前以 [AI 联动实现说明](supermath-ai-integration.md) 与各模块 README 为准。

## 0. 当前架构基线（2026-12-26 解耦重构后）

> 以下为当前真实实现；第 3.2 节之前的旧版组合/职责描述属于历史基线，不再作为实现依据。

### 0.1 组合根与依赖方向（无环）

`Container(settings)` 是唯一组合根，按依赖方向构造，**所有跨模块依赖经构造函数注入 public Protocol，禁止运行期 setter**：

```text
core
identity_access      learning_content      media_upload      supermath_ai
       ▲                     ▲                                   ▲
       │                     │                                   │
       │              learning_archive ◀── weekly_practice ─────┘
       │                     ▲                    ▲
       │                     │                    │
       └──── knowledge_commons ───────────────────┘
                             ▲
                       interactive_study
                             ▲
                  app.read_models（只读聚合，不拥有表、无 SQL）
                    ├── LearningInsightsService：dashboard / ranking
                    └── LearningHubService：/api/supermath-ai/overview
```

| 模块 | 当前职责与拥有的数据 | 对外公开能力（仅 public.py） |
|---|---|---|
| `identity_access` | 账号/角色/资料，`users` | `list_student_basics`、`get_users_basics(user_ids)` |
| `learning_content` | 资源中心/知识图谱，`learning_resources`、`knowledge_nodes` | `get_knowledge_node`、`list_knowledge_points`、`find_knowledge_point_id` |
| `learning_archive` | 学习事件 + 个人错题库，`learning_events`、`learning_mistakes` | 事件写入/计数、错题保存/列表/检索/校正、错题总览快照 |
| `weekly_practice` | 出题/提交/批改/分数投影，`questions`、`submissions`、`student_scores` | 提交统计、周批改汇总、总分、题目读取、周题快照 |
| `knowledge_commons` | 帖子/回复/知识卡草稿与修订，`forum_posts`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` | 已发布知识卡检索与总览 |
| `supermath_ai` | AI Provider/加密/OpenAI 调用 + **类型化任务契约** + 审计，`user_ai_settings`、`ai_tasks` | `weekly_hint`、`generate_weekly_review`、`get_latest_weekly_review`、`organize_knowledge_card`、`run_study_turn`、`summarize_study_session`、`get_provider_status` |
| `interactive_study` | 研习会话/步骤/阶段策略，`study_sessions`、`study_steps` | `get_overview_snapshot` |
| `media_upload` | 上传与文件访问，无表 | 无（仅供路由） |

### 0.2 本次解耦落点

- **无跨模块 SQL**：`supermath_ai` 删除 `get_overview` 跨表查询；总览由 `read_models.learning_hub` 调 `archive/weekly/interactive/knowledge/ai` 的 public 查询组合。`knowledge_commons` 不再 JOIN `users`，作者信息由 `identity_access.public.get_users_basics()` 批量补齐。`learning_archive` 不再查询 `knowledge_nodes`；知识点统一由 `learning_content.public` 提供。
- **无环依赖**：`weekly_practice → learning_archive` 单向；原 `learning_archive` 中的 dashboard/ranking 读模型迁至 `app.read_models.learning_insights`，只依赖 public API；`configure_ai` 已删除，周题构造注入 `ai/archive/content`。
- **AI 契约收拢**：提示词模板与模型输出 JSON 归一化集中到 `supermath_ai/tasks.py`；业务模块只传结构化上下文、只接收归一化结果，不再拼 `system_prompt/user_prompt`，也不解析模型 JSON。
- **交互研习拆分**：`interactive_study/context.py` 负责可追溯证据组装；`policy.py` 负责纯函数阶段/提示等级规则；`service.py` 只做用例编排、状态持久化与响应；Prompt/JSON 协议归还 `supermath_ai`。
- **自动化守护**：`backend/tests/test_architecture.py` 新增 SQL 表所有权映射、模块 public 依赖图无环、禁止 `configure_*` 运行期注入、read_models 仅读 public 且无 SQL 检查；任何模块越界都会使测试失败。

### 0.3 当前规则

1. 模块源码 SQL 只能引用自有表；需要其他模块数据时，向其 `public.py` 增加最小查询接口。
2. 只读聚合放 `app/read_models/`，只依赖 public API、不写表、不写 SQL、不被业务模块依赖。
3. 提示词、输出 JSON 结构、输出清洗属于 `supermath_ai`；业务模块调用类型化任务方法，不直接依赖模型文本格式。
4. 依赖只经 `Container` 构造函数注入；禁止 `configure_*` 之类的运行期 setter；新依赖必须保持模块依赖图无环。
5. 模块功能调整不应要求其他模块修改 SQL、Prompt 或内部 DTO；若需要跨界变更，先通过 public Protocol 显式声明。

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

`Container(settings)` 是唯一组合根，按**无环依赖方向**构造对象；模块之间只传 `public.py` Protocol，不再有 `configure_ai` 这样的运行期 setter 注入：

```text
core
identity_access      learning_content      media_upload      supermath_ai
       ▲                     ▲                                        ▲
       │                     │                                        │
       │              learning_archive ◀── weekly_practice ───────────┘
       │                     ▲                     ▲
       │                     │              content/supermath_ai
       └──── knowledge_commons ───────────────┘
                             ▲
                       interactive_study ◀── content / archive / weekly / knowledge / ai
                             │
                    app/read_models（只读聚合，不拥有表）
                      ├── LearningInsightsService：dashboard / ranking
                      └── LearningHubService：/api/supermath-ai/overview
```

`app/read_models/` 是应用层只读组合模型：通过各模块 public Protocol 获取数据，不执行 SQL、不写业务表，也不被业务模块反向依赖。`LearningInsightsService` 组合 `identity_access + weekly_practice + learning_archive` 的看板/排行；`LearningHubService` 组合 AI Provider 状态与错题、会话、知识卡、周题快照。`create_app(settings=None, container=None)` 只负责注册蓝图、请求钩子、错误处理器和健康检查；测试可传入自定义 `Settings`/`Container` 或替换容器内 service 方法。不引入 DI 框架。

## 4. 业务模块与数据所有权

| 模块 | 用例职责 | 拥有的表 | 对外公开能力（`public.py`） | 路由前缀 |
|---|---|---|---|---|
| `identity_access` | 注册、登录、角色切换/教师认证、管理员用户治理、个人资料 | `users` | `list_student_basics()`、`get_users_basics(user_ids)` | `/api/identity-access` |
| `weekly_practice` | 出题、提交、批改/重批、分数投影、周题提示与复盘用例 | `questions`、`submissions`、`student_scores` | 提交统计、周批改汇总、总分映射、题目读取、周题快照 | `/api/weekly-practice/student`、`/teacher` |
| `knowledge_commons` | 论坛帖子/回复、知识卡草稿/修订/确认、作者展示 | `forum_posts`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` | 已发布知识卡检索、知识卡总览 | `/api/knowledge-commons` |
| `learning_content` | 资源中心、知识图谱、知识点主数据 | `learning_resources`、`knowledge_nodes` | 知识节点读取、知识点词表、按名称解析知识点 | `/api/learning-content` |
| `learning_archive` | 学习事件与个人错题库（只此两类数据） | `learning_events`、`learning_mistakes` | 活动事件写入/计数、错题保存/列表/检索/校正、错题总览快照 | `/api/learning-archive`（错题）+ 读模型路由 |
| `media_upload` | 上传校验、保存与文件访问 | 无（`UPLOADS_DIR` 文件） | 无 | `/api/media-upload`、`/uploads/*` |
| `supermath_ai` | 用户/官方 AI Provider、密钥加密/掩码、连接测试、OpenAI 兼容调用、**结构化任务契约**、`ai_tasks` 审计 | `user_ai_settings`、`ai_tasks` | 类型化任务：周题提示/复盘、知识卡整理、研习引导/总结；Provider 状态查询 | `/api/supermath-ai`（`/provider*`、`/chat`；`/overview` 由读模型提供） |
| `interactive_study` | 三阶段交互研习会话/步骤、阶段与提示策略、证据组装、结束总结 | `study_sessions`、`study_steps` | 最近会话/已完成数量快照 | `/api/interactive-study` |

### 4.1 依赖方向（无环）

```text
identity_access      learning_content      media_upload      supermath_ai
                         ▲                                   ▲
                         │                                   │
                  learning_archive ◀── weekly_practice ─────┘
                         ▲                    ▲
                         │                    │
                  knowledge_commons ──────────┘（经过 identity_access / learning_content）
                         ▲
                  interactive_study（依赖 weekly / archive / content / knowledge / supermath_ai）
                         ▲
                  app.read_models（只依赖 public API，不被业务模块依赖）
```

- 业务模块 `weekly_practice / knowledge_commons / interactive_study` 使用 `supermath_ai.public.SuperMathAiPublicApi` 的**类型化任务方法**；提示词模板、JSON 输出解析和归一化集中在 `supermath_ai/tasks.py`，业务模块不拼 LLM Prompt、不解析模型 JSON。
- `learning_archive` 不再依赖 `weekly_practice`/`identity_access`；学情看板与排行榜移到 `app.read_models.learning_insights`，从源头消除 `weekly_practice ↔ learning_archive` 双向依赖。
- `supermath_ai.service` 不再提供跨表 `overview()`；`/api/supermath-ai/overview` 由 `app.read_models.learning_hub.LearningHubService` 组合公开查询结果。
- `knowledge_commons` 的作者昵称通过 `identity_access.public.get_users_basics()` 批量补齐，不再 JOIN `users`；`learning_archive / weekly_practice / knowledge_commons` 的知识点统一从 `learning_content.public` 获取，不再访问 `knowledge_nodes`。
- `knowledge_commons` 发帖事务内调用 `learning_archive.record_activity(..., conn=conn)`，复用调用方连接保持原子性；跨模块写只通过 public API + 可选 `conn`。

### 4.2 强制依赖规则（`backend/tests/test_architecture.py` 检查）

1. `core` 不允许导入 `app.modules`。
2. 模块导入其他模块时只能导入 `app.modules.<other>.public`；禁止导入其他模块的 service/repository/router/schemas/models。
3. **SQL 表所有权**：模块源码中的 SQL 只能引用 `OWNED_TABLES` 规定的自有表；发现跨模块表名即测试失败。
4. **依赖图无环**：跨模块 public 导入图必须为 DAG；禁止 `configure_*` 这类运行期依赖 setter，所有依赖经构造函数在 `Container` 注入。
5. `app/read_models` 只允许导入模块 `.public` 且禁止包含 SQL；业务模块不得反向导入 read_models。
6. 路由只做 HTTP 解析、权限、DTO 响应；Service 拥有事务边界；Repository 只接收 `conn` 并执行参数化 SQL。
7. 新外部依赖放 `core` 或对应模块适配器；模块职责变化不得迫使其他模块改 SQL、Prompt 或内部数据结构。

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