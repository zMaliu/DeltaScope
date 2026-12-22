# community 社区论坛模块

职责：论坛频道定义、已发布帖子列表（频道过滤、最近 20 条）、帖子详情、学生发帖。

- 拥有表：`forum_posts`（author_id 可空，官方示例帖为 NULL；回复/审核非本期范围）。
- 内部文件：`router.py`（/api/student/forum*）、`schemas.py`、`service.py::CommunityService`、`repository.py`。
- 跨模块：发布帖子时开启事务，通过 `insight.public.InsightPublicApi.record_activity(..., conn=conn)` 在同一连接写入 `forum_post` 学习事件，保证帖子和事件原子。
- 规则：标题/正文 4 字以上且符合 Pydantic 最大长度；频道枚举 qa/checkin/share/mentor；课程 ≤64；列表/详情仅 published。
- 公开能力：无（当前没有其他模块读取论坛数据；insight 只记录行为事件）。
- 测试：`tests/test_http_contract.py` 路由校验、`tests/test_integration_mysql.py` 发帖/列表/详情/看板事件、`frontend/tests/services.test.js`。
