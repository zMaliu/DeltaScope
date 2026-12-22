# 观微元 DeltaScope 接口契约

> 版本：1.0
> 代码实现以各模块 `router.py` + `schemas.py` 为准；本文件是前后端联调与契约测试依据。

## 1. 通用约定

| 项目 | 约定 |
|---|---|
| 基础地址 | 开发默认 `http://127.0.0.1:5051`（前端 `core/config.js`） |
| 数据格式 | 请求/响应 JSON，UTF-8；上传使用 `multipart/form-data` |
| 认证 | `Authorization: Bearer <token>`；不识别任何 `X-User-Id/X-User-Role` Header |
| 成功响应 | `{"code": 0, "data": <payload>}`；无数据时 `data` 为 `null`、`[]` 或 `{}` 按接口定义 |
| 业务/HTTP 错误 | HTTP 状态码与 `code` 一致：`{"code": 400, "message": "..."}`；409 手机号重复；401 未登录/令牌无效；403 角色无权限；404 路由不存在 |
| 参数校验失败 | HTTP 400：`{"code":400,"message":"请求数据无效","errors":[{"field":"phone","message":"..."}]}` |
| 未知异常 | HTTP 500：`{"code":500,"message":"服务器内部错误","request_id":"..."}`，服务端日志记录堆栈与 request_id |
| 请求追踪 | 所有响应携带 `X-Request-ID`（UUID hex），同时响应头包含 `X-Content-Type-Options: nosniff` |
| 日期时间 | 服务端 datetime 经 Flask 默认 JSON Provider 序列化为 RFC1123 GMT 文本（如 `Wed, 23 Dec 2026 23:59:00 GMT`）；**入参**为 Pydantic datetime（ISO8601 或前端当前格式 `YYYY-MM-DD HH:mm:ss`，无时区）。前端 `utils/date.js` 统一解析 |
| Decimal | 分数、满分、排行分数在 JSON 中为字符串（如 `"10.00"`）；批改响应 `score` 为请求分数转字符串 |
| ID | 整型 BIGINT |

## 2. 身份与权限（identity，前缀 `/api/common`）

| 方法 | 路径 | 认证/角色 | 请求 | 成功 `data` |
|---|---|---|---|---|
| POST | `/auth/register` | 公开 | `RegisterRequest`: `phone` 或 `account` 至少一个；`password` 8～128；`role` 仅 `"student"` | `AuthResult` |
| POST | `/auth/login` | 公开 | `LoginRequest`: `account` 或 `phone`；`password` 1～128；`role` ∈ `""/student/teacher/admin` 可选校验 | `AuthResult` |
| POST | `/auth/select-role` | 登录（任意非管理员角色） | `target_role`: `"student"` 或 `"teacher"`；`teacher_auth_code` ≤128（升教师必填） | `AuthResult`（新令牌） |
| GET | `/profile/me` | 登录 | 无 | `ProfileResponse` |
| POST | `/profile/update` | 登录（非管理员） | `ProfileUpdateRequest` | `ProfileResponse` |
| GET | `/admin/users/search?keyword=` | admin | `keyword` 可选（LIKE 模糊） | `UserSummary[]`（最多 20） |
| POST | `/admin/role/teacher/grant` | admin | `AccountRequest {account}` | `AdminRoleResult {account, role:"teacher"}` |
| POST | `/admin/role/teacher/revoke` | admin | `AccountRequest {account}` | `AdminRoleResult {account, role:"student"}` |

### DTO 字段

- **AuthResult**: `user_id:int, phone:str, nickname:str, role:str, token:str`（`phone` 对管理员为登录账号）
- **ProfileResponse**: `user_id, phone, nickname, avatar_url?, role, school, college, major, grade, class_name, real_name`
- **ProfileUpdateRequest**: `real_name(≤64), college(≤128), nickname(≤64), avatar_url(≤255), major(≤128), school(≤128), grade(≤32), class_name(≤64)`，全部字符串默认空串（整体更新语义）
- **UserSummary**: `id, account, nickname, avatar_url?, role`
- **AdminRoleResult**: `account, role`

### 错误提示

- 注册：`请输入11位手机号` / `密码至少需要 8 个字符` / `目标角色不合法` / HTTP 409 `手机号已注册`
- 登录：`手机号或密码错误` / `选择的身份与实际不符` / `手机号或密码格式无效`
- 认证：`教研授权码错误` / `管理员身份不支持切换` / `用户不存在`
- 管理员操作：`未找到该账号` / `管理员身份不支持修改` / `账号不能为空`
- 资料：`真实姓名不能为空` / `学院不能为空` / `专业不能为空` / `管理员资料不支持修改`

## 3. 每周一题与批改（assessment）

### 3.1 学生端（前缀 `/api/student`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/question/current` | 无 | `QuestionResponse` 或 `null` |
| POST | `/answer/submit` | `AnswerSubmitRequest {question_id(>0), image_urls(1~9, 去空后非空)}` | `{submission_id:int}` |
| GET | `/answer/result?question_id=` | query 正整数 | `SubmissionResponse` 或 `null` |

- **QuestionResponse**: `id, teacher_id, title, content, image_urls: string[], max_score: Decimal字符串, deadline: datetime字符串, status`
- **SubmissionResponse**: `id, question_id, student_id, answer_image_urls: string[], submit_time, score: Decimal字符串|null, teacher_comment: string|null, status:"submitted"|"graded"`
- 提交业务错误：`question_id 无效` / `当前题目不可提交` / `已超过截止时间` / `本周已提交，不能重复提交`（均 HTTP 400）

### 3.2 教师端（前缀 `/api/teacher`，角色 teacher）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| POST | `/question/publish` | `QuestionCreateRequest {title 1~128, content 1~5000, image_urls 1~9, max_score>0, deadline datetime}` | `{question_id:int}` |
| GET | `/submissions/pending` | 无 | `SubmissionResponse[]`（当前题 status=submitted；无当前题返回 []） |
| GET | `/submission/detail?submission_id=` | query 正整数 | `SubmissionResponse` 或 `null` |
| POST | `/submission/grade` | `GradeSubmitRequest {submission_id(>0), score>=0 Decimal, teacher_comment≤500 默认""}` | `{submission_id:int, score:str}` |

- 批改错误：`作答记录不存在` / `分数不能超过题目满分` / `批改更新失败` / `submission_id 无效`
- 批改支持重批；分数与评语更新、`student_scores` 增量投影在同一事务内完成。

## 4. 社区论坛（community，前缀 `/api/student`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/forum?channel=` | channel 可选 `qa/checkin/share/mentor` | `ForumHomeResponse {channels, posts}` |
| GET | `/forum/post/<post_id>` | path int | `ForumPostResponse` |
| POST | `/forum/post` | `ForumPostRequest {title 4~128, content 4~5000, channel enum="qa", course≤64=""}` | `{post_id:int}` |

- **ForumHomeResponse.channels[]**: `{name, value, desc}`（提问答疑区/学习打卡区/经验分享区/师生指导区）
- **ForumPostResponse**: `id, author_id(int|null), channel, course, title, content, reply_count:int, created_at:datetime`
- 列表：仅 published，最多 20 条，`created_at DESC,id DESC`；详情不存在或非 published → 400 `帖子不存在或已下架`
- 发帖：同事务写入论坛帖与 `forum_post` 学习事件

## 5. 学习资源与知识图谱（learning，前缀 `/api/student`，角色 student）

| 方法 | 路径 | 请求 | 成功 `data` |
|---|---|---|---|
| GET | `/resources?category=` | category 可选 | `ResourceCenterResponse {filters:[{label,value}], resources: ResourceSummary[]}` |
| GET | `/resources/<resource_id>` | path int | `ResourceDetailResponse` |
| GET | `/knowledge-graph?course=` | course 可选 | `KnowledgeGraphResponse {nodes: KnowledgeNode[], rules: string[]}` |

- **ResourceSummary**: `id, category, course, title, summary, status, sort_order`（仅 published/planning，最多 30）
- **ResourceDetail**: `id, category, course, title, summary, status`；不可查看或不存在 → 400 `资源不存在或暂不可查看`
- **KnowledgeNode**: `id, parent_id(int|null), course, name, description, difficulty:int, sort_order:int, status`
- 固定 `rules`：每个知识点对应一个星球节点。/ 完成测试或每周一题后点亮节点。/ 后续由学情数据推荐下一站。

## 6. 学情洞察（insight）

| 方法 | 路径 | 认证/角色 | 请求 | 成功 `data` |
|---|---|---|---|---|
| GET | `/api/student/learning-dashboard` | student | 无（按令牌用户） | `DashboardResponse` |
| GET | `/api/common/ranking?limit=50` | 公开 | limit 整数，服务端夹取到 1～100 | `RankingRow[]` |

- **DashboardResponse**:
  ```json
  {
    "dimensions": [{"label": "每周一题", "value": "3 次提交", "percent": 75}],
    "suggestions": ["优先保持每周一题连续提交，形成稳定的学习节奏。", "..."],
    "stats": {"submitted": 3, "graded": 2, "forum_posts": 1, "resource_views": 0}
  }
  ```
  `dimensions` 固定四项顺序（每周一题、批改反馈、论坛活跃、资源学习）；前端统计只使用 `stats`。
- **RankingRow**: `user_id, nickname, avatar_url?, week_score:Decimal字符串, total_score:Decimal字符串, question_id:int|null, teacher_comment:string|null`
  排序：周积分降序（无记录者最后）→ 首次提交时间升序 → user_id 升序；`limit` 截断。

## 7. 媒体（media）

| 方法 | 路径 | 认证 | 请求 | 成功 `data` |
|---|---|---|---|---|
| POST | `/api/common/upload` | 任意登录角色 | `multipart/form-data`，文件字段名 `file` | `{"url": "/uploads/<uuid>.<ext>"}` |
| GET | `/uploads/<path:filename>` | 公开静态文件 | 无 | 文件二进制流；不存在由 Flask send_from_directory 返回 404 JSON |

- 上传限制：扩展名白名单 `.jpg/.jpeg/.png/.webp`；`MAX_UPLOAD_MB` 默认 5；文件整体大小同时受 Flask `MAX_CONTENT_LENGTH` 限制（默认 5MB，超出可能在进入路由前由框架返回 413 JSON 错误）。
- 错误：`缺少文件` / `文件不能超过 XMB` / `仅支持 jpg/jpeg/png/webp 图片`（HTTP 400）。
- 上传成功时 URL 位于 `data.url`，前端 `services/upload.js` 读取该字段。

## 8. 健康检查与其它

| 方法 | 路径 | 认证 | 响应 |
|---|---|---|---|
| GET | `/health/live` | 公开 | 200 `{"status":"ok"}`（不访问数据库） |
| GET | `/health/ready` | 公开 | 200 `{"status":"ok"}`；数据库异常 503 `{"status":"unavailable","request_id":"..."}` |
| 任意 | 未匹配路由/方法 | — | 404/405 JSON `{"code":404,"message":"Not Found"}` |

## 9. 当前版本不提供的接口与鉴权头

- 本版本不提供微信登录接口。
- 后端仅认可 `Authorization: Bearer <token>`；`X-User-Id`、`X-User-Role` 等身份 Header 会被忽略。

## 10. 契约测试位置

- HTTP 入参、响应包、错误包、权限、DTO 序列化：`backend/tests/test_http_contract.py`
- 领域服务规则：`backend/tests/test_identity_service.py`、`test_assessment_service.py`、`test_insight_service.py`、`test_media_service.py`
- 真实 MySQL 全流程契约：`backend/tests/test_integration_mysql.py`
- 前端 service URL/请求体断言：`frontend/tests/services.test.js`
