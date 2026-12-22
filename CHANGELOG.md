# 变更记录

本项目遵循 Keep a Changelog 结构记录面向开发与架构的显著变更。

## [1.0.0] - 2026-12-22

### 产品能力

- 身份与权限：学生注册、账号/手机号登录、个人资料、教师认证码升级、管理员用户检索与教师角色授予/撤销。
- 每周一题：教师发布题目、学生提交答卷与查看结果、教师待批改列表、答卷详情、评分与重批。
- 社区论坛：频道筛选、帖子瀑布流、关键词搜索、帖子详情、学生发帖。
- 学习内容：学习资源中心与分类筛选、资源详情、知识图谱节点与规则展示。
- 学情洞察：学习行为事件、学情看板四个维度与结构化 `stats`、周积分排行榜与本人评语查看。
- 媒体能力：登录用户上传图片、上传文件访问。

### 架构与数据

- 后端为 Flask 模块化单体：`app/core` 提供配置、数据库/事务、错误、HTTP、鉴权与令牌机制；`app/modules` 包含 `identity、assessment、community、learning、insight、media` 六个业务模块，跨模块仅通过 `public.py` Protocol 协作。
- `Settings` 显式注入与 `Container` 组合根；仓储只接收 `conn`，service 控制事务边界；统一使用 Pydantic 请求/响应 DTO 与 `{code, message, data}` 接口包。
- 数据库使用 Alembic 版本化迁移：`users` 支持正式 admin 角色，建立外键、索引与唯一约束，`student_scores` 作为评估域分数投影，`learning_events` 由 insight 独占写入。
- 提供 `python manage.py migrate / bootstrap-admin / setup` 管理命令；Docker Compose 启动时自动迁移与初始化管理员。
- 小程序采用 `core（config/constants/request/session/page-guard）→ services → presenters → pages` 分层，统一 Bearer Token 与 401 处理，页面不直接访问网络层或登录缓存。

### 工程与质量

- 后端 pytest 测试覆盖单元、HTTP 契约、架构守护与真实 MySQL 集成流程；前端使用 Node 内置测试、ESLint、Prettier。
- 引入 ruff、black、mypy、pre-commit 与 GitHub Actions CI；前后端依赖版本固定，`package-lock.json` 与 `requirements-dev.txt` 可复现环境。
- 文档体系：产品设计与业务规则、架构设计、接口契约、开发规范、测试策略、部署运维、ADR 与各模块 README。
