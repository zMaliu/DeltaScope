# ADR-0003：Alembic 迁移、正式管理员与分数投影

- 状态：已采纳
- 日期：2026-12-22
- 相关：`backend/migrations/`、`backend/manage.py`、`student_scores` 表

## 背景

数据库结构需要版本化、可审计、可在空库和已有数据库上重复应用；管理员需要作为正式身份参与权限模型；学生总分属于批改结果的派生数据，需要明确数据所有者。

## 决策

1. 使用 Alembic 管理 schema 与种子数据：`0001_initial_schema` 创建结构，`0002_seed_content` 幂等写入种子内容；`manage.py` 封装 migrate/bootstrap-admin/setup。Schema 变更只通过新增 revision 完成。
2. 管理员作为正式数据库用户：`users.role ENUM('student','teacher','admin')`，密码经 PBKDF2 入库，由 `bootstrap-admin` 创建；登录统一从用户表校验。
3. 账号统一保存在 `account` 并建立唯一约束；不保存微信 openid。
4. 建立外键与必要索引；`forum_posts.author_id` 可空以保留官方示例帖。
5. 总分作为评估域的分数投影存放在 `student_scores`，由 `weekly_practice` 独占写入，批改事务内按分数差值 UPSERT；`users` 不承载分数列。

## 后果

- 正面：版本化可增量迁移、完整性约束明确、模块数据所有权清晰、管理员路径可测试可审计。
- 运维要求：生产发布前执行迁移；空库首次启动由 `manage.py setup` 自动建表并初始化管理员。
