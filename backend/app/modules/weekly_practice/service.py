from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core.clock import Clock, system_clock
from app.core.database import Database
from app.core.errors import ApiError
from app.modules.learning_archive.public import LearningArchivePublicApi
from app.modules.supermath_ai.public import SuperMathAiPublicApi
from app.modules.weekly_practice import repository as repo
from app.modules.weekly_practice.models import QuestionModel, SubmissionModel
from app.modules.weekly_practice.schemas import (
    AnswerSubmitRequest,
    GradeSubmitRequest,
    QuestionCreateRequest,
    WeeklyHintRequest,
)


def _clean_text(value: Any, limit: int = 4000) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


class WeeklyPracticeService:
    def __init__(
        self,
        db: Database,
        now: Optional[Clock] = None,
        ai: Optional[SuperMathAiPublicApi] = None,
        archive: Optional[LearningArchivePublicApi] = None,
    ) -> None:
        self._db = db
        self._now = now or system_clock
        self._ai = ai
        self._archive = archive

    def configure_ai(self, ai: SuperMathAiPublicApi, archive: LearningArchivePublicApi) -> None:
        self._ai = ai
        self._archive = archive

    def publish_weekly_question(self, teacher_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = QuestionCreateRequest(**payload)
        question = QuestionModel(
            id=None,
            teacher_id=teacher_id,
            title=request.title,
            content=request.content,
            image_urls=request.image_urls,
            max_score=Decimal(request.max_score),
            deadline=request.deadline,
            status="published",
        )
        with self._db.transaction() as conn:
            question_id = repo.insert_question(conn, question)
        return {"question_id": question_id}

    def get_current_question(self) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_current_active_question(conn, self._now())

    def submit_answer(self, student_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = AnswerSubmitRequest(**payload)
        now = self._now()
        with self._db.transaction() as conn:
            current = repo.get_current_active_question(conn, now)
            if not current or current["id"] != request.question_id:
                raise ValueError("当前题目不可提交")
            if now > current["deadline"]:
                raise ValueError("已超过截止时间")
            if repo.find_submission_by_student(conn, request.question_id, student_id):
                raise ValueError("本周已提交，不能重复提交")
            submission = SubmissionModel(
                id=None,
                question_id=request.question_id,
                student_id=student_id,
                answer_image_urls=request.image_urls,
                answer_text=request.answer_text,
                submit_time=now,
                score=None,
                teacher_comment=None,
                status="submitted",
            )
            submission_id = repo.insert_submission(conn, submission)
        return {"submission_id": submission_id}

    def fetch_student_result(self, question_id: int, student_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.find_submission_by_student(conn, question_id, student_id)

    def fetch_pending_submissions(self, question_id: int) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_submissions_by_question(conn, question_id, "submitted")

    def fetch_submission_detail(self, submission_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_submission_by_id(conn, submission_id)

    def grade_student_answer(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = GradeSubmitRequest(**payload)
        with self._db.transaction() as conn:
            target = repo.get_submission_with_question(conn, request.submission_id)
            if not target:
                raise ValueError("作答记录不存在")
            max_score = Decimal(target["max_score"])
            if request.score > max_score:
                raise ValueError("分数不能超过题目满分")
            current = repo.lock_submission_score(conn, request.submission_id)
            if not current:
                raise ValueError("作答记录不存在")
            previous_score = Decimal(current["score"] or 0)
            affected = repo.update_submission_grade(
                conn, request.submission_id, request.score, request.teacher_comment
            )
            if affected == 0:
                raise ValueError("批改更新失败")
            repo.apply_score_delta(conn, target["student_id"], request.score - previous_score)
        return {"submission_id": request.submission_id, "score": str(request.score)}

    def get_student_submission_stats(self, student_id: int) -> Dict[str, int]:
        with self._db.connection() as conn:
            return repo.get_student_submission_stats(conn, student_id)

    def get_weekly_graded_summary(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_weekly_graded_summary(conn)

    def get_total_score_map(self) -> Dict[int, Decimal]:
        with self._db.connection() as conn:
            rows = repo.get_score_totals(conn)
        return {int(row["user_id"]): Decimal(row["total_score"]) for row in rows}

    def get_question_by_id(self, question_id: int) -> Optional[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.get_question_by_id(conn, question_id)

    def _require_ai(self) -> SuperMathAiPublicApi:
        if self._ai is None:
            raise ApiError("AI 服务尚未装配", status_code=503, code=503)
        return self._ai

    def request_hint(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = WeeklyHintRequest(**payload)
        ai = self._require_ai()
        with self._db.connection() as conn:
            question = repo.get_question_by_id(conn, request.question_id)
        if not question or question.get("status") != "published":
            raise ValueError("题目不存在或暂不可用")
        if self._now() > question["deadline"]:
            raise ValueError("已超过截止时间，AI 提示仅在开放期提供")
        current_step = request.current_step.strip() or "学生尚未提交具体步骤，请先引导其识别已知条件与目标。"
        system_prompt = (
            "你是观微元 SuperMath AI 的周题精练引导助手。当前在作业截止前，只能提供题意澄清、"
            "概念提示、下一步追问或步骤自洽性反馈；严禁直接给出最终答案、完整数值结果或可直接照抄的完整解答链。"
            "若学生索要答案，改为给出一个可自行推进的问题。不要声称已形式化验证或已检索个人档案。"
            "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
            '{"title":"提示主题","hint":"引导性提示","next_question":"交给学生的下一步问题"}。'
        )
        user_prompt = (
            f"题目：{question['title']}\n题目正文：{question['content']}\n"
            f"学生当前步骤：{current_step}\n请给出不泄露最终答案的下一步引导。"
        )
        evidence = [{"type": "weekly_question", "id": int(question["id"]), "title": question["title"]}]
        result = ai.run_task(
            user_id,
            scene="weekly_practice",
            task_type="hint",
            source_type="weekly_question",
            source_id=int(question["id"]),
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=current_step,
        )
        data = _as_dict(result.get("data"))
        hint = _clean_text(data.get("hint"), 4000) or _clean_text(result.get("content"), 4000)
        return {
            "question_id": int(question["id"]),
            "title": _clean_text(data.get("title"), 128) or "SuperMath AI 提示",
            "hint": hint,
            "next_question": _clean_text(data.get("next_question"), 1000) or "你打算如何验证这一步？",
            "verification_status": "AI_GENERATED",
            "provider_source": result["provider_source"],
            "model": result["model"],
            "task_id": int(result["task_id"]),
            "evidence": evidence,
        }

    @staticmethod
    def _public_submission(row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            key: row.get(key)
            for key in (
                "id",
                "question_id",
                "student_id",
                "answer_image_urls",
                "answer_text",
                "submit_time",
                "score",
                "teacher_comment",
                "status",
            )
        }

    @staticmethod
    def _normalize_review(data: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
        summary = _clean_text(data.get("summary"), 2000) or "AI 已完成本次复盘，请结合教师反馈逐项核对。"
        steps: List[Dict[str, str]] = []
        for index, item in enumerate(_as_list(data.get("steps"))):
            if not isinstance(item, dict):
                continue
            assessment = _clean_text(item.get("assessment"), 16).lower()
            if assessment not in {"correct", "partial", "wrong", "unclear"}:
                assessment = "unclear"
            steps.append(
                {
                    "index": str(index + 1),
                    "step": _clean_text(item.get("step"), 500) or f"步骤 {index + 1}",
                    "assessment": assessment,
                    "comment": _clean_text(item.get("comment"), 1000),
                }
            )
        mistakes: List[Dict[str, str]] = []
        for item in _as_list(data.get("mistakes")):
            if not isinstance(item, dict):
                continue
            tag = _clean_text(item.get("tag"), 128)
            if not tag:
                continue
            confidence = _clean_text(item.get("confidence"), 16).lower()
            if confidence not in {"low", "medium", "high"}:
                confidence = "medium"
            mistakes.append(
                {
                    "tag": tag,
                    "knowledge_point": _clean_text(item.get("knowledge_point"), 128) or "待归类",
                    "detail": _clean_text(item.get("detail"), 1500),
                    "confidence": confidence,
                }
            )
        return {
            "summary": summary,
            "steps": steps,
            "mistakes": mistakes,
            "next_step": _clean_text(data.get("next_step"), 1500)
            or "对照教师评语重做关键步骤，并到交互研习完成一次再练。",
            "raw_fallback": "" if data else raw_content[:4000],
        }

    def _mistakes_for_submission(self, user_id: int, submission_id: int) -> List[Dict[str, Any]]:
        if self._archive is None:
            return []
        rows = self._archive.list_mistakes(user_id, limit=100)
        return [
            item
            for item in rows
            if item.get("source_scene") == "weekly_practice" and item.get("source_id") == submission_id
        ]

    def _review_payload(
        self,
        row: Dict[str, Any],
        review: Optional[Dict[str, Any]],
        task: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return {
            "submission_id": int(row["id"]),
            "question_id": int(row["question_id"]),
            "question_title": str(row.get("question_title") or ""),
            "submission": self._public_submission(row),
            "review": review,
            "task": task,
            "mistakes": self._mistakes_for_submission(int(row["student_id"]), int(row["id"])),
        }

    @staticmethod
    def _task_view(task: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not task:
            return None
        return {
            "id": int(task["id"]),
            "provider_source": task.get("provider_source") or "",
            "model": task.get("model") or "",
            "verification_status": task.get("verification_status") or "AI_GENERATED",
            "latency_ms": int(task.get("latency_ms") or 0),
            "evidence": task.get("evidence") or [],
            "created_at": task.get("created_at"),
        }

    def get_submission_review(self, user_id: int, submission_id: int) -> Dict[str, Any]:
        ai = self._require_ai()
        with self._db.connection() as conn:
            row = repo.get_student_submission_with_question(conn, submission_id, user_id)
        if not row:
            raise ValueError("作答记录不存在")
        task = ai.get_latest_task(user_id, "weekly_practice", "review", "weekly_submission", submission_id)
        review = (
            self._normalize_review(_as_dict(task.get("output_json")), task.get("output_text") or "")
            if task
            else None
        )
        return self._review_payload(row, review, self._task_view(task))

    def generate_submission_review(self, user_id: int, submission_id: int) -> Dict[str, Any]:
        ai = self._require_ai()
        with self._db.connection() as conn:
            row = repo.get_student_submission_with_question(conn, submission_id, user_id)
        if not row:
            raise ValueError("作答记录不存在")
        answer_text = (row.get("answer_text") or "").strip()
        if not answer_text:
            raise ValueError("本次作答仅含图片，当前未接入 OCR，无法分析具体步骤；请以教师批改反馈为准")
        knowledge_points: List[str] = []
        if self._archive is not None:
            knowledge_points = [str(item["name"]) for item in self._archive.list_knowledge_points()]
        if row.get("status") == "graded":
            teacher_context = f"教师评分 {row.get('score')} / {row.get('question_max_score')}；教师评语：{row.get('teacher_comment') or '无'}"
        else:
            teacher_context = "教师尚未批改；以下分析仅为 AI 候选复盘，不替代教师评分。"
        system_prompt = (
            "你是观微元 SuperMath AI 的周题复盘助手。学生已提交作答，请对照题目逐步骤诊断，"
            "说明做得好的地方、可能的错误或缺失条件，并归纳可复练的错因。"
            "只能依据给出的文字步骤，不得声称识别了未提供的图片或捏造学生没写的内容；"
            "所有判断都是 AI 候选分析，不是形式化证明或教师结论。"
            "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
            '{"summary":"整体反馈","steps":[{"step":"学生关键步骤","assessment":"correct|partial|wrong|unclear","comment":"依据与建议"}],'
            '"mistakes":[{"tag":"简短错因标签","knowledge_point":"知识点","detail":"错误说明","confidence":"low|medium|high"}],"next_step":"下一步行动"}。'
            "若没有明确错误，mistakes 返回空数组；不确定的判断用 unclear 或 low 置信度。"
        )
        kp_line = (
            "、".join(knowledge_points) if knowledge_points else "无预设词表，请使用简洁规范的知识点名称"
        )
        user_prompt = (
            f"题目：{row['question_title']}\n题目正文：{row['question_content']}\n"
            f"教师反馈：{teacher_context}\n可选知识点词表：{kp_line}\n"
            f"学生本次提交的文字步骤：\n{answer_text}\n"
            "请复盘这份已提交的作答。"
        )
        evidence = [
            {"type": "weekly_submission", "id": submission_id, "title": "本次文字作答"},
            {"type": "weekly_question", "id": int(row["question_id"]), "title": row["question_title"]},
        ]
        result = ai.run_task(
            user_id,
            scene="weekly_practice",
            task_type="review",
            source_type="weekly_submission",
            source_id=submission_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=evidence,
            request_excerpt=answer_text,
        )
        raw_data = _as_dict(result.get("data"))
        review = self._normalize_review(raw_data, result.get("content") or "")
        if self._archive is not None and review["mistakes"]:
            self._archive.save_mistakes(
                user_id,
                source_scene="weekly_practice",
                source_type="weekly_submission",
                source_id=submission_id,
                ai_task_id=int(result["task_id"]),
                title=f"周题复盘：{row['question_title']}",
                question_snapshot=f"{row['question_title']}\n{row['question_content']}",
                student_step=answer_text,
                items=review["mistakes"],
            )
        task = {
            "id": int(result["task_id"]),
            "provider_source": result["provider_source"],
            "model": result["model"],
            "verification_status": "AI_GENERATED",
            "latency_ms": int(result["latency_ms"]),
            "evidence": evidence,
            "created_at": None,
        }
        return self._review_payload(row, review, task)
