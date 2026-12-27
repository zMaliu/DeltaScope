# 参与开发（开发快速上手）

> 3 分钟知道怎么跑、怎么改、怎么提交。协作/交付/质量/开发/发布规范全部整合在本文（**唯一参与开发手册**）；后续协作要求也统一追加到本文。

## 1. 环境与启动

- 后端：Python **3.11 推荐**（3.9+ 可运行；CI/Docker 使用 3.11），MySQL 8.0+
- 前端工具链/文档检查：Node.js 22；AI 配置见 `backend/.env.example`（真实 Key 不入库）

```bash
# 后端（手动）
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # 编辑本地 DB/TOKEN_SECRET 等；不要提交 .env
set -a; source .env; set +a       # 应用不会自动读取 .env，手动启动前必须导出
python manage.py setup && python main.py
# 健康检查：GET http://127.0.0.1:5051/health/live 与 /health/ready

# 前端工具链（仓库根目录）
npm ci
# 微信开发者工具导入 frontend/miniprogram（默认后端地址见 core/config.js）
# 本地默认开发账号：admin / admin12345；教师认证码 gdutmath（仅开发默认值）
```

Docker 初次体验：根目录 `cp backend/.env.example backend/.env && docker compose up -d --build`（自动迁移 + 创建管理员）。

## 2. 修改前先想清楚

1. 有新需求/缺陷/决策 → 用 GitHub Issue 模板建单（DoR/DoD、WIP 与里程碑见第 7 节）；
2. 选一个分支：所有成员可**自主选择** `gzh` 或 `cwm`（不绑定成员），维护者小修也可走 PR；不要直接 push `main`；
3. 只改任务相关模块；跨模块必须走 `public.py`；SQL 只访问本模块自有表；依赖注入不要运行期 setter；AI Prompt/JSON 归一化只在 `supermath_ai/tasks.py`；
4. 查对应文档：产品规则 `product/product-design.md` + `product/modules/<模块>.md`；接口 `docs/api-contract.md`；架构 `docs/architecture.md`；模块内部看 `backend/app/modules/<模块>/README.md` 或 `frontend/README.md`。

## 3. 必跑验证（本地与 CI 一致）

```bash
# 后端（backend/）
ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
# 前端/文档/治理（仓库根）
npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage
npm run check:docs && npm run check:governance
# 需要真实 MySQL 时：RUN_DB_TESTS=1 python -m pytest（CI 自动用 MySQL 8 执行）
```

| 门禁 | 要求 |
|---|---|
| 后端静态检查 | ruff / black / mypy 零错误 |
| 后端测试 | pytest 全通过；真实 MySQL 集成由 CI 执行；行覆盖率 ≥59%（当前基线 59.77%，只升不降） |
| 前端测试 | Node tests 全通过；行/分支/函数覆盖率 ≥85% / 75% / 80% |
| 文档/治理 | `check:docs`（链接/表格）+ `check:governance`（治理文件/PII 跟踪拦截）通过 |
| 其他 | CodeQL、Dependabot 每周扫描；发布前见 `docs/deployment.md` |

## 4. 提交与 PR（最短路径）

```bash
git fetch origin && git checkout -b gzh origin/gzh   # 或 cwm，可自主选择
git merge origin/main                                 # 开发前同步
git add <本次文件> && git commit -m "type(scope): 摘要"
git push origin gzh                                   # base=main, compare=gzh
```

- PR 标题/说明写清楚：关联 Issue、功能 ID/验收编号、风险与回滚、验证记录；使用仓库 PR 模板。
- 合并前必须：CI 两项 required checks 通过 + `@zMaliu` Code Owner 审核；管理员维护通道仅用于 owner 自己的维护/紧急提交；成员不要自行合并。
- 合并前更新 `product/development-status.xlsx` 对应功能行（如涉及功能）与 `CHANGELOG.md`；接口/迁移/文档同 PR 同步。
- 详细分支权限、P0 隐私、质量/度量/风险见下文第 6～11 节；生产级部署/备份命令见 `docs/deployment.md`。

## 5. 提交信息与禁止项

- 提交类型：`feat / fix / docs / refactor / test / chore / ci`，示例 `fix(weekly_practice): 修复提示越界`。
- **禁止提交**：真实 `.env`、API Key/Token、密码、生产数据、上传文件、`product/reference/private/`、个人姓名/学号/电话/报名表/汇报原件、缓存/构建产物。
- 私有材料分级见 [product/reference/README.md](product/reference/README.md)；`check:governance` 在 CI 中拦截敏感文件被跟踪。

## 6. 按修改内容查文档

| 你要改什么 | 先看 |
|---|---|
| 后端模块/接口 | `docs/architecture.md` → `docs/api-contract.md` → `backend/app/modules/<模块>/README.md` |
| 前端页面/服务 | `frontend/README.md` → `frontend/miniprogram/README.md` → `frontend/tests/README.md` |
| 产品规则/验收 | `product/product-design.md` → `product/modules/<模块>.md` |
| 测试策略 | `docs/testing.md` |
| 数据库迁移 | `database/README.md` → `backend/migrations/README.md` |
| 发布/回滚/运维 | `docs/deployment.md` |
| 协作/质量/里程碑/风险/隐私 | 本文（CONTRIBUTING.md） |


## 7. 协作、分支与审核（唯一规则）

| 分支 | 用途 | 提交/合并 |
|---|---|---|
| `main` | 稳定可发布主分支 | 成员禁止直接 push；仅维护者合并/维护 |
| `gzh` / `cwm` | 成员**自主选择**的长期开发/集成分支，**不绑定成员身份** | write 成员可任意切换；通过 PR 合入 `main` |

- 当前协作者：`zMaliu`（admin）、`Jerry-Chen-sheep`（write）、`Research972`/`zyhzyh2007`（write 邀请待接受）。
- **main 保护已生效**：必须 PR；至少 1 个 approval；必须 Code Owner（`@zMaliu`）审核；新提交撤销旧 approval；所有对话必须解决；required checks 严格模式（分支须基于最新 main）；禁止 force push/删除。
- required checks：`Backend checks & MySQL integration`、`Mini program lint, format & unit tests`；另有 CodeQL/Dependabot。
- **管理员豁免**（`enforce_admins=false`）：owner 维护提交可走管理员通道；成员非 admin 必须得到 `@zMaliu` 批准且 CI 通过。
- **个人仓库限制**：GitHub 个人仓库不支持 users/teams push restrictions；保留成员 write 时，owner 批准后成员页面仍可能可点 Merge——流程上严禁成员自行合并。要系统级禁止：① 成员改 `read`，在各自 Fork 的 `gzh`/`cwm`（或临时分支）开发并向上游 `main` 提 PR；② 迁入 GitHub 组织并限制仅 `zMaliu` 可推送/合并 main。
- PR 规范：一个 PR 一个目标/模块；S≤半天、M 1–2天、L 3–5天（超 L 拆分）；目标≤400 行有效变更；PR 描述关联 Issue、功能 ID/验收编号、规模、风险/回滚、验证记录；`gzh`/`cwm` 长期保留，合并后同步 `origin/main` 再开发。
- 禁止提交无关 WIP、缓存、`.env`、密钥、个人材料；禁止向 `main` force push。

## 8. 计划、需求治理与 DoR/DoD（单人维护）

**闭环**：Issue → DoR → 迭代实现 → 测试/验收 → PR 门禁 → 更新台账/CHANGELOG → 合并 main → Release/部署 → 复盘。默认维护者一人（产品/开发/测试/发布），不强制角色分工。

| 事项 | 唯一事实源 |
|---|---|
| 产品规则/Qxx | `product/product-design.md` + `product/modules/*.md` |
| 任务/缺陷/决策 | GitHub Issues（feature/bug/decision 模板；Project/里程碑视图） |
| 功能验收/阶段快照 | `product/development-status.xlsx`（PR 合并前更新相关行；任务状态以 Issues 为准） |
| 接口/架构/协作/发布 | `docs/api-contract.md` / `docs/architecture.md` + ADR / 本文 / `docs/deployment.md` |
| 版本变化 | `VERSION`、Git tag/Release、`CHANGELOG.md` |

- **DoR**：Issue 写清背景/目标用户/场景、范围与非目标、可验证验收条件（验收编号如 `SM-Cxx`）、依赖 Qxx、涉及模块/迁移影响、规模。
- **DoD**：验收条件逐条有证据（测试名/命令/手工验收）；后端 ruff/black/mypy 零错误 + pytest 全通过 + 覆盖率≥59% + CI 真实 MySQL 集成；前端 eslint/prettier 零错误 + Node 测试 + 覆盖率 85%/75%/80%；架构/文档/治理检查通过；接口/Schema/前端 service/模块 README/契约/迁移（upgrade+downgrade）/ADR 同步；更新状态台账与 CHANGELOG；无敏感文件。
- **WIP/节奏**：每周一小迭代（周一计划、周五 10 分钟复盘）；同时最多 **1 个进行中 Issue + 1 个在审 PR**；阻塞>1天写原因/下一步/解除条件；两周未动退回 Backlog。
- **里程碑**：M0 工程基线（完成）；M1 治理与质量基线（已建立，持续执行）；M2 可发布 MVP 稳定版（三场景联动/可重复部署/发布）；M3 运营与持续改进（监控/SLO/反馈闭环）。
- **风险**：个人信息残留（私有原件 ignored + 历史清理 + CI 拦截）；单人 Bus Factor（文档/脚本化，计划第二可发布人）；需求膨胀/大 PR（WIP/DoR 拆分）；依赖漏洞（Dependabot/CodeQL 每周处理）；文档/台账漂移（DoD 强制更新+每周抽样 5 项）。
- **Qxx 决策**：以 `product/product-design.md` 附录 A 为准（Q06 周题 AI 边界、Q08/Q15 档案/隐私、Q10/Q20 知识卡、Q11/Q14 Lean/OCR/RAG 等）；进入对应迭代前由维护者确认并回写模块文档。

## 9. 质量门禁、度量与配置基线

- **度量（轻量）**：交付节奏（每周合入项）、需求交付周期、PR 评审响应（≤1 工作日记录）、CI 通过率（目标≥95%）、覆盖率趋势、变更失败/回退次数、缺陷重开率、文档/台账一致率（每周抽样 5 项=100%）；`python3 scripts/project-metrics.py` 只打印客观仓库快照（不写文件、不入库）；以 GitHub Actions/Security 实时结果为准。
- **配置基线**：main 保护与 required checks；`VERSION`+tag/Release（SemVer，发布后 tag 不可移动）；迁移以 `backend/migrations/README.md` 为准（当前 main 最新 `0004_supermath_learning_loop`）；依赖由 `requirements*.txt`/`package-lock.json` 锁定；`.env` 不入库、`.env.example` 同步；台账/文档/ADR 随 PR。
- **复盘**：周五运行度量并记录完成/阻塞/质量/风险/下周 Top3；发布后 24h 内按 deployment 手册记录；每月查依赖告警、备份恢复、文档一致率、Bus Factor。

## 10. 开发规范速查

### 后端
- 业务代码只放 `backend/app/modules/<module>/`，至少 `router.py、schemas.py、service.py、repository.py、README.md`，被其他模块读取时提供 `public.py` Protocol；`core` 不导入业务模块。
- 分层：Router（HTTP/鉴权/DTO）→ Service（规则/事务/public 调用）→ Repository（首参 `conn`、参数化 SQL、行映射/JSON 解码，不 commit/rollback，不访问 Flask g/request）；依赖构造函数注入，禁止模块级可写全局状态。
- Service 写用例用 `with self._db.transaction() as conn:` 并复用 `conn`；只读用 `connection()`；跨模块共同写入由发起方开事务并把 `conn` 传给被调 public 方法。
- Pydantic 请求/响应 DTO + `ok(ResponseModel(**data).dict())`；成功 `{code:0,data:...}`；错误走统一异常（ValueError→400、ConflictError→409、AuthenticationError→401、AuthorizationError→403、ApiError 子类）；字段与 API JSON 保持 snake_case。
- 新增接口：归属模块→public Protocol（如需跨模块）→schemas→repository→service→router（`@auth_required`、`validated_json/json_object/ok`）→Container（如新依赖）→单测/HTTP 契约/MySQL 集成测试→文档。
- 新增模块：建目录与 README/public→Container 导入实例化并注册蓝图→Alembic revision→架构测试/单测/集成→更新 architecture/api-contract/CHANGELOG；不提前预留未使用接口。
- 数据库：Alembic revision 必须含 upgrade/downgrade；不改已发布 revision；新列给默认值/分步迁移；新增迁移更新 `backend/migrations/README.md`；CI 用真实 MySQL 从空库迁移+集成测试。
- 架构硬约束：跨模块只 import `public`；SQL 只访问自有表（`test_architecture.py` 的 `OWNED_TABLES`）；public 依赖图无环；无 `configure_*` setter；只读聚合放 `app/read_models/`（只依赖 public、无 SQL）；AI Prompt/JSON 归一化只在 `supermath_ai/tasks.py`。

### 前端
- `core/`：配置/常量/请求/会话/页面守卫；`services/`：每后端模块一文件只封装 API；`presenters/`：展示模型；`utils/`：纯工具；`pages/`：只做状态/事件/调用 service/session/guard。
- 页面禁止直接 `wx.request/wx.uploadFile`、硬编码 `/api/` URL、读写 `loginUser/authToken`；角色/频道/路由/存储键走 `core/constants.js`；登录/注册/资料/退出只经 `session.activate/updateUser/clear`。
- JS 用 CommonJS + ES2022，Prettier（120 列/双引号/分号），ESLint 零错误；请求错误统一 `message/statusCode/code`；401 由 `core/request.js` 单次清理并跳登录。
- 新页面四件套在 `app.json` 注册、路径常量子集同步到 `ROUTES`，调用对应 `services/<domain>.js`；新增字段同步 service/测试/presenter；微信开发者工具只导入 `frontend/miniprogram`。

## 11. 发布与运维要点（详细手册见 docs/deployment.md）

- **发布前 Go/No-Go**：required checks 全绿、覆盖率达标、验收证据齐、迁移 upgrade+downgrade 审阅、接口/前端/.env.example/文档/台账/CHANGELOG 同步、回滚点+数据库备份确认。
- **版本**：SemVer `VERSION` + tag `vX.Y.Z` + GitHub Release 一致；发布后 tag 不可移动；流程：备份 MySQL → 迁移确认 → 部署 tag → `/health/live` `/health/ready` → 冒烟验证 → 记录。
- **回滚**：核心接口 5xx/登录权限不可用/迁移异常/数据损坏风险立即止损；代码切回上一稳定 tag/镜像（不改写 main 历史），DB 优先 Alembic downgrade（已审阅）或备份恢复并校验关键表。
- **备份/演练**：生产每日 MySQL 逻辑备份+uploads 增量备份（异盘/对象存储，保留≥7日+4周）；发布前额外备份；每季度至少一次恢复演练（首次上线前必须一次）；试点目标 RPO≤24h、RTO≤4h。
- **监控/应急**：日志含 request_id、禁止打印 Token/Key/密码/完整手机号；告警覆盖 readiness 失败、5xx、DB/磁盘、备份失败、依赖高危；SLO 试点可用性≥99%、核心读 P95≤1s；故障按「发现→止损→定位→回滚/恢复→验证→24h 复盘」执行。

## 12. 隐私与 PII 分级（P0）

- 含姓名/学号/电话/邮箱/证件号/学院班级/指导教师/成员名单或办公文档个人元数据的材料**只放 ignored `product/reference/private/`**，不得入库/公开/链接；公开仅脱敏 `product/reference/presentation/media/` 与说明（见 `product/reference/README.md`）。
- 敏感原件已于 2026-12-27 从 main/gzh/cwm Git 历史清理；**旧克隆必须重新 clone 或重置到新 origin 分支**；GitHub 缓存旧 SHA 如仍可访问，彻底清除需向 GitHub Support 申请清理历史对象。
- `scripts/check-governance.py` 在 CI 拦截被跟踪敏感原件/运行缓存；`.env`、`private/`、上传目录均被 `.gitignore` 忽略；不确定材料默认放 `private/`。

## 13. 后续协作要求与变更记录

- 新增/修订/废止协作要求直接改本文（CONTRIBUTING.md），随 PR 合入 `main`；涉及 GitHub 设置/分支/权限时同步记录实际状态；与 GitHub Settings 不一致时以实际状态为准并说明。

| 日期 | 变更 | 说明 |
|---|---|---|
| 2026-12-27 | 初版协作规范；新增 gzh/cwm 分支；PR 审核后由 zMaliu 合并 main | zMaliu |
| 2026-12-27 | 仓库转 public；main 启用 branch protection（1 approval + Code Owner + 2 required checks + 禁强推/删除 + 对话解决）；修复 CI Python/mypy 验证通过 | zMaliu |
| 2026-12-27 | 取消成员与分支绑定：gzh/cwm 为成员自主选择的共享分支 | zMaliu |
| 2026-12-27 | 建立治理/质量/发布/度量基线；私有材料迁入 ignored private/ 并清理公开历史；补充 LICENSE/SECURITY/Dependabot/CodeQL/Issue 模板 | zMaliu |
| 2026-12-27 | 文档瘦身：README 作为入口；项目计划/质量门禁/度量/协作/开发规范全部整合到本文件；发布运维细节归并 docs/deployment.md；删除重复索引与自动快照；开发状态表精简并增加分工周计划 | zMaliu |
