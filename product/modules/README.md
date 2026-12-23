# 产品模块详细设计索引

> 8 份模块详细设计工作稿已于 2026-12-23 创建，状态均为**工作稿（待评审）**。
> 总体定位、跨模块规则与待确认问题清单以 [产品设计与业务规则](../product-design.md) 为准；模块文档只展开本模块的场景、页面结构、流程详解与验收标准，不复制总纲。

## 1. 模块文档一览

| 文档 | 产品模块 | 文档状态 | 对应代码（现状） | 关联待确认 |
|---|---|---|---|---|
| [supermath-ai.md](supermath-ai.md) | SuperMath AI 智能中枢 | 工作稿（API 驱动入口已实现） | `backend/app/modules/supermath_ai/`（Provider 配置/加密/OpenAI 兼容 Chat）；`services/supermath-ai.js`、`pages/user/ai-settings` | Q02/Q06/Q11/Q13/Q14/Q20 |
| [weekly-practice.md](weekly-practice.md) | 周题精练 | 工作稿（MVP 部分已实现） | `backend/app/modules/weekly_practice`；学生/教师周题页面 | Q03/Q04/Q05/Q06/Q07/Q08/Q15 |
| [knowledge-commons.md](knowledge-commons.md) | 智库共研 | 工作稿（MVP 仅帖子） | `backend/app/modules/knowledge_commons`；`pages/student/{forum,compose,note}` | Q09/Q10/Q11/Q15/Q20 |
| [interactive-study.md](interactive-study.md) | 交互研习 | 工作稿（全部目标规则） | `backend/app/modules/interactive_study/` 接口骨架（501）；`services/interactive-study.js` | Q11/Q12/Q13/Q14/Q15 |
| [learning-archive.md](learning-archive.md) | 个人学习档案与学情洞察 | 工作稿（MVP 仅计数/看板/排行） | `backend/app/modules/learning_archive`；`pages/student/{learning,ranking}`、`pages/user/info` | Q07/Q08/Q13/Q15/Q16/Q19 |
| [identity-access.md](identity-access.md) | 身份、课程与权限 | 工作稿（MVP 账号/角色/资料已实现） | `backend/app/modules/identity_access`；`pages/auth/*`、`pages/user/*`、`pages/admin/permission` | Q03/Q15/Q18 |
| [learning-content.md](learning-content.md) | 学习内容与知识图谱 | 工作稿（MVP 目录/详情/节点已实现） | `backend/app/modules/learning_content`；`pages/student/{resources,graph,note}` | Q08/Q12/Q17/Q19 |
| [media-upload.md](media-upload.md) | 图片上传与访问 | 工作稿（MVP 上传/读取已实现） | `backend/app/modules/media_upload`；`services/media-upload.js`、提交/发布页 | Q05/Q12/Q14/Q15/Q18 |

## 2. 模块文档统一结构（已按此撰写）

每份模块文档固定按以下逻辑组织：

```text
1. 模块定位        —— 模块在整体产品中的角色、核心价值、边界
2. 场景            —— 谁在什么时机为了什么目标做什么（表格）
3. 页面大概结构    —— 当前 MVP 页面结构与目标概念/规划扩展（区分已实现与目标）
4. 功能详解
   4.1 流程框架    —— 端到端流程/状态流/分支
   4.x 规则详解    —— 字段、状态、分支、异常、数据/权限/AI 状态等
5. 验收标准        —— 已实现 MVP 验收 + 目标规则验收（编号、状态/依据、可观察条件）
6. 待确认与变更记录 —— 关联 Qxx 与版本记录
```

> 与早期通用模板的差异：按产品负责人要求，采用“模块定位—场景—页面大概结构—功能详解（流程框架+详解）—验收标准”的统一逻辑；不再单列 AI/数据等固定章节，将相关问题并入功能详解。

## 3. 编写与维护原则

- **单一事实源**：跨模块通用规则（验证状态模型、角色/数据边界、术语）引用 [产品设计总纲](../product-design.md) 对应章节；本目录只写本模块特有的场景、页面、流程、字段、验收。
- **现状与目标分开**：功能/验收项标注【已实现】或【目标规则】；未确认决定标【待确认 Qxx】，不写成既定事实或验收前提。
- **可验收**：验收标准使用唯一编号（如 `WP-C01`/`WP-T01`、`KC-T04`、`IS-T08`），写清可观察结果；目标项依赖的 Q 未确认时保留为待定项。
- **页面以真实页面为准**：当前页面结构按 `frontend/miniprogram/pages` 实际内容描述；目标页面引用 `product/reference/presentation/media/` 原型图标明“概念/规划”，不把原型示例当已上线。
- **同步更新**：模块文档评审确认后，把状态从“工作稿”更新为“评审中/已确认”，并同步接口契约、架构文档、代码模块/前端 README 与测试；修改或新增模块文档时同步更新本索引与根 README 文档地图。
- **变更记录**：每份模块文档底部维护版本表；总纲版本变化影响模块规则时同步升版并记录差异。
- **开发落地跟踪**：各功能实际开发状态统一登记在 [development-status.xlsx](../development-status.xlsx)（功能ID、状态、前后端进度、阶段、依赖 Qxx、负责人等）；模块规则/验收变化时同步更新台账对应行。
