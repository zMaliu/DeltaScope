# supermath_ai · SuperMath AI 智能中枢（AI API 驱动入口）

> 产品对应：[SuperMath AI 模块详细设计](../../../../product/modules/supermath-ai.md) · [产品设计与业务规则](../../../../product/product-design.md) 第 4.8 节
> 当前状态：**用户/官方双通道 AI Provider 配置 + OpenAI 兼容 Chat 调用入口已实现**；任务编排、OCR/RAG/Lean、逐步骤验证状态与学习记忆回写为目标规则（未实现）。

## 1. 已实现能力

- **用户 API 配置**：任意已登录用户可保存/更新/清除自己的 OpenAI 兼容 API（Base URL、API Key、模型、启用开关）；查询只返回掩码，明文 Key 加密存储。
- **官方 API 兜底**：通过环境变量 `AI_OFFICIAL_BASE_URL/AI_OFFICIAL_API_KEY/AI_OFFICIAL_MODEL` 配置官方驱动；用户未配置/关闭/密钥不可解密时使用官方 API；均未配置返回 503。
- **驱动优先级**：用户 API（启用且可解密）→ 官方 API → `none`；用户 API 调用失败不静默切换官方，修复配置或关闭后重试。
- **通用 Chat 调用入口**：`POST /api/supermath-ai/chat` 按当前有效驱动调用上游 `/chat/completions`，返回候选内容、`provider_source`、`model`、`verification_status:"AI_GENERATED"`、`evidence:[]`、`latency_ms`；服务端按 `scene/task_type` 生成系统提示词，不伪造 Lean/RAG/教师结果。
- **连接测试**：`POST /api/supermath-ai/provider/test` 用当前有效驱动发最小请求，返回来源/模型/耗时/回复预览。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 蓝图 `supermath_ai`，前缀 `/api/supermath-ai`；GET/PUT/DELETE `/provider`、POST `/provider/test`、POST `/chat`，均 `@auth_required()`（任意登录角色） |
| `schemas.py` | `AiProviderUpdateRequest`、`AiProviderStatusResponse`、`AiProviderTestResponse`、`AiChatRequest`、`AiChatResponse` |
| `service.py` | `SuperMathAiService(db, settings, client?)`：驱动解析（用户→官方→none）、加密保存/留空保留密钥、删除、状态组装、连接测试、Chat 调用与错误映射（502/503/504） |
| `repository.py` | 接收 `conn` 的参数化 SQL：`get_user_ai_setting`、`upsert_user_ai_setting`、`delete_user_ai_setting`（表 `user_ai_settings`，本模块独占写入） |
| `crypto.py` | Fernet 对称加密/解密：`AI_SETTINGS_SECRET`（缺省由 `TOKEN_SECRET` 域分离派生）→ 加密 API Key |
| `client.py` | `OpenAICompatibleClient`：URL 规范化/HTTPS 约束、重定向禁用、DNS 解析后拒绝非公网 IP（内网/回环/链路本地/保留/组播）、`POST {base_url}/chat/completions`、响应上限 2MB、超时/HTTP/解析错误映射、可选 `AI_ALLOW_PRIVATE_BASE_URL` 允许受信本地服务 |

## 3. HTTP 接口（均需登录，任意角色）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/api/supermath-ai/provider` | 无 | `{effective_source, user_configured, user_enabled, base_url, model, api_key_masked, updated_at?, official_available, official_model, policy}` |
| PUT | `/api/supermath-ai/provider` | `{base_url, api_key?, model, enabled?}`；更新时 `api_key=""` 保留原密钥，首次必须提供 | 同上；不返回原始 Key/密文 |
| DELETE | `/api/supermath-ai/provider` | 无 | 同上（个人配置已清除） |
| POST | `/api/supermath-ai/provider/test` | 无（使用当前有效驱动） | `{ok:true, provider_source, model, latency_ms, reply_preview}` |
| POST | `/api/supermath-ai/chat` | `{scene?, task_type?, prompt, knowledge_point_id?, question_id?, source_id?}` | `{content, provider_source, model, verification_status:"AI_GENERATED", evidence:[], latency_ms}` |

错误：未登录 401；Pydantic/业务校验（空 prompt、空模型、缺 Key、URL 非法/非 HTTPS/含凭据或查询串等）400；未配置任何驱动 503；上游认证/额度/格式/其他失败 502；上游超时 504。统一包 `{code,message}` / 成功 `{code:0,data}`。完整契约见 [docs/api-contract.md](../../../../docs/api-contract.md) 第 9 节。

## 4. 配置（环境变量，见 `.env.example`）

| 变量 | 说明 |
|---|---|
| `AI_OFFICIAL_BASE_URL` | 官方 OpenAI 兼容 API 根地址，默认 `https://api.openai.com/v1` |
| `AI_OFFICIAL_API_KEY` / `AI_OFFICIAL_MODEL` | 官方 API Key 与模型；两者均非空才算官方可用；只存服务端，不返回前端 |
| `AI_REQUEST_TIMEOUT` | 上游请求超时秒数，默认 30 |
| `AI_ALLOW_PRIVATE_BASE_URL` | 默认 false；仅管理员为可信本地/自建模型开启时允许 `http://` 与内网/本地地址 |
| `AI_SETTINGS_SECRET` | 用户 API Key 加密密钥；留空时由 `TOKEN_SECRET` 派生（轮换 `TOKEN_SECRET` 会让旧密文不可解密，需要用户重新保存 Key） |

## 5. 安全与数据规则

- API Key 仅以 Fernet 密文落库于 `user_ai_settings.api_key_encrypted`；`api_key_hint` 仅存末尾 4 位用于掩码；接口/日志/错误不输出明文或密文。
- Base URL 默认强制 HTTPS、禁止内嵌用户名/密码/查询串/片段；请求前校验 DNS 解析结果均为公网地址，禁止重定向；仅显式 `AI_ALLOW_PRIVATE_BASE_URL=true` 时放开 HTTP 与私有地址。
- 官方 API Key 仅从注入的 `Settings` 读取；状态接口只暴露 `official_available`/`official_model`。
- Chat 输出固定 `verification_status=AI_GENERATED`（未验证），当前不调用 OCR/RAG/Lean、不写学习档案；不得把文本候选内容展示为已验证/已证明。

## 6. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_supermath_ai_service.py` | 加密保存/掩码/留空保留密钥、首次缺 Key/HTTP/凭据 URL 拒绝、本地私网开关、用户→官方→none 优先级、官方/用户测试、Chat 提示词与 `AI_GENERATED`、502/504/503 错误映射 |
| `backend/tests/test_supermath_ai_client.py` | URL 规范化规则、内网/回环主机拦截、`POST /chat/completions` 请求体/Bearer/超时、401/超时/非法响应错误映射 |
| `backend/tests/test_http_contract.py` | provider 查询/保存/删除/测试路由、Chat 校验/响应、401、API Key 不回显、交互研习 501 骨架 |
| `backend/tests/test_integration_mysql.py` | 真实 MySQL：`0003_user_ai_settings` 迁移、用户配置保存/更新/关闭/删除流程、Key 不回显 |
| `frontend/tests/services.test.js` | `services/supermath-ai.js` 的 provider/chat URL、方法、请求体契约 |

## 7. 后续目标（未实现）

- 按 [supermath-ai 模块设计](../../../../product/modules/supermath-ai.md) 落地五步编排、OCR/多模态/RAG/Lean 工具链、逐步骤验证状态、学习记忆回写、持久化审计、反馈纠错与质量评测；当前 Chat 入口可作为这些能力的统一调用基础。
- 前端主学习场景接入 `services/supermath-ai.js` 的 `chat()`，接入时遵循总纲 4.4 的状态展示规则；不在页面本地存储 API Key。

## 8. 相关文档

- [产品模块详细设计](../../../../product/modules/supermath-ai.md) · [产品设计与业务规则](../../../../product/product-design.md) 第 4.8 节
- [模块索引](../README.md) · [后端开发说明](../../../README.md) · [接口契约](../../../../docs/api-contract.md) · [数据库说明](../../../../database/README.md)
