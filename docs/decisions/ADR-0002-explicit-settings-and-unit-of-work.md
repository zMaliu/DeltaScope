# ADR-0002：显式配置、组合根与 UnitOfWork

- 状态：已采纳
- 日期：2026-12-22
- 相关：`app/core/config.py`、`app/core/database.py`、`app/container.py`

## 背景

业务模块需要可测试、可替换的配置与依赖；涉及多表写入的用例需要统一事务边界，并在测试中隔离外部服务。

## 决策

1. 使用 frozen dataclass `Settings.from_env()` 集中读取与校验环境；业务模块和 TokenService 只接受注入的 Settings/参数。
2. `Container(settings)` 作为唯一组合根手工装配服务与路由，不引入 DI 框架。
3. 使用 PyMySQL 参数化 SQL。`Database` 负责连接与事务上下文（UnitOfWork），Repository 只接收 `conn`，Service 决定事务边界与连接复用。

## 后果

- 正面：测试可注入临时 Settings/Container/假服务；事务一致性与原子性由 service 明确掌控；结构简单、易于理解。
- 约束：写用例必须在 `with self._db.transaction() as conn:` 上下文内完成并复用同一连接；未来高并发可将 Database 内部替换为连接池而不改业务接口。
