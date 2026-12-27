# 项目度量与配置管理

> 单人维护默认：以轻量、可自动采集的指标为主，不做形式化的多人绩效/燃尽图。基线快照由 `python3 scripts/project-metrics.py` 从 Git/仓库/CI 采集；本文件解释口径与目标。

## 1. 指标口径

| 指标 | 定义/采集方式 | 当前目标 |
|---|---|---|
| 交付节奏 | 每周合入 `main` 的 Issue/PR 数；小步提交，WIP ≤ 1 | 每周 1–3 个可验收交付或等量维护 |
| 需求交付周期 | Issue 进入迭代 → 合并 `main` 的天数 | 小需求 ≤ 2 天；L 拆分后排期 |
| PR 评审响应 | 提交 PR → Code Owner 审核/合并（单人自审记录） | ≤ 1 个工作日 |
| 质量门禁通过率 | CI required checks 通过次数 / 运行次数 | ≥ 95%；红灯优先修复 |
| 测试覆盖率 | 后端行覆盖率≥60%；前端行/分支/函数≥85%/75%/80% | 只升不降（放宽需 PR 说明） |
| 变更失败率 | 合并后在发布/回归中回退或热修的变更数 / 总发布数 | 追踪趋势；每次失败产出复盘 Issue |
| 缺陷重开率 | 关闭后 14 天内重开的缺陷数 / 关闭缺陷数 | ≤ 10% |
| 平均恢复时间 MTTR | 发布/线上故障发生 → 恢复服务耗时（当前单机演示阶段从简） | 记录并下降；演练记录在发布手册 |
| 文档一致率 | 每周复盘抽样 5 项：Excel/CHANGELOG/接口契约/迁移/README 与实现一致比例 | 100% |

## 2. 配置基线与变更管理

| 配置项 | 基线/规则 | 变更控制 |
|---|---|---|
| `main` 分支 | 稳定可发布；保护规则要求 PR + Code Owner + required checks；当前 tag/Release 见 GitHub Releases | 仅维护者合并；强制推送/删除禁止；紧急维护需记录并补验证 |
| 版本号 | `VERSION` + Git tag `vX.Y.Z`；发布说明进 CHANGELOG/GitHub Release | 遵循 `release-and-operations.md`；发布后禁止移动 tag |
| 数据库迁移 | Alembic `backend/migrations/versions/`，当前 head 以 `backend/migrations/README.md` 为准（当前 `main` 为 `0004_supermath_learning_loop`；未合并的本地迁移不得写入说明） | 只新增迁移，不修改已发布迁移；必须含 upgrade/downgrade；CI 真 MySQL 执行 |
| 接口契约 | `docs/api-contract.md` + 前后端 service/DTO | 接口字段/错误码变化同 PR 更新契约与测试 |
| 环境变量 | `backend/.env.example` 为模板；真实密钥只在本地/部署环境，不入库；`.gitignore` 忽略 `.env` 与私有参考材料 | 新变量同步 `.env.example`、部署手册、`docs/development-guide.md` |
| 依赖版本 | `backend/requirements*.txt`、`package-lock.json` 锁定；Dependabot 每周检查 | 升级走 PR+CI；安全高危优先 |
| 状态台账 | `product/development-status.xlsx`（v1.1 起） | 每个 PR 合并前更新相关行；每周复盘核对 |
| 文档与 ADR | `docs/` + 各模块 README + `docs/adr/` | 改边界/契约/表/流程必须同 PR 同步；`check:docs` 与 `check:governance` 守护 |

## 3. 复盘节奏（单人可执行）

- **每周五 10 分钟**：运行 `python3 scripts/project-metrics.py`，记录交付/质量/风险/下周 Top3；更新 `docs/project-plan.md` 风险登记与状态；
- **每次发布后 24 小时内**：按 `docs/release-and-operations.md` 记录版本、迁移、回滚点、验证结果与异常；
- **每月一次**：检查依赖安全告警、文档/台账一致率、测试覆盖趋势、Bus Factor（至少能独立发布/回滚的第二人计划）；
- **指标不造假**：没有数据的项标注“未采集/不适用（当前阶段）”，不把未验证写成通过。

## 4. 自动采集

```bash
python3 scripts/project-metrics.py        # 输出当前仓库的客观指标（Markdown）并写入 docs/project-metrics-snapshot.md
```

采集项：提交数/作者数/首末提交日期、当前 main SHA、分支与 tag 数、跟踪文件数、Markdown 文档数、后端测试文件数、前端测试文件数、Excel 台账更新时间/行数（openpyxl 可用时）、治理检查结果。快照随迭代提交，作为趋势基线。
