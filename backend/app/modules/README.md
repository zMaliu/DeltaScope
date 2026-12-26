# 后端业务模块索引（backend/app/modules/）

> 后端模块已按产品模块重新对齐：**目录名 = 产品模块 slug 的 snake_case**；API 前缀 `/api/<产品 slug>`；前端 `services/<产品 slug>.js` 与之一一对应。
> 产品规则见 [产品设计与业务规则](../../../product/product-design.md)、[产品模块详细设计](../../../product/modules/README.md)；接口契约见 [api-contract.md](../../../docs/api-contract.md)。

## 1. 模块一览（8 个产品模块）

| 模块目录 | 拥有的表 | 对外公开能力（public.py） | 路由前缀 |
|---|---|---|---|
| `identity_access` | `users` | `list_student_basics()`、`get_users_basics(user_ids)` | `/api/identity-access` |
| `learning_content` | `learning_resources`、`knowledge_nodes` | `get_knowledge_node`、`list_knowledge_points`、`find_knowledge_point_id` | `/api/learning-content` |
| `learning_archive` | `learning_events`、`learning_mistakes` | `record_activity`、`get_event_counts`、`get_overview_snapshot`、`save_mistakes`、`list_mistakes`、`retrieve_mistakes`、`correct_mistake` | `/api/learning-archive`（错题；dashboard/ranking 由 read_models 提供） |
| `weekly_practice` | `questions`、`submissions`、`student_scores` | `get_student_submission_stats`、`get_weekly_graded_summary`、`get_total_score_map`、`get_question_by_id`、`get_weekly_snapshot` | `/api/weekly-practice/student`、`/teacher` |
| `knowledge_commons` | `forum_posts`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` | `search_published_cards`、`get_public_cards_overview` | `/api/knowledge-commons` |
| `interactive_study` | `study_sessions`、`study_steps` | `get_overview_snapshot` | `/api/interactive-study` |
| `supermath_ai` | `user_ai_settings`、`ai_tasks` | 类型化任务：`weekly_hint`、`get_latest_weekly_review`、`generate_weekly_review`、`organize_knowledge_card`、`run_study_turn`、`summarize_study_session`、`get_provider_status` | `/api/supermath-ai`（`/overview` 由 read_models 提供） |
| `media_upload` | 无（`UPLOADS_DIR` 文件） | 无 | `/api/media-upload`、`/uploads/*` |

## 2. 依赖方向（无环）

```text
core
identity_access      learning_content      media_upload      supermath_ai
       ▲                     ▲                                   ▲
       │                     │                                   │
       │              learning_archive ◀── weekly_practice ─────┘
       │                     ▲                    ▲
       │                     │                    │
       └──── knowledge_commons ───────────────────┘
                             ▲
                       interactive_study
                             ▲
                  app.read_models（只读聚合，仅依赖 public API、无 SQL）
```

- `weekly_practice` 依赖 `supermath_ai / learning_archive / learning_content` 的 public API；`learning_archive` 只依赖 `learning_content.public`。
- `knowledge_commons` 依赖 `identity_access / learning_content / learning_archive / supermath_ai` 的 public API；作者信息由 identity 批量补齐，知识点来自 content。
- `interactive_study` 依赖 `supermath_ai / learning_archive / learning_content / weekly_practice / knowledge_commons` 的 public API；内部拆分 `context.py`（证据组装）、`policy.py`（纯阶段/提示规则）。
- `supermath_ai` 的 `tasks.py` 独占提示词模板、JSON 解析与归一化；业务模块只调用类型化任务方法。`client.py / crypto.py / repository.py` 为其内部实现。
- `app/read_models/learning_insights.py`（dashboard/ranking）和 `learning_hub.py`（SuperMath 总览）只组合 public API，不访问数据库、不写表。

## 3. 强制规则（`backend/tests/test_architecture.py` 自动守护）

1. `core` 不导入 `app.modules`；模块跨模块导入只允许 `app.modules.<other>.public`。
2. **SQL 表所有权**：模块源码中的 SQL 只能引用自有表（见 `OWNED_TABLES`）；跨模块表查询会使测试失败。
3. **依赖图无环**：跨模块 public 导入图必须为 DAG；禁止 `configure_*` 运行期 setter；全部依赖经 `Container` 构造函数注入。
4. **只读聚合**：`app.read_models/` 只允许导入模块 public 协议且禁止 SQL；业务模块不得反向导入 read_models。
5. Service 拥有事务边界（`connection()`/`transaction()`）；Repository 只接收 `conn` 并执行参数化 SQL；Router 只做 HTTP/鉴权/DTO。
6. 跨模块读取先在目标模块 `public.py` 增加最小 Protocol 方法并在 Service 实现；不导入其他模块内部文件。
7. 新表/字段通过 Alembic revision 管理并更新 `database/README.md`；AI 提示词/输出 JSON 协议只能放在 `supermath_ai/tasks.py`，业务模块不得自行拼 Prompt 或解析模型 JSON。

## 4. 新增/调整模块检查表

- [ ] 确认产品模块归属与表所有权；新增表同步 `OWNED_TABLES` 与迁移。
- [ ] 只通过构造函数注入 public Protocol；不得引入新的模块依赖环或运行期 setter。
- [ ] 只读组合逻辑放 `app/read_models/`；需要跨模块数据时给目标模块加 public 查询方法。
- [ ] 如需调用模型，给 `supermath_ai.public` 增加类型化任务方法并在 `tasks.py` 管理 Prompt/解析，业务模块不接触 Prompt。
- [ ] 补 Service/HTTP 契约/架构测试与前端 `services.test.js`；同步本索引、架构、接口契约与模块 README。
