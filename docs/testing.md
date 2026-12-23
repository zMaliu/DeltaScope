# 测试策略

## 1. 测试金字塔与职责

| 层级 | 后端位置/工具 | 前端位置/工具 | 验证目标 |
|---|---|---|---|
| 单元测试 | `backend/tests/test_core_security.py`、`test_identity_access_service.py`、`test_weekly_practice_service.py`、`test_learning_archive_service.py`、`test_media_upload_service.py`、`test_supermath_ai_service.py`、`test_supermath_ai_client.py`；pytest | `frontend/tests/session.test.js`、`request.test.js`、`presenters.test.js`；`node --test` | 纯规则、Token/密码、服务编排、会话/请求/展示工具 |
| 契约测试 | `backend/tests/test_http_contract.py`；Flask test client + 真实容器/router + 替换 service 边界 | `frontend/tests/services.test.js` | HTTP 入参校验、认证/角色、响应统一包、DTO 序列化、错误处理、请求 URL/方法/请求体 |
| 架构守护 | `backend/tests/test_architecture.py`、`frontend/tests/architecture.test.js` | 同左 | 后端目录仅包含 core 与 modules、core 不依赖 modules、跨模块仅 public、service 不导入他模块内部、页面不直连网络/登录缓存，不包含非当前版本的功能入口 |
| MySQL 集成测试 | `backend/tests/test_integration_mysql.py`；`RUN_DB_TESTS=1` + 真实 MySQL 8 | — | Alembic 从空库迁移幂等、管理员 bootstrap、注册/登录/认证、出题/提交/批改/重批、排行、看板、论坛、资源、知识图谱、管理员授权、上传全流程 |

## 2. 本地执行

```bash
# 后端：无需数据库即可运行 54 个单元/契约/架构测试（集成用例自动跳过）
cd backend
python -m pytest
python -m pytest tests/test_weekly_practice_service.py -v

# 后端：真实 MySQL 集成（先准备空库/可清空库并设置 DB_* 环境变量）
RUN_DB_TESTS=1 python -m pytest tests/test_integration_mysql.py -v
# 或全量
RUN_DB_TESTS=1 python -m pytest --cov=app --cov-report=term-missing

# 前端：13 个 Node 测试
npm run test:frontend
# 文档：Markdown 本地链接与表格
npm run check:docs
```

> 本地 Python 3.9 与容器 Python 3.11 均受支持；CI 使用 3.11。当前基线：无数据库时后端 **61 passed + 2 integration skipped**（含 AI Provider/加密/URL 安全/可信主机、JSON 编排/成功与失败审计、周题提示边界与复盘归档、更新后的交互研习/Overview 契约），启用真实 MySQL 8 后集成测试由 CI 执行（含 0004 迁移）；前端 **13 passed**（含新增 AI 服务契约）。另以真实 DeepSeek 经微信开发者工具 CLI + `miniprogram-automator` 完成登录、AI 中枢、周题提示/复盘、论坛回复/知识卡确认发布、错题确认、交互研习三阶段与总结的端到端测试，详见 [AI 联动实现说明](supermath-ai-integration.md)。

## 3. CI 流水线（.github/workflows/ci.yml）

- **backend job**：Python 3.11 + MySQL 8.0 service container（healthcheck）→ 安装 `requirements-dev.txt` → `ruff check` → `black --check` → `mypy app` → `pytest --cov=app`（`RUN_DB_TESTS=1`，真实执行迁移与全流程集成）。
- **frontend job**：Node 22 → `npm ci` → `npm run lint:frontend` → `npm run format:frontend:check` → `npm run test:frontend` → `npm run check:docs`。
- 所有 PR 必须两个 job 全绿；任何 lint 告警视为失败。

## 4. 编写测试规范

### 4.1 后端

- 不依赖数据库的 service 测试：使用 `FakeDb`（提供 `connection/transaction` 上下文管理器产出伪 `conn`）+ monkeypatch 模块 repository 函数，断言调用参数/事务内数据变化/异常分支；可参考 `test_weekly_practice_service.py` 对分数增量的断言。
- HTTP 契约测试：使用 `app`/`client`/`container`/`token_service` fixtures，优先 monkeypatch `container.<module>.<method>` 返回固定数据，验证真实 router、Pydantic DTO、认证装饰器与全局错误包；禁止依赖数据库状态。
- 涉及 SQL 正确性、唯一约束、外键、事务回滚、迁移幂等时必须写 MySQL 集成测试，不 mock 数据库。集成测试模块标记 `pytest.mark.skipif(RUN_DB_TESTS != "1")`，CI 强制开启。
- 测试命名 `test_<behavior>_<expected>`，一个测试只验证一个行为；新业务规则至少包含正向、边界、失败路径。
- 不修改生产代码来迎合测试；测试私有属性仅限验证安全凭证（如令牌载荷）且优先通过公开行为断言。

### 4.2 前端

- 使用 Node 内置 `node:test` + `node:assert/strict`；每个测试文件自行注入 `global.wx` 桩（storage、request、uploadFile、reLaunch），不依赖微信开发者工具。
- 纯逻辑模块（session、request、services、presenters、utils、page-guard）必须有单测；页面 JS 以微信开发者工具真机/模拟器冒烟为主。
- `architecture.test.js` 静态扫描 pages：禁止 `wx.request/wx.uploadFile`、`/api/` URL、authToken/STORAGE_KEYS 直接访问以及非当前版本功能入口。
- 发布前使用微信开发者工具 + 官方自动化驱动对真实模拟器做端到端冒烟（登录、注册、资料、社区发帖、资源、图谱、学情看板、教师认证/批改、排行榜、管理员授权）。
- 新增 service 接口时在 `services.test.js` 断言 URL、HTTP 方法、请求体 snake_case 字段；上传断言读取 `data.url` 与 Bearer 头。

## 5. 发布前手工验收清单

- [ ] 微信开发者工具打开 `frontend/miniprogram` 编译无报错；真机检查登录、注册、资料完善、教师认证、退出登录。
- [ ] 管理员通过 `admin` 账号登录进入权限管理，搜索并授予/撤销教师。
- [ ] 教师发布题目、查看待批改、预览答卷、提交分数与评语、重批；学生看到得分评语。
- [ ] 学生论坛发帖、频道筛选、搜索、详情、草稿恢复；资源列表/详情、知识地图、排行榜评语查看、学习看板统计数值。
- [ ] 上传图片成功写入并可在小程序显示；图片超限/非法扩展名有友好提示。
- [ ] 生产环境变量检查通过；Alembic 迁移在预发/生产库演练；管理员 bootstrap 幂等。
