# 企业级开发规范与指南

## 1. 环境与工具链

| 工具 | 版本/说明 |
|---|---|
| Python | 3.9+（推荐 3.11，与容器一致） |
| Node.js | 22（仅前端 lint/format/test 工具链，运行时代码仍为原生小程序 JS） |
| MySQL | 8.0+ |
| 后端依赖 | `backend/requirements.txt`（运行时）、`backend/requirements-dev.txt`（pytest/ruff/black/mypy/types-PyMySQL） |
| 前端工具 | `package.json` + `package-lock.json`：ESLint 9、Prettier 3、Node 内置测试运行器 |

### 1.1 常用命令

```bash
# ===== 后端（根目录执行） =====
cd backend
python -m pip install -r requirements-dev.txt
python manage.py setup                 # Alembic 迁移 + bootstrap 管理员（需要 MySQL 与环境变量）
python main.py                         # 本地开发启动

ruff check app tests manage.py migrations
black --check app tests manage.py migrations      # 写入格式：black app tests manage.py migrations
mypy app
python -m pytest                                  # 自动跳过未开启的 MySQL 集成测试
RUN_DB_TESTS=1 python -m pytest                   # 配合真实 MySQL 执行全流程集成测试

# ===== 前端（根目录执行） =====
npm ci
npm run lint:frontend
npm run format:frontend:check
npm run format:frontend                # 自动格式化前端 JS
npm run test:frontend

# ===== 可选：Git 提交钩子 =====
pip install pre-commit && pre-commit install
```

### 1.2 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `APP_ENV` | development | `production` 时触发生产配置强校验 |
| `FLASK_RUN_HOST` / `FLASK_RUN_PORT` | 127.0.0.1 / 5051 | 后端监听地址与端口 |
| `FLASK_DEBUG` | false | 生产必须 false |
| `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME` | 127.0.0.1/3306/root/空/deltascope | 数据库连接；生产要求非空密码且不能 root |
| `DB_CONNECT_TIMEOUT/DB_READ_TIMEOUT/DB_WRITE_TIMEOUT` | 5/10/10 | 秒 |
| `TOKEN_SECRET` | 开发随机/生产必须显式提供 | 生产要求 ≥32 字符，缺失时不会随机补值 |
| `TOKEN_EXPIRES_IN` | 604800 | 令牌有效期秒 |
| `AI_OFFICIAL_BASE_URL` / `AI_OFFICIAL_API_KEY` / `AI_OFFICIAL_MODEL` | `https://api.openai.com/v1` / 空 / 空 | 官方 OpenAI 兼容 AI API（用户 API 优先、官方 API 兜底）；后两者均非空才可用官方；Key 只存服务端环境变量 |
| `AI_REQUEST_TIMEOUT` / `AI_ALLOW_PRIVATE_BASE_URL` / `AI_TRUSTED_HOSTS` | 30 / false / 空 | 上游请求超时秒数；仅可信本地/自建模型才开启允许 HTTP 与私有地址；`AI_TRUSTED_HOSTS` 为管理员显式信任的主机名（逗号分隔），仅豁免这些域名的 fake-IP 网段拦截。真实 Key 仅放本地 `backend/.env`（已忽略） |
| `AI_SETTINGS_SECRET` | 空（由 `TOKEN_SECRET` 派生） | 用户 AI API Key 的 Fernet 加密密钥；生产建议显式配置，轮换会使旧密文不可解密 |
| `ADMIN_ACCOUNT/ADMIN_PASSWORD/ADMIN_NICKNAME` | admin/空/系统管理员 | 仅 `manage.py bootstrap-admin` 初始化数据库管理员时使用；已存在同账号管理员则幂等跳过 |
| `TEACHER_AUTH_CODE` | 开发 gdutmath，生产空 | 教师认证码；生产必须提供 |
| `MAX_CONTENT_LENGTH` | 5242880 | Flask 请求体上限（字节） |
| `MAX_UPLOAD_MB` | 5 | 上传业务校验上限（MB） |
| `ALLOWED_UPLOAD_EXTENSIONS` | .jpg,.jpeg,.png,.webp | 上传扩展名白名单 |
| `UPLOADS_DIR` | backend/uploads | 上传保存目录；Docker 为 /app/uploads |

配置统一由 `app/core/config.py` 的 `Settings.from_env()` 读取并冻结为 dataclass；业务模块不得直接访问 `os.environ`。

## 2. 后端编码规范

### 2.1 分层与命名

- 业务代码只允许放在 `backend/app/modules/<module>/`，一个模块至少包含 `router.py、schemas.py、service.py、repository.py、README.md`；需要被其他模块读取时增加 `public.py` Protocol。
- 路由函数命名使用资源动作；Blueprint 名称全局唯一（当前：identity_access、weekly_practice_student、weekly_practice_teacher、knowledge_commons、learning_content、learning_archive_ranking、learning_archive_student、media_upload_api、media_upload_files、supermath_ai、interactive_study）。
- Service 使用类封装，依赖通过构造函数注入（`db`、其他模块 public 接口、Settings 等），不允许模块级可写全局状态。
- Repository 函数签名第一个参数为 `conn: Any`，只做参数化 SQL 与行映射/JSON 解码；禁止 `commit/rollback`、禁止访问 Flask `g/request`。
- 跨模块只能 `from app.modules.<other>.public import ...Protocol` 并按 Protocol 调用；不支持导入其他模块 service/repository/orm。
- `core` 不得导入任何业务模块。

### 2.2 类型与风格

- 公共函数/方法必须标注参数与返回值类型；`mypy` 配置覆盖 `app`，`ignore_missing_imports` 仅用于第三方无桩库，PyMySQL 使用 `types-PyMySQL`。
- 行宽 110，Black 统一格式，ruff 规则 `E,F,I,W`（忽略 E501 由 Black 掌握行宽），import 分组由 ruff 自动修复。
- 全角中文错误信息沿用现有产品文案；新代码优先复用 `ValueError("中文原因")`（映射 400）、`ConflictError`(409)、`AuthenticationError`(401)、`AuthorizationError`(403) 与 `ApiError` 子类。

### 2.3 请求与响应契约

- 每个接口必须声明 Pydantic 请求模型（需要时）与响应 DTO；路由 `return ok(ResponseModel(**data).dict())`，不在路由返回裸数据库行。
- 成功包固定 `{"code":0,"data":...}`；错误由全局处理器生成；不要手写非统一结构（包括上传，成功数据已迁入 `data.url`）。
- 字段命名：数据库 snake_case 与 API JSON 字段保持一致；前端 `services/` 负责映射到页面使用格式。
- 日期/Decimal 序列化口径见 [接口契约](api-contract.md)，新增字段不得破坏既有类型；需要变更契约时同步更新文档、后端 DTO、前端 service、契约测试。

### 2.4 事务与数据访问

- 写用例（甚至读改写）在 Service 使用 `with self._db.transaction() as conn:`，把同一 `conn` 传给该事务内所有 repository 调用；成功提交、异常回滚自动完成。
- 只读查询使用 `with self._db.connection() as conn:`，离开上下文自动关闭。
- 需要多个模块共同完成的写操作（如 knowledge_commons 发帖 + learning_archive 事件），由发起模块开启事务并把 `conn` 传给被调用 public 方法。模块目录/API 前缀/前端 service 统一按产品模块 slug 命名（snake_case / kebab-case）。
- 业务 SQL 参数化；动态排序/表名不可直接拼用户输入；模糊查询采用现有参数绑定模式。
- 数据所有权见架构文档；派生数据只允许所属模块写入。

### 2.5 新增后端接口/用例流程

1. 判断归属模块；若跨模块读取，先在目标模块 `public.py` 增加最小 Protocol 方法并在 `service.py` 实现。
2. 在 `schemas.py` 定义请求模型与响应 DTO（继承 Pydantic BaseModel，按现有校验风格）。
3. 在 `repository.py` 增加接收 `conn` 的函数。
4. 在 `service.py` 实现用例（校验、业务规则、事务、必要时调用 public 接口）。
5. 在 `router.py` 注册路由闭包，声明 `@auth_required(role=...)`，使用 `validated_json/json_object/ok`。
6. 若为跨模块新依赖，更新 `Container` 装配（通常无需，新路由自动随蓝图注册）。
7. 补单元测试、HTTP 契约测试与（涉及真实 SQL/事务时）集成测试；若变更公开接口，更新模块 README、架构/API 文档。
8. 本地执行 `ruff`、`black --check`、`mypy`、`pytest`。

### 2.6 新增业务模块流程

1. 新建 `app/modules/<name>/` 全套目录与 README；准备 `public.py`（若需要被其他模块读取）。
2. 在 `app/container.py` 导入并实例化 service，向 `blueprints()` 添加路由工厂返回值。
3. 数据库新表通过 Alembic 新 revision 创建，明确外键与索引。
4. 在 `tests/test_architecture.py` 无需改动即可自动约束导入规则；补充模块单元测试与集成测试。
5. 更新 `docs/architecture.md` 模块表、数据所有权、`docs/api-contract.md`、`CHANGELOG.md`。
6. 不在未使用前预留接口/端口/事件类型（见 ADR-0005）。

## 3. 数据库迁移规范

- 工具：Alembic（`backend/alembic.ini`、`backend/migrations/`）；连接信息从 `Settings` 读取，不写死在 ini 中。
- 新增 revision：`cd backend && python -m alembic revision -m "描述"`，在生成文件中编写 `upgrade()/downgrade()`；DDL 可直接 `op.execute("...")`。当前 schema 基线为 `0001_initial_schema`，种子数据为 `0002_seed_content`。
- 每个 revision 必须提供可执行的 `downgrade()`；新增列给默认值或分步迁移，避免锁表或不兼容上一发布版本。
- 不修改已发布 revision 的历史内容；需修正时追加新 revision。
- 提交前至少验证：空库 `alembic upgrade head --sql` 能生成完整 SQL；CI 使用真实 MySQL 从空库迁移并运行全流程集成测试；修改涉及降级时额外演练 `downgrade`。
- Schema 定义仅保存在 `backend/migrations/` 的 revision 中，不维护独立的 schema 导出文件。

## 4. 前端编码规范

### 4.1 目录职责

- `core/`：纯基础设施。`config.js` 只放环境配置；`constants.js` 集中 ROLES/STORAGE_KEYS/CHANNELS/ROUTES；`request.js` 负责网络协议；`session.js` 负责登录态；`page-guard.js` 负责角色跳转。
- `services/`：每个后端模块一个文件，只封装 API 调用；新增/修改接口先改对应 service。
- `presenters/`：页面无关的展示模型转换；`utils/`：无副作用纯工具。
- `pages/`：仅页面状态、事件绑定、调用 service/session/guard；不直接调用 `wx.request`/`wx.uploadFile`，不硬编码 `/api/` URL，不直接读写 `loginUser/authToken`（草稿类 UI 缓存可使用独立 key，如发帖草稿）。
- `components/`：可复用组件可依赖 core；不反向依赖 pages。

### 4.2 风格与约束

- 前端 JS 使用 CommonJS（`require/module.exports`），ES2022 语法；Prettier 统一格式（120 列、双引号、分号），ESLint `js.configs.recommended` 必须零错误。
- 新增角色、频道、路由、存储键必须走 `core/constants.js`；页面跳转使用 `ROUTES` 常量。
- 登录、注册、教师认证、资料更新、退出登录只能通过 `session.activate/updateUser/clear` 改会话；禁止把 token 放回 `LOGIN_USER` 对象。
- 请求错误统一为带 `message/statusCode/code` 对象；页面沿用 `error.message || 兜底文案`。401 由 `core/request.js` 单次清理并跳登录，页面不要重复 `reLaunch`。
- UI/交互逻辑保持稳定：调整页面实现时保留数据字段名与 WXML 绑定；新增错误提示/状态遵循对应页面既有模式。
- 微信开发者工具项目目录为 `frontend/miniprogram`；私有配置不入库。

### 4.3 新增页面/接口调用流程

1. 在 `pages/` 新建页面四件套并在 `app.json` 注册（路径常量同步到 `core/constants.js`）。
2. 页面调用对应 `services/<domain>.js`；若无对应能力先新增 service 函数与测试。
3. 需要登录页面在 `onLoad/onShow` 调用 `requireRole(...)` 并处理返回 `null`；角色首页使用 `homeForRole`。
4. 共享展示转换放 `presenters/`，不要跨页面复制。
5. 运行 `npm run lint:frontend`、`npm run format:frontend:check`、`npm run test:frontend`，微信开发者工具真机/模拟器冒烟关键流程。

## 5. Git 协作规范

- 主分支可运行；禁止直接推送未验证代码到 main，所有改动通过 PR + CI。
- 小步提交：每个 PR 聚焦一个模块/一个目标；架构调整与业务规则变更尽量分开；不提交大体积二进制、运行缓存、真实上传。
- 提交信息：`<type>(<scope>): <summary>`，type ∈ feat/fix/test/docs/chore/perf/build/ci/style；scope 使用产品模块名（identity-access、weekly-practice、knowledge-commons、interactive-study、learning-archive、identity-access、learning-content、media-upload、supermath-ai、frontend、ci、docs 等）。
- PR 模板自检清单必须勾选；涉及架构边界/技术选型变更需新增 ADR（`docs/adr/ADR-XXXX-*.md`），并更新 [ADR 索引](adr/README.md)。
- 代码评审至少关注：模块归属、依赖规则、DTO/错误契约、事务与数据所有权、迁移可回滚、测试与文档同步。

## 6. Definition of Done

- [ ] 需求/业务规则明确且与现有产品设计一致（或已更新文档）。
- [ ] 代码在正确模块，无跨模块内部导入、无死代码、无越层调用。
- [ ] 请求/响应 DTO、错误码、日期/Decimal 序列化符合契约并更新 API 文档。
- [ ] 数据库变更带 Alembic 迁移与 downgrade，数据完整性约束明确。
- [ ] 单元/契约/架构/集成/前端测试按影响面补齐并全部通过。
- [ ] ruff、black --check、mypy、ESLint、Prettier check、Node tests、pytest 全绿（CI 执行）。
- [ ] 同步更新相关 README/架构/业务规则/CHANGELOG；无新增已知架构违规。
