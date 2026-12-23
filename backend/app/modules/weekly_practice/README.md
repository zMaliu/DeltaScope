# weekly_practice · 周题精练与批改模块

> 路径：`backend/app/modules/weekly_practice/`
> 产品对应：**周题精练**（产品 v2.0 三场景之一）
> 当前状态：已实现教师发布题目、学生文字/公式步骤或图片提交、教师批改/重批、总分投影，以及 **SuperMath AI 截止前提示、提交后复盘与错因归档**（见 [AI 联动实现说明](../../../../docs/supermath-ai-integration.md)）。图片 OCR、课程/教学班归属、匿名共性错因与教师复盘页未实现。

## 1. 职责

- 教师发布周题（标题、正文、1～9 张图、满分、截止时间）；
- 学生查看当前有效题、提交作答图片、查看本人结果；
- 教师查看当前题待批改列表、提交详情、评分/重批；
- 维护 `student_scores.total_score` 分数投影（按批改差值 UPSERT）；
- 通过 `public.py` 向 `learning_archive` 提供提交统计、周批改汇总、总分映射。

## 2. 文件地图

| 文件 | 内容 |
|---|---|
| `router.py` | 导出两个蓝图：`weekly_practice_student`（前缀 `/api/weekly-practice/student`）与 `weekly_practice_teacher`（前缀 `/api/weekly-practice/teacher`） |
| `schemas.py` | 请求：`QuestionCreateRequest`、`AnswerSubmitRequest`、`GradeSubmitRequest`；响应：`QuestionResponse`、`SubmissionResponse`、`QuestionCreatedResponse`、`SubmissionCreatedResponse`、`GradeResultResponse` |
| `models.py` | 插入用 dataclass：`QuestionModel`、`SubmissionModel` |
| `service.py` | `WeeklyPracticeService(db, now=system_clock, ai=None, archive=None)`：原有批改流程 + `configure_ai(ai, archive)`、`request_hint`、`get_submission_review`、`generate_submission_review`；AI 失败不影响发布/提交/批改 |
| `repository.py` | 参数化 SQL、`image_urls`/`answer_image_urls` JSON 编解码、汇总与总分查询 |
| `public.py` | `WeeklyPracticePublicApi` Protocol：`get_student_submission_stats`、`get_weekly_graded_summary`、`get_total_score_map`（跨模块读模型最小接口；`get_current_question` 、`publish_weekly_question` 等仅由路由/内部调用，不进入公开 Protocol） |

## 3. HTTP 接口

| 蓝图 | 方法/路径 | 认证/角色 | 请求 → 响应（`data`） |
|---|---|---|---|
| student | GET `/api/weekly-practice/student/question/current` | student | 无 → `QuestionResponse` 或 `null`（当前有效题） |
| student | POST `/api/weekly-practice/student/answer/submit` | student | `AnswerSubmitRequest{question_id,image_urls?,answer_text?}`（至少一个载体）→ `{submission_id}` |
| student | POST `/api/weekly-practice/student/hint` | student | `{question_id,current_step?}` → `{title,hint,next_question,verification_status,provider_source,model,task_id,evidence}`；仅开放期 |
| student | GET/POST `/api/weekly-practice/student/submission/<id>/review` | student | 读取/生成本人 AI 复盘 → `{submission_id,question_id,question_title,submission,review,task,mistakes}`；POST 归档错因，仅图片时 400 提示未接入 OCR |
| student | GET `/api/weekly-practice/student/answer/result?question_id=` | student | 本人该题 `SubmissionResponse` 或 `null` |
| teacher | POST `/api/weekly-practice/teacher/question/publish` | teacher | `QuestionCreateRequest` → `{question_id}` |
| teacher | GET `/api/weekly-practice/teacher/submissions/pending` | teacher | 无当前题 `[]`；否则当前题 `status=submitted` 的 `SubmissionResponse[]` |
| teacher | GET `/api/weekly-practice/teacher/submission/detail?submission_id=` | teacher | `SubmissionResponse` 或 `null` |
| teacher | POST `/api/weekly-practice/teacher/submission/grade` | teacher | `GradeSubmitRequest{submission_id,score,teacher_comment}` → `{submission_id, score:"请求分数转字符串"}` |

## 4. 数据所有权

拥有三张表：

| 表 | 关键字段/约束 |
|---|---|
| `questions` | `id`、`teacher_id`（FK users）、`title`、`content`、`image_urls JSON`、`max_score DECIMAL(10,2)`、`deadline DATETIME`、`status ENUM('draft','published','closed')`、`created_at/updated_at`；索引 teacher/deadline/status |
| `submissions` | `id`、`question_id`、`student_id`、`answer_image_urls JSON`、`answer_text MEDIUMTEXT NULL`（迁移 0004）、`score DECIMAL(10,2) NULL`、`teacher_comment VARCHAR(500)`、`status ENUM('submitted','graded')`、`submit_time`、`graded_at`、`updated_at`；唯一键 `(question_id, student_id)`；索引 `(question_id,status)`、`student_id`；FK→questions/users |
| `student_scores` | `user_id PK`、`total_score DECIMAL(10,2)`、`updated_at`；FK→users ON DELETE CASCADE；**仅由本模块批改事务写入** |

## 5. 关键流程与事务

### 5.1 发布与当前题

- `publish_weekly_question`：用 `QuestionCreateRequest` 校验后构造 `QuestionModel(status="published")`，在事务内插入 `questions`；当前接口只产生 `published`，`draft/closed` 枚举未启用。
- `get_current_question`：`WHERE status='published' AND deadline >= now ORDER BY deadline DESC, id DESC LIMIT 1`；`now` 来自可注入的 `system_clock`；当前全局只有一条当前题。

### 5.2 学生提交

`submit_answer(student_id, payload)`：在 `db.transaction()` 内：检查当前题且 `current.id == request.question_id` → 检查 `now <= deadline` → 检查该学生该题无记录 → 插入 `submission(status='submitted', submit_time=now, score=None...)`。串行重复返回 `ValueError`（400）；截止/非当前题均 400。

### 5.3 教师批改与总分投影（核心）

`grade_student_answer(payload)` 在单个事务内：

1. 读取提交与题目的 `student_id/max_score`，校验 `score <= max_score`；
2. `SELECT score FROM submissions WHERE id=%s FOR UPDATE` 锁定该提交当前分数；
3. `UPDATE submissions SET score, teacher_comment, status='graded', graded_at=NOW()`，`rowcount==0` 抛“批改更新失败”；
4. `apply_score_delta(conn, student_id, request.score - previous_score)`：`INSERT INTO student_scores ... ON DUPLICATE KEY UPDATE total_score = total_score + delta`；
5. 提交事务；异常回滚。重批只调整差值，首次批改从 0 起算；`student_scores` 无记录时按差值插入。

### 5.4 读模型公开能力

- `get_student_submission_stats(student_id)`：`submitted_count`（该学生全部提交数）、`graded_count`（已批改数）。
- `get_weekly_graded_summary()`：对已批改提交按题目 `deadline` 所在周（`YEARWEEK(q.deadline,1)=YEARWEEK(NOW(),1)`）按学生 `SUM(score)`、`MIN(submit_time)`、`MAX(question_id)`、`MAX(teacher_comment)`；供 learning_archive 排行榜。
- `get_total_score_map()`：读全量 `student_scores` 返回 `{user_id: Decimal}`。

## 6. 关键规则与已知边界

- 标题 1～128、正文 1～5000、图片 1～9 且去空白非空、满分 `>0`、截止时间为 datetime；响应 Decimal 序列化为字符串。
- 批改响应 `score` 是请求分数转字符串（可能为 `"8"`/`"6.5"`），读取提交时是数据库格式（如 `"6.50"`），两者格式不统一。
- **教师共享批改池**：`grade_student_answer` 不接收教师身份，任何 teacher 可批改任意提交/查看任意详情；目标为按课程/教学班归属校验（尚未实现）。
- 当前题全局选取，不绑定课程/教学班；有效期重叠的多道已发布题只会显示 `deadline` 最大者，其余提交不可见/不可批改；目标每教学班每周至多一道有效题（尚未实现）。
- 并发重复提交：唯一键保证不重复入库，但 `IntegrityError` 未映射业务错误，可能返回 500；串行重复为 400。
- 分数请求未限制小数位（数据库 DECIMAL(10,2)）；时间均为无时区本地时间，提交用 Python `datetime.now()`，`graded_at`/周汇总用数据库 `NOW()`。
- 当前仅支持图片作答（1～9 张），无公式/步骤输入；无 AI 错题整理/OCR/检查、无匿名共性错因汇总、无周末复盘/再练流程；`draft/closed` 状态未实现。
- 待实现目标与 Q 清单见 [产品设计与业务规则](../../../../product/product-design.md) 第 5.1、7 节及 Q04～Q08。

## 7. 测试映射

| 测试 | 覆盖内容 |
|---|---|
| `backend/tests/test_weekly_practice_service.py` | `publish`/`submit` 规则、批改与重批差值、满分拒绝、缺记录拒绝、Service 不内联 SQL 断言、提交去重 |
| `backend/tests/test_http_contract.py` | student/teacher 路由角色、DTO 校验、响应包与错误包 |
| `backend/tests/test_integration_mysql.py` | 发布→当前题→提交→重复→结果→待批改→详情→批改→重批→排行总分全流程 |
| `frontend/tests/services.test.js` | `weekly_practice.js` 各接口 URL/方法/字段契约 |

## 8. 相关文档

- [产品设计与业务规则](../../../../product/product-design.md) 第 5.1 节 · [周题精练模块详细设计](../../../../product/modules/weekly-practice.md)
- [架构设计](../../../../docs/architecture.md) · [接口契约](../../../../docs/api-contract.md) · [后端开发说明](../../../README.md) · [模块索引](../README.md)
