# SuperMath AI 与三场景联动实现说明

> 状态：已实现（2026-12-23）；**2026-12-26 解耦重构后**：Prompt/JSON 归一化集中在 `supermath_ai/tasks.py`，业务模块只调 `SuperMathAiPublicApi` 类型化任务；`/overview` 由 `app/read_models.LearningHubService` 组合 public 查询；`learning_archive` 不再承担看板/排行或查询 `knowledge_nodes`，`knowledge_commons` 不再 JOIN `users`。范围限定为 **SuperMath AI 中枢 + 周题精练 + 智库共研 + 交互研习**，**不包含 Lean 验证与图片 OCR**。
> 对应迁移：`0004_supermath_learning_loop`。产品规则仍以 [产品设计与业务规则](../product/product-design.md) 为准。

## 1. 交付范围

| 层 | 已实现 | 未实现（不在本次范围） |
|---|---|---|
| SuperMath AI | OpenAI 兼容/DeepSeek 官方与个人 API 双通道；结构化 JSON 任务编排；`ai_tasks` 审计；`overview` 学习中枢聚合；失败映射 502/503/504 | OCR/多模态、向量 RAG、Lean 形式化检查、逐步骤形式化状态 |
| 周题精练 | 文字/公式步骤与图片二选一或同时提交；截止前 AI 引导提示；提交后逐步骤 AI 复盘；错因写入个人错题库；教师评分/重批原有流程保留 | 图片 OCR 识读；课程/教学班归属；教师读匿名汇总页 |
| 智库共研 | 帖子回复；AI 整理待作者确认知识卡；作者编辑、确认发布、退回；版本记录与来源署名；关联相似讨论；公共知识卡库 | 点赞/收藏/举报/审核后台；多人协作确认 |
| 交互研习 | 三阶段会话（理解→尝试→验证）；个人错题库 + 已发布知识卡 RAG；分级提示 L1–L4 与完整讲解门槛；显式推进；完成总结、建议与中止记录；历史列表 | Lean 局部检查、图片 OCR、3D/AR |
| 学习档案 | 个人错题库聚合重复错因、待确认/已确认状态、错误纠正接口；学习页展示与确认按钮；AI 中枢统计 | 精细掌握度权重、教师匿名汇总、数据导出 |

所有 AI 生成内容统一标记 `AI_GENERATED`（未验证）；知识卡经作者确认后标记 `AUTHOR_CONFIRMED`，只代表内容责任确认，不代表形式化证明。

## 2. 数据模型（迁移 0004）

| 表 | 所有者 | 说明 |
|---|---|---|
| `ai_tasks` | `supermath_ai` | 场景、任务类型、来源对象、Provider、模型、提示版本、请求摘要、结构化输出、真实证据、耗时、成功/失败 |
| `learning_mistakes` | `learning_archive` | 个人错题：来源、题目快照、学生步骤、错因标签、知识点映射、说明、置信度、确认状态、复现次数 |
| `study_sessions` | `interactive_study` | 学生、知识点、关联周题、阶段、状态、总结、推荐 |
| `study_steps` | `interactive_study` | 学生尝试/提示请求/阶段确认与 AI 开场/反馈/提示/推进/总结；含提示层级、verdict、证据 |
| `forum_replies` | `knowledge_commons` | 帖子回复与署名资料 |
| `knowledge_cards` | `knowledge_commons` | 来源帖子、作者、标题、摘要、正文、课程/知识点/标签、相似帖子、来源引用、草稿/已发布/退回、版本 |
| `knowledge_card_revisions` | `knowledge_commons` | 每次 AI 整理、作者编辑、确认、退回的版本快照 |

`submissions` 增加 `answer_text MEDIUMTEXT NULL`，兼容原有仅图片提交。

## 3. 联动闭环

```text
周题精练：提交文字步骤 → AI 逐步骤复盘 → 错因写入 learning_mistakes
                                      │
智库共研：帖子 + 回复 → AI 整理草稿 → 作者编辑/确认 → 公共知识卡
                                      │
交互研习：读取本人错题库 + 已发布且作者确认知识卡 → 开场/提示/反馈/总结
                                      ↓
新一轮尝试中的 partial/incorrect/stuck → 同错因 occurrence_count + 1
                                      ↓
学习档案与 SuperMath AI 中枢：聚焦反复错点、最近研习、公共知识卡与周题状态
```

- 检索严格限定 `user_id = 当前学生` 的错题与 `status = published` 的知识卡；低置信度/待确认错题在提示中标注为不确定线索。
- 周题提示在截止前只提供题意澄清、概念提示与追问；复盘必须在提交后调用，且只分析文字步骤，不虚构图片内容。
- 知识卡只能由原发帖作者触发整理、编辑与确认；未确认/已退回草稿不进入公共列表与研习检索。
- 交互研习完整讲解（L4）仅在 `request_full_solution=true` 或有效尝试达到 2 次后允许；提示等级由服务端计算并限制。
- AI 输出均在 `ai_tasks` 留痕；上游失败不影响周题提交/教师批改/论坛浏览等基础流程，下次操作可重试。

## 4. HTTP 接口增量

### 4.1 SuperMath AI

- `GET /api/supermath-ai/overview`：返回 `{provider, weekly:{question,submission}, mistakes[3], sessions[3], cards[3], stats}`，其中 `stats` 含 `mistakes_total/mistakes_pending/repeated_mistakes/sessions_completed/cards_published`。
- 原有 `/provider`、`/provider/test`、`/chat` 保留；`/chat` 也写入 `ai_tasks`。

### 4.2 周题精练（student）

- `POST /api/weekly-practice/student/answer/submit`：`image_urls` 可为空，新增 `answer_text ≤10000`，两者至少一个非空。
- `POST /api/weekly-practice/student/hint`：`{question_id, current_step?}`；仅 `published` 且未截止；返回 `{title,hint,next_question,verification_status,provider_source,model,task_id,evidence}`。
- `GET /api/weekly-practice/student/submission/<id>/review`：读取本人提交与最新成功 AI 复盘。
- `POST /api/weekly-practice/student/submission/<id>/review`：生成复盘并归档错因；仅含图片时返回 400 说明未接入 OCR。返回 `{submission_id,question_id,question_title,submission,review,task,mistakes}`。

### 4.3 智库共研（student）

- `POST /api/knowledge-commons/forum/post/<id>/reply`：`{content 1~2000}` → `{reply_id}`；事务内写回复、`reply_count+1`、`forum_reply` 事件。
- 详情扩展返回 `author_name`、`replies[]`、`knowledge_card`（已发布或仅作者可见的草稿摘要）。
- `POST /api/knowledge-commons/forum/post/<id>/organize`：仅原作者；返回草稿 `KnowledgeCardResponse`，含 `source_refs`、`related_post_ids`、`related_posts`、`version`。
- `GET /api/knowledge-commons/cards?scope=public|mine&keyword=&course=`：公共库只返回已发布；mine 返回本人全部状态。
- `GET /api/knowledge-commons/cards/<id>`：已发布或本人可见，含版本记录。
- `PUT /api/knowledge-commons/cards/<id>`：原作者编辑，版本 +1；已发布版本保持发布并标记 `AUTHOR_CONFIRMED`，草稿保持 `AI_GENERATED`。
- `POST /api/knowledge-commons/cards/<id>/confirm`：原作者确认发布，`verification_status=AUTHOR_CONFIRMED`。
- `POST /api/knowledge-commons/cards/<id>/reject`：原作者退回，移出公共库。

### 4.4 交互研习（student）

- `GET /api/interactive-study/sessions`：本人历史。
- `POST /api/interactive-study/sessions`：`{knowledge_point_id, question_id?}`；创建后生成 AI 开场并记录检索证据。
- `GET /api/interactive-study/sessions/<id>`：阶段、状态、消息、证据、推荐、尝试次数、完整讲解权限。
- `POST /api/interactive-study/sessions/<id>/opening/retry`：AI 开场失败后的重试。
- `POST /api/interactive-study/sessions/<id>/steps`：`{action:"attempt"|"hint"|"advance", content?, image_urls?, request_full_solution?}`。
  - `attempt`：需文字内容；服务端判定阶段推进，错误/部分/卡住时归档错因。
  - `hint`：达到次数时自动升级 L1→L4；`request_full_solution=true` 直接请求 L4；服务端钳制不允许的层级。
  - `advance`：学生确认理解后进入下一阶段，不可跳跃，verify 阶段不能调用。
- `POST /api/interactive-study/sessions/<id>/finish`：`{confirm:true, aborted?:false}`；仅在 verify 阶段完成并生成 AI 总结/推荐；其他情况记录为 `aborted`，不标记完成。

### 4.5 学习档案（student）

- `GET /api/learning-archive/mistakes?limit=50`：本人错题记忆，按复现次数与更新时间排序。
- `POST /api/learning-archive/mistakes/<id>/correct`：`{status:"confirmed"|"corrected"|"pending", error_tag?, error_detail?}`；仅本人。

## 5. 配置与密钥

- 本地密钥仅放 `backend/.env`（根 `.gitignore` 与 `backend/.dockerignore` 均排除），模板为 `backend/.env.example`。**不要把真实 Key 写入示例、文档、提交或前端。**
- Docker Compose 通过可选 `env_file: ./backend/.env` 注入官方 AI 变量；文件不存在仍可启动，只是 `effective_source=none`。
- DeepSeek 官方配置：`AI_OFFICIAL_BASE_URL=https://api.deepseek.com/v1`、`AI_OFFICIAL_MODEL=deepseek-chat`、`AI_OFFICIAL_API_KEY=<本地密钥>`。
- 若本机 DNS 将公网域名解析到 fake-IP 保留段，可为该域名显式设置 `AI_TRUSTED_HOSTS=api.deepseek.com`；仅跳过该主机名的 IP 段拦截，其余主机继续执行 SSRF 防护。
- 小程序端不保存官方 Key；个人 Key 仍由后端 Fernet 加密存储并仅返回掩码。

## 6. 前端页面增量

- `pages/student/supermath/index`：AI 中枢（驱动、三场景、错题记忆、最近研习、公共知识卡）。
- `pages/student/review/index`：周题答题复盘（教师反馈、AI 总结、逐步骤反馈、错因与研习入口）。
- `pages/student/card/index`、`pages/student/cards/index`：知识卡编辑/确认/退回与公共/个人知识卡库。
- `pages/student/study/index`：交互研习主题选择、历史、三阶段对话、分级提示、完整讲解、总结。
- 增强：首页 AI 入口、提交页文字步骤与开放期提示、帖子回复与 AI 整理、学习页错题记忆与确认。

## 7. 验证记录

- 后端：ruff、black、mypy、pytest 全部通过（无数据库的单元/契约测试；真实 MySQL 由本地 Docker 与微信开发者工具端到端覆盖）。
- 前端：eslint、prettier 检查、Node 测试全部通过。
- 微信开发者工具（官方 CLI + `miniprogram-automator`，真实 DeepSeek `deepseek-chat`）：登录 → 中枢 → 周题提示 → 文字步骤提交 → 自动 AI 复盘 → 错因归档 → 论坛发帖/回复 → AI 知识卡草稿 → 作者编辑 → 作者确认发布 → 公共知识卡库 → 学生错题记忆确认 → 交互研习开场（证据同时含个人错题与已发布知识卡）→ L1 提示 → 两次尝试 → 显式完整讲解 → 理解/求解/验证三阶段推进 → AI 总结与推荐 → 中枢统计更新。
