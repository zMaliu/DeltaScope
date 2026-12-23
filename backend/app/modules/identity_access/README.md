# identity_access · 身份、课程与权限模块

> 路径：`backend/app/modules/identity_access/`
> 产品对应：身份、角色、资料（产品 v2.0 的课程/教学班/成员模型尚未实现，见 [产品设计与业务规则](../../../../product/product-design.md) 第 3 节、Q03/Q18）
> 状态：MVP 已实现；角色即时生效、微信登录、密码重置等为目标/待确认项。

## 1. 职责

- 学生注册、账号/手机号登录、登录身份校验；
- 教师认证码切换教师、教师自降级为学生；
- 管理员按账号搜索用户、授予/撤销教师角色；
- 个人资料读取与整体更新（真实姓名、学院、专业、头像等）；
- 部署 CLI `bootstrap-admin` 创建初始管理员。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `identity_access`，前缀 `/api/identity-access`；注册/登录/切换角色/管理员/资料路由与 DTO 包装 |
| `schemas.py` | 请求模型：`RegisterRequest`、`LoginRequest`、`SelectRoleRequest`、`AccountRequest`、`ProfileUpdateRequest`；响应 DTO：`AuthResult`、`UserSummary`、`AdminRoleResult`、`ProfileResponse` |
| `service.py` | `IdentityAccessService`：用例编排、密码哈希/校验、角色与资料规则、管理员 bootstrap；依赖 `Database`、`TokenService`、`Settings` |
| `repository.py` | 接收 `conn` 的参数化 SQL：按账号/ID 查询、创建用户、更新角色/资料、搜索用户、列出学生基础信息 |
| `public.py` | `IdentityAccessPublicApi` Protocol：`list_student_basics()`，供 `learning_archive` 组合排行榜 |

## 3. HTTP 接口

| 方法 | 路径 | 认证/角色 | 请求 → 响应（`data`） |
|---|---|---|---|
| POST | `/api/identity-access/auth/register` | 公开 | `RegisterRequest`（手机号或账号、密码、role 仅 student）→ `AuthResult`（含 token） |
| POST | `/api/identity-access/auth/login` | 公开 | `LoginRequest`（account 或 phone、password、可选 role 限定）→ `AuthResult` |
| POST | `/api/identity-access/auth/select-role` | Bearer 任意非管理员 | `SelectRoleRequest`（target_role、teacher_auth_code）→ 新 `AuthResult` |
| GET | `/api/identity-access/admin/users/search?keyword=` | admin | → `UserSummary[]`（账号模糊匹配，按 id 倒序最多 20 条） |
| POST | `/api/identity-access/admin/role/teacher/grant` | admin | `AccountRequest{account}` → `{account, role:"teacher"}` |
| POST | `/api/identity-access/admin/role/teacher/revoke` | admin | `AccountRequest{account}` → `{account, role:"student"}` |
| GET | `/api/identity-access/profile/me` | Bearer | → `ProfileResponse` |
| POST | `/api/identity-access/profile/update` | Bearer 非管理员 | `ProfileUpdateRequest` → `ProfileResponse` |

成功统一 `{"code":0,"data":...}`；参数校验失败由 Pydantic 全局处理返回 400 明细；`ValueError` → 400；`ConflictError` → 409。

## 4. 数据所有权

拥有 `users` 表（由 Alembic `0001_initial_schema` 创建）：

- `id BIGINT PK`、`account VARCHAR(64) UNIQUE NOT NULL`、`password_hash`、`nickname`、`avatar_url`、`role ENUM('teacher','student','admin')`；
- 资料列：`school`、`college`、`major`、`grade`、`class_name`、`real_name`；`created_at/updated_at`；`idx_users_role`。
- 不存储微信 openid，不存储 `total_score`（总分是 `weekly_practice` 的 `student_scores` 投影）。

## 5. 关键规则与流程

- **注册**：仅学生；手机号或账号至少一个；手机号只保留数字且须 11 位；密码 8～128；先查重（读连接）再创建（写事务），唯一键冲突 `IntegrityError` 映射 `ConflictError(409)`；密码使用 PBKDF2 哈希。
- **登录**：账号或手机号 + 密码；`phone` 字段走数字规范化；验证失败统一“手机号或密码错误”；可选 `role` 与数据库实际角色不一致时报错；成功签发含 `user_id、role、phone、exp` 的 HMAC 令牌。
- **角色切换/教师认证**：`select_role` 仅允许 student/teacher；目标为 teacher 时用 `hmac.compare_digest` 比较 `TEACHER_AUTH_CODE`；在事务内更新 `users.role` 并按新角色重签令牌；管理员拒绝切换。
- **管理员操作**：搜索/授予/撤销需要 `admin` 角色；目标账号不存在报错；目标为 admin 时拒绝修改；授予写 `teacher`，撤销写 `student`。
- **个人资料**：整体更新语义；真实姓名与学院必填；学生专业必填、昵称空时默认真实姓名；教师昵称强制等于真实姓名；管理员只读；写入事务后重新读取返回 `ProfileResponse`。
- **bootstrap-admin**：`IdentityAccessService.bootstrap_admin()` 由 `python manage.py bootstrap-admin/setup` 调用；读取 `ADMIN_ACCOUNT/ADMIN_PASSWORD/ADMIN_NICKNAME` 创建正式 `admin` 用户；同账号已是管理员则幂等返回，不是管理员则报错；修改环境变量不会重置已存在管理员密码。

## 6. 依赖与边界

- 依赖 `app.core.database.Database`、`app.core.security.passwords/tokens`、`app.core.config.Settings`、`app.core.errors.ConflictError`；认证装饰器在 `app/core/auth.py`。
- 被 `learning_archive` 通过 `public.py` 读取学生基础资料；不导入其他业务模块内部。
- **已知边界**：令牌角色不回查数据库，管理员撤销教师/用户自降级后旧令牌在过期前（默认 7 天）仍有效；无登录/认证码限流与失败审计；无密码重置/账号注销；无微信一键登录/openid；个人资料与课程/教学班/选课无正式关系（仅自由文本 `class_name` 等）。

## 7. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_identity_access_service.py` | 注册/登录/角色切换/管理员操作/资料 Service 规则 |
| `backend/tests/test_http_contract.py` | identity-access 路由校验、角色访问、DTO 与错误包 |
| `backend/tests/test_integration_mysql.py` | 管理员 bootstrap 幂等、注册/重复 409、登录、教师认证切换、资料更新、管理员搜索/授予/撤销 |
| `frontend/tests/services.test.js`（identity-access） | 前端 service URL/方法/请求体契约 |

## 8. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 3、5.5.1 节 · [身份、课程与权限模块详细设计](../../../../product/modules/identity-access.md)
- 关联待确认：Q03、Q15、Q18
- [架构设计](../../../../docs/architecture.md) · [接口契约](../../../../docs/api-contract.md) · [后端开发说明](../../../README.md) · [模块索引](../README.md)
