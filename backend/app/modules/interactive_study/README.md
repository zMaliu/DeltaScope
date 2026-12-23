# interactive_study · 交互研习（接口骨架）

> 产品对应：[交互研习模块详细设计](../../../../product/modules/interactive-study.md)
> 状态：**仅接口与模块骨架，业务逻辑尚未实现**；调用接口返回 HTTP 501。

## 职责（目标）

围绕知识点/典型问题进行三阶段（理解问题→尝试求解→完成验证）引导对话：依据学生当前作答与个人错题库 RAG 追问/分级提示，必要时调用 Lean 局部检查，完成后回写学习档案并推荐再练；详见产品模块文档。

## 当前文件

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `interactive_study`，前缀 `/api/interactive-study`；仅学生可用，全部接口返回 501（`NotImplementedError` 全局处理器） |
| `schemas.py` | 会话/步骤/结束 DTO 草案：`StudySessionCreateRequest/Response`、`StudyStepRequest/Response`、`StudySessionFinishRequest/FinishedResponse` |
| `service.py` | `InteractiveStudyService`：`create_session/get_session/submit_step/finish_session` 占位方法 |

## 接口骨架（未实现，返回 501）

| 方法 | 路径 | 认证 | 请求/响应草案 |
|---|---|---|---|
| POST | `/api/interactive-study/sessions` | student | `{knowledge_point_id, question_id?}` → `{session_id, phase:"understand"}` |
| GET | `/api/interactive-study/sessions/<session_id>` | student | → `{session_id, knowledge_point_id, phase, status, steps[]}` |
| POST | `/api/interactive-study/sessions/<session_id>/steps` | student | `{content?, image_urls?}`（二者至少一个非空）→ `{session_id, phase, feedback, verification_status, next_action}` |
| POST | `/api/interactive-study/sessions/<session_id>/finish` | student | `{confirm:bool}` → `{session_id, status}` |

字段为模块边界草案，待 Q11/Q12/Q13 确认后冻结；当前不读写数据库、不调用 AI/Lean、不返回伪造的反馈或验证状态。

## 实现指引（后续迭代）

- 按 [interactive-study.md](../../../../product/modules/interactive-study.md) 三阶段/提示分级/RAG/Lean 局部检查/掌握证据规则落地；只通过 public Protocol 访问其他模块，不跨模块写表。
- `verification_status` 必须使用总纲 4.4 状态集合；失败/不适用/未完成明确区分，禁止无范围“已验证”。
- 完成会话回写学习档案；仅检索当前学生本人错题库与已发布公共知识卡；外部 AI 传输最小化/脱敏（Q14/Q15）。
- 实现时补单元/HTTP 契约/集成测试，并在 `container.py` 注入真实依赖；移除 501 占位后更新本 README 与接口契约。

## 相关文档

- [产品模块详细设计](../../../../product/modules/interactive-study.md) · [产品设计与业务规则](../../../../product/product-design.md) 第 4、5.3 节
- [模块索引](../README.md) · [后端开发说明](../../../README.md) · [接口契约](../../../../docs/api-contract.md)
