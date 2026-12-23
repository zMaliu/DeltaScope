# 后端业务模块索引（backend/app/modules/）

> 每个业务模块是独立目录，内部固定分层 `router → schemas / service → repository`，需要跨模块读取时提供 `public.py` Protocol；模块 README 记录该模块的接口、数据、规则、测试与已知边界。
> 业务目标与目标规则见 [产品设计与业务规则](../../../product/product-design.md)；整体架构见 [架构设计](../../../docs/architecture.md)；后端总入口见 [backend/README.md](../../README.md)。

## 1. 模块一览

| 模块目录 | 中文名 | 对应产品场景（v2.0） | 拥有的数据 | 路由前缀 | 公开能力（public.py） | 模块 README |
|---|---|---|---|---|---|---|
| `identity` | 身份与权限 | SuperMath AI / 全部场景的账号、角色、课程成员基础 | `users` | `/api/common`（auth/profile/admin） | `IdentityPublicApi.list_student_basics()` | [identity/README.md](identity/README.md) |
| `assessment` | 周题与批改 | 周题精练（MVP） | `questions`、`submissions`、`student_scores` | `/api/student`、`/api/teacher`（题目/答卷） | `AssessmentPublicApi`：提交统计、周批改汇总、总分映射 | [assessment/README.md](assessment/README.md) |
| `community` | 社区论坛 | 智库共研（MVP 仅帖子） | `forum_posts` | `/api/student/forum*` | 无 | [community/README.md](community/README.md) |
| `learning` | 学习内容 | 学习资源与知识图谱支撑 | `learning_resources`、`knowledge_nodes` | `/api/student/resources*`、`/api/student/knowledge-graph` | 无 | [learning/README.md](learning/README.md) |
| `insight` | 学情洞察 | 个人学习档案 / 错题库 / 学情洞察（当前仅事件计数、看板、排行） | `learning_events` | `/api/common/ranking`、`/api/student/learning-dashboard` | `InsightPublicApi.record_activity(..., conn=None)` | [insight/README.md](insight/README.md) |
| `media` | 媒体上传与访问 | 图片上传/作答图片/题图 | `UPLOADS_DIR` 文件（无表） | `/api/common/upload`、`/uploads/<path>` | 无 | [media/README.md](media/README.md) |

## 2. 依赖方向（无环）

```text
                ┌──────────────────────┐
                │        core          │◀──── 所有模块只依赖 core 机制
                └──────────────────────┘
identity ◀── assessment ◀── insight ◀── community
    ▲                           ▲
    └───────────────────────────┘
learning：仅依赖 core（无跨模块依赖）
media：仅依赖 core（Settings / 文件系统）
```

- `insight` 构造注入 `AssessmentPublicApi`、`IdentityPublicApi`，在应用层组合排行榜/看板读模型，不跨模块 JOIN 业务表。
- `community` 发布帖子时在同一事务内调用 `insight.record_activity(..., conn=conn)` 写学习事件。
- `container.py` 负责装配具体 Service；模块之间只依赖接口 Protocol。
- 注意：`assessment` 的数据表有 `teacher_id/student_id/user_id` 外键引用 `users`，这是数据层对 identity 的依赖；`assessment` 代码不导入 identity 模块。

## 3. 强制规则（由 `backend/tests/test_architecture.py` 部分守护）

1. `core` 不导入 `app.modules`；模块跨模块导入只允许 `app.modules.<other>.public`。
2. 跨模块同步调用公开 Protocol；不引入事件总线/消息队列（见 [ADR-0001](../../../docs/adr/ADR-0001-modular-monolith.md)）。
3. 路由只做 HTTP 解析、权限、DTO 包装；不写 SQL、不写业务文件。
4. Service 拥有业务规则与事务边界（`connection()`/`transaction()`）；Repository 只接收 `conn` 并执行参数化 SQL，不 commit/rollback。
5. 一个业务概念只能有一个模块写入；派生的 `student_scores` 由 `assessment` 独占维护，`users` 不存总分。
6. 跨模块读取先在目标模块 `public.py` 增加最小 Protocol 方法并在 Service 实现；不导入其他模块的 service/repository/router/schemas/models。
7. 新增外部依赖放 `core` 能力或对应模块适配器，经 `Container` 注入；不提前预留未使用接口。

> 说明：架构测试主要检查导入方向与遗留目录；事务/SQL 放置等规则由代码评审、模块 README 与集成测试共同保证。

## 4. 新增/调整模块检查表

- [ ] 确认业务归属（先看产品规则与模块索引，避免把规则写入错误模块）。
- [ ] 新建模块目录：`router.py、schemas.py、service.py、repository.py、README.md`；需要对外读取时增加 `public.py`，需要领域数据对象时增加 `models.py`。
- [ ] 在 `backend/app/container.py` 实例化 Service 并在 `blueprints()` 注册蓝图；跨模块依赖只传 Protocol。
- [ ] 新表/字段变更通过新增 Alembic revision（`backend/migrations/versions/`），提供 upgrade/downgrade 与必要外键/索引，更新 [database/README.md](../../../database/README.md) 归属表。
- [ ] 补测试：Service 单测（FakeDb/monkeypatch）、HTTP 契约测试（真实 router + 假 service）、涉及 SQL/约束/事务时补 MySQL 集成测试；前端新增接口同步补 `services.test.js`。
- [ ] 更新本索引、[backend/README.md](../../README.md)、[docs/architecture.md](../../../docs/architecture.md)、[docs/api-contract.md](../../../docs/api-contract.md) 与对应产品文档（`product/modules/` 如已创建）。
- [ ] 运行 ruff/black/mypy/pytest 与前端检查（见 [测试策略](../../../docs/testing.md)）。

## 5. 与产品 v2.0 的关系

当前代码仍是 v1.0 的六个模块。产品 v2.0 中的 SuperMath AI 调度、RAG/Lean、知识卡、交互研习、错题库/学习档案、课程/教学班、回复互动等属于【目标规则】，尚未创建后端模块；启动这些迭代前，先按产品文档附录 A 确认待定口径，再在 `container.py`/新模块中按上述规则落地，不在现有模块内堆放跨领域逻辑。
