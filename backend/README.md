# 后端工作区（backend/）开发说明

> 面向后端开发、测试与运维。业务规则见 [产品设计与业务规则](../product/product-design.md)，总体架构见 [架构设计](../docs/architecture.md)，接口字段见 [接口契约](../docs/api-contract.md)。

## 1. 技术栈与定位

Flask 模块化单体（`core + modules`）：单部署单元、单 MySQL 8 实例、不引入微服务/消息队列/ORM。运行环境 Python 3.9+（容器与 CI 用 3.11）、Flask 2.3、Pydantic 1.10、PyMySQL、Alembic。当前实现 MVP；AI/错题库/知识卡/交互研习等均为【目标规则】。

## 2. 快速开始

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt          # 仅运行可用 requirements.txt
cp .env.example .env                          # 编辑 DB_*、ADMIN_PASSWORD、TOKEN_SECRET、TEACHER_AUTH_CODE
set -a && source .env && set +a               # 后端不会自动加载 .env
python manage.py setup                        # Alembic 迁移 + 幂等创建管理员
python main.py                                # 默认 http://127.0.0.1:5051
```

- 健康检查：`GET /health/live`、`GET /health/ready`（数据库可用）。
- Docker：根目录 `docker compose up -d --build`（容器命令 `python manage.py setup && python main.py`）；生产部署见 [部署与运维](../docs/deployment.md)。

## 3. 目录地图

```text
backend/
├── README.md / main.py / manage.py / alembic.ini / pyproject.toml / requirements*.txt / Dockerfile
├── app/
│   ├── __init__.py              # create_app(settings, container)：蓝图、request_id、全局错误处理、健康检查
│   ├── container.py             # 唯一组合根：装配 Database/TokenService/Service/Blueprint
│   ├── core/README.md           # 技术基座（config/database/errors/http/auth/clock/security）
│   └── modules/README.md        # 8 个产品模块索引、规则、新增模块检查表
│       ├── identity_access/ weekly_practice/ knowledge_commons/ learning_content/ learning_archive/ media_upload/
│       ├── supermath_ai/       # Provider 双通道、有界只读工具循环、类型化任务编排、审计
│       └── interactive_study/   # 三阶段交互研习、个人错题/知识卡检索、总结推荐
├── migrations/README.md         # Alembic env、versions（schema 唯一来源）
└── tests/README.md              # 单元/契约/架构/MySQL 集成测试
```

业务模块固定分层：`router.py`（HTTP/鉴权/DTO）→ `schemas.py`（Pydantic 请求/响应）→ `service.py`（业务规则/事务/跨模块调用）→ `repository.py`（参数化 SQL，只接收 `conn`）；跨模块读取另提供 `public.py` Protocol，`weekly_practice` 另有 `models.py`。`supermath_ai` 实现用户/官方双通道、API Key 加密、连接测试、Chat、`tasks.py` 类型化任务 Prompt/解析/审计（`public.py` 只暴露类型化任务与 Provider 状态）；`weekly_practice` / `knowledge_commons` / `interactive_study` 只传结构化上下文并消费归一化结果。`learning_archive` 只拥有 `learning_events/learning_mistakes`；看板/排行与 SuperMath 总览由 `app/read_models/` 通过 public API 只读组合；模块无跨表 SQL、依赖图无环、无 `configure_*` setter。Lean 与 OCR 尚未实现。模块细节看各自 README。

## 4. 架构规则

```text
请求 → app/__init__.py（request_id / 错误处理 / 响应头）→ router(@auth_required, validated_json, ok(DTO))
     → service(规则 + with db.transaction()/connection() + public Protocol 跨模块调用)
     → repository(conn, SQL) → MySQL
```

- **依赖方向无环（自动守护）**：`weekly_practice → learning_archive / supermath_ai / learning_content`；`knowledge_commons → identity_access / learning_content / learning_archive / supermath_ai`；`interactive_study → weekly / knowledge_commons / archive / content / supermath_ai`；`learning_archive` 不再依赖 weekly/identity；`app/read_models → public APIs`。`test_architecture.py` 检查 public 导入图无环、SQL 仅访问自有表、禁止 `configure_*` 运行期注入、read_models 仅用 public 且无 SQL。
- **跨模块只允许导入 `app.modules.<other>.public`**；不能导入其他模块的 service/repository/router/schemas/models；`backend/tests/test_architecture.py` 做 AST 导入守护。
- **事务边界在 Service**：写用例 `with self._db.transaction() as conn:`，同一事务内所有 repository 复用同一 `conn`；只读用 `connection()`；Repository 不 commit/rollback、不访问 Flask `g/request`。
- **数据所有权**：每张表只有一个写入方且模块 SQL 只访问自有表；`users`、`knowledge_nodes` 只能经 public API 被读取；派生总分 `student_scores` 由 `weekly_practice` 独占维护；跨模块共同写入（knowledge_commons 发帖 + learning_archive 事件）共享调用方 `conn`。
- **响应/错误**：成功 `{"code":0,"data":...}`；`ApiError` 子类映射 401/403/409/400，`ValueError→400`，Pydantic 校验→400 带 `errors`，`NotImplementedError→501`（骨架接口），未知异常→500 并记录 `request_id`；所有响应带 `X-Request-ID`、`X-Content-Type-Options: nosniff`。
- **认证**：自研 HMAC-SHA256 Bearer 令牌（`base64url(payload).hexsign`，默认 7 天）；`auth_required(role)` 只校验令牌声明，不回查数据库。

## 5. 模块索引

| 模块 | 职责 | 拥有的数据 | 对外 HTTP | 文档 |
|---|---|---|---|---|
| `identity_access` | 注册/登录/角色/资料/管理员 bootstrap | `users` | `/api/identity-access`（auth/profile/admin） | [README](app/modules/identity_access/README.md) |
| `weekly_practice` | 周题发布、文字/图片提交、批改/重批、总分投影、开放期 AI 提示、提交后 AI 复盘与错因归档 | `questions`、`submissions`、`student_scores` | `/api/weekly-practice/student`、`/api/weekly-practice/teacher` | [README](app/modules/weekly_practice/README.md) |
| `knowledge_commons` | 论坛四频道列表/详情/发帖、回复、AI 知识卡草稿、作者编辑/确认/退回、公共知识卡检索 | `forum_posts`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` | `/api/knowledge-commons` | [README](app/modules/knowledge_commons/README.md) |
| `learning_content` | 学习资源、知识图谱 | `learning_resources`、`knowledge_nodes` | `/api/learning-content` | [README](app/modules/learning_content/README.md) |
| `learning_archive` | 学习事件、学情看板、排行榜、个人错题库聚合/确认/检索 | `learning_events`、`learning_mistakes` | `/api/learning-archive` | [README](app/modules/learning_archive/README.md) |
| `media_upload` | 图片上传与静态访问 | `UPLOADS_DIR` 文件 | `/api/media-upload`、`/uploads/*` | [README](app/modules/media_upload/README.md) |
| `supermath_ai` | Provider 配置（用户优先/官方兜底、Key 加密/掩码）、连接测试、Chat、有界只读工具循环（`AgentLoop` + `ToolRegistry`/`PermissionManager`/`context` 预算）、类型化任务编排/JSON 校验/审计（含 `tool_trace`）；OCR/Lean 未实现 | `user_ai_settings`、`ai_tasks` | `/api/supermath-ai`（`/provider*`、`/chat`、`/overview`） | [README](app/modules/supermath_ai/README.md) |
| `interactive_study` | 三阶段交互研习、分级提示与完整讲解门槛、个人错题/已发布知识卡检索、完成总结/中止记录 | `study_sessions`、`study_steps` | `/api/interactive-study` | [README](app/modules/interactive_study/README.md) |

公共 Protocol：`identity_access` 提供学生基础信息与批量作者目录；`learning_content` 提供知识点读取/词表/名称解析；`weekly_practice` 提供提交统计、周批改汇总、总分映射、题目读取与周题快照；`learning_archive` 提供事件写入/计数、错题归档/确认/检索与错题总览快照；`knowledge_commons` 提供已发布知识卡检索与总览；`supermath_ai` 提供类型化 AI 任务与 Provider 状态；`interactive_study` 提供会话总览快照。`app/read_models` 仅组合这些 Protocol。详见 [模块索引](app/modules/README.md) 与 [AI 联动实现说明](../docs/supermath-ai-integration.md)。

## 6. 配置与扩展

- 配置只在 `app/core/config.py::Settings.from_env()` 读取并冻结；完整环境变量表见 [.env.example](.env.example)。核心：`APP_ENV`、`FLASK_RUN_HOST/PORT/DEBUG`、`DB_*`、`TOKEN_SECRET/TOKEN_EXPIRES_IN`、`ADMIN_*`、`TEACHER_AUTH_CODE`、`MAX_CONTENT_LENGTH/MAX_UPLOAD_MB/ALLOWED_UPLOAD_EXTENSIONS/UPLOADS_DIR`；AI 驱动：`AI_OFFICIAL_BASE_URL/AI_OFFICIAL_API_KEY/AI_OFFICIAL_MODEL/AI_REQUEST_TIMEOUT/AI_ALLOW_PRIVATE_BASE_URL/AI_TRUSTED_HOSTS/AI_SETTINGS_SECRET`，Agent 运行时：`AI_AGENT_MAX_STEPS/AI_AGENT_SOFT_TOKEN_LIMIT/AI_AGENT_HARD_TOKEN_LIMIT/AI_TOOL_RESULT_MAX_CHARS/AI_DEFAULT_MAX_TOKENS`；真实 Key 仅放本地 `backend/.env`（已忽略）。生产强校验 DB 密码非空且非 root、`TOKEN_SECRET` ≥32 字符、管理员/教师认证配置齐全、debug 关闭。
- 既有模块新增用例：`schemas.py`（DTO）→ `repository.py`（conn SQL）→ `service.py`（规则/事务）→ `router.py`（鉴权/校验/包装）→ 补单元/契约/集成测试与模块 README/接口契约/产品条款。
- 新增业务模块：建 `app/modules/<name>/`（router/schemas/service/repository/README + 按需 public/models）→ 在 `container.py` 装配并注册蓝图 → 新增 Alembic revision（见 [database/README.md](../database/README.md)）→ 更新 [模块索引](app/modules/README.md)、架构/接口/产品文档与测试。
- 不预留未使用接口；新外部依赖放 core 或模块适配层，经 Container 注入。

## 7. 测试与质量

```bash
cd backend
ruff check app tests manage.py migrations
black --check app tests manage.py migrations     # 格式化：black app tests manage.py migrations
mypy app
python -m pytest                                # 单元/契约/架构（集成自动跳过）
RUN_DB_TESTS=1 python -m pytest                 # 需 MySQL 与 DB_* 环境，执行迁移+集成
```

测试文件分工、fixtures、编写约定见 [tests/README.md](tests/README.md) 与 [docs/testing.md](../docs/testing.md)；CI 见 [.github/workflows/ci.yml](../.github/workflows/ci.yml)。

## 8. 已知边界（摘要）

- 令牌角色不回查数据库：角色撤销/降级后旧令牌在过期前仍有效；目标为角色变更即时生效。
- 周题为全局当前题、教师共享批改池、仅图片作答与手动批改；课程/教学班、教师归属、AI 错题整理等为目标。
- 公开排行榜响应包含 `teacher_comment`；时间口径混用 Python `datetime.now()` 与 MySQL `NOW()`/`YEARWEEK`。
- 并发重复提交唯一键冲突可能落 500；分数小数位未校验；上传仅校验扩展名且 `/uploads/*` 公开可读。
- 已实现用户/官方双通道 OpenAI 兼容文本 Chat 与 AI Provider 配置（输出固定 `AI_GENERATED`）；尚无 OCR/RAG/Lean/任务编排/逐步骤验证状态/学习记忆回写，以及错题库、知识卡、交互研习、学习档案与课程模型。

完整差距与目标见 [产品设计与业务规则](../product/product-design.md) 第 7 节。

## 9. 相关文档

- [模块索引](app/modules/README.md) · [core 说明](app/core/README.md) · [迁移目录](migrations/README.md) · [测试目录](tests/README.md)
- [架构设计](../docs/architecture.md) · [接口契约](../docs/api-contract.md) · [参与开发手册](../CONTRIBUTING.md) · [测试策略](../docs/testing.md) · [部署与运维](../docs/deployment.md) · [ADR](../docs/adr/README.md)
- [数据库说明](../database/README.md) · [产品工作区](../product/README.md) · [产品模块详细设计（8 份工作稿）](../product/modules/README.md) · [根 README](../README.md)
