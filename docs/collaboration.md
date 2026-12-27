# 协作规范（分支、权限与 PR 流程）

> 本文档是项目协作要求的**唯一维护入口**；后续新增或调整的协作要求统一追加到本文，不再散落在聊天或临时约定中。
> 适用仓库：`zMaliu/DeltaScope`（**public**，2026-12-27 起）；最后更新：2026-12-27。
> **配套规范**：项目计划与需求治理 [project-plan.md](project-plan.md) · 质量量化门禁 [quality-gates.md](quality-gates.md) · 发布与运维 [release-and-operations.md](release-and-operations.md) · 度量与配置管理 [project-metrics.md](project-metrics.md) · 安全策略 [../SECURITY.md](../SECURITY.md)

## 1. 分支模型与权限约定

| 分支 | 用途 | 谁可以提交 | 合并目标 |
|---|---|---|---|
| `main` | 稳定/可发布主分支，唯一正式基线 | **仅维护者 zMaliu 合并**；成员禁止直接 push/直接提交 | — |
| `gzh` | 成员可选的开发/集成分支（长期共享分支，不绑定成员） | 所有 write 成员可按任务自主选择；维护者保留管理权限 | 通过 PR 合入 `main` |
| `cwm` | 成员可选的开发/集成分支（长期共享分支，不绑定成员） | 所有 write 成员可按任务自主选择；维护者保留管理权限 | 通过 PR 合入 `main` |

- `gzh`、`cwm` 已从最新 `main` 创建，初始内容与 `main` 一致。
- `gzh`、`cwm` **只是两个可选的成员开发分支名称，不与任何 GitHub 账号、真实姓名或成员身份绑定**；不存在“某成员只能使用某分支”的限制。每位成员每次开发可按任务自主选择 `gzh` 或 `cwm`（可随时切换、交叉使用），无需向维护者固定分配。
- 成员日常在**本次自主选定的分支**提交与推送，不直接在 `main` 上开发，不合并他人的 PR，不执行 `git push --force` 到 `main`；同一分支多人协作时由成员自行协调，避免覆盖他人提交。
- 维护者 `zMaliu` 负责最终审核与合并；成员无合并权。分支名称仅表示工作分支，不代表成员账号，PR 审核只看变更内容与规则。
- 当前仓库协作者（以 GitHub Settings → Collaborators 为准）：`zMaliu`（admin）、`Jerry-Chen-sheep`（write）、`Research972`（write 邀请待接受）、`zyhzyh2007`（write 邀请待接受）。待接受邀请的成员需先在 GitHub 接受邀请后才能推送分支/提交 PR。

### 1.1 权限强制力的现状（2026-12-27 实测）

仓库已转为 **public**，`main` 已启用服务端 **Branch protection**（经典保护规则，API 返回 200）：

- **Require a pull request before merging**：`required_approving_review_count=1`、`require_code_owner_reviews=true`（`.github/CODEOWNERS` 指定 `* @zMaliu`）、`dismiss_stale_reviews=true`、`required_conversation_resolution=true`；
- **Require status checks to pass**：`strict=true`（分支需为最新 base）、必填检查为 `Backend checks & MySQL integration` 与 `Mini program lint, format & unit tests`（GitHub Actions app id `15368`）；
- **禁止强推/删除**：`allow_force_pushes=false`、`allow_deletions=false`；
- **管理员豁免**：`enforce_admins=false`。仓库 owner `zMaliu` 仍可直接推送 `main` 或合并自己的维护提交；成员不是 admin，受上述保护约束：不能直接 push `main`，可自主选择从 `gzh`/`cwm` 提 PR，必须获得 `@zMaliu` 的 Code Owner 批准，且两项 required checks 通过（新 push 会撤销旧批准）才能合并。若要对 owner 也完全强制，需要第二个可审核的管理员账号或组织角色，否则 owner 本人 PR 无法自审。
- `gzh`、`cwm` 不设置合并保护，保留 write 成员推送权限，同时已快进到最新 `main`。

**尚未能强制的一项：成员自行点击 Merge**。GitHub 个人仓库不支持用户/团队 push restrictions，API 返回：
> `Only organization repositories can have users and team restrictions`（HTTP 422）

在保留成员 write（可推送 `gzh`/`cwm`）的前提下，owner 已批准且 checks 通过后 GitHub UI 仍会允许 write 成员点击 Merge；流程上严禁成员自行合并。要系统级禁止成员自行合并，必须二选一：

1. 将成员权限改为 `read`，成员在各自 **Fork** 中自主选择 `gzh`/`cwm`（或临时分支）开发并向本仓库 `main` 提 PR（上游只有 `zMaliu` 可写/合并）；或
2. 将仓库迁入 GitHub **组织**，在 `main` 保护规则中启用 users/teams push restrictions 仅允许 `zMaliu`（同时可保留成员 write 推分支）。

当前保留成员 write 权限以维持 `gzh`/`cwm` 推送；如选择上述方案之一，在 GitHub Settings 完成调整后同步更新本节。

> CI 配置已同步修复：CI 后端使用 Python 3.11（`mypy python_version=3.11`，与 Docker 运行时一致）；`main` 提交 `b12f17a` 的 CI 两个 job 均通过。

## 1.2 隐私分级与 PII 治理（P0）

- 含个人信息/团队身份信息的原始材料（推荐表、报名表、汇报 PPT/PPTD/页面源文件及个人元数据）**只允许放本地 ignored 的 `product/reference/private/`**，不得入库、不得公开、不得在文档中链接；公开保留的只有已脱敏的产品原型素材 `product/reference/presentation/media/` 与说明文档，具体分级见 [product/reference/README.md](../product/reference/README.md)。
- 敏感原件曾存在于公开历史中，已于 2026-12-27 从 `main`/`gzh`/`cwm` 的 Git 历史清理；协作者必须重新克隆或按维护者通知重置本地分支，不能继续推送旧历史。
- CI 的 `scripts/check-governance.py` 会拦截被跟踪的敏感原件/运行缓存；真实 `.env`、密钥、上传文件、私有目录均被 `.gitignore` 忽略。
- 新增材料先按“是否含姓名、学号、电话、邮箱、证件号、学院/班级、指导教师、成员名单或办公文档个人元数据”分级；不确定时默认放 `private/`。

## 2. 成员工作流程

```bash
# 首次：获取仓库并自主选择一个成员分支（gzh 或 cwm，任选其一，不绑定成员）
git clone https://github.com/zMaliu/DeltaScope.git
cd DeltaScope
git fetch origin
git checkout -b gzh origin/gzh      # 也可改为 cwm，可随时切换

# 每次开发前同步 main（把最新协作规范/主分支改动带入本次选择的分支）
git fetch origin
git checkout gzh                     # 或 cwm
git merge origin/main                # 不使用 rebase，避免重写共享分支历史

# 小步提交并推送到本次选择的分支
git add <本次修改的文件>
git commit -m "type(scope): 简明说明"
git push origin gzh                 # 或 cwm，取决于本次选择
```

**分支同步（维护者合并其他 PR 后）**：成员在下次开发前执行 `git fetch origin && git merge origin/main`（或 GitHub PR 页面 Update branch），解决冲突后在本地跑完验证再推送。禁止把自己的分支 reset/force-push 成与 `main` 不同历史的强制覆盖。

## 3. 提交 PR 流程（成员 → 维护者）

1. 推送到本次自主选择的 `gzh` 或 `cwm` 分支后，在 GitHub 发起 PR：**base = `main`，compare = 本次选择的分支（`gzh` 或 `cwm`）**；不要求按成员身份固定分支。
2. 按 `.github/pull_request_template.md` 填写变更说明、所属模块、验证记录；自检清单逐条确认。
3. 确认 CI 通过（`.github/workflows/ci.yml`）且没有未解决对话；请求 `@zMaliu` 审核。
4. 审核意见通过后续提交直接追加到**同一个分支/同一个 PR**，不另开重复 PR；重新运行本地验证并推送。
5. 只有维护者 `zMaliu` 在审核通过且 CI 通过后点击 Merge 合入 `main`。成员不得自行合并 PR，不得绕过审核直接 push `main`。
6. 合并后 `gzh`/`cwm` 分支**保留**，不要删除；成员下一次开发可自主选择任一分支并先 `git merge origin/main` 同步。

### 3.1 PR 拆分与内容要求

- 一个 PR 只解决一个目标/一个模块；功能、重构、文档、数据库迁移可拆分为多个小 PR，避免大杂烩。
- 不允许把与 PR 目标无关的本地改动、临时文件、缓存、`.env`、真实密钥带入提交。
- 所有 PR 必须满足架构与测试规则：
  - 模块间只能经 `public.py` 协作；禁止跨模块 SQL；SQL 只能访问所属模块自有表；
  - 依赖经 `Container` 构造函数注入，保持模块 public 依赖图无环；禁止 `configure_*` 运行期 setter；
  - 只读聚合放 `app/read_models/`（只依赖 public API、无 SQL）；
  - AI Prompt/输出 JSON 解析归一化放 `supermath_ai/tasks.py`，业务模块调用类型化 AI 任务方法；
  - 新增/修改接口同步 Pydantic Schema、前端 service、`docs/api-contract.md` 与测试；
  - 数据库变更必须附 Alembic 迁移（upgrade + downgrade）并更新数据库说明；
  - 至少通过：`ruff`、`black --check`、`mypy`、`pytest`、`eslint`、`prettier`、`node --test`、`npm run check:docs`（按改动范围）。
- 维护者合并前复核：范围是否聚焦、是否改到其他模块所有权、测试/文档是否齐全、是否存在跨模块耦合或 Prompt/JSON 外泄；未满足可要求修改或关闭 PR。

## 4. 合并与发布

- 合并方式由维护者决定；默认 Squash merge（每个 PR 一条清晰记录），也可在需要保留提交历史时使用 Merge commit；合并后确认 `main` 的 CI 结果。
- `main` 必须始终保持可运行/可部署；未通过 CI 或审核的变更不得合入。
- 发布/部署前按 `docs/deployment.md` 与 `docs/testing.md` 清单执行；回滚不通过改写 `main` 历史完成。

## 5. 后续协作要求的维护

- 新增、修订、废止协作要求时，直接修改本文件（提交到对应分支后按上述 PR 流程合入 `main`），不要只发聊天消息。
- 每次修改在本文件末尾追加一条变更记录：日期、变更内容、生效范围/负责人；若涉及 GitHub 设置/分支/权限，同时注明实际配置状态。
- 本文与 GitHub 仓库实际设置不一致时，以 GitHub Settings 实际状态为准，并在本文补充说明；安全/权限类变更由维护者 `zMaliu` 最终确认。

## 6. 变更记录

| 日期 | 变更 | 说明/负责人 |
|---|---|---|
| 2026-12-27 | 初版协作规范；新增 `gzh`、`cwm` 集成分支；约定通过 PR 由 zMaliu 审核后合入 `main` | zMaliu |
| 2026-12-27 | 仓库转 public；`main` 启用 branch protection（1 approval + Code Owner 审查 + 2 项 required checks + 禁止 force push/删除 + 对话解决）；修复 CI Python/mypy 版本并验证通过 | zMaliu |
| 2026-12-27 | **取消成员与分支绑定**：`gzh`、`cwm` 为成员可自主选择的共享开发分支，不要求固定成员对应固定分支 | zMaliu |
| 2026-12-27 | 建立单人版项目计划/需求治理、质量量化门禁、发布运维手册、度量与配置基线；个人材料迁入 ignored `product/reference/private/` 并清理公开 Git 历史；补充 LICENSE/SECURITY/Dependabot/CodeQL/Issue 模板 | zMaliu |
