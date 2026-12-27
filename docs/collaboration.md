# 协作规范（分支、权限与 PR 流程）

> 本文档是项目协作要求的**唯一维护入口**；后续新增或调整的协作要求统一追加到本文，不再散落在聊天或临时约定中。
> 适用仓库：`zMaliu/DeltaScope`（私有）；最后更新：2026-12-27。

## 1. 分支模型与权限约定

| 分支 | 用途 | 谁可以提交 | 合并目标 |
|---|---|---|---|
| `main` | 稳定/可发布主分支，唯一正式基线 | **仅维护者 zMaliu 合并**；成员禁止直接 push/直接提交 | — |
| `gzh` | 成员 gzh 的集成开发分支（长期分支） | gzh 成员本人；维护者保留管理权限 | 通过 PR 合入 `main` |
| `cwm` | 成员 cwm 的集成开发分支（长期分支） | cwm 成员本人；维护者保留管理权限 | 通过 PR 合入 `main` |

- `gzh`、`cwm` 已从最新 `main` 创建，初始内容与 `main` 一致。
- 成员日常在**自己的对应分支**提交与推送，不直接在 `main` 上开发，不合并他人的 PR，不执行 `git push --force` 到 `main`。
- 维护者 `zMaliu` 负责最终审核与合并；成员无合并权。若成员 GitHub 账号与分支名 `gzh`/`cwm` 不一致，以仓库 Settings → Collaborators 中维护者确认的账号对照为准。
- 当前仓库协作者（以 GitHub Settings → Collaborators 为准）：`zMaliu`（admin）、`Jerry-Chen-sheep`（write）、`Research972`（write 邀请待接受）、`zyhzyh2007`（write 邀请待接受）。待接受邀请的成员需先在 GitHub 接受邀请后才能推送分支/提交 PR。

### 1.1 权限强制力的现状（重要）

本仓库是 GitHub 个人账号下的**私有仓库**，当前账户没有 GitHub Pro：GitHub API 对 rulesets 与经典 branch protection 均返回：
> `Upgrade to GitHub Pro or make this repository public to enable this feature.`

因此服务器端目前**无法**强制“禁止直接 push main / 必须审核后合并 / 必须 CI 通过”；当前依靠：

1. 所有协作者为 `write` 权限（可向仓库分支推送并提交 PR，不具备 admin 权限）；
2. 团队约定 + 维护者手动审核合并（成员不合并 PR）；
3. `.github/CODEOWNERS` 将仓库审查所有者设为 `@zMaliu`，PR 自动请求维护者审查（建议开启，见仓库设置）；
4. 如需**系统级强制**，由维护者选择以下任一方式后再启用保护规则：
   - 升级 GitHub Pro/Team（保持私有）；或
   - 将仓库改为 public（**会公开全部源码与历史，必须由维护者明确决定**）；或
   - 将仓库迁入支持保护的 GitHub 组织方案。

升级/转为 public 后建议为 `main` 配置规则：Require a pull request before merging（至少 1 个 approval、要求 Code Owner 审查、新提交撤销旧 approval、要求所有对话解决）、Require status checks（CI 通过）、Block force pushes、Restrict deletions、Do not allow bypassing；`gzh`/`cwm` 不设置合并保护，保留成员推送权限。

## 2. 成员工作流程

```bash
# 首次：获取仓库并切到自己的分支（二选一，替换成 gzh 或 cwm）
git clone https://github.com/zMaliu/DeltaScope.git
cd DeltaScope
git fetch origin
git checkout -b gzh origin/gzh      # cwm 成员改为 cwm

# 每次开发前同步 main（把最新协作规范/主分支改动带入自己的分支）
git fetch origin
git checkout gzh                     # cwm 成员改为 cwm
git merge origin/main                # 不使用 rebase，避免重写共享分支历史

# 小步提交并推送到自己的分支
git add <本次修改的文件>
git commit -m "type(scope): 简明说明"
git push origin gzh                 # cwm 成员改为 cwm
```

**分支同步（维护者合并其他 PR 后）**：成员在下次开发前执行 `git fetch origin && git merge origin/main`（或 GitHub PR 页面 Update branch），解决冲突后在本地跑完验证再推送。禁止把自己的分支 reset/force-push 成与 `main` 不同历史的强制覆盖。

## 3. 提交 PR 流程（成员 → 维护者）

1. 推送自己的 `gzh` / `cwm` 分支后，在 GitHub 发起 PR：**base = `main`，compare = 自己的分支（`gzh` 或 `cwm`）**。
2. 按 `.github/pull_request_template.md` 填写变更说明、所属模块、验证记录；自检清单逐条确认。
3. 确认 CI 通过（`.github/workflows/ci.yml`）且没有未解决对话；请求 `@zMaliu` 审核。
4. 审核意见通过后续提交直接追加到**同一个分支/同一个 PR**，不另开重复 PR；重新运行本地验证并推送。
5. 只有维护者 `zMaliu` 在审核通过且 CI 通过后点击 Merge 合入 `main`。成员不得自行合并 PR，不得绕过审核直接 push `main`。
6. 合并后 `gzh`/`cwm` 分支**保留**，不要删除；成员下一次开发前先 `git merge origin/main` 同步。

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
