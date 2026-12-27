# 协作与交付规范

> 仓库 `zMaliu/DeltaScope`（public）**协作/交付/质量/度量要求的唯一维护入口**；后续协作要求统一追加到本文。
> 新手先读 [CONTRIBUTING.md](../CONTRIBUTING.md) 完成环境与提交；发布/回滚/运维见 [docs/deployment.md](deployment.md)；长期产品规则见 [product-design.md](../product/product-design.md)。默认 **单人维护（维护者 zMaliu 兼顾产品/开发/测试/发布）**，不强制角色分工。

## 1. 分支、权限与审核

| 分支 | 用途 | 提交权 | 合并目标 |
|---|---|---|---|
| `main` | 稳定可发布主分支 | 成员禁止直接 push；仅维护者合并/维护 | — |
| `gzh` / `cwm` | 成员可选的长期开发/集成分支，**不绑定成员身份** | 所有 write 成员可按任务自主选择、随时切换 | 通过 PR 合入 `main` |

- `gzh`、`cwm` 只是两个可选的共享分支名称，不存在“某成员只能使用某分支”的规定；多人同用一分支时自行协调、避免覆盖。
- 当前协作者：`zMaliu`（admin）、`Jerry-Chen-sheep`（write）、`Research972`/`zyhzyh2007`（write 邀请待接受）。待接受邀请者需先接受才能推送。
- **main 服务端保护已生效**：必须 PR；`required_approving_review_count=1`；`require_code_owner_reviews=true`（`.github/CODEOWNERS` 指向 `@zMaliu`）；新提交撤销旧批准；必须解决所有对话；required checks 严格模式（分支须基于最新 main）；禁止 force push/删除。
- required checks：`Backend checks & MySQL integration`、`Mini program lint, format & unit tests`（GitHub Actions app id 15368）；另有 CodeQL/Dependabot 安全扫描。
- **管理员豁免**：`enforce_admins=false`，owner 维护提交可用管理员通道合并；成员非 admin 必须获得 `@zMaliu` Code Owner 批准且 CI 通过。
- **个人仓库限制**：GitHub 个人仓库不支持 users/teams push restrictions（API 422）。保留成员 write（可推 `gzh`/`cwm`）时，owner 批准+checks 通过后 UI 仍允许成员点击 Merge——流程上严禁成员自行合并。要系统级禁止，二选一：① 成员改 `read`，在各自 Fork 的 `gzh`/`cwm`（或临时分支）开发并向 `main` 提 PR；② 迁入 GitHub 组织并限制仅 `zMaliu` 可推送/合并 `main`。

## 2. 成员工作流与 PR

```bash
git clone https://github.com/zMaliu/DeltaScope.git && cd DeltaScope
git fetch origin && git checkout -b gzh origin/gzh   # 或 cwm，可自主选择
git merge origin/main                                 # 每次开发前同步主分支
git add <本次文件> && git commit -m "type(scope): 摘要"
git push origin gzh                                   # base=main, compare=本次选择的分支
```

1. 新需求/缺陷/决策先用仓库 Issue 模板建单（feature/bug/decision）；PR 关联 Issue、功能 ID/验收编号、规模、风险/回滚与验证记录。
2. 一个 PR 只解决一个目标/模块；S ≤半天、M 1–2 天、L 3–5 天（超 L 拆分）；目标 ≤400 行有效变更（不含生成物/文档迁移）。
3. 审核意见修改追加到同一分支/PR；只有 `zMaliu` 最终合并（Squash/merge 自选）；`gzh`/`cwm` 长期保留，合并后成员同步 `origin/main` 再开发。
4. 禁止把无关 WIP、缓存、`.env`、真实密钥、个人材料带入提交；禁止向 `main` force push。

## 3. 项目计划与需求治理（单人版）

**闭环**：Issue → DoR → 迭代实现 → 测试/验收 → PR 门禁 → 更新台账/CHANGELOG → 合并 `main` → Release/部署 → 复盘。

| 事项 | 唯一事实源 |
|---|---|
| 产品规则 / Qxx | `product/product-design.md` + `product/modules/*.md` |
| 任务/缺陷/决策 | GitHub Issues（Project/里程碑视图） |
| 功能验收/阶段快照 | `product/development-status.xlsx`（PR 合并前更新相关行；未同步项以 Issue/代码测试为准） |
| 接口契约 | `docs/api-contract.md` |
| 架构/数据所有权 | `docs/architecture.md` + ADR + 架构测试 |
| 协作/质量/度量/风险 | 本文件 |
| 发布/运维 | `docs/deployment.md` |
| 版本/变更 | `VERSION`、Git tag/Release、`CHANGELOG.md` |

### DoR（进入迭代前）
- Issue 写清背景/目标用户/场景、范围与非目标、可验证验收条件、依赖 Qxx、涉及模块/迁移影响、规模估算；验收编号对应模块文档（如 `SM-Cxx`）。

### DoD（合并前）
- 验收条件逐条有证据（测试名/命令输出/手工验收）；
- 后端 ruff/black/mypy 零错误；pytest 全通过 + 覆盖率≥59%；真实 MySQL 集成 CI 通过；
- 前端 eslint/prettier 零错误；Node tests 全通过 + 覆盖率行≥85%/分支≥75%/函数≥80%；
- 架构测试（public 导入、SQL 自有表、无环依赖、无 `configure_*`、read_models 无 SQL）通过；
- `check:docs`、`check:governance` 通过；无敏感/私有文件被跟踪；
- 接口/Schema/前端 service/模块 README/接口契约/迁移（upgrade+downgrade）/ADR 同 PR 同步；
- 更新 `development-status.xlsx` 对应行与 `CHANGELOG.md`；PR 自检完整。

### WIP 与节奏
- 每周一个小迭代（周一计划/周五 10 分钟复盘）；同时最多 **1 个进行中 Issue + 1 个在审 PR**；阻塞 >1 天记录原因/下一步/解除条件；两周未动退回 Backlog。

### 里程碑与风险
- **M0 工程基线**：已完成（架构解耦、CI、main 保护、协作规范）。
- **M1 治理与质量闭环**：已建立（v0.1.0：精简入口、质量门禁、发布手册、P0 隐私清理、度量脚本）；持续执行。
- **M2 可发布 MVP 稳定版**：认证、周题核心链路、AI Provider、三场景联动在可重复部署环境验收；发布后续版本。
- **M3 运营与持续改进**：监控告警、SLO、定量复盘、用户反馈闭环。

Top 风险：① 公众仓库个人信息残留→原件只放 ignored `private/`、历史已清理、CI 拦截；② 单人 Bus Factor→文档/脚本化、计划第二可发布人；③ 需求膨胀/超大 PR→WIP/DoR 拆分；④ 依赖漏洞→Dependabot/CodeQL 每周处理；⑤ 文档/台账漂移→DoD 强制更新+每周抽样。产品待确认 Qxx（Q06/Q08/Q15/Q10/Q20/Q11/Q14 等）以 `product/product-design.md` 附录 A 为准，进入对应迭代前由维护者决策并回写模块文档。

## 4. 质量门禁、度量与配置基线

- **质量门禁（CI 硬门禁，命令见 CONTRIBUTING）**：后端 ruff/black/mypy、pytest + 真实 MySQL 集成 + 行覆盖率≥59%（当前 Python3.9 基线 59.77%，只升不降）；前端 eslint/prettier/Node 测试 + 覆盖率 85%/75%/80%；文档/治理/PII 检查；Dependabot（pip/npm/Actions 每周）与 CodeQL（PR/push/每周）。
- **度量（轻量、自动采集）**：交付节奏（每周合入项）、需求交付周期、PR 评审响应（单人记录，目标≤1 工作日）、CI 通过率（目标≥95%）、覆盖率趋势、变更失败/回退次数、缺陷重开率、文档/台账一致率（每周抽样 5 项=100%）。`python3 scripts/project-metrics.py` 仅打印客观仓库快照（不写文件、不入库）；CI/Security 实时结果为准。
- **配置基线**：`main` 保护与 required checks；版本 `VERSION` + tag/Release（SemVer，发布后 tag 不可移动）；迁移以 `backend/migrations/README.md` 为准（当前 main 最新 `0004_supermath_learning_loop`）；依赖由 `backend/requirements*.txt`/`package-lock.json` 锁定；`.env` 不入库，`.env.example` 同步；状态台账/文档/ADR 变更随 PR。
- **复盘**：每周五运行度量脚本并记录完成/阻塞/质量/风险/下周 Top3；发布后 24h 内按 deployment 手册记录并复盘；每月检查依赖告警、备份恢复、文档一致率与 Bus Factor。

## 5. 隐私分级与 PII 治理（P0）

- 含姓名/学号/电话/邮箱/证件号/学院班级/指导教师/成员名单或办公文档个人元数据的材料只能放本地 ignored 的 `product/reference/private/`，不得入库/公开/在文档链接；公开保留仅脱敏素材 `product/reference/presentation/media/` 与说明，详见 [product/reference/README.md](../product/reference/README.md)。
- 敏感原件已从 `main`/`gzh`/`cwm` 的 Git 历史清理（2026-12-27 重写历史）；**旧克隆必须重新 clone 或重置到新 origin 分支**；GitHub 缓存旧 SHA 如仍可访问，彻底清除需向 GitHub Support 请求清理历史对象。
- `scripts/check-governance.py` 在 CI 拦截被跟踪敏感原件/运行缓存；`.env`、`private/`、上传目录等均被 `.gitignore` 忽略。新增材料不确定时默认放 `private/`。

## 6. 后续协作要求与变更记录

- 新增/修订/废止协作要求直接改本文件，随 PR 合入 `main`；涉及 GitHub 设置/分支/权限时同步记录实际配置状态；与 GitHub Settings 不一致时以实际状态为准并补充说明。

| 日期 | 变更 | 说明 |
|---|---|---|
| 2026-12-27 | 初版协作规范；新增 gzh/cwm 分支；PR 审核后由 zMaliu 合入 main | zMaliu |
| 2026-12-27 | 仓库转 public；main 启用 branch protection（1 approval + Code Owner + 2 required checks + 禁强推/删除 + 对话解决）；修复 CI Python/mypy 并验证 | zMaliu |
| 2026-12-27 | 取消成员与分支绑定：gzh/cwm 为成员自主选择的共享分支 | zMaliu |
| 2026-12-27 | 建立治理/质量/发布/度量基线；私有材料迁入 ignored private/ 并清理公开历史；补充 LICENSE/SECURITY/Dependabot/CodeQL/Issue 模板 | zMaliu |
| 2026-12-27 | 文档瘦身：合并项目计划/质量门禁/度量/协作为本文件；发布运维并入 deployment.md；删除重复索引与自动快照；README/CONTRIBUTING 改为快速入口；修复 onboarding 文档漂移与覆盖率自检 | zMaliu |
