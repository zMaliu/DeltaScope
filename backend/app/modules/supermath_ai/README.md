# supermath_ai · SuperMath AI 智能中枢

> 产品对应：[SuperMath AI 模块详细设计](../../../../product/modules/supermath-ai.md) · [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)
> 状态：用户/官方双通道 Provider、OpenAI 兼容 Chat、结构化任务编排、有界只读工具循环、风险分级权限、审计与学习中枢总览已实现；**OCR、向量 RAG、Lean 未实现**。

## 1. 能力

- **双通道**：用户 API（启用且可解密）优先，官方 API 兜底，均未配置返回 503；用户 API 失败不静默切换。API Key 仅以 Fernet 密文存 `user_ai_settings`，接口只回掩码。
- **URL/SSRF 防护**：默认 HTTPS；禁止 URL 内凭据/查询串/片段；DNS 解析后拒绝非公网地址、禁止重定向、响应 ≤2MB。`AI_ALLOW_PRIVATE_BASE_URL=true` 为管理员显式放开本地/私有；`AI_TRUSTED_HOSTS` 仅对管理员显式列出的主机名豁免 fake-IP 网段拦截。
- **有界工具循环（借鉴 NamiAgent）**：`AgentLoop` 调模型 → 校验参数/权限 → 执行工具 → 把 `role=tool` 结果写回上下文 → 再调模型，直到得到最终回答或耗尽 `AI_AGENT_MAX_STEPS`（默认 5 步）。仅当客户端支持 `complete()` 且存在可用工具时启用；否则保持单轮 `chat()` 兼容路径。
- **只读工具集**（全部 `Risk.SAFE`，模型参数里没有 `user_id`，当前用户由服务端注入）：`search_my_mistakes`（个人错题，`LIKE` 检索，上限 5 条）、`search_knowledge_cards`（仅已发布且 `AUTHOR_CONFIRMED` 的公共知识卡）、`get_weekly_question`（仅 `published` 周题）。写入仍由业务模块在用户显式操作后完成，模型无法直接改库。
- **权限模型**：`PermissionManager` 依次执行硬限制（JSON Schema 参数校验、枚举/范围/长度）→ 风险分级（`SAFE/CONFIRM/DENY`）→ 人工确认（默认只读模式；`CONFIRM` 在无确认通道时 fail-closed 拒绝）。
- **上下文预算**：单条工具结果超 `AI_TOOL_RESULT_MAX_CHARS`（默认 3000）时保留首尾；估算/上报的 `prompt_tokens` 超 `AI_AGENT_SOFT_TOKEN_LIMIT`（默认 12000）清理旧工具结果为占位符；超 `AI_AGENT_HARD_TOKEN_LIMIT`（默认 20000）立即停止并返回 502。
- **结构化编排**：`run_task` 解析 JSON（支持单个代码围栏），返回 `data/content/provider_source/model/latency_ms/task_id/verification_status=AI_GENERATED/evidence/tool_trace`；解析失败或上游失败也写入失败审计。工具检索到的证据会合并进返回的 `evidence` 与审计。
- **审计**：`ai_tasks` 记录场景、任务类型、来源对象、Provider/模型、提示版本（当前 `v2`）、请求摘要、模型原始输出、解析 JSON、证据、错误、耗时与 `tool_trace`（每步工具名、是否放行、是否成功、错误摘要）。
- **双通道测试**：`POST /provider/test` 使用当前驱动发最小请求；`/chat` 保留并同样写审计，返回 `evidence` 与 `tool_trace`。
- **中枢总览**：`GET /overview` 由 `LearningHubService` 聚合 Provider、最近截止的开放周题/提交状态、前 3 条错题、最近研习、公共知识卡和计数。

## 2. 文件

| 文件 | 内容 |
|---|---|
| `router.py` | `/api/supermath-ai`：`/provider` GET/PUT/DELETE、`/provider/test`、`/chat`、`/overview`（均需登录） |
| `schemas.py` | Provider、Chat、Overview DTO（Chat `evidence` 支持工具证据对象） |
| `service.py` | `SuperMathAiService`：Provider 解析、加密、测试、Chat、内部 `run_task/get_latest_task`、类型化任务方法（委托 `tasks.py`）；仅在有可用工具且客户端支持时进入 `AgentLoop` |
| `public.py` / `tasks.py` | `SuperMathAiPublicApi` 仅暴露类型化任务与 Provider 状态；`tasks.py` 独占提示词（`PROMPT_VERSION`、`TOOL_GUIDANCE`）、归一化 |
| `agent_loop.py` | `AgentLoop`：有界 `tools → tool_calls → role=tool → 再次调用` 循环、工具参数解析、权限/工具白名单、证据收集、`tool_trace`、`AgentLoopError` |
| `tools.py` | `Risk`、`Tool`、`ToolRegistry`、`PermissionManager`、`ToolDependencies`、默认只读工具注册表与统一执行器（永不抛异常，始终返回文本） |
| `context.py` | `truncate_tool_result`、`clear_old_tool_results`、`estimate_tokens` 与上下文预算常量 |
| `repository.py` | 用户配置读写、`ai_tasks` 写入/读取（含可选 `tool_trace`） |
| `client.py` / `crypto.py` | OpenAI 兼容上游客户端（`complete()` 支持 `tools/tool_calls/usage/reasoning_content`，`chat()` 保持旧签名）与 Fernet 加密 |

## 3. 环境变量

`AI_OFFICIAL_BASE_URL`、`AI_OFFICIAL_API_KEY`、`AI_OFFICIAL_MODEL`、`AI_REQUEST_TIMEOUT`（默认 30s，可设 60）、`AI_ALLOW_PRIVATE_BASE_URL`、`AI_TRUSTED_HOSTS`、`AI_SETTINGS_SECRET`；Agent 运行时：`AI_AGENT_MAX_STEPS`（5）、`AI_AGENT_SOFT_TOKEN_LIMIT`（12000）、`AI_AGENT_HARD_TOKEN_LIMIT`（20000）、`AI_TOOL_RESULT_MAX_CHARS`（3000）、`AI_DEFAULT_MAX_TOKENS`（0 表示不显式设置）。真实 Key 仅放本地 `backend/.env`（已忽略），模板见 `backend/.env.example`。

## 4. 调用边界

- 所有 AI 结果保持 `AI_GENERATED`（未验证）；不伪造 Lean 通过/教师批改/AI 自查。
- 场景模块传入真实存在的证据列表；工具额外检索到的证据并入 `evidence`。外部模型不发送账号、手机号、真实姓名；工具只接受当前服务端注入的 `user_id`。
- 当前 JSON 任务覆盖周题 hint/review、知识卡 organize、交互研习 guide/hint/summary；各任务允许的只读工具：hint/organize→公共知识卡；review→个人错题；研习回合→个人错题+公共知识卡；研习总结→个人错题；通用 chat→个人错题+公共知识卡（带 `question_id` 时加周题读取）。未接入 OCR、向量 RAG 与 Lean。

## 5. 测试映射

- `backend/tests/test_supermath_ai_service.py` / `test_supermath_ai_client.py`：Provider 加密、优先级、Chat 审计、错误映射、URL/SSRF、可信主机。
- `backend/tests/test_agent_tools.py`：工具注册/校验/异常兜底、只读工具用户隔离与证据、权限分级与默认拒绝、上下文截断/清理、`complete()` 的 tools/tool_calls/usage/reasoning_content 解析。
- `backend/tests/test_agent_loop.py`：脚本化假模型驱动的工具循环、未知工具/非法参数/坏 JSON 拒绝、工具异常回传、最大步数、软/硬 token 预算、类型化任务接入工具并合并证据与 `tool_trace`。
- `backend/tests/test_study_and_review_guards.py`：研习阶段推进/完成须有对应作答且仅 `correct` 才推进；周题复盘重复 POST 幂等、不重复累计错题次数。
- `backend/tests/test_ai_orchestration.py`、`test_typed_ai_and_hub.py`、`test_http_contract.py`：编排/归一化/路由契约；`test_architecture.py` 守护模块边界。
- 真实 DeepSeek + 微信开发者工具端到端记录见 [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)。
