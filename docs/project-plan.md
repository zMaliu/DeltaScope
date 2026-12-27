# 项目计划与需求治理（单人维护版）

> 适用：`zMaliu/DeltaScope`。默认 **一个人维护（产品、开发、测试、发布均由维护者承担）**，不强制角色分工；需要外部协作时只按 `docs/collaboration.md` 的分支/PR 规则参与。
> 配套：需求总源 [product/product-design.md](../product/product-design.md) · 模块规则 [product/modules/README.md](../product/modules/README.md) · 状态台账 [product/development-status.xlsx](../product/development-status.xlsx) · 质量门禁 [quality-gates.md](quality-gates.md) · 发布运维 [release-and-operations.md](release-and-operations.md)

## 1. 单一事实源与边界

| 事项 | 唯一事实源 | 更新触发 |
|---|---|---|
| 产品规则 / 非目标 / 待确认 Qxx | `product/product-design.md` + `product/modules/*.md` | 规则变更、Qxx 决策后 |
| 功能清单 / 状态 / 迭代阶段 | `product/development-status.xlsx`（`FeatureStatus`） | 每个 PR 合并前必须更新对应行；状态以代码+测试为准 |
| 接口契约 | `docs/api-contract.md` | 接口/Schema 变更时同步 |
| 架构与依赖规则 | `docs/architecture.md` + 架构测试 | 模块边界/依赖/数据所有权变化时 |
| 计划、迭代、风险、决策 | 本文件 | 每周复盘、范围变化、风险触发时 |
| 质量门槛 | `docs/quality-gates.md` + CI 配置 | 门槛调整需在 PR 说明理由 |
| 发布/回滚/运维 | `docs/release-and-operations.md` | 每次发布前检查并在发布后更新记录 |

## 2. 需求全生命周期闭环

```text
想法/问题 → Issue（模板）→ 需求澄清（DoR）→ 排期进入迭代
  → 功能 ID / 验收编号（模块文档）→ 分支实现（可附 Issue）→ 测试与验收证据
  → PR 自检 + CI 质量门禁 → 更新 Excel 状态 → 合并 main → Release/部署 → 复盘与指标更新
```

1. **收集**：任何新需求/缺陷/决策先在 GitHub Issue 建单（模板：需求、缺陷、决策）；临时想法只进 Backlog，不直接改 `main`。
2. **澄清（Definition of Ready）**：目标用户/场景、范围与非目标、可验证验收条件、依赖/待确认 Qxx、预估规模（S/M/L）、涉及模块与迁移影响明确后，才进入“当前迭代”。
3. **编号与追踪**：需求归入 8 个模块之一，分配/复用功能 ID（如 `SM-* / WP-*`）；验收标准写入模块文档并有编号（如 `SM-Cxx / SM-Txx`）。PR 描述必须填写关联 Issue 与验收编号。
4. **实现**：一个 PR 只做一个目标；小步提交；遵守架构 public API/表所有权/AI 任务契约；跨模块变更先更新接口契约与模块文档。
5. **验收（Definition of Done）**：见第 3 节；未满足 DoD 不得合并到 `main`。
6. **状态回写**：合并前在同一 PR 更新 `development-status.xlsx` 对应功能行（状态/后端/前端/最近更新/备注），并在 `CHANGELOG.md` 记录用户可见变化；禁止代码已完成但台账仍为旧状态。
7. **发布与复盘**：按 `release-and-operations.md` 发布；发布后 24 小时内完成自检复盘（指标、缺陷、回滚、文档/台账是否一致），行动项进 Issue。

## 3. Definition of Ready / Definition of Done

### DoR（进入迭代前）
- [ ] Issue 已填写背景/目标用户/场景与期望结果；
- [ ] 范围与非目标明确，验收条件可执行/可测试；
- [ ] 依赖的 Qxx 决策已确认，或明确标为阻塞并说明解除条件；
- [ ] 涉及模块、数据迁移、接口/前端页面影响已识别；
- [ ] 规模估算 S（≤半天）/ M（1–2天）/ L（3–5天，需拆分）；超过 L 必须拆成多个 Issue。

### DoD（合并前）
- [ ] 验收条件逐条有对应实现与验证证据（测试名/命令输出/手工验收记录）；
- [ ] 后端 `ruff`、`black --check`、`mypy`、`pytest --cov` 通过且覆盖率达到门槛；
- [ ] 前端 `eslint`、`prettier --check`、`node --test`（含覆盖率门槛）、文档与治理检查通过；
- [ ] 架构测试通过：public 接口、SQL 表所有权、无环依赖、read_models 无 SQL；
- [ ] 接口/Schema/前端 service/模块 README/接口契约同步；数据库变更有 Alembic upgrade+downgrade；
- [ ] `development-status.xlsx` 对应行更新，`CHANGELOG.md` 已更新（用户可见变化）；
- [ ] PR 自检清单完整，关联 Issue/验收编号/风险与回滚说明；
- [ ] 无未处理的个人信息、真实密钥、运行缓存或无关本地 WIP。

## 4. 迭代计划与 WIP 限制（单人适配）

单人维护不划分角色，但必须限制并行 WIP，保证“可验证的小批量交付”：

| 项 | 约定 |
|---|---|
| 迭代节奏 | 每周一个小迭代（周一计划、周五复盘）；发布按 `release-and-operations.md` 触发 |
| 当前迭代 WIP | 同时最多 **1 个进行中 Issue + 1 个在审 PR**；其余仅放 Backlog/阻塞，不并行开分支 |
| 分支 | `main` 稳定；成员可自主选 `gzh`/`cwm`；维护者小修可直接提交 `main` 或走 PR |
| PR 大小 | 目标 ≤ 400 行有效变更（不含生成物/文档迁移）；超过需说明并拆分 |
| 阻塞 | 超过 1 天未推进 → 记录阻塞原因、下一步和解除条件；连续两周未动的需求退回 Backlog |

### 当前阶段路线（里程碑）

| 里程碑 | 目标 | 验收出口 | 状态 |
|---|---|---|---|
| M0 工程基线 | 架构解耦、CI、分支保护、协作规范 | `main` 保护生效、CI 两 job 通过、协作规范合入 | 已完成（2026-12-27） |
| M1 治理与质量闭环 | 计划/需求治理、质量量化门禁、发布运维、P0 隐私修复、度量快照 | 本文件/质量门禁/发布手册/License/Security/Issue 模板生效；敏感原件已忽略且历史清理；覆盖率与安全扫描门禁生效 | 进行中 |
| M2 可发布 MVP 稳定版 | 认证、周题核心链路、AI Provider、三场景联动在可重复部署环境通过验收；发布 `v0.1.0` | 发布检查单全绿、staging 部署、回滚演练、已知风险清单 | 待排期（以 Backlog/Issue 为准） |
| M3 运营与持续改进 | 监控告警、SLO、定量复盘、用户反馈闭环 | 每迭代指标复盘、事故复盘有记录、关键 SLO 达标 | 待排期 |

> 路线表只维护阶段目标与出口；具体可执行任务以 GitHub Issues/Project 为准，不在多处复制任务列表。

## 5. 决策与风险登记（单人默认：决策人=维护者 zMaliu）

### 待确认产品决策（来自总纲附录 A）

| 决策 ID | 需确认问题 | 影响范围 | 状态/阻塞条件 | 决策时限 |
|---|---|---|---|---|
| Q06 | 周题截止前 AI 介入边界 | weekly_practice / supermath_ai / 验收 | 待确认；阻塞 SM-T07 | 进入对应迭代前 |
| Q08/Q15 | 学习档案与记忆回写范围/隐私 | learning_archive / interactive_study | 待确认；阻塞 SM-12 | 进入 M2 前 |
| Q10/Q20 | 知识卡责任与反馈复核 | knowledge_commons / supermath_ai | 待确认；阻塞 SM-T09/知识卡发布规则 | 进入对应迭代前 |
| Q11/Q14 | Lean 范围、OCR/RAG/多模态边界与数据合规 | supermath_ai 工具链/质量指标 | 待确认；阻塞 SM-T02/SM-10 | 进入 M2 前 |

> 其余 Qxx 以 `product/product-design.md` 附录 A 为准；更新决策后在对应行写入结论/日期，并同步模块文档。

### 风险登记（Top）

| 风险 | 概率/影响 | 触发信号 | 缓解/应急 | 负责人 |
|---|---|---|---|---|
| 公众仓库残留个人信息（原件/历史） | 高/高 | 敏感文件被跟踪、历史可检索 | 敏感原件移动至 ignored `product/reference/private/`；清理 Git 历史；CI 治理检查拦截；`SECURITY.md` 接收报告 | zMaliu |
| 单人 Bus Factor / 维护中断 | 中/高 | 只有一人能发布/处理故障 | 文档、发布手册、脚本化检查；优先补第二位可发布协作者（临时可授权） | zMaliu |
| CI 检查长期红灯导致绕过 | 中/中 | required checks 失败或跳过 | 保护规则禁止绕过（除管理员维护）；修复优先于新功能；红灯不合并 | zMaliu |
| 需求膨胀/超大 PR | 中/中 | WIP>2、PR>400 行、跨多个模块 | WIP 限制、DoR 拆分、PR 范围检查 | zMaliu |
| 依赖/密钥/供应链漏洞 | 中/高 | Dependabot/CodeQL/Secret scanning 告警 | 每周处理高危；依赖升级走 PR+CI；不提交真实 `.env` | zMaliu |
| 文档/Excel 与实现漂移 | 高/中 | PR 未更新台账/接口契约 | PR 模板强制勾选；每周复盘抽样核对；状态以代码+测试为准 | zMaliu |

### 决策记录规则
- 架构类决策写 ADR（`docs/adr/`）；产品口径变化写回 `product/product-design.md` + 模块文档；
- 流程/权限/协作类变化写 `docs/collaboration.md` 变更记录；
- 每次迭代复盘记录：完成了什么/未完成原因/指标变化/下周 Top3/新风险。

## 6. 单周复盘模板（默认一人，10 分钟）

```markdown
### 迭代复盘 YYYY-MM-DD
- 本迭代完成（关联 Issue/PR）：
- 未完成及原因（范围/阻塞/估算偏差）：
- 质量门禁：CI 是否全绿；覆盖率；新增缺陷/事故；
- 指标：交付 Issue 数、PR 数量/平均评审时间（自审记录）、变更失败次数；
- 文档与配置一致性：Excel/CHANGELOG/接口契约/迁移/README 是否同步；
- 下周 Top3 + WIP 上限确认；
- 新风险/决策（写入上表）。
```
