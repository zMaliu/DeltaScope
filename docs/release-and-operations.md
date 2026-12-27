# 发布与运维管理

> 适用：`zMaliu/DeltaScope` 当前阶段（单体 Flask + MySQL + 微信小程序前端/静态资源）。默认单人维护，发布、回滚、运维责任均由维护者承担；目标是让每次发布可重复、可验证、可回滚、可追溯。

## 1. 环境与版本策略

| 环境 | 用途 | 规则 |
|---|---|---|
| local/dev | 本地开发与单测 | `APP_ENV=development`；真实 `.env` 不入库；可不用真实 AI Key |
| CI | 每次 PR/push 自动验证 | GitHub Actions：后端 Python 3.11 + MySQL 8 集成；前端 lint/format/test/coverage/docs/governance |
| staging（目标/可选） | 发布前验收、迁移演练、回滚验证 | 用独立 `.env`/数据库；不得用生产密钥；上线前若暂未部署 staging，在发布检查单注明并人工在本地 Docker 完成同项演练 |
| production（目标部署） | 面向试点用户 | `APP_ENV=production`；强校验 DB/TOKEN_SECRET/ADMIN/TEACHER_AUTH_CODE；仅反代 HTTPS 暴露；AI Key 只放服务端环境变量 |

版本规则（SemVer）：`MAJOR.MINOR.PATCH`，仓库根 `VERSION` 与 Git tag `vX.Y.Z` 一致；`main` 每个可发布里程碑打 tag 并创建 GitHub Release；发布后 tag 不可移动/重打（需要修正则递增 PATCH）。

## 2. 发布前门禁（Go / No-Go）

发布必须在 `main`（或拟发布 commit）上确认：

- [ ] `main` 的 required checks 全绿：`Backend checks & MySQL integration`、`Mini program lint, format & unit tests`；
- [ ] 后端覆盖率 ≥59%，前端覆盖率 ≥85%/75%/80%；无失败测试；mypy/ruff/black/eslint/prettier 0 error；
- [ ] 与本次发布相关的验收条件（模块文档编号 / PR）已有证据；
- [ ] 数据库迁移已审阅：`upgrade` 与 `downgrade` 完整，已用真实 MySQL 跑过迁移/业务集成；记录迁移前备份与回滚迁移步骤；
- [ ] 接口/前端/配置变更同步：`docs/api-contract.md`、`.env.example`、模块 README、`CHANGELOG.md`、`development-status.xlsx`；
- [ ] `python3 scripts/check-governance.py`、`python3 scripts/check-docs.py` 通过；无敏感文件/个人材料被跟踪；
- [ ] 已确认回滚点（上一版本镜像/commit + 数据库备份路径）与回滚步骤；
- [ ] staging 验收或本地等效演练完成（记录命令/结果）；如某项未做，必须写原因、风险、补偿措施并由维护者确认。

## 3. 发布步骤（可重复执行）

1. **冻结范围**：确认 `main` 通过全部门禁；停止合并无关 PR；记录发布 commit SHA。
2. **打版本**：更新 `CHANGELOG.md`、`VERSION`；提交版本变更（维护者小提交）；创建 GitHub Release/tag：
   ```bash
   git tag -a v0.1.0 -m "DeltaScope v0.1.0"
   git push origin v0.1.0
   gh release create v0.1.0 --verify-tag --generate-notes
   ```
3. **数据库备份/迁移**：按 `docs/deployment.md` 备份 MySQL（`mysqldump --single-transaction --routines --triggers`）并验证备份文件非空/可读取；执行 `python manage.py migrate`（或容器入口 `setup`），确认 Alembic 版本到当前 head；失败立即停止，不启动新版本。
4. **部署**：拉取指定 tag/commit 构建镜像；更新 `.env` 配置（不要打印密钥）；启动服务；执行健康检查 `/health/ready`（活体检查 `/health/live`；均见 `backend/app/__init__.py` 与 `docs/deployment.md`）。
5. **冒烟验证**：登录、健康检查、核心链路（周题/权限/AI Provider 状态至少各一项，按本次改动裁剪）；记录结果与时间。
6. **发布记录**：更新 `docs/release-and-operations.md` 第 8 节发布记录表或对应 Release 说明；发布失败/回滚在 24 小时内写复盘 Issue。

## 4. 回滚与故障处理

- **触发条件**：核心接口 5xx、登录/权限不可用、数据迁移异常、关键功能不可用或数据损坏风险；不要等待“再观察一下”扩大影响。
- **代码回滚**：切回上一稳定 tag/镜像重新部署；不要通过修改 `main` 历史回滚；修复走新提交/PR。
- **数据库回滚**：优先使用 Alembic downgrade（如已审阅）；破坏性变更使用发布前备份恢复，并在恢复后校验关键表计数/抽样数据。
- **回滚后**：确认健康检查、核心链路恢复；记录时间线、影响范围、根因、修复、预防措施（Issue 跟踪）；更新风险登记/测试。

## 5. 备份、恢复与演练

| 项 | 要求 | 频率 |
|---|---|---|
| MySQL 备份 | `mysqldump` 逻辑备份；存放到与数据库不同磁盘/对象存储；保留至少 7 个日备份 + 4 个周备份（生产落地后） | 生产每日；发布前必须额外备份 |
| 上传文件目录 | `UPLOADS_DIR` 增量备份（生产持久化卷） | 与数据库同频 |
| 恢复演练 | 从备份恢复到临时库/临时目录，验证迁移版本、关键表计数、登录+1 条核心链路 | 每季度至少一次；首次上线前必须一次 |
| 配置备份 | `.env` 加密保管（不在仓库）；记录变量清单见 `.env.example` | 配置变化时 |
| 目标 | 业务试点阶段 RPO ≤ 24h、RTO ≤ 4h（正式生产按业务要求收紧并重新评审） | 每次演练复核 |

## 6. 监控、日志与 SLO（分阶段落地）

当前阶段已有：带 request_id 的异常日志、健康检查、CI 质量门禁。生产试点前至少补齐：

- **日志**：应用日志（含 request_id、状态码、耗时、错误摘要；禁止打印 Token/API Key/密码/完整手机号）；容器日志保留 ≥7 天；
- **告警**：readiness 连续失败、5xx 比例、数据库连接/磁盘空间、备份失败、Dependabot/CodeQL 高危 → 通知唯一维护者（邮件/IM/Webhook 均可，记录在发布手册）；
- **SLO 建议（试点期）**：可用性 ≥99%（按月计划内维护除外）；核心读请求 P95 ≤1s；AI 外部调用失败需显式降级/错误提示，不计为服务可用但需监控失败率；
- **每日/每周巡检**：健康检查、错误日志 Top、磁盘/数据库容量、备份是否成功、告警是否处理；记录在迭代复盘。

## 7. 应急预案（单人最小版）

1. 发现：告警/用户反馈/巡检异常 → 记录时间与现象，必要时先切回上一稳定版本止损；
2. 定位：查 request_id 日志、健康检查、数据库/外部 AI 状态；确认是否安全/数据事件；
3. 处置：代码回滚/数据库恢复/临时禁用外部 AI（无官方 Key 或用户关闭 API 时的降级行为）；
4. 恢复验证与沟通：确认核心链路、记录受影响范围与恢复时间；
5. 复盘：24 小时内完成故障复盘（时间线、根因、影响、改进项/回归测试），更新风险登记。

## 8. 发布记录

| 日期 | 版本/tag | commit | 迁移/备份 | 验证结果 | 回滚点 | 备注/复盘链接 |
|---|---|---|---|---|---|---|
| 待首次发布填写 | `v0.1.0`（拟） | 以发布时 `main` 为准 | 发布前按检查单记录 | 待填写 | 上一稳定版本 | 初始基线发布 |

## 9. 常用运维命令（参考）

```bash
# 健康检查（以实际路由为准，见 docs/deployment.md）
curl -fsS https://<api-host>/health/ready
# 数据库备份（示例：凭据从环境变量读取，不写入命令历史）
mysqldump --single-transaction --routines --triggers -h "$DB_HOST" -u "$DB_USER" -p"$DB_PASSWORD" "$DB_NAME" > backup-$(date +%F-%H%M).sql
# 本地质量门禁
npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage
cd backend && python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59
```
