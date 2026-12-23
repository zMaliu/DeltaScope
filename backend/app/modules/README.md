# 后端业务模块索引（backend/app/modules/）

> 后端模块已按产品模块重新对齐：**目录名 = 产品模块 slug 的 snake_case**；API 前缀 `/api/<产品 slug>`；前端 `services/<产品 slug>.js` 与之一一对应。
> 产品规则见 [产品设计与业务规则](../../../product/product-design.md)、[产品模块详细设计](../../../product/modules/README.md)；接口契约见 [api-contract.md](../../../docs/api-contract.md)。

## 1. 模块一览（8 个产品模块）

| 模块目录 | 产品模块 | 实现状态 | 拥有的数据 | API 前缀 | 公开 Protocol（public.py） | README |
|---|---|---|---|---|---|---|
| `identity_access` | 身份、课程与权限（identity-access） | MVP 已实现 | `users` | `/api/identity-access` | `IdentityAccessPublicApi.list_student_basics()` | [README](identity_access/README.md) |
| `weekly_practice` | 周题精练（weekly-practice） | MVP 已实现（图片作答/批改） | `questions`、`submissions`、`student_scores` | `/api/weekly-practice/student`、`/api/weekly-practice/teacher` | `WeeklyPracticePublicApi`：提交统计、周批改汇总、总分映射 | [README](weekly_practice/README.md) |
| `knowledge_commons` | 智库共研（knowledge-commons） | MVP 已实现（帖子列表/详情/发帖） | `forum_posts` | `/api/knowledge-commons` | 无（调用 `learning_archive.public` 记事件） | [README](knowledge_commons/README.md) |
| `learning_content` | 学习内容与知识图谱（learning-content） | MVP 已实现（目录/节点） | `learning_resources`、`knowledge_nodes` | `/api/learning-content` | 无 | [README](learning_content/README.md) |
| `learning_archive` | 学习档案与学情洞察（learning-archive） | MVP 部分实现（看板/排行） | `learning_events` | `/api/learning-archive` | `LearningArchivePublicApi.record_activity(..., conn=None)` | [README](learning_archive/README.md) |
| `media_upload` | 图片上传与访问（media-upload） | MVP 已实现（上传/读取） | `UPLOADS_DIR` 文件（无表） | `/api/media-upload`、`/uploads/*` | 无 | [README](media_upload/README.md) |
| `supermath_ai` | SuperMath AI 智能中枢（supermath-ai） | **API 驱动入口已实现**（Provider 配置/加密/Chat）；编排/OCR/RAG/Lean/验证/记忆为目标 | `user_ai_settings`（用户 AI 配置，Key 加密） | `/api/supermath-ai`（`/provider*`、`/chat`） | 暂无（目标实现时按需增加） | [README](supermath_ai/README.md) |
| `interactive_study` | 交互研习（interactive-study） | **接口骨架（501）** | 目标：会话/步骤等（未建表） | `/api/interactive-study` | 暂无（后续按需增加） | [README](interactive_study/README.md) |

## 2. 依赖方向（无环）

```text
                   ┌──────────────────────────────┐
                   │            core              │◀── 所有模块只依赖 core 机制
                   └──────────────────────────────┘
identity_access ◀── weekly_practice ◀── learning_archive ◀── knowledge_commons
       ▲                                    ▲
       └────────────────────────────────────┘
learning_content：仅依赖 core（无跨模块依赖）
media_upload：仅依赖 core（Settings / 文件系统）
supermath_ai（已实现 AI API 驱动入口）：内部依赖 core/Database/Settings 与自有 client/crypto/repository；目标编排能力实现时通过 public Protocol 读取档案/周题/知识库，不跨模块写表
interactive_study（骨架）：目标依赖 learning_archive / learning_content / supermath_ai 的公开接口与 AI 能力
```

- `learning_archive` 构造注入 `WeeklyPracticePublicApi`、`IdentityAccessPublicApi`，在应用层组合排行榜/看板读模型，不跨模块 JOIN。
- `knowledge_commons` 发布帖子时在同一事务内调用 `learning_archive.record_activity(..., conn=conn)` 写学习事件。
- `weekly_practice` 数据表有外键引用 `users`（identity_access），代码层不导入 identity_access 模块。
- `supermath_ai` 已实现用户/官方双通道 AI Provider 配置（`GET/PUT/DELETE /provider`）、连接测试（`POST /provider/test`）与 `POST /chat`（OpenAI 兼容调用，返回 `AI_GENERATED`）；API Key 加密存于 `user_ai_settings`，不回显明文。
- `interactive_study` 当前为接口骨架：`router.py` 做认证/参数校验后调用 service 占位方法抛出 `NotImplementedError`，由全局错误处理器映射 HTTP 501；不访问数据库、不调用 AI。

## 3. 强制规则（`backend/tests/test_architecture.py` 部分守护）

1. `core` 不导入 `app.modules`；模块跨模块导入只允许 `app.modules.<other>.public`。
2. 跨模块同步调用公开 Protocol；不引入事件总线/消息队列（见 [ADR-0001](../../../docs/adr/ADR-0001-modular-monolith.md)）。
3. 路由只做 HTTP 解析、权限、DTO 包装；不写 SQL、不写文件。
4. Service 拥有业务规则与事务边界（`connection()`/`transaction()`）；Repository 只接收 `conn` 并执行参数化 SQL，不 commit/rollback。
5. 一个业务概念只能有一个模块写入；派生 `student_scores` 由 `weekly_practice` 独占维护，`users` 不存总分。
6. 跨模块读取先在目标模块 `public.py` 增加最小 Protocol 方法并在 Service 实现；不导入其他模块内部文件。
7. 新增外部依赖放 `core` 或对应模块适配器，经 `Container` 注入；不提前预留未使用接口。
8. 骨架模块（`supermath_ai`/`interactive_study`）只暴露接口草案并明确返回 501，不得写伪成功响应或伪造 AI/Lean 验证状态。

## 4. 新增/调整模块检查表

- [ ] 确认产品模块归属：[product/modules/README.md](../../../product/modules/README.md) 与总纲。
- [ ] 新建 `app/modules/<product_slug_snake>/`：`__init__.py、router.py、schemas.py、service.py、repository.py、README.md`；需要对外读取时增加 `public.py` Protocol，需要领域对象时增加 `models.py`。
- [ ] 在 `backend/app/container.py` 实例化 Service 并在 `blueprints()` 注册；跨模块依赖只传 Protocol。
- [ ] 新表/字段变更通过新增 Alembic revision，提供 upgrade/downgrade 与外键/索引，更新 [database/README.md](../../../database/README.md)。
- [ ] 补测试：Service 单测、HTTP 契约测试（含角色/参数/501 骨架）、涉及 SQL/约束/事务时补 MySQL 集成；前端同步 `services.test.js`。
- [ ] 同步更新本索引、[backend/README.md](../../README.md)、[docs/architecture.md](../../../docs/architecture.md)、[docs/api-contract.md](../../../docs/api-contract.md)、前端 service 与对应产品模块文档。
