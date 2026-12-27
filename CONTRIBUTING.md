# 参与开发手册（CONTRIBUTING）

> **唯一参与开发入口**：环境、开发规范、质量门禁、分支/PR、计划治理与发布/隐私要点均在这里；后续协作要求追加到本文末尾。
> 深入细节按需查阅：[架构](docs/architecture.md) · [接口契约](docs/api-contract.md) · [测试策略](docs/testing.md) · [部署运维](docs/deployment.md) · [产品总纲](product/product-design.md) · [后端 README](backend/README.md) · [前端 README](frontend/README.md)。

## 1. 环境与启动

- 后端：推荐 **Python 3.11**（3.9+ 可运行；CI/Docker 用 3.11），MySQL 8.0+；Node.js 22 用于前端工具链/文档检查。

```bash
# 后端（手动）
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
# 编辑 .env（不要提交）后导出变量；应用不自动读取 .env
set -a; source .env; set +a
python manage.py setup && python main.py    # 健康检查 /health/live、/health/ready
# 仓库根：前端工具链；微信开发者工具导入 frontend/miniprogram
npm ci
```

Docker 初次体验：根目录 `cp backend/.env.example backend/.env && docker compose up -d --build`。本地默认开发账号 `admin / admin12345`，教师认证码 `gdutmath`（仅开发默认值）。

## 2. 开发规则（要点）

- **先建 Issue 再动手**：feature / bug / decision 模板；关联验收编号与功能 ID；一个 PR 只做一个目标/模块，目标 ≤400 行有效变更。
- **模块边界**：跨模块只走 `public.py` Protocol；SQL 只访问本模块自有表；`read_models` 只做只读组合且无 SQL；依赖经 `Container` 构造注入，禁止 `configure_*`；AI Prompt/JSON 归一化只在 `supermath_ai/tasks.py`。
- **后端**：Router（鉴权/DTO）→ Service（规则/事务）→ Repository（只接收 `conn`、参数化 SQL、不 commit）；写操作用 `with self._db.transaction() as conn` 并复用连接；接口必须有 Pydantic 请求/响应 DTO 和统一 `{code,data}` 包。
- **数据库**：只通过 Alembic 新 revision 变更（必须含 upgrade + downgrade），不改已发布 revision；新表/字段同步 `database/README.md` 与 `backend/migrations/README.md`。
- **前端**：`pages → services/<domain>.js → core/request`；页面禁止直接 `wx.request/wx.uploadFile`、硬编码 `/api/`、读写 `loginUser/authToken`；新路由/角色/频道走 `core/constants.js`；`ROUTES` 与 `app.json` 同步。
- **详细编码规范**：后端见 `backend/README.md` / `backend/app/modules/README.md` / `app/core/README.md`；前端见 `frontend/README.md` / `frontend/miniprogram/README.md`。

## 3. 质量门禁（合并前必须全过）

| 门禁 | 要求 |
|---|---|
| 后端静态检查 | `ruff`、`black --check`、`mypy` 零错误 |
| 后端测试 | `pytest` 全通过；真实 MySQL 集成由 CI 执行；行覆盖率 **≥59%**（当前基线 59.77%，只升不降） |
| 前端测试 | Node tests 全通过；行/分支/函数覆盖率 **≥85% / 75% / 80%** |
| 文档与治理 | `check:docs`、`check:governance`（含 PII/敏感文件跟踪拦截）通过 |
| 安全与架构 | 架构测试（public/表所有权/无环/read_models）、CodeQL、Dependabot 每周巡检 |

```bash
cd backend && ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
# 仓库根
npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage && npm run check:docs && npm run check:governance
# 可选：查看当前仓库客观度量（仅打印，不写文件）
python3 scripts/project-metrics.py
```

## 4. 分支、提交与审核

- 分支：`main` 为稳定主分支；成员开发**自主选择** `gzh` 或 `cwm`（不绑定成员，可随时切换）。
- 提交流程：`git fetch origin` → `git checkout -b gzh origin/gzh`（或 `cwm`）→ `git merge origin/main` → 提交 → `git push origin gzh` → 在 GitHub 提 PR（**base=main**，compare=本次选择的分支）。
- **main 保护**：必须 PR + 至少 1 个 approval + `@zMaliu` Code Owner 审核 + 两个 required checks（`Backend checks & MySQL integration`、`Mini program lint, format & unit tests`）+ 对话解决；禁止 force push/删除 `main`。
- **权限现状**：成员 `write`（可推 `gzh`/`cwm`）；owner `zMaliu` 有管理员维护通道（`enforce_admins=false`），可维护/合并自己的提交；成员 PR 需 `@zMaliu` 批准。
- **成员不得自行合并 PR**：流程强制；个人仓库不支持限制 write 成员在批准后点击 Merge（要系统级禁止须改为成员只读 + Fork PR，或迁入组织仓库）。合并后保留 `gzh`/`cwm`，下次开发前同步 `origin/main`。
- 提交类型：`feat/fix/docs/refactor/test/chore/ci`（Conventional Commits）；PR 按模板填写关联 Issue、验收编号、风险/回滚与验证记录。
- **禁止提交**：真实 `.env`/Key/Token/密码、生产数据、上传文件、`product/reference/private/`、缓存与构建产物。

## 5. 计划与交付（默认单人维护）

- **闭环**：Issue → DoR → 实现 → 测试/验收 → PR 门禁 → 更新台账/CHANGELOG → 合并 `main` → Release → 复盘。
- **DoR**：目标/范围/非目标、可验证验收条件（模块文档编号如 `SM-Cxx`）、依赖 Qxx、涉及模块/迁移、规模估算明确。
- **DoD**：验收证据、全部门禁、架构约束、接口/Schema/前端 service/文档/迁移/ADR 同步、更新 [product/development-status.xlsx](product/development-status.xlsx) 对应功能行（如涉及）与 [CHANGELOG.md](CHANGELOG.md)。
- **WIP/节奏**：同时最多 **1 个进行中 Issue + 1 个在审 PR**；每周一小迭代（周一计划，周五 10 分钟复盘）；S ≤半天 / M 1–2天 / L 3–5天（超 L 拆分）；阻塞 >1天记录原因与解除条件。
- **阶段**：M1 治理与质量基线已建立（`v0.1.0`）→ **M2 可发布 MVP 稳定版（当前）**→ M3 运营与持续改进（监控/SLO/反馈）。
- **Qxx 待确认**：以 [product/product-design.md](product/product-design.md) 附录 A 为准（Q06/Q08/Q15/Q10/Q20/Q11/Q14 等）；进入对应迭代前由维护者确认并回写模块文档。
- **度量（轻量）**：交付节奏、需求交付周期、CI 通过率（≥95%）、覆盖率趋势、变更失败/回退、缺陷重开率、文档一致率（每周抽样 5 项）；每周五 `scripts/project-metrics.py` 查看客观快照。

## 6. 发布、运维与隐私

- **发布**：SemVer `VERSION` + tag `vX.Y.Z` + GitHub Release；发布前确认 CI 全绿、验收证据、迁移 upgrade/downgrade、接口/配置/文档/台账/CHANGELOG 同步与回滚点；流程：备份 MySQL → 迁移 → 部署 tag → `/health/live`、`/health/ready` → 冒烟验证 → 记录。详细手册见 [docs/deployment.md](docs/deployment.md)。
- **回滚**：核心故障立即止损；代码切回上一稳定 tag/镜像（不改写 main 历史）；DB 优先 Alembic downgrade 或发布前备份恢复并校验。备份/监控/告警/恢复演练/SLO/应急流程见 deployment 手册（当前 main 的 staging、自动备份、告警仍待实际落地）。
- **PII 隐私（P0）**：含姓名/学号/电话/邮箱/证件号/学院班级/指导教师/成员名单或办公文档个人元数据的材料**只放本地 ignored `product/reference/private/`**，不得入库/公开/链接；公开仅脱敏素材 `product/reference/presentation/media/`（见 [product/reference/README.md](product/reference/README.md)）。
- 敏感原件已从 `main`/`gzh`/`cwm` Git 历史清理；旧克隆需重新 clone 或重置到新 origin 分支；GitHub 缓存旧 SHA 如仍可访问，彻底清除需向 GitHub Support 申请；CI 的 `check:governance` 会拦截被跟踪敏感文件。

## 7. 后续协作要求与变更记录

后续新增/修订协作要求统一追加到本节（不再另开文件）；涉及 GitHub 设置/分支/权限时同步记录实际状态，以仓库 Settings 实际状态为准。

| 日期 | 变更 |
|---|---|
| 2026-12-27 | 初版协作规范；新增 `gzh`/`cwm`；PR 审核后由 zMaliu 合并 `main` |
| 2026-12-27 | 仓库转 public；`main` 启用分支保护（PR + Code Owner + 2 required checks + 对话解决 + 禁强推/删除）；CI Python/mypy 对齐 3.11 |
| 2026-12-27 | `gzh`/`cwm` 改为成员自主选择的共享分支，不绑定成员 |
| 2026-12-27 | 建立质量/发布/度量基线；私有材料迁入 ignored `product/reference/private/` 并清理历史；新增 LICENSE/SECURITY/Dependabot/CodeQL/Issue 模板 |
| 2026-12-27 | 文档精简：项目计划/质量门禁/协作/开发规范/发布要点统一整合为本手册；README 仅保留入口；台账精简并增加分工周计划 |
