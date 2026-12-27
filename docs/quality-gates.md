# 质量保证与量化门禁

> 适用：`zMaliu/DeltaScope` 单人维护默认；所有合并到 `main` 的变更（含维护者自己的 PR）都必须满足本文件门槛。CI 为强制执行入口；本地用对应命令预检。

## 1. 强制质量门禁（CI required checks）

`main` 分支保护要求以下两个 GitHub Actions check 全绿且分支为最新 `main`：

| Required check | 包含的门禁 | 量化门槛 |
|---|---|---|
| `Backend checks & MySQL integration` | Ruff、Black、mypy、pytest + 真实 MySQL 迁移/业务集成 | lint/format/type 零错误；后端**行覆盖率 ≥ 59%**（当前 Python 3.9 本地基线约 59.77%，CI Python 3.11 约 60%；只允许持平或提升）；0 failed tests |
| `Mini program lint, format & unit tests` | ESLint、Prettier、Node 测试+覆盖率、文档链接/表格检查、治理检查 | ESLint/Prettier 零错误；Node 测试全部通过；前端**行覆盖率 ≥ 85%、分支 ≥ 75%、函数 ≥ 80%**；文档检查与治理检查通过 |

## 2. 后端门禁明细

```bash
cd backend
/path/to/venv/bin/ruff check app tests manage.py migrations        # 静态风格/未使用变量等，0 error
/path/to/venv/bin/black --check app tests manage.py migrations    # 格式，0 diff
/path/to/venv/bin/mypy app                                         # 类型检查 0 error（Python 3.11 目标）
/path/to/venv/bin/python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
```

- 覆盖率由 `pytest-cov` 统计 `app/` 行覆盖率；CI 与本地命令一致（`backend/pyproject.toml` 同步设置 `fail_under=59`，并额外执行 `coverage report --fail-under=59` 作为独立硬校验（避免仅输出 FAIL 文案但进程退出码为 0））；
- 真实 MySQL 集成测试通过 `RUN_DB_TESTS=1` 在 CI MySQL service 执行；本地无 DB 的 skipped 不能算通过；
- 架构约束由 `backend/tests/test_architecture.py` 自动检查：public Protocol 导入、SQL 表所有权、无环 public 依赖图、禁止 `configure_*` setter、read_models 无 SQL；
- 覆盖率下调或门禁放宽必须在 PR 说明原因并获得 Code Owner 审核，禁止在功能 PR 中顺手降低门槛。

## 3. 前端与文档门禁明细

```bash
npm ci
npm run lint:frontend                 # ESLint 0 error
npm run format:frontend:check         # Prettier 0 diff
npm run test:frontend:coverage        # Node 测试 + 覆盖率门槛（行 85 / 分支 75 / 函数 80）
npm run check:docs                    # Markdown 本地链接/表格检查
npm run check:governance              # 治理文件/敏感文件跟踪检查
```

- 前端覆盖率当前包含测试/工具/服务/架构/展示层；页面级真机回归仍需按 `docs/testing.md` 清单人工验收；
- 涉及 UI 的 PR 必须在 PR 验证记录中附微信开发者工具/真机验收结论（截图或步骤）。

## 4. 供应链与安全门禁

- **Dependabot**：`.github/dependabot.yml` 每周检查 `backend` pip、根目录 npm、GitHub Actions；高危漏洞优先开 Issue 并在下一迭代修复；
- **CodeQL**：`.github/workflows/codeql.yml` 在 PR / push main / 每周定时扫描 Python + JavaScript/TypeScript，发现高危/严重问题按安全 Issue 处理；
- **Secret scanning / push protection**：公开仓库启用 GitHub 原生能力；不得提交真实 `.env`、API Key、Token；
- **PII 治理**：含个人信息的原始文档仅允许放 ignored 的 `product/reference/private/`；`scripts/check-governance.py` 在 CI 中拦截被跟踪的敏感原件；
- 依赖审计（本地/迭代前）：`pip-audit -r backend/requirements.txt`（或 `pip-audit -r backend/requirements-dev.txt`）与 `npm audit --omit=dev --audit-level=high`；高危未经处理的项必须登记风险并说明。

## 5. 质量度量与复盘

| 指标 | 目标/口径 | 采集频率 |
|---|---|---|
| 后端行覆盖率 | ≥59%，逐步提升；当前 Python 3.9 基线 59.77% | 每次 CI |
| 前端行/分支/函数覆盖率 | ≥85% / ≥75% / ≥80% | 每次 CI |
| 测试失败数 | 0 failed；skipped 不计入通过 | 每次 CI |
| 静态检查错误 | ruff / black / mypy / eslint / prettier 均 0 | 每次 PR |
| 架构越界 | 0（架构测试失败即阻断） | 每次 PR |
| 高危依赖/安全告警 | 0 未处理；修复时限 ≤ 下一迭代 | 每周 Dependabot/CodeQL 复盘 |
| PR 返工/缺陷回退 | 记录在 Issue/复盘；同一缺陷重复出现需补回归测试 | 每迭代 |

未满足任一 required checks 不得合并；如因紧急故障需管理员维护，必须在 `main` 提交说明并在 24 小时内补 PR/验证记录与复盘。
