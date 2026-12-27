# 部署与运维指南

> 本文档提供本地与生产部署基线；生产拓扑落地属于独立运维任务。

## 1. 本地 Docker Compose（推荐初次体验）

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

- `db`：MySQL 8.0，数据卷 `mysql_data`，健康检查通过后才启动 backend。
- `backend`：镜像基于 `python:3.11-slim`，容器启动命令：
  `python manage.py setup && python main.py`。
  `setup` 先执行 `alembic upgrade head`（建表 + 种子内容），再幂等 bootstrap 管理员（由 `ADMIN_ACCOUNT/ADMIN_PASSWORD/ADMIN_NICKNAME` 决定，默认开发账号 `admin/admin12345`）。
- 上传文件保存在 `uploads_data` 卷，`UPLOADS_DIR=/app/uploads`。
- 端口默认 5051；健康检查 `/health/live`、`/health/ready`。
- 停止：`docker compose down`（保留卷）；完全重置本地库：`docker compose down -v`（会删除数据，仅限开发）。

### 1.1 数据库结构/种子升级流程

1. Schema 或种子变更只通过新增 Alembic revision 完成。
2. 容器启动时 `manage.py setup` 自动执行增量迁移；空数据库会依次应用 `0001_initial_schema`、`0002_seed_content` 并初始化管理员。
3. 新增种子内容使用新的 data migration 或业务初始化逻辑，不修改已有 revision。

## 2. 手动本地安装

```bash
# 1) 准备 MySQL 8 数据库与专用账号，导入空库 deltascope
# 2) 后端依赖与配置
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # 手动编辑 DB_*、ADMIN_PASSWORD、TOKEN_SECRET、TEACHER_AUTH_CODE
set -a && source .env && set +a
python manage.py setup  # Alembic head + 创建管理员
python main.py          # 默认 127.0.0.1:5051
```

> 后端不会自动加载 `.env`；README 中的 shell/PowerShell 加载方式仍然适用。`UPLOADS_DIR` 留空时使用默认 `backend/uploads`。

微信开发者工具导入 `frontend/miniprogram`，本地默认请求 `http://127.0.0.1:5051`（`core/config.js` 单一配置点）。真机调试需改为电脑局域网 IP 并保证后端监听对应地址。

## 3. 管理命令

| 命令 | 作用 | 幂等 |
|---|---|---|
| `python manage.py migrate` | 应用全部 Alembic 迁移（`alembic upgrade head`） | 是 |
| `python manage.py bootstrap-admin` | 按 `ADMIN_ACCOUNT/ADMIN_PASSWORD/ADMIN_NICKNAME` 创建 role=admin 的用户；已存在同角色管理员则直接返回 | 是；若账号已存在但角色不是 admin 则报错，避免提权覆盖 |
| `python manage.py setup` | migrate + bootstrap-admin | 是 |

管理员 bootstrap 密码经 PBKDF2 入库；登录只通过数据库用户表校验。修改环境里的 `ADMIN_PASSWORD` 不会更新已存在管理员密码（当前无重置密码接口，需通过受控脚本重置数据库哈希或重建管理员）。

## 4. 生产环境配置检查清单

| 项 | 要求 |
|---|---|
| `APP_ENV` | 必须为 `production`，触发 `Settings.validate_production_config()` |
| `DB_PASSWORD` | 必须提供；数据库账号不能是 root（建议独立最小权限账号） |
| `TOKEN_SECRET` | 必须显式提供且 ≥32 字符；缺失时生产配置不会退回进程随机值，启动即失败 |
| `ADMIN_PASSWORD` / `ADMIN_ACCOUNT` | 必须提供随机强密码；仅在首次 bootstrap 生效，禁止使用开发默认值 |
| `TEACHER_AUTH_CODE` | 必须提供非默认值 |
| `FLASK_DEBUG` | 必须 false（否则生产校验失败） |
| `AI_OFFICIAL_BASE_URL/AI_OFFICIAL_API_KEY/AI_OFFICIAL_MODEL` | 建议配置官方 OpenAI 兼容 API（用户未配置/关闭个人 API 时兜底）；官方 Key 仅存服务端环境变量，不下发前端 |
| `AI_SETTINGS_SECRET` | 用户个人 API Key 的 Fernet 加密密钥；生产建议显式配置强随机值（未配置时由 `TOKEN_SECRET` 派生；轮换会使旧密文不可解密） |
| `AI_ALLOW_PRIVATE_BASE_URL` | 生产默认 false（拒绝 HTTP 与内网/回环地址，防 SSRF）；仅可信本地/自建模型部署才开启 |
| 网络 | 仅反向代理暴露 HTTPS 443；MySQL 与后端内网监听，不对公网开放 |
| 小程序 | 配置 HTTPS 合法请求/上传域名；`core/config.js` 的 `BASE_URL` 改为正式 API 域名 |
| 备份 | 定时备份 `mysql_data`（mysqldump/物理备份）与 `uploads_data`，并定期实际恢复演练 |
| 日志 | 收集容器/应用日志；当前已带 request_id 的异常日志与健康检查，生产可接入集中日志/错误追踪告警 |
| 发布 | 新版本启动前运行 `python manage.py migrate`（镜像 CMD 已包含 setup）；保留上一镜像可回滚；迁移只向前追加，回滚前评估 downgrade 数据影响 |

> 生产校验不读取 `WECHAT_APP_ID/WECHAT_APP_SECRET`，也不支持 `ALLOW_HEADER_AUTH`；仅接受数据库账号登录与 Bearer Token 鉴权。

## 5. 生产部署参考拓扑（后续运维落地）

```text
微信小程序 → HTTPS 443 → Caddy/Nginx（TLS、请求体大小限制、基础限流）
                         → Waitress/其他 WSGI（多线程，backend 镜像已有 waitress 依赖）
                         → Flask 模块化单体 → MySQL 8（内网）
                                             → uploads 持久化卷/对象存储
```

当前 `main.py` 与 Dockerfile 默认仍使用 Flask 开发服务器 + `main.py` 启动，适合本地/小规模内测；面向公网正式上线时，运维部署层应切换到 Waitress/Gunicorn 并配置反向代理与告警。这是独立生产化任务，不影响模块化代码结构。

## 6. 备份恢复与排障

- `/health/live` 返回 200 表示进程存活；`/health/ready` 返回 503 表示数据库不可用，先看 `db` 健康状态与后端日志 request_id。
- 迁移失败：查看 `alembic current` 与 `alembic history`；修复后在测试库演练，不直接手工改 `alembic_version`。
- 管理员无法初始化：确认 `ADMIN_PASSWORD` 非空、数据库已迁移、账号未被普通用户占用；普通用户的 `account` 是规范化手机号，不会与 `admin` 冲突。
- 上传无法访问：检查 `UPLOADS_DIR`、卷挂载与目录写权限；上传文件通过 `/uploads/<uuid>.<ext>` 访问。
- 修改了 `core/config.js` 后需重新编译小程序；生产环境变量修改后需重启后端容器。

## 7. 版本、发布与回滚

### 7.1 环境与版本

- 环境：local/dev、CI、staging（发布前验收/迁移演练，可选）、production（`APP_ENV=production` 强校验；仅 HTTPS 反代暴露）。当前 `main.py`/Dockerfile 默认开发服务器，正式上线切换 Waitress/Gunicorn + 反代/告警（独立生产化任务）。
- 版本：SemVer `MAJOR.MINOR.PATCH`；根 `VERSION`、Git tag `vX.Y.Z`、GitHub Release 一致；`main` 每个可发布里程碑打 tag，发布后 tag 不可移动。

### 7.2 发布前 Go/No-Go 检查单

- [ ] `main` 的 required checks 全绿（后端+前端/文档/治理）；覆盖率门槛达标；ruff/black/mypy/eslint/prettier 零错误；
- [ ] 验收条件有证据；接口/前端/配置/迁移同步 `docs/api-contract.md`、`.env.example`、模块 README、`CHANGELOG.md`、`development-status.xlsx`；
- [ ] 数据库迁移 upgrade+downgrade 已审阅并在真实 MySQL/CI 跑过；记录迁移前备份与回滚步骤；
- [ ] 已确认回滚点（上一稳定 tag/镜像 + 数据库备份）；staging 或本地等效演练完成并记录，未做项写明风险/补偿。

### 7.3 发布步骤

1. 冻结范围，记录发布 commit SHA；确认全部门禁通过。
2. 更新 `VERSION`/`CHANGELOG.md`，提交版本变更；创建并推送 tag/Release：
   ```bash
   git tag -a vX.Y.Z -m "DeltaScope vX.Y.Z" && git push origin vX.Y.Z
   gh release create vX.Y.Z --verify-tag --generate-notes
   ```
3. 备份 MySQL（`mysqldump --single-transaction --routines --triggers`，验证备份非空可读）；执行 `python manage.py migrate`/容器 `setup`，确认 Alembic head；失败停止、不启动新版本。
4. 部署指定 tag/commit；更新 `.env`（不打印密钥）；启动；检查 `/health/live` 与 `/health/ready`。
5. 冒烟验证：登录、健康检查、本次改动相关核心链路；记录结果/时间；更新 GitHub Release/发布记录；失败 24h 内写复盘 Issue。

### 7.4 回滚与故障处理

- 触发：核心接口 5xx、登录/权限不可用、迁移异常、关键功能不可用或数据损坏风险——立即止损，不等待扩大。
- 代码回滚：切回上一稳定 tag/镜像重新部署；不改写 `main` 历史，修复走新提交/PR。数据库回滚优先 Alembic downgrade（已审阅），破坏性变更用发布前备份恢复并校验关键表/抽样数据。
- 恢复后确认健康检查/核心链路；记录时间线、影响、根因、修复与预防措施（Issue 跟踪），更新风险/测试。

## 8. 备份、监控与应急

- **备份**：生产每日 MySQL 逻辑备份（保留≥7 日+4 周）与 `UPLOADS_DIR` 增量备份，存放到异盘/对象存储；发布前额外备份；`.env` 加密保管不入库；目标试点期 RPO≤24h、RTO≤4h（正式生产按业务收紧）。
- **恢复演练**：每季度至少一次（首次上线前必须一次）：备份恢复到临时库/目录，验证迁移版本、关键表计数、登录+核心链路；记录在 Issue/Release。
- **日志/告警（生产试点前补齐）**：应用日志含 request_id/状态码/耗时/错误摘要，禁止打印 Token/API Key/密码/完整手机号，保留≥7 天；告警覆盖 readiness 连续失败、5xx 比例、DB 连接/磁盘、备份失败、Dependabot/CodeQL 高危，通知唯一维护者并记录渠道。
- **SLO 建议（试点期）**：可用性≥99%（计划维护除外）；核心读请求 P95≤1s；外部 AI 调用失败显式降级/提示并监控失败率。每日/每周巡检健康、错误日志、容量、备份、告警，记录进迭代复盘。
- **应急预案**：发现→记录并必要时切回上一稳定版本→查 request_id/健康/DB/AI 状态→回滚/恢复/禁用外部 AI→验证并记录影响/恢复时间→24h 内复盘（时间线/根因/改进项/回归测试）。

## 9. 发布记录

| 日期 | 版本/tag | commit | 迁移/备份 | 验证结果 | 回滚点 | 备注 |
|---|---|---|---|---|---|---|
| 2026-12-27 | v0.1.0 | 29da9a0 | 初始基线（无新迁移） | CI 全绿 | 上一稳定版本 | 治理与质量基线首发 |
