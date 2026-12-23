# learning_content · 学习内容与知识图谱模块

> 路径：`backend/app/modules/learning_content/`
> 产品对应：学习资源中心与知识图谱（产品 v2.0 中的学习内容支撑，见 [产品设计与业务规则](../../../../product/product-design.md) 第 5.5.2 节、Q17）
> 当前状态：MVP 已实现资源列表/筛选/详情与知识图谱节点/规则展示；资源正文/附件、按知识点关联错题/知识卡/推荐等为目标规则。

## 1. 职责

- 学习资源中心：固定筛选项（全部/课程资料/题目解析/备考专题），按 `category` 精确过滤，返回 `status IN ('published','planning')`、按 `sort_order ASC, id ASC` 最多 30 条；
- 资源详情：仅 `published/planning` 可查看；当前不返回正文 `content`；
- 知识图谱：按 `course` 可选过滤，返回全部节点（含 `parent_id`、难度、状态）与三条固定展示规则。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `learning_content`，前缀 `/api/learning-content`；3 个路由均要求 `student` |
| `schemas.py` | `ResourceFilterResponse`、`ResourceSummaryResponse`、`ResourceCenterResponse`、`ResourceDetailResponse`、`KnowledgeNodeResponse`、`KnowledgeGraphResponse` |
| `service.py` | `LearningContentService(db)`：`fetch_resource_center`、`fetch_resource_detail`、`fetch_knowledge_graph`（拼固定筛选与展示规则） |
| `repository.py` | 参数化 SQL：`list_resources`、`get_resource`、`list_knowledge_nodes` |
| 跨模块 | 无；不写学习事件（`resource_view` 埋点未实现） |

## 3. HTTP 接口（均需 student 角色）

| 方法 | 路径 | 请求/查询 | 响应 `data` |
|---|---|---|---|
| GET | `/api/learning-content/resources?category=` | 可选 category（不校验枚举，非空值精确匹配） | `{filters:[{label,value}], resources: ResourceSummaryResponse[]}` |
| GET | `/api/learning-content/resources/<int:resource_id>` | 路径参数 | `ResourceDetailResponse{id,category,course,title,summary,status}`；不存在/不可查看抛 `ValueError("资源不存在或暂不可查看")` → 400 |
| GET | `/api/learning-content/knowledge-graph?course=` | 可选 course（精确匹配） | `{nodes: KnowledgeNodeResponse[], rules: string[]}` |

## 4. 数据所有权

拥有两张表：

| 表 | 关键字段/约束 |
|---|---|
| `learning_resources` | `id`、`category`（默认 course）、`course`、`title`、`summary`、`content TEXT NULL`（当前接口未返回）、`status ENUM('draft','published','planning')`、`sort_order`、`created_at/updated_at`；索引 category/status/sort_order |
| `knowledge_nodes` | `id`、`parent_id BIGINT NULL`（自引用 FK，ON DELETE SET NULL）、`course`、`name`、`description`、`difficulty INT`、`sort_order`、`status ENUM('planning','available')`、`created_at/updated_at`；索引 parent_id/course/sort_order |

种子内容（`0002_seed_content`）：3 条 planning 资源（数学分析章节笔记、每周一题优秀解法、考研数学可视化专题）、5 个知识节点（极限初探、导数利刃、积分领地、泰勒迷宫、线性空间）；种子 downgrade 按标题/名称删除。

## 5. 规则与边界

- 资源列表：`WHERE status IN ('published','planning')`，可选 `category` 精确过滤，`ORDER BY sort_order ASC, id ASC LIMIT 30`；`filters` 固定为 `[{全部,""},{课程资料,course},{题目解析,solution},{备考专题,exam}]`。
- 资源详情：`WHERE id=%s AND status IN ('published','planning')`；返回字段不含 `content` 与 `sort_order`；不可查看与不存在统一 400。
- 知识图谱：`ORDER BY sort_order ASC, id ASC`，可选 `course` 精确过滤；返回全部状态节点（包括 planning）；`rules` 为三条固定文案，其中“后续由学情数据推荐下一站”目前没有真实推荐实现。
- 目标定位（产品 v2.0）：知识图谱作为课程知识点受控词表，供错题、知识卡、掌握度与推荐关联；学习资源承接补强材料并可被 AI/知识卡引用；是否保留独立入口与资源正文/附件形态待确认 Q17。
- 当前不写任何 `learning_events`；`learning_archive` 看板里 `resource_view` 恒为 0。

## 6. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_http_contract.py` | 资源列表/详情、知识图谱路由的角色校验与 DTO 校验 |
| `backend/tests/test_integration_mysql.py` | 种子资源列表/筛选、资源详情、知识图谱课程过滤 |
| `frontend/tests/services.test.js` | `learning-content.js` 接口 URL/查询参数契约 |

## 7. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 5.5.2 节 · [学习内容与知识图谱模块详细设计](../../../../product/modules/learning-content.md)
- [架构设计](../../../../docs/architecture.md) · [接口契约](../../../../docs/api-contract.md) · [后端开发说明](../../../README.md) · [模块索引](../README.md)
