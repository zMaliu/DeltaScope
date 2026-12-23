# 后端迁移目录（backend/migrations/）

> 本目录是数据库 schema 与种子数据的唯一来源；完整数据库说明、表归属与迁移规范见 [database/README.md](../../database/README.md)。

## 1. 文件

- `env.py`：Alembic 运行环境；从 `app.core.config.Settings.from_env()`（或 `config.attributes["settings"]`）构建 SQLAlchemy + PyMySQL 连接，不把数据库密码写死在 `alembic.ini`。
- `script.py.mako`：新 revision 生成模板。
- `versions/0001_initial_schema.py`：创建 8 张表、外键与索引（`upgrade` 创建、`downgrade` 逆序 DROP）。
- `versions/0002_seed_content.py`：幂等种子（3 条资源、2 条示例帖、5 个知识节点；`downgrade` 按标题/名称清理）。
- `versions/0003_user_ai_settings.py`：新增 `user_ai_settings` 表（用户 AI Provider 配置，API Key 加密存储；`downgrade` DROP TABLE IF EXISTS）。

## 2. 命令（在 `backend/` 执行，先加载环境变量）

```bash
cd backend
python manage.py migrate                 # upgrade head
python manage.py setup                   # migrate + bootstrap-admin
python -m alembic revision -m "描述"      # 新建 revision 骨架（放 versions/）
RUN_DB_TESTS=1 python -m pytest tests/test_integration_mysql.py -v   # 真实 MySQL 验证迁移幂等与全流程
```

## 3. 修改规则

- 只追加 revision，不修改已发布 revision 历史；新 revision 的 `down_revision` 指向当前 head（当前 `0003_user_ai_settings`）。
- 每个 revision 同时提供可执行 `upgrade()` 与 `downgrade()`；新增列给默认值或分步迁移，评估锁表与旧版本兼容。
- 表/字段变更同步更新对应模块 `repository.py`、模块 README、[docs/architecture.md](../../docs/architecture.md)、[docs/api-contract.md](../../docs/api-contract.md)（若字段暴露）与 [database/README.md](../../database/README.md) 归属表。
