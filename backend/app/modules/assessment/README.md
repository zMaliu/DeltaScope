# assessment 每周一题与批改模块

职责：教师发布题目、查询当前有效题目、学生提交答卷/查看本人结果、教师待批改/答卷详情、批改与重批、维护学生总分投影，并向外提供周积分与提交统计查询。

- 拥有表：`questions`、`submissions`、`student_scores`（分数投影）。
- 内部文件：`router.py` 导出 student/teacher 两个 Blueprint；`schemas.py` 请求 + 响应 DTO；`models.py` QuestionModel/SubmissionModel 用于插入；`service.py::AssessmentService`；`repository.py` 纯 SQL。
- 公开能力（`public.py::AssessmentPublicApi`）：`get_student_submission_stats`、`get_weekly_graded_summary`、`get_total_score_map`、`get_current_question`，供 insight 读取。
- 事务：`submit_answer` 在同一事务内检查当前题/截止时间/重复提交并插入；`grade_student_answer` 在事务内校验满分、`SELECT ... FOR UPDATE` 锁定提交、更新评分并调用 `apply_score_delta` UPSERT `student_scores`。
- 依赖：仅 core 与自身仓储；不直接导入其他业务模块内部。
- 已知边界：无时区原始时间、分数小数位、并发重复提交异常映射、教师共享批改池/归属校验待后续产品安全迭代。
- 测试：`tests/test_assessment_service.py`、`tests/test_http_contract.py`、`tests/test_integration_mysql.py`。
