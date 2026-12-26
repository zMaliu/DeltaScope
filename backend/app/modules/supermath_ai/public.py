from typing import Any, Dict, List, Optional, Protocol


class SuperMathAiPublicApi(Protocol):
    """Typed AI task boundary consumed by business modules and read models."""

    def get_provider_status(self, user_id: int) -> Dict[str, Any]: ...

    def weekly_hint(
        self,
        user_id: int,
        *,
        question_id: int,
        question_title: str,
        question_content: str,
        current_step: str,
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]: ...

    def get_latest_weekly_review(self, user_id: int, submission_id: int) -> Optional[Dict[str, Any]]: ...

    def generate_weekly_review(
        self,
        user_id: int,
        *,
        submission_id: int,
        question_title: str,
        question_content: str,
        answer_text: str,
        knowledge_points: List[str],
        graded: bool,
        score: Optional[str] = None,
        max_score: Optional[str] = None,
        teacher_comment: Optional[str] = None,
        evidence: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]: ...

    def organize_knowledge_card(
        self,
        user_id: int,
        *,
        post_id: int,
        post: Dict[str, Any],
        replies: List[Dict[str, Any]],
        knowledge_points: List[str],
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]: ...

    def run_study_turn(
        self,
        user_id: int,
        *,
        session_id: int,
        mode: str,
        topic: str,
        course: str,
        phase: str,
        attempts: int,
        allowed_hint: int,
        solution_allowed: bool,
        evidence: List[Dict[str, Any]],
        evidence_text: str,
        node_name: str = "",
        node_description: str = "",
        focus: str = "",
        target_phase: str = "",
    ) -> Dict[str, Any]: ...

    def summarize_study_session(
        self,
        user_id: int,
        *,
        session_id: int,
        topic: str,
        attempts: int,
        evidence: List[Dict[str, Any]],
        evidence_text: str,
        transcript: str,
    ) -> Dict[str, Any]: ...
