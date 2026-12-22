# identity 身份与权限模块

职责：学生注册、通用登录、角色切换/教师认证、管理员用户搜索与角色授予/撤销、个人资料读写、管理员 bootstrap。

- 拥有表：`users`（含正式 admin 角色；无 openid、无 total_score）。
- 内部文件：`router.py`（/api/common 下 auth/profile/admin 路由）、`schemas.py`（请求与 AuthResult/ProfileResponse 等 DTO）、`service.py`（IdentityService）、`repository.py`（接收 conn 的 SQL）。
- 公开能力：`public.py::IdentityPublicApi.list_student_basics()`，供 insight 组合排行榜。
- 外部依赖：`core.security.passwords/tokens`、`Settings.admin_*/teacher_auth_code`。认证装饰器在 core，本模块只签发/校验密码与角色数据。
- 关键规则：手机号 11 位数字、密码 8～128、仅学生可注册、手机号唯一冲突 409、教师认证码常量时间比较、管理员不可切换/被修改角色、学生资料必须专业、教师昵称=真实姓名、管理员资料只读。详见 docs/product-design.md。
- 测试：`tests/test_identity_service.py`、`tests/test_http_contract.py`、`tests/test_integration_mysql.py`。
