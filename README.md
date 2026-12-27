# 观微元 DeltaScope

> AI 时代面向高校数学学习场景的微信小程序 —— 项目总览与工作区导航（文档结构 2.0，2026-12-23）

DeltaScope（观微元）以 **SuperMath AI** 为智能中枢，连接 **周题精练、智库共研、交互研习** 三个学习场景，并用个人错题库与学习档案串起“练习—交流—理解—诊断—再练”闭环。

> **状态**：已实现 **SuperMath AI 中枢与周题精练、智库共研、交互研习三场景联动**：AI 结构化任务编排与审计、周题开放期提示/提交后复盘与错因归档、帖子回复与作者确认知识卡、三阶段交互研习（个人错题库 + 已发布知识卡检索）、个人错题记忆与 AI 中枢看板。Lean 形式化验证与图片 OCR 尚未实现，AI 输出保持 `AI_GENERATED`（未验证）。详见 [AI 联动实现说明](docs/supermath-ai-integration.md) 与 [产品设计与业务规则](product/product-design.md)。

## 1. 按角色进入

| 角色 | 第一站 | 主要目录 |
|---|---|---|
| 产品 / 设计 | [产品工作区](product/README.md) · [产品设计与业务规则](product/product-design.md) · [原始材料说明](product/reference/README.md) | `product/` |
| 前端开发 | [前端开发说明](frontend/README.md) · [小程序目录说明](frontend/miniprogram/README.md) | `frontend/` |
| 后端开发 | [后端开发说明](backend/README.md) · [架构设计](docs/architecture.md) · [接口契约](docs/api-contract.md) | `backend/` |
| 测试 / QA | [测试策略](docs/testing.md) · [后端测试说明](backend/tests/README.md) · [前端测试说明](frontend/tests/README.md) | `backend/tests/`、`frontend/tests/` |
| 运维 / 发布 | [部署与运维](docs/deployment.md) · [CI](.github/workflows/ci.yml) | `docker-compose.yml`、`backend/Dockerfile` |
| 数据库 | [数据库说明](database/README.md) · [迁移目录说明](backend/migrations/README.md) | `backend/migrations/` |
| 新成员 / 贡献 | [参与开发](CONTRIBUTING.md) · [协作规范（分支/权限/PR）](docs/collaboration.md) · [项目计划与需求治理](docs/project-plan.md) · [质量门禁](docs/quality-gates.md) · [发布运维](docs/release-and-operations.md) · [开发规范](docs/development-guide.md) · [变更记录](CHANGELOG.md) | 根目录 + 上述目录 |

## 2. 目录架构

```text
观微元/
├── README.md / CONTRIBUTING.md / CHANGELOG.md   # 项目总览、贡献规范、变更记录
├── docker-compose.yml                           # 本地 MySQL 8 + 后端容器
├── package.json / package-lock.json             # 根 Node 工具链：前端 lint / format / test / 文档检查
├── eslint.config.mjs / .prettierrc.json / .editorconfig / .pre-commit-config.yaml
├── .github/workflows/ci.yml                     # CI：后端检查+MySQL集成、前端检查+Node测试+文档检查
├── scripts/check-docs.py                        # 本地 Markdown 链接/表格检查（CI 同步执行）
│
├── product/                                     # 【产品设计工作区】产品/设计维护
│   ├── README.md                                # 产品工作区说明、状态标签、文档规划
│   ├── product-design.md                        # 产品设计与业务规则 v2.0（总纲）
│   ├── development-status.xlsx                  # 开发状态总表（144 项功能、模块进度公式、迭代计划、字典、变更记录）
│   ├── modules/                                 # 8 份模块详细设计工作稿 + 索引（定位/场景/页面结构/流程/验收）
│   └── reference/                               # 原始材料分级归档（见 product/reference/README.md）
│       ├── README.md                            # 公开/本地私有分级规则
│       ├── presentation/media/                  # 已脱敏公开原型/概念设计素材
│       └── private/                             # 【ignored】个人/团队材料原件，仅本地保留、不入库
│
├── docs/                                        # 【工程文档工作区】架构/契约/规范/测试/部署/ADR
│   ├── README.md · architecture.md · api-contract.md · development-guide.md
│   ├── testing.md · deployment.md
│   └── adr/                                     # ADR-0001 ～ ADR-0004
│
├── backend/                                     # 【后端工作区】Flask 模块化单体
│   ├── README.md                                # 后端开发总入口
│   ├── main.py / manage.py / alembic.ini / pyproject.toml / Dockerfile / requirements*.txt
│   ├── app/
│   │   ├── __init__.py（create_app）· container.py（组合根）
│   │   ├── core/README.md                       # 配置、Database/UoW、错误、鉴权、令牌、密码
│   │   └── modules/README.md                    # 业务模块索引与扩展规则
│   │       ├── supermath_ai/       # Provider 配置/加密 + 结构化任务编排、审计、学习中枢总览
│   │       ├── interactive_study/   # 三阶段交互研习：会话/步骤/提示分级/RAG 证据/总结回写
│   │       └── identity_access/ weekly_practice/ knowledge_commons/ learning_content/ learning_archive/ media_upload/   # 已实现模块，各含 README 与分层代码
│   ├── migrations/README.md                     # Alembic 迁移唯一来源、versions/
│   └── tests/README.md                          # 单元/契约/架构/MySQL 集成测试
│
├── frontend/                                    # 【前端工作区】原生微信小程序 + Node 测试
│   ├── README.md                                # 前端开发总入口（分层、页面/服务地图）
│   ├── miniprogram/README.md                    # 微信开发者工具导入目录（不要选仓库根）
│   │   ├── app.js / app.json / app.wxss / project.config.json / sitemap.json
│   │   ├── core/ services/ presenters/ pages/   # 基础设施 / 领域 API / 展示模型 / 23 页面
│   │   ├── components/ custom-tab-bar/ templates/ styles/ utils/ assets/
│   └── tests/README.md                          # session/request/services/presenters/架构守护
│
└── database/README.md                           # schema 归属、迁移命令与新增迁移规范
```

### 产品名称与代码模块对照

| 产品模块（v2.0） | 代码模块 / service（已按产品模块对齐） | 当前状态 |
|---|---|---|
| SuperMath AI 智能中枢 | `backend/app/modules/supermath_ai/` ↔ `services/supermath-ai.js`；`pages/user/ai-settings`、`pages/student/supermath` | 已实现用户/官方双通道、JSON 任务编排、`ai_tasks` 审计、学习中枢总览；Lean/OCR 未实现 |
| 周题精练 | `backend/app/modules/weekly_practice/` ↔ `services/weekly-practice.js`；`pages/student/{hall,submit,review}`、`pages/teacher/{list,detail,publish}` | 文字步骤/图片提交 + 教师批改 + 截止前 AI 提示 + 提交后 AI 复盘/错因归档 |
| 智库共研 | `backend/app/modules/knowledge_commons/` ↔ `services/knowledge-commons.js`；`pages/student/{forum,compose,note,card,cards}` | 四频道帖子 + 回复 + AI 知识卡草稿/作者编辑确认/退回 + 公共知识卡库 + 相似讨论关联 |
| 交互研习 | `backend/app/modules/interactive_study/` ↔ `services/interactive-study.js`；`pages/student/study` | 三阶段引导 + L1–L4 提示门槛 + 个人错题/已发布知识卡检索 + 总结推荐 |
| 个人学习档案 / 错题库 / 学情洞察 | `backend/app/modules/learning_archive/` ↔ `services/learning-archive.js`；`pages/student/{learning,ranking}`、`pages/user/info` | 事件计数/看板/排行 + 个人错题库（AI 归因、重复计数、确认/纠正）；精细掌握度未实现 |
| 身份、课程与权限 | `backend/app/modules/identity_access/` ↔ `services/identity-access.js`；`pages/auth/*`、`pages/user/*`、`pages/admin/permission` | MVP：注册/登录/角色/资料；课程/教学班为目标 |
| 学习内容与知识图谱 | `backend/app/modules/learning_content/` ↔ `services/learning-content.js`；`pages/student/{resources,graph,note}` | MVP：资源目录/知识节点展示 |
| 图片上传与访问 | `backend/app/modules/media_upload/` ↔ `services/media-upload.js`；提交/发布页上传组件 | MVP：上传/读取；内容校验/访问控制为目标 |

## 3. 快速开始

```bash
# 推荐：根目录 Docker Compose（后端容器自动迁移 + 创建管理员）
# 若要启用官方 AI，先在本地创建 backend/.env（已被忽略），参考 backend/.env.example 填写 AI_OFFICIAL_*；不要提交真实 Key
docker compose up -d --build
# 健康检查：http://127.0.0.1:5051/health/live 与 /health/ready

# 手动启动后端（Python 3.9+，推荐 3.11；MySQL 8.0+）：详细步骤见 backend/README.md
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env   # 编辑本地配置（不要提交）
set -a; source .env; set +a                          # 应用不自动读取 .env，手动启动前需导出环境变量
python manage.py setup && python main.py

# 前端：微信开发者工具导入 frontend/miniprogram；默认后端地址见 core/config.js
# 本地开发默认账号：管理员 admin / admin12345；教师认证码 gdutmath（仅开发默认值）
```

### 校验命令

```bash
# 后端（backend/）
ruff check app tests manage.py migrations && black --check app tests manage.py migrations && mypy app
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=59   # 单元/契约/架构 + 覆盖率门槛；集成自动跳过
RUN_DB_TESTS=1 python -m pytest                   # 需真实 MySQL，执行迁移与全流程集成

# 前端与文档（仓库根目录，Node.js 22）
npm ci && npm run lint:frontend && npm run format:frontend:check && npm run test:frontend:coverage
npm run check:docs && npm run check:governance    # Markdown 链接/表格检查 + 治理/PII 检查
python3 scripts/project-metrics.py                # 更新 docs/project-metrics-snapshot.md（Excel 统计需 openpyxl）
```

完整测试说明见 [测试策略](docs/testing.md)；生产部署与配置检查见 [部署与运维](docs/deployment.md)。

## 4. 文档地图

| 范围 | 入口 |
|---|---|
| 产品 | [产品工作区](product/README.md) · [产品设计与业务规则](product/product-design.md) · [开发状态总表（Excel）](product/development-status.xlsx) · [模块详细设计（8 份工作稿）](product/modules/README.md) · [原始材料](product/reference/README.md) |
| 工程 | [工程文档中心](docs/README.md) · [AI 三场景联动实现](docs/supermath-ai-integration.md) · [架构设计](docs/architecture.md) · [接口契约](docs/api-contract.md) · [开发规范](docs/development-guide.md) · [测试策略](docs/testing.md) · [部署运维](docs/deployment.md) · [ADR](docs/adr/README.md) |
| 后端 | [后端 README](backend/README.md) · [core](backend/app/core/README.md) · [模块索引](backend/app/modules/README.md) · 各模块 README |
| 前端 | [前端 README](frontend/README.md) · [小程序 README](frontend/miniprogram/README.md) · [前端测试](frontend/tests/README.md) |
| 数据库与协作 | [数据库说明](database/README.md) · [迁移目录](backend/migrations/README.md) · [参与开发](CONTRIBUTING.md) · [协作规范（分支/权限/PR）](docs/collaboration.md) · [项目计划](docs/project-plan.md) · [质量门禁](docs/quality-gates.md) · [发布运维](docs/release-and-operations.md) · [度量快照](docs/project-metrics-snapshot.md) · [安全策略](SECURITY.md) · [变更记录](CHANGELOG.md) |

## 5. 规范

1. **工作区边界**：`product/` 放产品规则与模块详细设计；`docs/` 放工程文档与 ADR；`backend/`、`frontend/` 放代码与模块 README；`product/reference/` 只读归档原始材料；`database/` 只做迁移入口说明，schema 唯一来源是 `backend/migrations/versions/`。
2. **单一事实源**：产品总规则只在 `product/product-design.md`；接口字段与模块前缀只在 `docs/api-contract.md`；模块细节只在 `product/modules/*.md` 与代码模块 README；后端模块目录=产品模块 snake_case，API 前缀 `/api/<产品模块 kebab-case>`，前端 service 文件=产品模块 kebab-case；跨文档用相对链接，不复制大段内容。
3. **状态标签**：产品文档统一使用【已实现】【目标规则】【待确认 Qxx】；未确认项不作为验收依据，目标能力不得写成“已上线”。
4. **命名**：Python/后端文件用 snake_case；前端目录小写；文档用英文小写短横线；ADR 为 `docs/adr/ADR-XXXX-短横线标题.md`；原始材料归档用简短英文文件名（原中文长文件名已整理）。
5. **变更同步**：新增/修改接口或页面同步更新接口契约、对应模块 README 与前端页面/服务地图；改动目录/文档同步更新受影响链接并运行 `npm run check:docs`。
6. **清理**：不提交运行上传文件（`backend/uploads/`）、本地私有配置（`project.private.config.json`、`.env`）、缓存与临时产物；不要保留无引用代码/文档，删除前确认无引用并同步文档。
