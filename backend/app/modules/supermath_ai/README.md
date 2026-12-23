# supermath_ai · SuperMath AI 智能中枢（接口骨架）

> 产品对应：[SuperMath AI 模块详细设计](../../../../product/modules/supermath-ai.md)
> 状态：**仅接口与模块骨架，业务逻辑尚未实现**；调用接口返回 HTTP 501。

## 职责（目标）

SuperMath AI 是三场景共享的全局调度中枢：任务感知/规划/路由、调用 LLM/OCR/RAG/Lean、复核并标注验证状态、回写个人学习档案；产品边界与验证状态见产品文档与模块详细设计。

## 当前文件

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `supermath_ai`，前缀 `/api/supermath-ai`；仅学生可用，两个接口均返回 501（由 `NotImplementedError` 全局处理器映射） |
| `schemas.py` | 目标请求/响应 DTO 草案：`AiTaskCreateRequest`、`AiTaskCreatedResponse`、`AiTaskResponse` |
| `service.py` | `SuperMathAiService`：`create_task`、`get_task` 占位方法，抛出 `NotImplementedError` |
| `__init__.py` | 包说明 |

## 接口骨架（未实现，返回 501）

| 方法 | 路径 | 认证 | 请求/响应草案 |
|---|---|---|---|
| POST | `/api/supermath-ai/tasks` | student | `AiTaskCreateRequest`（scene、task_type、知识点/题目/来源 ID、content、1～9 张图）→ `AiTaskCreatedResponse{task_id,status}` |
| GET | `/api/supermath-ai/tasks/<task_id>` | student | → `AiTaskResponse{task_id,status,task_type,result?,verification_status?,evidence[]}` |

接口字段是模块边界草案，待 Q02/Q06/Q11/Q12/Q13/Q14 确认后冻结；当前不调用任何 LLM/RAG/Lean，不读写学习档案，不伪造验证状态。

## 实现指引（后续迭代）

- 按 [supermath-ai.md](../../../../product/modules/supermath-ai.md) 五步闭环落地；只通过 `public.py` Protocol 读取其他模块（学习档案、周题、知识库等），不跨模块写表。
- 验证状态遵循总纲 4.4：`AI_GENERATED / AI_SELF_CHECKED / LEAN_PASSED / LEAN_FAILED / UNVERIFIED_NOT_APPLICABLE / TEACHER_REVIEWED / AUTHOR_CONFIRMED`；输出逐步骤标注状态与范围。
- 外部模型/OCR/Lean 调用超时或不可用需降级并显式返回未验证/不可用；记录审计（模型、工具、来源、状态、耗时、主体）。
- 新增实现时补单元/HTTP 契约/集成测试，并在 `container.py` 注入真实依赖；移除 501 占位后更新本 README 与接口契约。

## 相关文档

- [产品模块详细设计](../../../../product/modules/supermath-ai.md) · [产品设计与业务规则](../../../../product/product-design.md) 第 4 章
- [模块索引](../README.md) · [后端开发说明](../../../README.md) · [接口契约](../../../../docs/api-contract.md)
