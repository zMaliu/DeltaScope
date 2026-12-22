# learning 学习内容模块

职责：学习资源中心（固定筛选 + 最多 30 条 published/planning 资源）、资源详情、知识图谱节点与规则展示。

- 拥有表：`learning_resources`、`knowledge_nodes`。
- 内部文件：`router.py`（/api/student/resources*、/knowledge-graph）、`schemas.py`、`service.py::LearningService`、`repository.py`。
- 规则：资源可按 category 精确过滤，按 sort_order/id 排序；不可查看/不存在抛 ValueError 映射 400；知识图谱可按 course 过滤并按 sort/id 排序，返回三条固定展示规则（知识节点、完成学习点亮、后续由学情数据推荐）。
- 跨模块依赖：无；不写学习事件（资源浏览埋点为后续产品需求）。
- 测试：`tests/test_http_contract.py`、`tests/test_integration_mysql.py`。
