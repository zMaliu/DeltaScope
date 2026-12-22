# 观微元 DeltaScope

观微元是一个面向数学学习的微信小程序，围绕“每周一题”提供出题、提交、批改反馈，以及社区论坛、学习资源、知识地图、学情看板与排行榜。

项目由三部分组成：

- `backend/`：Python Flask 模块化单体 API（`core + modules`）、Alembic 迁移、pytest 测试
- `frontend/miniprogram/`：微信小程序原生前端（`core/services/presenters/pages` 分层）
- `docs/`：企业级产品设计、架构、接口契约、开发规范、测试、部署与 ADR 文档

> 项目采用模块化单体架构。完整文档入口见 [docs/README.md](docs/README.md)；参与贡献见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 一、推荐启动方式：Docker Compose

需要安装并启动 Docker Desktop、最新版微信开发者工具。

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

- 后端容器启动时自动执行 `python manage.py setup`：Alembic 建表/种子数据迁移 + 幂等创建管理员，然后启动 API。
- 首次启动/构建可能需要几分钟；数据库健康检查通过后 backend 才启动。
- 健康检查：
  - http://127.0.0.1:5051/health/live → `{"status":"ok"}`
  - http://127.0.0.1:5051/health/ready → `{"status":"ok"}` 表示数据库连接正常
- 停止：`docker compose down`（保留 `mysql_data`、`uploads_data` 卷）。
- 完全重置本地数据库：`docker compose down -v && docker compose up -d --build`（会删除本地数据，仅限开发）。

### 小程序联调

1. 微信开发者工具导入目录选择 `frontend/miniprogram`（不要选仓库根目录）。
2. AppID 可使用项目配置测试 AppID 或自己的 AppID。
3. 本地设置勾选“不校验合法域名、web-view、TLS 版本以及 HTTPS 证书”（仅本地联调）。
4. 默认后端地址为 `http://127.0.0.1:5051`，统一在 `frontend/miniprogram/core/config.js` 修改；真机调试需改为局域网可达地址，正式发布改为 HTTPS 域名。
5. 首次可注册学生账号（11 位手机号、密码至少 8 位）；教师身份通过“我的 → 教师身份认证”输入认证码（Compose 开发默认 `gdutmath`，来自 `TEACHER_AUTH_CODE`），或由管理员在权限管理页授予。
6. 管理员：本地 Compose 默认账号 `admin`、密码 `admin12345`（`ADMIN_ACCOUNT/ADMIN_PASSWORD` 在首次 bootstrap 时写入数据库）。在小程序登录页“手机号 / 账号”输入 `admin` 即可登录权限管理页；生产环境必须使用随机强密码。

## 二、手动本地启动（不使用 Docker）

需要 Python 3.9+（推荐 3.11）、MySQL 8.0+、Node.js 22（仅工具链使用）。

### 1. 准备数据库

以 MySQL 管理员登录，创建数据库与专用账号（示例密码请替换）：

```sql
CREATE DATABASE IF NOT EXISTS deltascope
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'deltascope'@'127.0.0.1' IDENTIFIED BY 'change-this-password';
GRANT ALL PRIVILEGES ON deltascope.* TO 'deltascope'@'127.0.0.1';
FLUSH PRIVILEGES;
```

### 2. 安装后端依赖与配置

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt   # 运行+开发工具；仅运行可用 requirements.txt
cp .env.example .env                   # 编辑 DB_*、ADMIN_PASSWORD、TOKEN_SECRET、TEACHER_AUTH_CODE 等
set -a && source .env && set +a          # 后端不会自动读取 .env，需加载到当前终端
python manage.py setup                 # Alembic 迁移 + 创建管理员
python main.py                         # 默认 http://127.0.0.1:5051
```

Windows PowerShell 加载 `.env`：

```powershell
Get-Content .env | Where-Object { $_ -and $_ -notmatch '^\s*#' } | ForEach-Object {
  $name, $value = $_ -split '=', 2
  Set-Item -Path "Env:$name" -Value $value
}
python manage.py setup
python main.py
```

管理命令：

| 命令 | 说明 |
|---|---|
| `python manage.py migrate` | 应用全部 Alembic 迁移（建表 + 种子内容） |
| `python manage.py bootstrap-admin` | 按环境变量创建/确认管理员，幂等 |
| `python manage.py setup` | migrate + bootstrap-admin |

## 三、测试与质量工具

```bash
# 后端（在 backend 目录）
ruff check app tests manage.py migrations
black --check app tests manage.py migrations
mypy app
python -m pytest                         # 不依赖数据库的单元/契约/架构测试；集成用例自动跳过
RUN_DB_TESTS=1 python -m pytest          # 需 MySQL，执行迁移与真实全流程集成

# 前端工具链（仓库根目录）
npm ci
npm run lint:frontend
npm run format:frontend:check
npm run test:frontend
```

测试分层、CI 与验收清单见 [docs/testing.md](docs/testing.md)。GitHub Actions 配置位于 `.github/workflows/ci.yml`，对每个 PR 执行后端 lint/format/type/pytest(MySQL) 与前端 lint/format/Node tests。

## 四、架构速览

```text
backend/app/
├── core/       配置 Settings、Database/UnitOfWork、错误、HTTP、auth、security
├── container.py 组合根，手工装配依赖
└── modules/
    ├── identity    账号、登录、角色与教师认证、管理员授权、资料
    ├── assessment  每周一题、提交、批改、分数投影
    ├── community   论坛帖子
    ├── learning    学习资源、知识图谱
    ├── insight     学习事件、学情看板、排行榜读模型
    └── media       上传与文件访问

frontend/miniprogram/
├── core/       config/constants/request/session/page-guard
├── services/   与后端模块对应的领域 API 封装
├── presenters/ 展示模型（feed 卡片等）
├── pages/      页面状态与事件（auth/user/admin/student/teacher）
└── utils/      日期等纯工具
```

- 模块只能通过 `public.py` 的 Protocol 跨模块调用，路由不写 SQL，repository 不提交事务，service 控制事务边界。
- 数据库结构由 `backend/migrations/` 的 Alembic revision 管理，迁移命令说明见 [database/README.md](database/README.md)。
- 当前版本业务范围：身份与权限、每周一题与批改、社区论坛、学习资源、知识图谱、学情看板与排行榜、媒体上传。
- 详细设计见 [架构设计](docs/architecture.md)、[业务规则与产品设计](docs/product-design.md)、[接口契约](docs/api-contract.md)、[开发规范](docs/development-guide.md)。

## 五、上线前提醒

Docker Compose 默认值仅用于本地开发：管理员密码、教师认证码、数据库密码、Token 密钥必须替换。生产设置 `APP_ENV=production` 后启动校验会强制数据库密码非空且非 root、`TOKEN_SECRET` ≥32 字符且显式配置、`ADMIN_PASSWORD` 与 `TEACHER_AUTH_CODE` 非空、关闭调试。HTTPS 反向代理、域名白名单、备份与监控等生产化事项见 [docs/deployment.md](docs/deployment.md)。

## 六、文档与变更

- [文档中心](docs/README.md)
- [变更记录](CHANGELOG.md)
- [贡献指南](CONTRIBUTING.md)
- 数据库迁移说明：[database/README.md](database/README.md)
