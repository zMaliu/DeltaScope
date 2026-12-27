# 参与开发（开发快速上手）

> 3 分钟知道怎么跑、怎么改、怎么提交。协作/交付/质量/里程碑等**完整规则统一在 [docs/collaboration.md](docs/collaboration.md)**；本文只给最短路径和可执行命令。

## 1. 环境与启动

- 后端：Python **3.11 推荐**（3.9+ 可运行；CI/Docker 使用 3.11），MySQL 8.0+
- 前端工具链/文档检查：Node.js 22；AI 配置见 `backend/.env.example`（真实 Key 不入库）

```bash
# 后端（手动）
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # 编辑本地 DB/TOKEN_SECRET 等；不要提交 .env
set -a; source .env; set +a       # 应用不会自动读取 .env，手动启动前必须导出
python manage.py setup && python main.py
# 健康检查：GET http://127.0.0.1:5051/health/live 与 /health/ready

# 前端工具链（仓库根目录）
npm ci
# 微信开发者工具导入 frontend/miniprogram（默认后端地址见 core/config.js）
# 本地默认开发账号：admin / admin12345；教师认证码 gdutmath（仅开发默认值）
```

Docker 初次体验：根目录 `cp backend/.env.example backend/.env && docker compose up -d --build`（自动迁移 + 创建管理员）。

## 2. 修改前先想清楚

1. 有新需求/缺陷/决策 → 用 GitHub Issue 模板建单（链接 [docs/collaboration.md](docs/collaboration.md) 的 DoR/DoD 与 WIP 规则）；
2. 选一个分支：所有成员可**自主选择** `gzh` 或 `cwm`（不绑定成员），维护者小修也可走 PR；不要直接 push `main`；
3. 只改任务相关模块；跨模块必须走 `public.py`；SQL 只访问本模块自有表；依赖注入不要运行期 setter；AI Prompt/JSON 归一化只在 `supermath_ai/tasks.py`；
4. 查对应文档：产品规则 `product/product-design.md` + `product/modules/<模块>.md`；接口 `docs/api-contract.md`；架构 `docs/architecture.md`；模块内部看 `backend/app/modules/<模块>/README.md` 或 `frontend/README.md`。

## 3. 必跑验证（本地与 CI 一致）

```bash
# 后端（backend/）
ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59 && python -m coverage report --fail-under=59
# 前端/文档/治理（仓库根）
npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage
npm run check:docs && npm run check:governance
# 需要真实 MySQL 时：RUN_DB_TESTS=1 python -m pytest（CI 自动用 MySQL 8 执行）
```

| 门禁 | 要求 |
|---|---|
| 后端静态检查 | ruff / black / mypy 零错误 |
| 后端测试 | pytest 全通过；真实 MySQL 集成由 CI 执行；行覆盖率 ≥59%（当前基线 59.77%，只升不降） |
| 前端测试 | Node tests 全通过；行/分支/函数覆盖率 ≥85% / 75% / 80% |
| 文档/治理 | `check:docs`（链接/表格）+ `check:governance`（治理文件/PII 跟踪拦截）通过 |
| 其他 | CodeQL、Dependabot 每周扫描；发布前见 `docs/deployment.md` |

## 4. 提交与 PR（最短路径）

```bash
git fetch origin && git checkout -b gzh origin/gzh   # 或 cwm，可自主选择
git merge origin/main                                 # 开发前同步
git add <本次文件> && git commit -m "type(scope): 摘要"
git push origin gzh                                   # base=main, compare=gzh
```

- PR 标题/说明写清楚：关联 Issue、功能 ID/验收编号、风险与回滚、验证记录；使用仓库 PR 模板。
- 合并前必须：CI 两项 required checks 通过 + `@zMaliu` Code Owner 审核；管理员维护通道仅用于 owner 自己的维护/紧急提交；成员不要自行合并。
- 合并前更新 `product/development-status.xlsx` 对应功能行（如涉及功能）与 `CHANGELOG.md`；接口/迁移/文档同 PR 同步。
- 详细分支权限、P0 隐私、发布/回滚/备份/监控、度量与风险见 [docs/collaboration.md](docs/collaboration.md) 与 [docs/deployment.md](docs/deployment.md)。

## 5. 提交信息与禁止项

- 提交类型：`feat / fix / docs / refactor / test / chore / ci`，示例 `fix(weekly_practice): 修复提示越界`。
- **禁止提交**：真实 `.env`、API Key/Token、密码、生产数据、上传文件、`product/reference/private/`、个人姓名/学号/电话/报名表/汇报原件、缓存/构建产物。
- 私有材料分级见 [product/reference/README.md](product/reference/README.md)；`check:governance` 在 CI 中拦截敏感文件被跟踪。

## 6. 按修改内容查文档

| 你要改什么 | 先看 |
|---|---|
| 后端模块/接口 | `docs/architecture.md` → `docs/api-contract.md` → `backend/app/modules/<模块>/README.md` |
| 前端页面/服务 | `frontend/README.md` → `frontend/miniprogram/README.md` → `frontend/tests/README.md` |
| 产品规则/验收 | `product/product-design.md` → `product/modules/<模块>.md` |
| 测试策略 | `docs/testing.md` |
| 数据库迁移 | `database/README.md` → `backend/migrations/README.md` |
| 发布/回滚/运维 | `docs/deployment.md` |
| 协作/质量/里程碑/风险/隐私 | `docs/collaboration.md` |
