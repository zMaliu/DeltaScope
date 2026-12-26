# learning_archive · 学习档案与学情洞察模块

> 路径：`backend/app/modules/learning_archive/`
> 产品对应：个人学习档案 / 错题库 / 学情洞察（当前仅 MVP：行为事件计数、学情看板、公开排行榜；档案/错题库/掌握度/推荐为目标规则，见 [产品设计与业务规则](../../../../product/product-design.md) 第 5.4 节）
> 状态：事件/看板/排行已实现，并在迁移 0004 新增 **个人错题库**（AI 归因写入、重复错因计数、待确认/已确认/已校正、检索给交互研习）；`resource_view` 仍恒为 0，精细掌握度未实现。详见 [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)。

## 1. 职责

- 拥有并写入 `learning_events`（学习行为事件）；
- 提供 `record_activity(..., conn=None)` 供其他模块（目前 knowledge_commons）记录事件，可复用调用方事务连接；
- 学情看板：按当前学生统计事件计数 + weekly_practice 提交统计，返回四个展示维度、固定建议与结构化 `stats`；
- 公开排行榜：通过 identity_access/weekly_practice 的 public Protocol 取全体学生基础信息、周批改汇总、总分投影，在应用层组合排序。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 导出 `learning_archive_ranking`（前缀 `/api/learning-archive`：公开排行榜 `/ranking`）与 `learning_archive_student`（前缀 `/api/learning-archive`：学习看板 `/dashboard`，需 student） |
| `schemas.py` | `DashboardStats`、`DashboardDimension`、`DashboardResponse`、`RankingRow` |
| `service.py` | `LearningArchiveService(db, content=None)`：只拥有学习事件与错题库（`save_mistakes`、`list_mistakes`、`retrieve_mistakes`、`correct_mistake`、`get_event_counts`、`get_overview_snapshot`）；知识点解析经 `LearningContentPublicApi`，不再依赖 weekly/identity |
| `repository.py` | 事件写入/计数；错题写入/聚合更新/确认/按知识点或关键词检索；知识点词表读取 |
| `public.py` | `LearningArchivePublicApi`：`record_activity`、`get_event_counts`、`get_overview_snapshot`、`save_mistakes`、`list_mistakes`、`retrieve_mistakes`、`correct_mistake` |

## 3. HTTP 接口

| 方法 | 路径 | 认证/角色 | 响应 `data` |
|---|---|---|---|
| GET | `/api/learning-archive/ranking?limit=50` | **公开（无鉴权）** | `RankingRow[]`：`user_id、nickname、avatar_url、week_score、total_score、question_id、teacher_comment`；`limit` 限制 1～100 |
| GET | `/api/learning-archive/dashboard` | student | `{dimensions:[{label,value,percent}], suggestions:string[], stats:{submitted,graded,forum_posts,resource_views}}` |
| GET | `/api/learning-archive/mistakes?limit=50` | student | 本人 `MistakeResponse[]`（含来源、错因、知识点、置信度、确认状态、复现次数） |
| POST | `/api/learning-archive/mistakes/<id>/correct` | student（仅本人） | `{status:"confirmed"\|"corrected"\|"pending", error_tag?, error_detail?}` → `MistakeResponse` |

## 4. 数据所有权

拥有 `learning_events` 表：`id BIGINT PK`、`user_id`（FK users ON DELETE CASCADE）、`event_type VARCHAR(32)`、`target_type VARCHAR(32)`、`target_id BIGINT NULL`、`metadata JSON NULL`（当前未写入/读取）、`created_at`；索引 user_id/event_type/created_at。不拥有业务表 `submissions`、`student_scores`、`users`、`forum_posts` 等，只通过 public 读模型获取数据。

## 5. 关键规则与流程

### 5.1 事件写入

- `record_activity(...)`：`conn is not None` 时直接调用 `repo.insert_learning_event(conn, ...)`（不自行提交，由调用方事务负责）；`conn is None` 时自开 `db.transaction()` 写入并提交。
- 当前业务触发点只有 `knowledge_commons.publish_forum_post` → `record_activity(user_id, "forum_post", "forum_post", post_id, conn=conn)`；`resource_view` 没有上报接口。

### 5.2 学情看板

- `get_dashboard(user_id)`：`_event_counts` 用一次 `connection()` 读取事件计数 → `weekly_practice.get_student_submission_stats(user_id)` 另开连接读取提交/批改数；`forum_posts = counts.get("forum_post",0)`，`resource_views = counts.get("resource_view",0)`。
- 四个维度固定：每周一题（提交数 ×25 封顶 100）、批改反馈（已批改数 ×25 封顶）、论坛活跃（发帖数 ×20 封顶）、资源学习（浏览数 ×15 封顶）；`value` 为中文展示文案；`suggestions` 三条固定文本（其中提到“学情预测”但无预测实现）。
- `stats` 是前后端约定的结构化口径，前端统计卡片只读 `stats` 数值字段，不解析中文文案。

### 5.3 排行榜

- 取 `identity_access.list_student_basics()`（当前所有 `role='student'` 用户）→ `weekly_practice.get_weekly_graded_summary()`（按题目 deadline 所在周聚合）→ `weekly_practice.get_total_score_map()`（读 `student_scores`）。三次读取各自连接，非同一数据库快照。
- 对每个学生构造 `week_score`（无记录为 0）、`total_score`（无投影为 0）、`question_id`、`teacher_comment`；排序键 `(无周积分记录, -week_score, first_submit_time 或 datetime.max, user_id)`，最后截取 `limit`。
- `teacher_comment` 来自周汇总 `MAX(teacher_comment)`；公开接口原样返回所有学生评语，前端仅对当前用户展示弹窗，属于已知隐私/契约边界。

## 6. 依赖与边界

- 构造注入 `WeeklyPracticePublicApi`、`IdentityAccessPublicApi`（仅导入 `app.modules.*.public`）；不跨模块 SQL JOIN。
- `record_activity` 的可选 `conn` 是跨模块事务参与口：调用方传 `conn` 时必须处于自己的事务上下文；若传普通连接则既不提交也不报错，扩展时需谨慎。
- 已知边界：`resource_view` 恒 0；看板提交数为全历史累计、百分比为线性经验值、建议固定；`metadata`/`target_type/target_id` 只写不读；公开排行榜暴露教师评语、先全量取数再内存排序、周口径依赖数据库 `YEARWEEK(NOW())`；均为产品 v2.0 治理项。
- 产品目标（档案/错题库/知识卡/掌握度/KPI）尚未落库，见产品文档第 5.4 节、Q07/Q08/Q13/Q15/Q16/Q19。

## 7. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_learning_archive_service.py` | 排行榜稳定排序与缺省值、看板 stats/固定维度、record_activity 复用调用方 conn |
| `backend/tests/test_integration_mysql.py` | 发帖产生事件、看板 stats、排行总分与周积分读取 |
| `backend/tests/test_http_contract.py` | 排行/看板路由响应 DTO 与权限 |
| `frontend/tests/services.test.js` | `learning_archive.js` 接口 URL/查询参数契约 |

## 8. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 5.4、5.5.3 节 · [个人学习档案与学情洞察模块详细设计](../../../../product/modules/learning-archive.md)
- [架构设计](../../../../docs/architecture.md) · [接口契约](../../../../docs/api-contract.md) · [后端开发说明](../../../README.md) · [模块索引](../README.md)
