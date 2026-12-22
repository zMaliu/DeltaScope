# insight 学情洞察模块

职责：写入/统计学习行为事件；提供学情看板与公开排行榜读模型。

- 拥有表：`learning_events`（唯一写入方）；不拥有 assessment/identity 业务表。
- 内部文件：`router.py` 导出 common/student 蓝图（/api/common/ranking、/api/student/learning-dashboard）、`schemas.py`、`service.py::InsightService`、`repository.py`。
- 跨模块（仅通过 public Protocol）：构造注入 `AssessmentPublicApi` 与 `IdentityPublicApi`，读取学生提交统计、周批改汇总、总分投影、学生基础资料，在应用层组合排序为排行榜读模型；不跨模块 SQL JOIN。
- 公开能力：`public.py::InsightPublicApi.record_activity(user_id,event_type,target_type,target_id,conn=None)`，community 可传入事务连接。
- 学情看板包含四个展示维度与固定建议，并提供结构化 `stats {submitted,graded,forum_posts,resource_views}` 供前端直接使用；当前仅 forum_post 事件业务上报，resource_view 恒为 0（已知边界）。
- 测试：`tests/test_insight_service.py`、`tests/test_integration_mysql.py`。
