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
