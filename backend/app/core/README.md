# core 技术基座

职责：配置、数据库连接与事务（UnitOfWork）、错误体系、HTTP 请求/响应辅助、鉴权装饰器、时钟类型、密码哈希与令牌签发。

- 不包含业务规则、不导入 `app.modules`。
- `Settings.from_env()` 是唯一环境读取点，生产校验在 `validate_production_config`。
- 仓储只接收 `conn`，事务由各模块 service 通过 `Database.transaction()` 控制。
- 任何新业务依赖都放入对应模块或显式适配器，不在 core 预留未使用接口。
