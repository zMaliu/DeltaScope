# 观微元 DeltaScope 接口契约

> 版本：2.0（按产品模块调整，2026-12-23）
> 代码实现以各模块 `router.py` + `schemas.py` 为准；本文件是前后端联调、模块边界与契约测试依据。
> 模块业务规则见 [产品模块详细设计](../product/modules/README.md) 与 [产品设计与业务规则](../product/product-design.md)。

## 1. 通用约定

| 项目 | 约定 |
|---|---|
| 基础地址 | 开发默认 `http://127.0.0.1:5051`（前端 `core/config.js`） |
| 路由组织 | `/api/<产品模块 slug>/...`，slug 与 `backend/app/modules/<module>/`、`frontend/miniprogram/services/<slug>.js` 一一对应 |
| 数据格式 | 请求/响应 JSON，UTF-8；上传使用 `multipart/form-data` |
| 认证 | `Authorization: Bearer <token>`；不识别任何 `X-User-Id/X-User-Role` Header |
| 成功响应 | `{"code": 0, "data": <payload>}`；无数据时 `data` 为 `null`、`[]` 或 `{}` 按接口定义 |
| 业务/HTTP 错误 | HTTP 状态码与 `code` 一致：`{"code": 400, "message": "..."}`；409 手机号重复/冲突；401 未登录或令牌无效；403 角色/权限不足；404 路由不存在；502 AI 上游/格式异常；503 AI 未配置；504 AI 超时 |
| 参数校验失败 | HTTP 400：`{"code":400,"message":"请求数据无效","errors":[{"field":"phone","message":"..."}]}` |
| 未实现能力 | 图片 OCR 与 Lean 未实现；周题复盘遇到仅图片步骤返回 400 说明，AI 输出统一 `AI_GENERATED`（未验证）。全局 501 处理器保留给未来扩展 |
| 未知异常 | HTTP 500：`{"code":500,"message":"服务器内部错误","request_id":"..."}`，服务端日志记录堆栈与 request_id |
| 请求追踪 | 所有响应携带 `X-Request-ID`（UUID hex），同时响应头包含 `X-Content-Type-Options: nosniff` |
| 日期时间 | 服务端 datetime 经 Flask JSON Provider 序列化为 RFC1123 GMT 文本；入参为 Pydantic datetime（ISO8601 或 `YYYY-MM-DD HH:mm:ss`，无时区）。前端 `utils/date.js` 统一解析 |
| Decimal | 分数、满分、排行分数在 JSON 中为字符串（如 `"10.00"`）；批改响应 `score` 为请求分数转字符串 |
| ID | 整型 BIGINT |

## 2. 产品模块与接口前缀总览

| 产品模块 slug | 后端模块 | 前端 service | 接口前缀 | 当前状态 |
|---|---|---|---|---|
| `identity-access` | `identity_access` | `services/identity-access.js` | `/api/identity-access` | MVP 已实现 |
| `weekly-practice` | `weekly_practice` | `services/weekly-practice.js` | `/api/weekly-practice/student`、`/api/weekly-practice/teacher` | 已实现文字/图片提交、教师批改、开放期 AI 提示、提交后 AI 复盘/错因归档 |
| `knowledge-commons` | `knowledge_commons` | `services/knowledge-commons.js` | `/api/knowledge-commons` | 已实现帖子/回复、AI 知识卡草稿、作者编辑确认/退回、公共知识卡库 |
| `learning-content` | `learning_content` | `services/learning-content.js` | `/api/learning-content` | MVP 已实现（资源/知识图谱目录） |
| `learning-archive` | `learning_archive` | `services/learning-archive.js` | `/api/learning-archive` | 已实现看板/排行榜、个人错题库（AI 归因/重复计数/确认纠正）；掌握度未实现 |
| `media-upload` | `media_upload` | `services/media-upload.js` | `/api/media-upload`、`/uploads/*` | MVP 已实现（上传/读取） |
| `supermath-ai` | `supermath_ai` | `services/supermath-ai.js` | `/api/supermath-ai` | 已实现 Provider 双通道、Chat、结构化任务编排/审计、Overview；OCR/Lean 未实现 |
| `interactive-study` | `interactive_study` | `services/interactive-study.js` | `/api/interactive-study` | 已实现三阶段会话、分级提示、RAG 证据、总结推荐；Lean/OCR 未实现 |

> 本次实现的增量接口（周题提示/复盘、帖子回复、知识卡、交互研习、错题记忆、AI Overview）详见 [AI 联动实现说明](supermath-ai-integration.md)；课程/班级成员、OCR/多模态、Lean 仍待确认或后续迭代。

## 3. identity-access（身份、课程与权限，前缀 `/api/identity-access`）

| 方法 | 路径 | 认证/角色 | 请求 | 成功 `data` |
|---|---|---|---|---|
| POST | `/api/identity-access/auth/register` | 公开 | `RegisterRequest`: `phone` 或 `account` 至少一个；`password` 8～128；`role` 仅 `"student"` | `AuthResult` |
| POST | `/api/identity-access/auth/login` | 公开 | `LoginRequest`: `account` 或 `phone`；`password` 1～128；`role` ∈ `""/student/teacher/admin` 可选校验 | `AuthResult` |
| POST | `/api/identity-access/auth/select-role` | 登录（任意非管理员角色） | `target_role`: `"student"` 或 `"teacher"`；`teacher_auth_code` ≤128（升教师必填） | `AuthResult`（新令牌） |
| GET | `/api/identity-access/profile/me` | 登录 | 无 | `ProfileResponse` |
| POST | `/api/identity-access/profile/update` | 登录（非管理员） | `ProfileUpdateRequest` | `ProfileResponse` |
| GET | `/api/identity-access/admin/users/search?keyword=` | admin | `keyword` 可选（LIKE 模糊） | `UserSummary[]`（最多 20） |
| POST | `/api/identity-access/admin/role/teacher/grant` | admin | `AccountRequest {account}` | `AdminRoleResult {account, role:"teacher"}` |
| POST | `/api/identity-access/admin/role/teacher/revoke` | admin | `AccountRequest {account}` | `AdminRoleResult {account, role:"student"}` |

**DTO**：`AuthResult {user_id:int, phone:str, nickname:str, role:str, token:str}`；`ProfileResponse {user_id, phone, nickname, avatar_url?, role, school, college, major, grade, class_name, real_name}`；`ProfileUpdateRequest {real_name≤64, college≤128, nickname≤64, avatar_url≤255, major≤128, school≤128, grade≤32, class_name≤64}`（全部字符串默认空串、整体更新语义）；`UserSummary {id, account, nickname, avatar_url?, role}`；`AdminRoleResult {account, role}`。

**错误提示**：注册 `请输入11位手机号` / `密码至少需要 8 个字符` / `目标角色不合法` / 409 `手机号已注册`；登录 `手机号或密码错误` / `选择的身份与实际不符`；认证 `教研授权码错误` / `管理员身份不支持切换` / `用户不存在`；管理员操作 `未找到该账号` / `管理员身份不支持修改` / `账号不能为空`；资料 `真实姓名不能为空` / `学院不能为空` / `专业不能为空` / `管理员资料不支持修改`。

## 4. weekly-practice（周题精练，前缀 `/api/weekly-practice/student|teacher`）

### 4.1 学生端（前缀 `/api/weekly-practice/student`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/api/weekly-practice/student/question/current` | 无 | `QuestionResponse` 或 `null` |
| POST | `/api/weekly-practice/student/answer/submit` | `AnswerSubmitRequest {question_id(>0), image_urls?(0~9), answer_text?(≤10000)}`，两者至少一个非空 | `{submission_id:int}` |
| POST | `/api/weekly-practice/student/hint` | `{question_id, current_step?}` | 开放期 AI 引导提示 `{question_id,title,hint,next_question,verification_status,provider_source,model,task_id,evidence}` |
| GET/POST | `/api/weekly-practice/student/submission/<id>/review` | 无请求体 | 本人复盘 `{submission_id,question_id,question_title,submission,review?,task?,mistakes[]}`；POST 触发 AI 并归档错因，仅图片提交返回 400（未接入 OCR） |
| GET | `/api/weekly-practice/student/answer/result?question_id=` | query 正整数 | `SubmissionResponse` 或 `null` |

- `QuestionResponse`: `id, teacher_id, title, content, image_urls: string[], max_score: Decimal字符串, deadline: datetime字符串, status`。
- `SubmissionResponse`: `id, question_id, student_id, answer_image_urls: string[], answer_text: string, submit_time, score: Decimal字符串|null, teacher_comment: string|null, status:"submitted"|"graded"`。
- 提交业务错误（HTTP 400）：`question_id 无效` / `当前题目不可提交` / `已超过截止时间` / `本周已提交，不能重复提交`（并发唯一键冲突映射为规范错误为后续优化项）。

### 4.2 教师端（前缀 `/api/weekly-practice/teacher`，角色 teacher）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| POST | `/api/weekly-practice/teacher/question/publish` | `QuestionCreateRequest {title 1~128, content 1~5000, image_urls 1~9, max_score>0, deadline datetime}` | `{question_id:int}` |
| GET | `/api/weekly-practice/teacher/submissions/pending` | 无 | `SubmissionResponse[]`（当前题 status=submitted；无当前题返回 []） |
| GET | `/api/weekly-practice/teacher/submission/detail?submission_id=` | query 正整数 | `SubmissionResponse` 或 `null` |
| POST | `/api/weekly-practice/teacher/submission/grade` | `GradeSubmitRequest {submission_id(>0), score>=0 Decimal, teacher_comment≤500 默认""}` | `{submission_id:int, score:str}` |

- 批改错误：`作答记录不存在` / `分数不能超过题目满分` / `批改更新失败` / `submission_id 无效`。
- 批改支持重批；分数与评语更新、`student_scores` 增量投影在同一事务完成。

## 5. knowledge-commons（智库共研，前缀 `/api/knowledge-commons`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/api/knowledge-commons/forum?channel=` | channel 可选 `qa/checkin/share/mentor` | `ForumHomeResponse {channels, posts}` |
| GET | `/api/knowledge-commons/forum/post/<post_id>` | path int | `ForumPostResponse` |
| POST | `/api/knowledge-commons/forum/post` | `ForumPostRequest {title 4~128, content 4~5000, channel enum="qa", course≤64=""}` | `{post_id:int}` |
| POST | `/api/knowledge-commons/forum/post/<id>/reply` | `{content 1~2000}` | `{reply_id:int}` |
| POST | `/api/knowledge-commons/forum/post/<id>/organize` | 仅原作者；无请求体 | 生成/更新草稿 `KnowledgeCardResponse` |
| GET | `/api/knowledge-commons/cards?scope=public\|mine&keyword=&course=` | student | 公共库仅 published；mine 为本人全部状态 |
| GET/PUT | `/api/knowledge-commons/cards/<id>` | 已发布或本人可见；PUT 仅原作者编辑 | `KnowledgeCardResponse`（含 `source_refs/related_posts/revisions`） |
| POST | `/api/knowledge-commons/cards/<id>/confirm\|reject` | 仅原作者 | 确认发布（`AUTHOR_CONFIRMED`）或退回（移出公共库） |

- `ForumHomeResponse.channels[]`: `{name, value, desc}`（提问答疑区/学习打卡区/经验分享区/师生指导区）。
- `ForumPostResponse`: `id, author_id(int|null), author_name, channel, course, title, content, reply_count:int, created_at:datetime, replies[], knowledge_card?`。
- 知识卡草稿仅原作者可见；只有作者确认后的 `status=published` 版本进入公共库与研习检索，`verification_status` 保持 AI_GENERATED（草稿）或 AUTHOR_CONFIRMED（作者确认）。
- 列表仅 published、最多 20 条、`created_at DESC, id DESC`；详情不存在或非 published → 400 `帖子不存在或已下架`；发帖同事务写 `forum_posts` 与 `learning_events(event_type='forum_post')`。

## 6. learning-content（学习内容与知识图谱，前缀 `/api/learning-content`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/api/learning-content/resources?category=` | category 可选 | `ResourceCenterResponse {filters:[{label,value}], resources: ResourceSummary[]}` |
| GET | `/api/learning-content/resources/<resource_id>` | path int | `ResourceDetailResponse` |
| GET | `/api/learning-content/knowledge-graph?course=` | course 可选 | `KnowledgeGraphResponse {nodes: KnowledgeNode[], rules: string[]}` |

- `ResourceSummary`: `id, category, course, title, summary, status, sort_order`（仅 published/planning，最多 30 条，按 sort_order/id 升序）。
- `ResourceDetail`: `id, category, course, title, summary, status`；不可查看或不存在 → 400 `资源不存在或暂不可查看`（当前不返回正文/附件）。
- `KnowledgeNode`: `id, parent_id(int|null), course, name, description, difficulty:int, sort_order:int, status`；固定 `rules` 三条展示文案；当前仅目录展示。

## 7. learning-archive（学习档案与学情洞察，前缀 `/api/learning-archive`）

| 方法 | 路径 | 认证/角色 | 请求 | 成功 `data` |
|---|---|---|---|---|
| GET | `/api/learning-archive/dashboard` | student（按令牌用户） | 无 | `DashboardResponse` |
| GET | `/api/learning-archive/ranking?limit=50` | 公开 | limit 整数，服务端夹取到 1～100 | `RankingRow[]` |

- `DashboardResponse`: `dimensions:[{label,value,percent}]`（当前固定四项：每周一题、批改反馈、论坛活跃、资源学习）、`suggestions:[str]`（固定文案）、`stats:{submitted,graded,forum_posts,resource_views}`；前端统计只使用 `stats`；当前 `resource_views` 恒 0。
- `RankingRow`: `user_id, nickname, avatar_url?, week_score:Decimal字符串, total_score:Decimal字符串, question_id:int|null, teacher_comment:string|null`；排序：周积分降序（无记录最后）→ 首次提交时间升序 → user_id 升序；`limit` 截断（现有基线包含 `teacher_comment`，隐私改造见产品目标）。
- 当前未提供个人档案/错题库/掌握度接口；目标契约待 Q07/Q08/Q13/Q15/Q19 等确认后补充。

## 8. media-upload（图片上传与访问，前缀 `/api/media-upload` / `/uploads`）

| 方法 | 路径 | 认证 | 请求 | 成功 `data` |
|---|---|---|---|---|
| POST | `/api/media-upload/upload` | 任意登录角色 | `multipart/form-data`，文件字段名 `file` | `{"url": "/uploads/<uuid>.<ext>"}` |
| GET | `/uploads/<path:filename>` | 公开静态文件（当前） | 无 | 文件二进制流；不存在返回 404 JSON |

- 上传限制：扩展名白名单 `.jpg/.jpeg/.png/.webp`；`MAX_UPLOAD_MB` 默认 5；整体请求体受 Flask `MAX_CONTENT_LENGTH` 限制（默认 5MB）。
- 错误（HTTP 400）：`缺少文件` / `文件不能超过 XMB` / `仅支持 jpg/jpeg/png/webp 图片`；无扩展名按 `.jpg` 处理（当前实现）。
- 上传成功 URL 位于 `data.url`，前端 `services/media-upload.js` 读取该字段并拼接 `BASE_URL` 展示；当前读取无需鉴权、仅校验扩展名（目标改造见 media-upload 模块文档）。

## 9. supermath-ai（SuperMath AI 智能中枢 / AI API 驱动入口，前缀 `/api/supermath-ai`）

> **已实现**：用户/官方双通道 AI Provider 配置（OpenAI 兼容）、加密保存与掩码、连接测试、Chat、结构化任务编排/审计与学习中枢 Overview。以下接口要求任意已登录角色（`@auth_required()`）；未登录返回 401。OCR 与 Lean 未实现；所有 AI 输出为 `AI_GENERATED`（未验证）。

### 9.1 AI 驱动配置与调用接口（已实现）

| 方法 | 路径 | 认证 | 请求 | 成功 `data` |
|---|---|---|---|---|
| GET | `/api/supermath-ai/provider` | 任意登录用户 | 无 | `AiProviderStatusResponse`：`effective_source:"user"\|"official"\|"none"`、`user_configured`、`user_enabled`、`base_url`、`model`、`api_key_masked`、`updated_at?`、`official_available`、`official_model`、`policy:"user_first_then_official"` |
| PUT | `/api/supermath-ai/provider` | 任意登录用户 | `AiProviderUpdateRequest {base_url(1~512), api_key(0~512, 留空保留已存密钥), model(1~128), enabled:bool=true}` | `AiProviderStatusResponse`（不返回原始 API Key/密文） |
| DELETE | `/api/supermath-ai/provider` | 任意登录用户 | 无 | `AiProviderStatusResponse`（清除个人配置，回退官方/未配置） |
| POST | `/api/supermath-ai/provider/test` | 任意登录用户 | 无（使用当前有效驱动） | `AiProviderTestResponse {ok:true, provider_source:"user"\|"official", model, latency_ms:int, reply_preview:str}` |
| POST | `/api/supermath-ai/chat` | 任意登录用户 | `AiChatRequest {scene:"general"\|"home_guidance"\|"weekly_practice"\|"knowledge_commons"\|"interactive_study"\|"learning_archive"="general", task_type:"chat"\|"explain"\|"hint"\|"retrieve"\|"organize"\|"verify"="chat", prompt(1~8000, trim 后非空), knowledge_point_id?, question_id?, source_id?}` | `AiChatResponse {content:str, provider_source:"user"\|"official", model:str, verification_status:"AI_GENERATED", evidence:[], latency_ms:int}`；调用结果写 `ai_tasks` |
| GET | `/api/supermath-ai/overview` | 任意登录用户 | 无 | 学习中枢 Overview（见 9.2） |

**驱动解析与优先级**

1. 用户配置存在、`enabled=true` 且 `api_key_encrypted` 可解密 → `effective_source="user"`，使用用户的 `base_url/api_key/model`。
2. 否则若官方 API 已配置（`AI_OFFICIAL_API_KEY` 与 `AI_OFFICIAL_MODEL` 非空；Base URL 默认 `https://api.openai.com/v1`）→ `effective_source="official"`。
3. 否则 `effective_source="none"`；`POST /provider/test` 与 `POST /chat` 返回 **503** `{"code":503,"message":"未配置可用的 AI API：请先填写个人 API 配置，或由管理员配置官方 API"}`。
4. 用户 API 调用失败不自动切换官方 API；关闭个人开关或 DELETE 后才回退。官方 Key/Base URL 不通过接口暴露，状态仅返回 `official_available`、`official_model`。

**配置/安全校验**

- `base_url`：必须 `http://` 或 `https://`；默认必须 HTTPS；不能包含用户名/密码、查询参数、片段；尾部 `/` 规范化去除。`AI_ALLOW_PRIVATE_BASE_URL=true` 时允许 HTTP 与本地/私有地址（仅管理员为可信自建模型开启）。
- 真实请求前解析主机全部地址，默认拒绝非公网 IP（内网/回环/链路本地/保留/组播）；不跟随 HTTP 重定向；读取响应上限 2MB；超时 `AI_REQUEST_TIMEOUT` 默认 30 秒。
- 用户 API Key 使用 Fernet 加密入库（`user_ai_settings.api_key_encrypted`），加密密钥由 `AI_SETTINGS_SECRET` 提供（未配置时从 `TOKEN_SECRET` 域分离派生）；DB 同时保存 `api_key_hint`（后 4 位）用于掩码 `••••5678`（≤8 位统一 `••••`）。查询/保存/删除响应、日志与错误均不包含原始 Key 或密文。首次保存缺 Key 返回 400“请填写 API Key”；更新时 `api_key=""` 保留已保存密钥（无法解密时要求重新填写）。
- 上游调用：`POST {base_url}/chat/completions`，请求头 `Authorization: Bearer <key>`、`Content-Type: application/json`，请求体 `{model, messages, temperature:0.2, stream:false}`（测试时 `max_tokens:16`）；解析 `choices[0].message.content`。上游 401/403 → **502**“AI 服务调用失败：AI 服务认证失败，请检查 API Key”；429 → 502 额度/频率错误；超时 → **504**“AI 服务连接超时，请稍后重试”；格式错误/无有效内容/其他 HTTP 错误 → 502（不返回上游原文）。
- 系统提示词按 `scene/task_type` 在服务端生成，要求引导式回答且明确“不得声称已经过 Lean 形式化验证、RAG 检索或教师批改”；`/chat` 当前固定返回 `verification_status="AI_GENERATED"`、`evidence=[]`，不调用 OCR/RAG/Lean、不写学习档案。
- 用户配置持久化表 `user_ai_settings`（Alembic `0003_user_ai_settings`）由 `supermath_ai` 独占写入；删除用户时 FK ON DELETE CASCADE 清理配置。

### 9.2 任务编排、审计与 Overview（已实现）

| 方法 | 路径 | 认证 | 成功 `data` |
|---|---|---|---|
| GET | `/api/supermath-ai/overview` | 任意登录用户 | `{provider, weekly:{question,submission}, mistakes[3], sessions[3], cards[3], stats:{mistakes_total,mistakes_pending,repeated_mistakes,sessions_completed,cards_published}}` |

- `SuperMathAiPublicApi` 向场景提供类型化任务方法（周题提示/复盘、知识卡整理、研习引导/总结）；Prompt 模板、JSON 解析与归一化封装在 `supermath_ai/tasks.py`，业务模块不直接拼 Prompt 或解析模型输出。`/api/supermath-ai/overview` 由 `app.read_models.LearningHubService` 组合各模块 public 查询生成。
- 任务成功与失败均写 `ai_tasks`（场景、任务类型、来源、Provider/模型、请求摘要、输出、解析 JSON、证据、错误、耗时）；JSON 格式异常映射 502 并记录失败审计。
- `AI_TRUSTED_HOSTS` 为管理员显式信任的主机名列表，仅对这些主机名豁免 fake-IP 网段拦截；其他主机仍执行公网 IP 校验。真实 Key 仅放本地 `backend/.env`（已忽略）。
- OCR/多模态、向量 RAG、Lean 与质量评测未实现；知识卡作者确认使用 `AUTHOR_CONFIRMED`，仅代表内容责任确认。

## 10. interactive-study（交互研习，前缀 `/api/interactive-study`，角色 student）

> **已实现**：三阶段会话、文字/公式步骤、分级提示、个人错题库与已发布知识卡检索、总结/推荐与历史。**Lean 与图片 OCR 未实现**；仅支持文字/公式步骤。

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/api/interactive-study/sessions` | 无 | 本人研习历史列表 |
| POST | `/api/interactive-study/sessions` | `{knowledge_point_id(>0), question_id?}` | `{session_id, phase:"understand", topic, opening:{step_id,message,verification_status:"AI_GENERATED",task_id,provider_source,model,latency_ms,evidence}}` |
| GET | `/api/interactive-study/sessions/<id>` | path 正整数 | `{session_id, knowledge_point_id, topic, course, phase, status, steps[], summary?, evidence[], recommendations[], attempts, can_request_full_solution, created_at, updated_at, finished_at}` |
| POST | `/api/interactive-study/sessions/<id>/opening/retry` | 无 | 重新生成缺失开场；已有开场返回现有开场摘要 |
| POST | `/api/interactive-study/sessions/<id>/steps` | `{action:"attempt"|"hint"|"advance", content≤5000, image_urls≤9, request_full_solution?:false}` | `{session_id, phase, status, feedback, verification_status:"AI_GENERATED", next_action, hint_level, verdict, evidence, task_id, provider_source, model, mistakes[], can_request_full_solution, attempts}` |
| POST | `/api/interactive-study/sessions/<id>/finish` | `{confirm:true, aborted?:false}` | `{session_id, status:"completed"|"aborted", summary?, verification_status?, recommendations[], task_id?, provider_source?, model?, evidence[]}` |

- 阶段：`understand` → `solve` → `verify`；仅 `advance` 或 AI 在尝试后建议达成时逐级推进；verify 不能 advance。
- 提示：L1→L4；`hint` 每次最多升一级；`request_full_solution=true` 直接请求 L4，但服务端仅当有效尝试≥2 或显式请求时允许；反馈属 AI 候选，不冒充 Lean 证明。
- `attempt` 需文字/公式内容；当 verdict 为 `incorrect/partial/stuck` 且有错因时归档到本人 `learning_mistakes`，重复出现累计 `occurrence_count`。
- 检索只取本人错题与 `published` 知识卡，并在 `evidence[]` 返回可读来源；已实现见 [AI 联动实现说明](supermath-ai-integration.md)。

## 11. 健康检查与其它

| 方法 | 路径 | 认证 | 响应 |
|---|---|---|---|
| GET | `/health/live` | 公开 | 200 `{"status":"ok"}`（不访问数据库） |
| GET | `/health/ready` | 公开 | 200 `{"status":"ok"}`；数据库异常 503 `{"status":"unavailable","request_id":"..."}` |
| 任意 | 未匹配路由/方法 | — | 404/405 JSON `{"code":404,"message":"Not Found"}` |

- 当前不提供微信登录接口（Q18）；后端仅认可 `Authorization: Bearer <token>`，忽略 `X-User-Id`、`X-User-Role` 等身份 Header。
- 所有接口路径已按产品模块前缀调整（旧 `/api/common`、`/api/student`、`/api/teacher` 路径不再使用）；前端 `services/*` 与后端 `router.py` 已同步。

## 12. 契约测试与模块文档位置

- HTTP 契约/认证/DTO/AI 配置与 Chat/交互研习/Overview：`backend/tests/test_http_contract.py`
- 服务规则：`test_identity_access_service.py`、`test_weekly_practice_service.py`、`test_learning_archive_service.py`、`test_media_upload_service.py`、`test_supermath_ai_service.py`、`test_supermath_ai_client.py`、`test_ai_orchestration.py`
- 周题提示/复盘、回复、知识卡、交互研习、错题记忆与 Overview 的增量契约：[AI 联动实现说明](supermath-ai-integration.md)
- 真实 MySQL 全流程契约：`backend/tests/test_integration_mysql.py`
- 前端 service URL/请求体断言：`frontend/tests/services.test.js`
- 各模块业务规则与验收标准：[product/modules/README.md](../product/modules/README.md)
