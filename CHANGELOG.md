# 变更记录

本项目遵循 Keep a Changelog 结构记录面向开发与架构的显著变更。

## [2026-12-26 · SuperMath AI Agent 运行时规范化（借鉴 NamiAgent）]

### 新增

- **有界只读工具循环**：新增 `supermath_ai/agent_loop.py`（`AgentLoop`、`AgentRunResult`、`AgentLoopError`）——模型请求 `tool_calls` → 参数校验/权限检查 → 执行 → `role=tool` 写回上下文 → 再次调用，`AI_AGENT_MAX_STEPS` 默认 5；超步数/超硬预算 502 并写失败审计。
- **工具注册表与风险分级权限**：新增 `supermath_ai/tools.py`——`ToolRegistry`/`Tool`/`Risk(SAFE|CONFIRM|DENY)`/`PermissionManager`/`ToolDependencies`；三个只读工具 `search_my_mistakes`、`search_knowledge_cards`、`get_weekly_question` 通过容器注入的 public API 回调访问数据，当前用户由服务端注入；默认 `read_only`，`CONFIRM` 无确认通道 fail-closed，**模型不能直接写库**。
- **上下文预算**：新增 `supermath_ai/context.py`——工具结果首尾截断（`AI_TOOL_RESULT_MAX_CHARS` 默认 3000）、超软限（默认 12000 token）清理旧工具结果、超硬限（默认 20000）停止循环；优先使用上游 `usage.prompt_tokens`。
- **客户端升级**：`OpenAICompatibleClient.complete()` 支持 `tools`、`tool_calls`、`usage`、`reasoning_content`（带工具调用时原样回传）；`chat()` 旧签名/旧请求体保持不变，无工具时自动回退单轮调用。
- **审计扩展**：Alembic `0005_ai_task_tool_trace` 为 `ai_tasks` 增加 `tool_trace JSON NULL`；任务返回 `tool_trace`，Chat 响应 `evidence` 可含工具证据对象；提示版本 `v2`。
- **类型化任务接入工具并合并证据**：周题 hint→公共知识卡；周题复盘→个人错题；知识卡整理→公共知识卡；研习回合→个人错题+公共知识卡；研习总结→个人错题；证据合并进返回值与审计。

### 修复（代码强制规则）

- 交互研习 `advance` 必须有新的学生 `attempt` 才允许；AI 的 `advance/finish` 建议仅在 `verdict=correct` 时采纳；`finish` 需在 `verify` 阶段且最后推进之后有一次作答，杜绝零作答通关。
- 周题复盘重复 POST 改为幂等复用已有成功复盘，不再重复调用模型、不再累加错题 `occurrence_count`。
- `get_current_active_question` 改为 `ORDER BY deadline ASC`（最近截止的开放题）；公共知识卡检索增加 `verification_status='AUTHOR_CONFIRMED'` 过滤。

### 测试

- 新增 `tests/test_agent_tools.py`（10 项）、`tests/test_agent_loop.py`（8 项）、`tests/test_study_and_review_guards.py`（7 项）；后端 `pytest` **93 passed, 2 skipped**（MySQL 集成测试跳过），`ruff`/`black --check`/`mypy` 全部通过；前端未改动。
- 文档：更新 `backend/app/modules/supermath_ai/README.md`、`docs/supermath-ai-integration.md` 第 8 节、`backend/.env.example`。

## [2026-12-23 · SuperMath AI 三场景联动] - 2026-12-23

### 新增

- **AI 编排与审计**：`SuperMathAiService.run_task` 统一 JSON 任务编排、解析与 `ai_tasks` 成功/失败审计；新增 `GET /api/supermath-ai/overview` 学习中枢聚合；支持管理员显式 `AI_TRUSTED_HOSTS`，本地真实 Key 仅放已忽略的 `backend/.env`。
- **周题精练 × AI**：提交支持 `answer_text` + 可选图片；开放期 `POST /student/hint` 仅给引导提示；`GET/POST /student/submission/<id>/review` 逐步骤复盘并把错因归档到个人错题库（仅图片时明确未接入 OCR）。新增复盘页与提交页提示面板。
- **智库共研 × AI**：新增回复；AI 整理仅原作者可触发，生成待作者确认知识卡草稿、来源署名与相似讨论；作者可编辑、确认发布或退回并保留版本；公共知识卡库仅展示已发布版本，另设“我的知识卡”。
- **交互研习 × AI**：迁移 `study_sessions/study_steps`，实现三阶段会话、个人错题库 + 已发布知识卡检索证据、L1–L4 分级提示与完整讲解门槛、错因复现聚合、完成总结/推荐与中止记录；新增主题/历史/会话页。
- **学习档案**：`learning_mistakes` 支持同错因复现计数、待确认/已确认/已校正与学生纠正接口；学习页/AI 中枢展示错题记忆、最近研习与公共知识卡。

### 数据与验证

- Alembic `0004_supermath_learning_loop`：`ai_tasks`、`learning_mistakes`、`study_sessions`、`study_steps`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` 与 `submissions.answer_text`。
- 新增 [AI 联动实现说明](docs/supermath-ai-integration.md) 并同步 README、API 契约、模块 README。
- 后端 ruff/black/mypy/pytest、前端 eslint/prettier/Node 测试通过；使用真实 DeepSeek `deepseek-chat` 经微信开发者工具（CLI + miniprogram-automator）完成登录、AI 中枢、周题提示/复盘、论坛回复/知识卡确认发布、错题确认、交互研习三阶段与总结的端到端验证。

## [Unreleased] - 2026-12-23

### 架构重构（2026-12-26）

- **无环依赖与构造注入**：删除 `WeeklyPracticeService.configure_ai` 运行期 setter；`weekly_practice → learning_archive` 单向；`learning_archive` 的 dashboard/ranking 与 `supermath_ai` 的 overview 迁至 `app/read_models/`（`LearningInsightsService`、`LearningHubService`），只组合 public API、不写 SQL。
- **数据所有权归位**：`supermath_ai/repository.py` 删除跨表 `get_overview`；`knowledge_commons` 不再 JOIN `users`（新增 `identity_access.get_users_basics` 批量目录）；`knowledge_nodes` 仅由 `learning_content` 访问（新增 `list_knowledge_points`、`find_knowledge_point_id`）；`learning_archive` 只拥有 `learning_events/learning_mistakes`，错题知识点经 `LearningContentPublicApi` 解析。
- **AI 契约收拢**：新增 `supermath_ai/tasks.py` 集中管理周题提示/复盘、知识卡整理、交互研习开场/评估/分级提示/阶段切换/总结的 Prompt 模板、JSON 解析与归一化；`SuperMathAiPublicApi` 改为类型化任务方法，`weekly_practice/knowledge_commons/interactive_study` 不再拼模型 Prompt 或解析模型 JSON。
- **交互研习拆分**：`interactive_study/context.py`（public API 证据组装）与 `policy.py`（纯阶段/提示等级/错题字段规则）拆出；`service.py` 只保留用例编排、状态与持久化。
- **架构守护**：`backend/tests/test_architecture.py` 新增 SQL 表所有权检查、模块 public 依赖图无环、禁止 `configure_*` setter、read_models 仅用 public 且无 SQL；新增 `test_typed_ai_and_hub.py`。后端 68 passed / 2 skipped，前端 13 passed。

### 文档工具

- 精简开发状态台账：移除临时 Markdown/CSV 镜像、导出脚本与推荐的扩展清单文件，仓库只保留唯一主表 `product/development-status.xlsx`；保留 xlsx 兼容性修复（仅表格级筛选器、`fullCalcOnLoad=1`、ZIP/XML/公式校验正常）。VS Code 查看统一通过已安装的 Spreadsheet Viewer（`GrapeCity.gc-excelviewer`）插件预览，不再维护重复副本。

### 新增功能

- **AI API 驱动入口（用户 API 优先 / 官方 API 兜底）**：`supermath_ai` 模块实现用户 OpenAI 兼容 API 配置（`GET/PUT/DELETE /api/supermath-ai/provider`）、连接测试（`POST /provider/test`）与通用 Chat 调用（`POST /chat`）；用户配置优先，未配置/关闭/不可解密时回退官方 API（`AI_OFFICIAL_*`），均未配置返回 503；上游失败/超时映射 502/504。
- **密钥与调用安全**：用户 API Key 经 Fernet 加密存入 `user_ai_settings`（迁移 `0003_user_ai_settings`），接口只返回掩码；默认强制 HTTPS、解析域名拒绝内网/回环/保留地址、禁止重定向、限制响应大小，`AI_ALLOW_PRIVATE_BASE_URL=true` 才允许可信本地/自建模型；官方 Key 仅存服务端环境变量。
- **小程序配置页**：新增 `pages/user/ai-settings`（我的 → AI 服务配置），展示当前驱动/官方可用性/我的配置掩码，支持保存/启用开关/清除/测试连接；`services/supermath-ai.js` 封装 Provider/Chat 接口；当前输出固定 `AI_GENERATED`（未验证）。
- **文档与台账**：更新 `product/product-design.md`（4.8 AI API 驱动入口）及 `supermath-ai.md`、接口契约 v2.0、架构/前后端/测试/部署文档；`development-status.xlsx` 升级 v1.1（144 项功能、SM 模块 17 项反映实现状态）；新增后端 AI Provider/Client/HTTP 契约测试（54 passed, 2 skipped 基线）。

### 产品与文档

- 产品设计与业务规则升级到 v2.0：SuperMath AI 为全局中枢，连接周题精练、智库共研、交互研习，补充验证状态模型、个人学习档案/错题库闭环、目标与 MVP 差距及 20 项待确认问题。
- 产品文档调整：`product/modules/identity-access.md` 移除原 3.2 目标页面/流程扩展与 4.6 目标课程—教学班—成员与数据范围，后续小节重排为 4.6/4.7；新增 `product/development-status.xlsx` 开发状态总表（使用说明/模块总览/功能清单 138 项/迭代计划/字典/变更记录，含下拉校验、条件格式、命名范围与 COUNTIF/COUNTIFS 自动统计），并同步产品/根/工程文档入口与维护规范。
- 前后端按产品模块重新对齐：后端 `app/modules/` 改名为 `identity_access / weekly_practice / knowledge_commons / learning_content / learning_archive / media_upload`，新增 `supermath_ai / interactive_study` 接口骨架（认证+参数校验后返回 501）；Service/Protocol/Blueprint 名称与模块一致；API 路径统一为 `/api/<产品模块 slug>/...`（如 `/api/identity-access`、`/api/weekly-practice/student`、`/api/learning-archive`、`/api/media-upload`）；前端 `services/` 改为 8 个同名 kebab-case 文件（含 `supermath-ai.js`、`interactive-study.js` 目标封装），所有页面 import 与调用同步；`docs/api-contract.md` v2.0、架构/测试/模块 README 与 PR 模板同步；新增骨架接口 HTTP 契约测试。
- 新增 `product/modules/` 8 份模块详细设计工作稿（SuperMath AI、周题精练、智库共研、交互研习、学习档案与学情洞察、身份课程与权限、学习内容与知识图谱、图片上传与访问），统一按“模块定位—场景—页面大概结构—功能详解（流程框架+详解）—验收标准”撰写，并同步模块索引、产品/根/工程文档中心、前后端与各后端模块 README 链接。
- 目录规范化：`docs/product-design.md` 迁至 `product/product-design.md`；新增 `product/` 产品设计工作区（README、`modules/` 索引与模板、`reference/` 原始材料）；原 `teamdocx/` 并入 `product/reference/`；`docs/decisions/` 更名为 `docs/adr/`。
- 新增/重构工作区 README：根 README 按角色与目录导航、后端 README、前端 README、小程序 README、后端模块索引、产品区各 README；扩写 `core` 与六个业务模块 README、工程文档中心、数据库说明；同步更新 CONTRIBUTING、PR 模板与 ESLint 忽略路径。
- 精简根/后端/前端/小程序 README，统一为“角色入口 + 目录地图 + 必要规则 + 链接”结构；新增 `scripts/check-docs.py`、`npm run check:docs` 并接入 CI 检查本地链接与表格。
- 原始材料规范化命名：`product/reference/presentation/`（`deltascope-mvp-presentation.pptx/.pptd`）、`recommendation-form.docx`、`yiban-registration-form.docx`，同步更新引用；删除 `backend/uploads/` 中 3 个历史运行上传文件，`.gitignore` 移除失效 `docx/` 规则。
- 代码清理（无行为变化）：`WeeklyPracticePublicApi` 移除跨模块未使用的 `get_current_question`；`WeeklyPracticeService` 复用 `Clock` 类型；移除未使用的 `StudentBasic` DTO；`knowledge_commons` 频道定义收口为单一常量；`app.js` 移除未使用的 `globalData.baseUrl/logoUrl`。

## [1.0.0] - 2026-12-22

### 产品能力

- 身份与权限：学生注册、账号/手机号登录、个人资料、教师认证码升级、管理员用户检索与教师角色授予/撤销。
- 每周一题：教师发布题目、学生提交答卷与查看结果、教师待批改列表、答卷详情、评分与重批。
- 社区论坛：频道筛选、帖子瀑布流、关键词搜索、帖子详情、学生发帖。
- 学习内容：学习资源中心与分类筛选、资源详情、知识图谱节点与规则展示。
- 学情洞察：学习行为事件、学情看板四个维度与结构化 `stats`、周积分排行榜与本人评语查看。
- 媒体能力：登录用户上传图片、上传文件访问。

### 架构与数据

- 后端为 Flask 模块化单体：`app/core` 提供配置、数据库/事务、错误、HTTP、鉴权与令牌机制；`app/modules` 包含 `identity、weekly_practice、knowledge_commons、learning、learning_archive、media` 六个业务模块，跨模块仅通过 `public.py` Protocol 协作。
- `Settings` 显式注入与 `Container` 组合根；仓储只接收 `conn`，service 控制事务边界；统一使用 Pydantic 请求/响应 DTO 与 `{code, message, data}` 接口包。
- 数据库使用 Alembic 版本化迁移：`users` 支持正式 admin 角色，建立外键、索引与唯一约束，`student_scores` 作为评估域分数投影，`learning_events` 由 learning_archive 独占写入。
- 提供 `python manage.py migrate / bootstrap-admin / setup` 管理命令；Docker Compose 启动时自动迁移与初始化管理员。
- 小程序采用 `core（config/constants/request/session/page-guard）→ services → presenters → pages` 分层，统一 Bearer Token 与 401 处理，页面不直接访问网络层或登录缓存。

### 工程与质量

- 后端 pytest 测试覆盖单元、HTTP 契约、架构守护与真实 MySQL 集成流程；前端使用 Node 内置测试、ESLint、Prettier。
- 引入 ruff、black、mypy、pre-commit 与 GitHub Actions CI；前后端依赖版本固定，`package-lock.json` 与 `requirements-dev.txt` 可复现环境。
- 文档体系：产品设计与业务规则、架构设计、接口契约、开发规范、测试策略、部署运维、ADR 与各模块 README。
