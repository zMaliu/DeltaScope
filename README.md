# 观微元 DeltaScope

> 面向高校数学学习场景的微信小程序：**SuperMath AI 智能中枢**连接周题精练、智库共研、交互研习，学习档案与个人错题库贯穿“练习—交流—理解—诊断—再练”。当前版本基线 `v0.1.0`。

## 30 秒开始

```bash
# 方式 A：Docker（推荐初次体验；自动迁移 + 创建管理员）
cp backend/.env.example backend/.env   # 按需填写；不要提交真实 Key
docker compose up -d --build
# 健康检查：http://127.0.0.1:5051/health/live · /health/ready

# 方式 B：手动启动后端（推荐 Python 3.11；Python 3.9+ 可用；MySQL 8.0+）
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
# 编辑 .env 后，应用不会自动读取它，必须在当前 shell 导出：
set -a; source .env; set +a
python manage.py setup && python main.py
# 前端：用微信开发者工具导入 frontend/miniprogram（默认后端见 core/config.js）
```

## 先读什么（按角色，只读需要的）

| 你是 | 从这里开始 | 说明 |
|---|---|---|
| 新成员 / 所有开发者 | [CONTRIBUTING.md](CONTRIBUTING.md) | **唯一开发入口**：环境、验证命令、提交 PR 的快速流程 |
| 需要协作/质量/交付规则 | [docs/collaboration.md](docs/collaboration.md) | **唯一协作与交付规范**：分支权限、DoR/DoD、质量门禁、里程碑/风险、隐私、后续协作要求都放这里 |
| 管理者 / 复盘 | 本页「当前状态」+ [docs/collaboration.md](docs/collaboration.md) | 里程碑、WIP、质量门槛、风险、交付节奏；任务以 GitHub Issues 为准 |
| 后端开发 | [docs/architecture.md](docs/architecture.md) → [docs/api-contract.md](docs/api-contract.md) | 模块 public 边界、SQL 所有权、AI 类型化任务；再按需看 `backend/app/modules/<模块>/README.md` |
| 前端开发 | [frontend/README.md](frontend/README.md) → [frontend/miniprogram/README.md](frontend/miniprogram/README.md) | 页面/service 地图、微信开发者工具导入与联调 |
| 产品 / 设计 | [product/product-design.md](product/product-design.md) → [product/modules/README.md](product/modules/README.md) | 产品规则总纲与 8 个模块工作稿（按任务查阅，不必一次读完） |
| 测试 / 发布 / 运维 | [docs/testing.md](docs/testing.md) · [docs/deployment.md](docs/deployment.md) | 测试策略；部署、发布检查单、回滚、备份、运维手册 |
| 数据库 / 迁移 | [database/README.md](database/README.md) · [backend/migrations/README.md](backend/migrations/README.md) | 表归属与 Alembic 迁移规范 |
| 变更历史 / 决策 | [CHANGELOG.md](CHANGELOG.md) · [docs/adr/README.md](docs/adr/README.md) | 版本变化与架构决策记录 |

## 一条命令验证（详细见 CONTRIBUTING）

```bash
# 前端/文档/治理（仓库根，Node.js 22）
npm ci && npm run lint:frontend && npm run format:frontend:check
npm run test:frontend:coverage && npm run check:docs && npm run check:governance
# 后端
cd backend && ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
# 可选度量快照（只打印，不写文件）：python3 scripts/project-metrics.py
```

## 当前状态（管理者 1 分钟版）

- **已实现**：身份/资料权限、周题精练（图片/文字作答、教师批改、AI 提示/复盘）、智库共研（帖子/回复、AI 知识卡草稿与作者确认）、交互研习（三阶段引导/提示分级/证据/总结）、学习档案与个人错题库、AI Provider 用户/官方双通道（加密存储/测试连接/聊天）、8 个模块的架构边界与 SQL 所有权测试。
- **未实现/边界**：Lean 形式化验证、图片 OCR 未接入；AI 输出固定 `AI_GENERATED`；staging、自动备份、监控告警、恢复演练目前是发布手册中的落地项，尚未完成实际演练。
- **工程基线**：`main` 受保护（PR + Code Owner + 2 项 required checks），CI 含真实 MySQL 集成、后端覆盖率≥59%、前端覆盖率≥85%/75%/80%、Dependabot、CodeQL、PII/治理检查；版本见 [VERSION](VERSION) 与 [GitHub Releases](https://github.com/zMaliu/DeltaScope/releases)。
- **当前阶段**：M1 治理与质量基线已建立（`v0.1.0`）；下一阶段 M2 可发布 MVP 稳定版。具体任务/优先级以 GitHub Issues 和 `docs/collaboration.md` 的里程碑为准。
- **已知限制**：单人维护（Bus Factor=1）；成员可自主选择 `gzh`/`cwm` 分支；主分支合入需审核（管理员维护通道与成员自行合并限制见协作规范）；开发状态 Excel 是阶段性功能台账，任务状态以 Issues 为准。

## 目录速查

```text
product/     产品规则、模块设计、状态台账（product-design.md 为产品规则总源）
backend/     Flask 模块化单体：app/core、app/modules/<8 模块>、migrations、tests
frontend/    微信小程序（miniprogram/）+ Node 测试（tests/）
docs/        架构、接口契约、协作/质量、开发/测试、部署运维、ADR（按需查阅）
database/    数据库说明与迁移入口；scripts/ 文档/治理/PII/度量脚本
.github/     CI、CodeQL、Dependabot、CODEOWNERS、Issue/PR 模板
```

## 文档原则

1. **入口唯一**：新人只读 `README.md` → `CONTRIBUTING.md`；规则冲突时，以 `docs/collaboration.md`（协作/质量）、`docs/architecture.md`（架构）、`docs/api-contract.md`（接口）、`docs/deployment.md`（发布运维）为准。
2. **按需阅读**：产品模块、ADR、模块 README、历史说明是参考库，不要求一次读完；具体任务由 Issue + 验收条件驱动。
3. **不重复维护**：命令只在 CONTRIBUTING 维护；规则只在协作规范维护；长期产品规则在 `product-design.md`/模块文档，逐次变更记录在 CHANGELOG/Release。
