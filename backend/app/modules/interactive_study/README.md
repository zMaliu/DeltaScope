# interactive_study · 交互研习

> 产品对应：[交互研习模块详细设计](../../../../product/modules/interactive-study.md) · [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)
> 状态：三阶段引导、RAG 证据、提示分级、完成总结与历史已实现；**Lean 与图片 OCR 未实现**，AI 输出保持 `AI_GENERATED`。

## 1. 职责

- `InteractiveStudyService` 拥有 `study_sessions` 与 `study_steps`；按学生隔离。
- 阶段：`understand → solve → verify`，`NEXT_PHASE` 只允许逐级推进；`advance` 不能跳过阶段或在 verify 调用。
- 真实证据 `_gather_context`：`learning_archive.retrieve_mistakes(user_id, kp_id, name)` 仅取本人错题；`knowledge_commons.search_published_cards` 先按知识点、无结果再按课程检索已发布且作者确认知识卡。
- 提示：L1 追问 → L2 概念提示 → L3 局部示范 → L4 完整讲解；服务端按历史最高层级 +1 并钳制；L4 仅 `attempts>=2` 或 `request_full_solution=true`。
- 尝试：文字/公式内容必填；`incorrect/partial/stuck` 且模型给出错因时调用 `learning_archive.save_mistakes`，同错因聚合 `occurrence_count`。
- 结束：仅 verify 且确认时调用 AI 总结并推荐知识卡/反复错点/下一步；其他情况记录 `aborted`，不标记完成。

## 2. 文件

| 文件 | 内容 |
|---|---|
| `router.py` | `/api/interactive-study`，全部 student：创建/列表/详情/步骤/开场重试/结束 |
| `schemas.py` | 会话、步骤、结束请求/响应；`action=attempt|hint|advance` |
| `service.py` | 用例编排与状态持久化，只调用 `supermath_ai.public` 类型化任务方法（不拼 Prompt/不解析模型 JSON）；证据组装在 `context.py`，阶段/提示规则在 `policy.py` |
| `repository.py` | 会话/消息 CRUD、尝试计数、最高提示层级、最近学生步骤 |

## 3. 接口

| 方法 | 路径 | 请求 → 响应 `data` |
|---|---|---|
| POST | `/sessions` | `{knowledge_point_id, question_id?}` → `{session_id,phase,topic,opening}` |
| GET | `/sessions` | 本人历史列表 |
| GET | `/sessions/<id>` | `{session_id,knowledge_point_id,topic,course,phase,status,steps,summary,evidence,recommendations,attempts,can_request_full_solution,...}` |
| POST | `/sessions/<id>/steps` | `{action,content?,image_urls?,request_full_solution?}` → `{session_id,phase,status,feedback,verification_status,next_action,hint_level,verdict,evidence,task_id,...,mistakes,attempts}` |
| POST | `/sessions/<id>/opening/retry` | 重新生成缺失的 AI 开场 |
| POST | `/sessions/<id>/finish` | `{confirm,aborted?}` → `{session_id,status,summary?,verification_status?,recommendations,task_id?,...}` |

## 4. 已知边界

- 仅支持文字/公式步骤，图片字段保留但非空且无文字时提示 OCR 未接入。
- 不调用 Lean，`verification_status` 仅 `AI_GENERATED`；中止说明为系统提示，`verification_status=null`。
- AI 失败时已写入的学生步骤/会话保留，可重试；未实现断点自动重放。
- 外部模型不发送账号/手机号/真实姓名；检索仅本人错题与已发布知识卡。

## 5. 测试

- `backend/tests/test_http_contract.py`：路由鉴权、DTO、步骤/结束契约。
- `backend/tests/test_ai_orchestration.py`：AI 任务 JSON 解析/审计与失败记录。
- 微信开发者工具真实 DeepSeek 端到端：开场证据同时包含个人错题与公共知识卡、L1 提示、两次尝试、L4 显式完整讲解、逐级推进、verify 完成总结与中枢统计。
