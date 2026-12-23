# core 技术基座（backend/app/core/）

> core 只提供跨模块复用的技术机制，不包含业务规则，也不导入 `app.modules.*`。
> 业务目标与边界见 [产品设计与业务规则](../../../product/product-design.md)；整体架构见 [架构设计](../../../docs/architecture.md)；后端总入口见 [backend/README.md](../../README.md)。

## 1. 文件地图

| 文件 | 职责 | 关键内容/约束 |
|---|---|---|
| `config.py` | 环境配置与生产校验 | `Settings` frozen dataclass；`Settings.from_env()` 是唯一环境读取点；`db_config` 生成 PyMySQL 参数；`validate_production_config()` 强制生产提供 DB 密码（非 root）、≥32 位 `TOKEN_SECRET`、`ADMIN_PASSWORD`、`TEACHER_AUTH_CODE`、关闭 debug；生产不随机补 `TOKEN_SECRET` |
| `database.py` | 连接与 UnitOfWork | `Database.connect()` 每次新建 PyMySQL `DictCursor` 连接；`connection()` 只读、离开关闭；`transaction()` 成功 commit、异常 rollback、最终 close；无连接池 |
| `errors.py` | 业务异常体系 | `ApiError(message,status_code=400,code=400)`；子类 `AuthenticationError`(401)、`AuthorizationError`(403)、`ConflictError`(409)；由 `app/__init__.py` 全局错误处理器映射 HTTP JSON |
| `http.py` | 请求/响应辅助 | `json_object()` 要求 body 是 JSON 对象；`validated_json(model)` 用 Pydantic 模型校验并返回 `.dict()`；`ok(data)` 返回 `{"code":0,"data":...}` |
| `auth.py` | 认证装饰器 | `auth_required(role=None)` 解析 `Authorization: Bearer`，调用 `TokenService.verify_token`，校验 `user_id` 与角色集合，写入 `g.user_id/g.user_role/g.auth_payload`；角色不匹配抛 403；无身份 Header 回退 |
| `clock.py` | 时钟类型 | `Clock = Callable[[], datetime]`；`system_clock()` 返回 `datetime.now()`（无时区）；目前仅 `weekly_practice` 注入使用，其他时间仍由数据库 `NOW()` 产生 |
| `security/passwords.py` | 密码哈希/校验 | `hash_password`：PBKDF2-HMAC-SHA256、600,000 次迭代、16 字节随机盐，格式 `pbkdf2_sha256$iterations$salt$hex`；`verify_password` 兼容历史无盐 SHA-256（只读兼容，登录后不自动升级）；比较使用 `hmac.compare_digest` |
| `security/tokens.py` | 令牌签发/校验 | `TokenService(secret, expires_in)`；`create_token(payload, expires_in=None)` 生成 `base64url(payload).hex_hmac_sha256`，自动写入 `exp`；`verify_token` 校验签名（常量时间）、JSON 结构、过期时间；默认有效期 7 天（604800 秒） |

`app/__init__.py`（应用工厂、request_id、全局错误处理、健康检查）与 `app/container.py`（组合根）在 `core/` 之外，但依赖这里提供的 Settings、Database、TokenService、ApiError 等机制。

## 2. 关键机制说明

### 2.1 配置与依赖方向

- 业务模块、`TokenService` 不直接读 `os.environ`；需要配置时从构造函数接收 `Settings` 或具体参数。`Settings` 同时承载 AI 驱动配置：`ai_official_base_url/api_key/model`、`ai_request_timeout`、`ai_allow_private_base_url`、`ai_settings_secret`（见 `.env.example`）；`supermath_ai` 从注入的 Settings 读取，不在业务模块直接读环境变量。
- `core` 不得导入 `app.modules`；`tests/test_architecture.py` 自动检查。
- 不在 core 预留未使用接口；新的外部依赖（短信、对象存储、AI 供应商等）放到对应模块适配层或显式注入 `Container`（见 [开发规范](../../../docs/development-guide.md)）。

### 2.2 事务边界

- 只读：`with self._db.connection() as conn:`；写：`with self._db.transaction() as conn:`；同一事务内所有 repository 调用必须传同一个 `conn`。
- 跨模块共同写入由发起模块开事务，把 `conn` 传给其他模块的 public 方法（示例：`knowledge_commons.publish_forum_post` → `learning_archive.record_activity(..., conn=conn)`）。
- 当前每次 `connection()`/`transaction()` 新建连接，一次请求可能建立多条连接；后续可在 `Database` 内部替换为连接池而不改 Service 接口。

### 2.3 认证与令牌

- 令牌载荷含 `user_id`、`role`、`phone`、`exp`（Base64URL 明文可解码，不加密）。`auth_required(role)` 只信任令牌声明，不回查数据库。
- 角色授予/撤销/降级后旧令牌在过期前仍可能有效，这是当前已知安全边界（产品 v2.0 目标为角色变更即时生效，见产品文档第 7 节）。修改认证行为需同时更新测试与产品/架构文档。
- 密码兼容旧 SHA-256 哈希属于迁移期技术债；新增/修改密码逻辑必须保持 PBKDF2 主路径与常量时间比较。

### 2.4 错误与响应

- 业务层可直接抛 `ValueError("中文原因")` → 全局处理器返回 400；需要 401/403/409/业务码时使用 `ApiError` 子类；骨架模块 `supermath_ai`/`interactive_study` 抛 `NotImplementedError` → 全局处理器返回 501（仅用于未实现接口，不得用于正常业务）。
- 路由返回 `ok(DtoModel(**data).dict())`；未知异常统一 500，不返回堆栈，仅返回 `request_id` 并记录服务端日志。

## 3. 测试与修改指引

- 安全相关测试：`backend/tests/test_core_security.py`（密码哈希与旧哈希兼容、令牌篡改/过期/错密钥、生产配置校验与不随机补密钥）。
- 事务/SQL 行为主要由各模块 service 测试与 `test_integration_mysql.py` 验证（真实 MySQL）。
- 修改 `Settings` 字段/校验：同步更新 `.env.example`、[开发规范](../../../docs/development-guide.md)（环境变量表）、部署文档与 `test_core_security.py`。
- 修改令牌格式/认证：同步更新 `core/security/tokens.py`、`core/auth.py`、身份模块测试、接口契约与 `docs/architecture.md`；若要实现角色即时回查，需评估新增数据库依赖/缓存与性能。
- 修改错误映射/响应包：同步更新 `tests/test_http_contract.py`、接口契约与前端 `core/request.js` 错误处理约定。

## 4. 已知边界

- 无连接池；`Database` 每次上下文新建连接，规模增长时优先替换内部实现。
- 时间口径未统一：`clock.py` 只被 `weekly_practice` 使用，其他业务仍用数据库 `NOW()`；无时区原始时间在容器/用户时区不一致时会产生周界和截止偏差。
- 令牌为自研 HMAC 紧凑格式，非标准 JWT；无刷新令牌、无吊销列表、无版本号。
- 认证错误（过期/无效）统一 401 由上层 `AuthenticationError` 表达；旧令牌角色不回查。
