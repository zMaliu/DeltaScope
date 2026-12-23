# 数据库工作区说明（database/）

> 本目录是数据库变更的入口说明；**schema 的唯一来源是 `backend/migrations/versions/` 下的 Alembic revision**，仓库不维护独立的 schema SQL 导出文件。
> 业务数据归属见 [架构设计](../docs/architecture.md) 与 [产品设计与业务规则](../product/product-design.md)；迁移执行与运维见 [部署与运维](../docs/deployment.md)。

## 1. 表与模块归属

| 表 | 所属后端模块 | 说明 |
|---|---|---|
| `users` | `identity_access` | 账号、PBKDF2 密码哈希、昵称头像、角色枚举 `teacher/student/admin`、学籍资料；不含 openid、不含总分 |
| `questions` | `weekly_practice` | 周题：题干、图片 JSON、满分 DECIMAL、截止时间、状态；FK teacher_id→users |
| `submissions` | `weekly_practice` | 作答：图片 JSON、分数、评语、状态、时间；唯一键 `(question_id, student_id)`；FK→questions/users |
| `student_scores` | `weekly_practice` | 分数投影：`user_id PK`、`total_score DECIMAL(10,2)`；批改事务内按差值 UPSERT 维护；FK users ON DELETE CASCADE |
| `learning_resources` | `learning_content` | 学习资源内容、分类、状态（draft/published/planning）、排序 |
| `knowledge_nodes` | `learning_content` | 知识点节点：自引用 `parent_id` 外键、课程、难度、状态、排序 |
| `forum_posts` | `knowledge_commons` | 论坛帖子：作者可空（官方示例帖 NULL）、四频道、内容、状态、`reply_count`（预留） |
| `learning_events` | `learning_archive` | 学习行为事件：`user_id`、`event_type`、`target_type/target_id`、`metadata JSON`、`created_at`；FK users ON DELETE CASCADE |
| `user_ai_settings` | `supermath_ai` | 用户个人 AI 驱动配置：`user_id PK`、`base_url`、`api_key_encrypted`（Fernet 密文）、`api_key_hint`（后4位掩码）、`model`、`enabled TINYINT(1)`、`created_at/updated_at`；FK users ON DELETE CASCADE；迁移 `0003_user_ai_settings` |

迁移历史：`0001_initial_schema` 创建初始 8 张表、外键与索引；`0002_seed_content` 幂等写入 3 条资源、2 条示例帖、5 个知识节点；`0003_user_ai_settings` 新增 `user_ai_settings` 表（当前共 9 张表，head 为 `0003_user_ai_settings`）。

## 2. 常用命令（先在 `backend/` 目录准备环境）

```bash
cd backend
# 需先加载环境变量（DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME 等），后端不会自动读取 .env
set -a && source .env && set +a
python manage.py migrate           # 应用全部 Alembic 迁移到 head
python manage.py bootstrap-admin   # 仅按 ADMIN_ACCOUNT/ADMIN_PASSWORD 创建/确认管理员
python manage.py setup             # migrate + bootstrap-admin
```

- `alembic.ini` 与 `migrations/env.py` 位于 `backend/`；连接 URL 由 `Settings`（即环境变量）构建，不写死在 ini 中。
- Docker Compose 本地环境：`docker compose up -d --build` 时后端容器启动自动执行 `python manage.py setup`；彻底重置本地数据 `docker compose down -v`（会删除数据卷，仅限开发）。
- 迁移与集成测试（需真实 MySQL 8）：在 `backend/` 执行 `RUN_DB_TESTS=1 python -m pytest tests/test_integration_mysql.py -v`，会连续执行两次迁移验证幂等并跑完整业务流程。

## 3. 新增迁移规范

1. **只追加 revision**：schema/种子数据变更必须新增 Alembic revision，不修改已发布 revision 的历史内容。
2. 生成骨架：`cd backend && python -m alembic revision -m "描述"`（或手写带 `revision`、`down_revision` 的文件放入 `backend/migrations/versions/`）；当前 head 为 `0002_seed_content`。
3. 每个 revision 提供可执行 `upgrade()` 与 `downgrade()`；DDL 可直接 `op.execute("...")`；新增列给默认值或分步迁移，评估锁表与旧版本兼容。
4. 同步更新：对应模块 `repository.py`/`models.py`、模块 README、[架构设计](../docs/architecture.md) 数据架构、[接口契约](../docs/api-contract.md)（若字段暴露）、本文件归属表；业务字段/规则变化同步产品文档。
5. 验证：空库/预发库演练 `upgrade`、`downgrade`（如涉及）、CI 的 MySQL 集成测试；不要在预发/生产直接手改 `alembic_version`。
6. 种子数据保持幂等（例如 `INSERT ... SELECT ... WHERE NOT EXISTS`），并在 `downgrade` 中准确清理；当前种子内容见 [0002_seed_content.py](../backend/migrations/versions/0002_seed_content.py)。

## 4. 当前数据边界（与产品 v2.0 的差距）

- 当前无课程、教学班、成员/选课表；周题不绑定课程，教师共享批改池。
- 无个人错题库、学习档案、知识卡、交互研习会话、Lean 检查记录、AI 任务审计等目标表（见产品文档第 4–6 节、7 节）；`user_ai_settings` 仅存用户 AI 驱动配置（不存官方 API Key 与聊天记录）。
- `student_scores` 是纯增量投影，暂无重算/对账工具；`learning_events.metadata` 与 `resource_view` 尚未写入真实业务数据。
- 时间列使用无时区 DATETIME，应用与数据库时间口径混用；`student_scores`、`submissions` 等约束设计见迁移文件。

## 5. 相关入口

- [架构设计](../docs/architecture.md) · [部署与运维](../docs/deployment.md) · [后端开发说明](../backend/README.md)
- [迁移目录说明](../backend/migrations/README.md) · [数据库迁移环境 env.py](../backend/migrations/env.py)
- [产品设计与业务规则](../product/product-design.md) · [根 README](../README.md)
