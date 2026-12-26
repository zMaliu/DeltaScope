# supermath_ai · SuperMath AI 智能中枢

> 产品对应：[SuperMath AI 模块详细设计](../../../../product/modules/supermath-ai.md) · [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)
> 状态：用户/官方双通道 Provider、OpenAI 兼容 Chat、结构化任务编排、审计与学习中枢总览已实现；**OCR、向量 RAG、Lean 未实现**。

## 1. 能力

- **双通道**：用户 API（启用且可解密）优先，官方 API 兜底，均未配置返回 503；用户 API 失败不静默切换。API Key 仅以 Fernet 密文存 `user_ai_settings`，接口只回掩码。
- **URL/SSRF 防护**：默认 HTTPS；禁止 URL 内凭据/查询串/片段；DNS 解析后拒绝非公网地址、禁止重定向、响应 ≤2MB。`AI_ALLOW_PRIVATE_BASE_URL=true` 为管理员显式放开本地/私有；`AI_TRUSTED_HOSTS` 仅对管理员显式列出的主机名豁免 fake-IP 网段拦截。
- **结构化编排**：`run_task` 构建 system/user 消息、调用当前驱动、解析 JSON（支持单个代码围栏）、返回 `data/content/provider_source/model/latency_ms/task_id/verification_status=AI_GENERATED/evidence`；解析失败或上游失败也写入失败审计。
- **审计**：`ai_tasks` 记录场景、任务类型、来源对象、Provider/模型、提示版本、请求摘要、模型原始输出、解析 JSON、证据、错误、耗时。
- **双通道测试**：`POST /provider/test` 使用当前驱动发最小请求；`/chat` 保留并同样写审计。
- **中枢总览**：`GET /overview` 聚合 Provider、周题/提交状态、前 3 条错题、最近研习、公共知识卡和计数，供小程序 AI 中枢页展示。

## 2. 文件

| 文件 | 内容 |
|---|---|
| `router.py` | `/api/supermath-ai`：`/provider` GET/PUT/DELETE、`/provider/test`、`/chat`、`/overview`（均需登录） |
| `schemas.py` | Provider、Chat、Overview DTO |
| `service.py` | `SuperMathAiService`：Provider 解析、加密、测试、Chat、内部 `run_task/get_latest_task`、类型化任务方法（委托 `tasks.py`）；不再承担跨表 overview |
| `public.py` / `tasks.py` | `SuperMathAiPublicApi` 仅暴露类型化任务（周题提示/复盘、知识卡整理、研习引导/总结）与 Provider 状态；`tasks.py` 独占提示词、JSON 解析与归一化；`run_task` 仅为内部底层调用 |
| `repository.py` | 用户配置读写、`ai_tasks` 写入/读取、中枢聚合读模型 |
| `client.py` / `crypto.py` | OpenAI 兼容上游客户端与 Fernet 加密 |

## 3. 环境变量

`AI_OFFICIAL_BASE_URL`、`AI_OFFICIAL_API_KEY`、`AI_OFFICIAL_MODEL`、`AI_REQUEST_TIMEOUT`（默认 30s，可设 60）、`AI_ALLOW_PRIVATE_BASE_URL`、`AI_TRUSTED_HOSTS`、`AI_SETTINGS_SECRET`。真实 Key 仅放本地 `backend/.env`（已忽略），模板见 `backend/.env.example`。

## 4. 调用边界

- 所有 AI 结果保持 `AI_GENERATED`（未验证）；不伪造 Lean 通过/教师批改/AI 自查。
- 场景模块必须传入真实存在的证据列表（个人错题/已发布知识卡/题目/会话来源）；外部模型不发送账号、手机号、真实姓名。
- 当前 JSON 任务覆盖周题 hint/review、知识卡 organize、交互研习 guide/hint/summary；未接入 OCR 与 Lean。

## 5. 测试映射

- `backend/tests/test_supermath_ai_service.py` / `test_supermath_ai_client.py`：Provider 加密、优先级、Chat 审计、错误映射、URL/SSRF、可信主机。
- `backend/tests/test_ai_orchestration.py`：JSON 解析、成功/失败审计、周题提示边界、复盘错因归档。
- `backend/tests/test_http_contract.py`：路由鉴权/DTO/Overview。
- 真实 DeepSeek + 微信开发者工具端到端记录见 [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)。
