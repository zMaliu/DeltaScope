# knowledge_commons · 智库共研（论坛 MVP）

> 路径：`backend/app/modules/knowledge_commons/`
> 产品对应：**智库共研**（产品 v2.0 三场景之一）
> 当前状态：四频道帖子、回复、**SuperMath AI 知识卡草稿、作者编辑/确认发布/退回、公共知识卡库、相似讨论关联与版本记录**已实现；点赞/收藏/举报/审核与 Lean 标注未实现。详见 [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)。

## 1. 职责

- 返回固定四频道定义（提问答疑 `qa`、学习打卡 `checkin`、经验分享 `share`、师生指导 `mentor`）；
- 已发布帖子列表（按频道过滤、`created_at DESC, id DESC` 取最近 20 条）；
- 已发布帖子详情；
- 学生发帖：事务内写 `forum_posts` 并通过 learning_archive 同一连接记录 `learning_events(event_type='forum_post')`。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `knowledge_commons`，前缀 `/api/knowledge-commons`；三个路由均要求 `student` 角色（见下表） |
| `schemas.py` | `ForumPostRequest`、`ForumChannelResponse`、`ForumPostResponse`、`ForumHomeResponse`、`ForumPostCreatedResponse` |
| `service.py` | `KnowledgeCommonsService(db, learning_archive, ai=None)`：频道、帖子/回复、AI 整理、作者编辑/确认/退回、公共检索；仅作者可触发整理/确认，未确认草稿不进入公共列表 |
| `repository.py` | 帖子/回复、知识卡与版本快照、相似帖/已发布知识卡检索（参数化 SQL） |
| 跨模块 | 构造注入 `IdentityAccessPublicApi / LearningContentPublicApi / LearningArchivePublicApi / SuperMathAiPublicApi`；作者昵称经 identity 补齐、知识点来自 content、Prompt/JSON 归一化由 AI 模块负责；对外提供 `search_published_cards` 与 `get_public_cards_overview` |

## 3. HTTP 接口（均需 student 角色）

| 方法 | 路径 | 请求/查询 | 响应 `data` |
|---|---|---|---|
| GET | `/api/knowledge-commons/forum?channel=` | 可选频道过滤（不校验频道枚举，未知值返回空列表） | `{channels: ForumChannelResponse[], posts: ForumPostResponse[]}`，最多 20 条 |
| GET | `/api/knowledge-commons/forum/post/<int:post_id>` | 路径参数正整数 | `ForumPostResponse`；不存在/非 published 抛 `ValueError("帖子不存在或已下架")` → 400 |
| POST | `/api/knowledge-commons/forum/post` | `ForumPostRequest{title,content,channel,course}` | `{post_id}` |
| POST | `/api/knowledge-commons/forum/post/<id>/reply` | `{content 1~2000}` | `{reply_id}`；递增 `reply_count` 并写 `forum_reply` 事件 |
| POST | `/api/knowledge-commons/forum/post/<id>/organize` | 仅原作者 | 生成/更新待确认草稿，返回 `KnowledgeCardResponse` |
| GET | `/api/knowledge-commons/cards?scope=public\|mine&keyword=&course=` | student | 公共库仅 published；mine 为本人全部状态 |
| GET/PUT | `/api/knowledge-commons/cards/<id>` | 已发布/本人读取；PUT 仅原作者编辑并 +1 版本 | `KnowledgeCardResponse`（含 `source_refs/related_posts/revisions`） |
| POST | `/api/knowledge-commons/cards/<id>/confirm\|reject` | 仅原作者 | 确认发布（`AUTHOR_CONFIRMED`）或退回（移出公共库） |

## 4. 数据所有权

拥有 `forum_posts`、`forum_replies`、`knowledge_cards`、`knowledge_card_revisions` 表（后三张由迁移 0004 新增）：

- `id`、`author_id BIGINT NULL`（FK users，ON DELETE SET NULL；种子官方示例帖作者为 NULL）、`channel VARCHAR(32)`、`course VARCHAR(64)`、`title VARCHAR(128)`、`content TEXT`、`status ENUM('draft','published','archived')`（默认 published）、`reply_count INT`（预留，当前无回复写入）、`created_at/updated_at`；
- 索引：author/channel/status/created。
- 不拥有 `learning_events`（由 learning_archive 模块写入，经 public 方法复用当前事务连接）。

## 5. 业务规则与事务

- 发帖字段校验：`ForumPostRequest` 要求标题 4～128 字、正文 4～5000 字、频道枚举四选一（默认 `qa`）、课程 ≤64 字；Service 再 trim 标题/正文并检查长度至少 4 字、频道再次校验。
- 在 `db.transaction()` 内：`create_forum_post` 插入 `status='published'`（`created_at/updated_at=NOW()`）→ `learning_archive.record_activity(user_id, "forum_post", "forum_post", post_id, conn=conn)` 写 `learning_events`；帖子与学习事件同一事务提交/回滚。
- 列表/详情只返回 `status='published'`；列表默认最近 20 条，响应固定包含四频道 `{name,value,desc}` 与帖子数组。
- 当前只创建 `published` 帖子；`draft/archived` 枚举与审核/回复/点赞/收藏功能未实现（`reply_count` 恒为 0）。

## 6. 跨模块与依赖

- 只通过 `app.modules.learning_archive.public.LearningArchivePublicApi.record_activity(..., conn=conn)` 写学习事件；不导入 learning_archive 内部实现。
- 无其他模块读取论坛数据，不提供 `public.py`；`learning_archive` 看板中论坛发帖数来自 `learning_events` 的 `forum_post` 事件计数，不是直接查 `forum_posts`。
- `Container` 注入顺序：`IdentityAccessService`、`LearningContentService`、`LearningArchiveService(db, learning_content)` 先就绪，再构造 `KnowledgeCommonsService(db, identity_access, learning_content, learning_archive, supermath_ai)`；不再 JOIN `users`，Prompt/JSON 归一化交给 AI 模块。

## 7. 已知边界与目标差距

当前仅支持学生发帖/浏览（教师/管理员不能发帖）；无回复、点赞、收藏、置顶、搜索、举报、审核；频道硬编码在后端 Service 与前端 `core/constants.js`，需双端同步；无作者昵称/头像冗余字段，前端 `presenters/feed.js` 目前用“同学 {author_id}”占位。产品 v2.0 目标（AI 归类、相似讨论、待作者确认知识卡、公共知识库、Lean 步骤标注）均未实现，见产品文档 5.2 节、Q09/Q10/Q20。

## 8. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_http_contract.py` | 发帖入参校验、路由角色、统一响应/错误 |
| `backend/tests/test_integration_mysql.py` | 发帖、频道列表、详情、看板 forum_post 事件计数 |
| `frontend/tests/services.test.js` | `knowledge_commons.js` 三个接口的 URL/方法/字段契约 |

## 9. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 5.2 节 · [智库共研模块详细设计](../../../../product/modules/knowledge-commons.md)
- [架构设计](../../../../docs/architecture.md) · [接口契约](../../../../docs/api-contract.md) · [后端开发说明](../../../README.md) · [模块索引](../README.md)
