# 后端测试目录（backend/tests/）

> 测试策略、CI 与验收清单见 [docs/testing.md](../../docs/testing.md)；后端整体结构见 [backend/README.md](../README.md)。

## 1. 运行方式

```bash
cd backend
python -m pytest                                   # 无数据库依赖的单元/契约/架构测试（集成自动跳过）
python -m pytest tests/test_weekly_practice_service.py -v
RUN_DB_TESTS=1 python -m pytest                    # 需要真实 MySQL 8 与 DB_* 环境变量；执行迁移+集成
RUN_DB_TESTS=1 python -m pytest tests/test_integration_mysql.py -v
python -m pytest --cov=app --cov-report=term-missing
```

> 运行前需安装 `requirements-dev.txt` 并加载环境变量；当前应用工厂依赖 PyMySQL/Flask/Pydantic/Alembic。

## 2. 测试文件分工

| 文件 | 类型 | 覆盖内容/维护提示 |
|---|---|---|
| `conftest.py` | fixtures | `settings`（临时 uploads 目录、测试密钥）、`container`、`app`、`client`、`token_service`、`auth_headers`；不依赖数据库 |
| `test_core_security.py` | 单元 | PBKDF2 哈希/旧 SHA-256 兼容、令牌往返/篡改/错密钥/过期、生产配置校验与不随机补 `TOKEN_SECRET` |
| `test_identity_access_service.py` | Service 单测 | 注册/登录/角色切换/管理员操作/资料规则；用 FakeDb/monkeypatch 仓储 |
| `test_weekly_practice_service.py` | Service 单测 | 出题校验、提交规则、批改/重批差值、满分/缺记录拒绝、Service 不内联 SQL 断言 |
| `test_learning_archive_service.py` | Service 单测 | 排行榜组合排序/缺省、看板 stats/固定维度、`record_activity` 复用调用方 conn |
| `test_media_upload_service.py` | Service/HTTP 单测 | 保存上传、拒绝空/超限/非法扩展名、路径安全、HTTP 上传与读取 |
| `test_supermath_ai_service.py` | Service 单测 | AI Provider 加密保存/掩码/留空保留密钥、URL/私网校验、用户→官方→none 优先级、测试连接、Chat 提示词与 `AI_GENERATED`、502/503/504 错误映射 |
| `test_supermath_ai_client.py` | Client 单测 | Base URL 规范化、内网/回环主机拦截、OpenAI 兼容 `/chat/completions` 请求与 Bearer 头、HTTP 401/超时/非法响应错误映射 |
| `test_http_contract.py` | HTTP 契约 | Flask test client + 真实 router/容器、替换 service 边界：认证/角色、Pydantic 入参校验、统一响应/错误包、DTO 序列化；AI Provider/测试/Chat 路由与 Key 不回显；交互研习 501 骨架 |
| `test_architecture.py` | 静态架构守护 | AST 导入检查：遗留目录已移除、core 不导入 modules、跨模块仅 public、service 不导入其他模块内部 |
| `test_integration_mysql.py` | MySQL 集成（`RUN_DB_TESTS=1`） | 从空库迁移两次验证幂等、bootstrap-admin、注册/重复 409/登录/教师认证、出题/当前题/提交/重复/结果/待批改/详情/批改/重批/排行、资料、发帖/列表/详情/看板、资源/图谱、管理员搜索/授予/撤销、上传/读取、用户 AI Provider 配置保存/更新/关闭/删除（Key 不回显） |

## 3. 编写约定

- 无数据库依赖的 Service 测试使用 `FakeDb`（提供 `connection/transaction` 上下文管理器产出伪 `conn`）并 monkeypatch 模块 repository 函数；不 mock 真实 SQL 正确性。
- HTTP 契约测试使用 `app/client/container/token_service` fixtures，优先替换 `container.<module>.<method>` 返回固定数据，验证真实 router、Pydantic DTO、鉴权装饰器与全局错误处理；禁止依赖数据库状态。
- 涉及唯一约束、外键、事务回滚、迁移幂等、完整流程必须写入 `test_integration_mysql.py`（真实 MySQL，不用 mock）。
- 新增/修改业务规则时至少覆盖：正常路径、边界、失败路径；同步更新对应模块 README 与 [docs/testing.md](../../docs/testing.md)。
- 集成测试跳过条件：`pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", ...)`；CI 中由 `RUN_DB_TESTS=1` 与 MySQL service 强制执行（见 [.github/workflows/ci.yml](../../.github/workflows/ci.yml)）。
