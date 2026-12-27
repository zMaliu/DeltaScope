# 观微元 DeltaScope

> 面向高校数学学习场景的微信小程序：**SuperMath AI** 连接周题精练、智库共研、交互研习，学习档案与个人错题库贯穿学习闭环。当前基线：`v0.1.0`。
> 已实现三场景核心功能、AI Provider 双通道与错题/知识卡/研习流程；**Lean、OCR 未实现**，AI 输出为 `AI_GENERATED`；staging、自动备份与监控告警仍属发布手册待落地项。

## 快速开始

```bash
# 推荐 Docker（自动迁移 + 创建管理员）
cp backend/.env.example backend/.env && docker compose up -d --build
# 健康检查：http://127.0.0.1:5051/health/live · /health/ready

# 手动后端（推荐 Python 3.11；MySQL 8.0+）
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
set -a; source .env; set +a        # 应用不自动读取 .env，必须导出环境变量
python manage.py setup && python main.py
# 前端：微信开发者工具导入 frontend/miniprogram；默认后端见 core/config.js
```

## 阅读路线（按角色）

| 角色 | 从这里开始 |
|---|---|
| 新成员 / 所有开发者 | **[CONTRIBUTING.md](CONTRIBUTING.md)** —— 唯一参与开发手册（环境、规范、质量门禁、分支/PR、计划、发布/隐私要点） |
| 管理者 / 复盘 | 本页「当前状态」+ [CONTRIBUTING.md](CONTRIBUTING.md) 的「计划与交付」「质量门禁」；任务以 GitHub Issues 为准 |
| 后端 / 架构 | [docs/architecture.md](docs/architecture.md) → [docs/api-contract.md](docs/api-contract.md) → `backend/app/modules/<模块>/README.md` |
| 前端 | [frontend/README.md](frontend/README.md) → [frontend/miniprogram/README.md](frontend/miniprogram/README.md) |
| 产品 / 设计 | [product/product-design.md](product/product-design.md) → [product/modules/README.md](product/modules/README.md) |
| 测试 / 发布 / 运维 | [docs/testing.md](docs/testing.md) · [docs/deployment.md](docs/deployment.md) |
| 数据库 / 变更 / 决策 | [database/README.md](database/README.md) · [CHANGELOG.md](CHANGELOG.md) · [docs/adr/README.md](docs/adr/README.md) |

## 当前状态（管理者 1 分钟版）

- **已完成**：三场景联动、个人错题库、知识卡确认、AI Provider 双通道/加密/连接测试、8 模块边界与架构测试、CI（真实 MySQL + 覆盖率 + Dependabot + CodeQL + PII 检查）、`v0.1.0` Release。
- **当前阶段**：进入 **M2 可发布 MVP 稳定版**；zyk、gzh（业务开发）与 cwm（Agent 开发）的下一周分工与工作内容见 [product/development-status.xlsx](product/development-status.xlsx)「工作分工」页。
- **关键规则**：成员自主选择 `gzh`/`cwm`；`main` 需 PR + Code Owner 审核 + required checks；单人维护下管理员维护通道与成员自合并限制见 CONTRIBUTING 第 4 节。
- **风险/待确认**：单人维护（Bus Factor=1）；Qxx 产品口径、staging、自动备份、监控告警与恢复演练待落地。

## 常用验证

```bash
# 仓库根（Node 22）：前端、文档、治理/PII
npm ci && npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage && npm run check:docs && npm run check:governance
# 后端（backend/）
ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
```

## 目录速查

- `product/`：产品规则（`product-design.md`）、模块设计、开发状态表、原始材料分级说明
- `backend/`：Flask 模块化单体（`app/core`、`app/modules`、`migrations`、`tests`）；`frontend/`：微信小程序与 Node 测试
- `docs/`：架构、接口契约、测试、部署运维、ADR（按需查阅；发布细节看 `docs/deployment.md`）
- `database/`、`scripts/`、`.github/`：迁移说明、文档/治理/度量脚本、CI/Issue/PR 模板
