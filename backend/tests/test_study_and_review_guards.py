from contextlib import contextmanager

import pytest
from app.modules.interactive_study import policy
from app.modules.interactive_study import repository as study_repo
from app.modules.interactive_study.service import InteractiveStudyService
from app.modules.weekly_practice import repository as weekly_repo
from app.modules.weekly_practice.service import WeeklyPracticeService


class FakeDb:
    def __init__(self):
        self.conn = object()

    @contextmanager
    def connection(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


class FakeContent:
    def get_knowledge_node(self, knowledge_point_id):
        return {
            "id": knowledge_point_id,
            "name": "积分领地",
            "description": "二重积分换元",
            "course": "微积分",
        }


class RecordingAi:
    def __init__(self, turn_result=None, summary_result=None):
        self.calls = []
        self.turn_result = turn_result
        self.summary_result = summary_result

    def run_study_turn(self, user_id, **kwargs):
        self.calls.append(("turn", user_id, kwargs))
        return self.turn_result

    def summarize_study_session(self, user_id, **kwargs):
        self.calls.append(("summary", user_id, kwargs))
        return self.summary_result


def _session(phase="understand", status="active"):
    return {
        "id": 12,
        "user_id": 7,
        "knowledge_point_id": 3,
        "question_id": None,
        "topic": "积分领地",
        "course": "微积分",
        "phase": phase,
        "status": status,
        "summary": None,
        "recommendations": [],
    }


def _patch_study(monkeypatch, session, steps):
    captured = {"inserted": [], "phases": [], "finished": []}
    monkeypatch.setattr(study_repo, "get_session", lambda conn, sid, uid=None: dict(session))
    monkeypatch.setattr(study_repo, "list_steps", lambda conn, sid: list(steps))
    monkeypatch.setattr(study_repo, "get_last_student_content", lambda conn, sid: "")
    monkeypatch.setattr(
        study_repo,
        "count_attempts",
        lambda conn, sid: sum(1 for s in steps if s.get("role") == "student" and s.get("kind") == "attempt"),
    )

    def fake_insert(conn, *args, **kwargs):
        captured["inserted"].append((args, kwargs))
        return 1

    def fake_phase(conn, sid, phase):
        captured["phases"].append((sid, phase))

    def fake_finish(conn, sid, status, summary, recommendations):
        captured["finished"].append((sid, status, summary, recommendations))

    monkeypatch.setattr(study_repo, "insert_step", fake_insert)
    monkeypatch.setattr(study_repo, "update_session_phase", fake_phase)
    monkeypatch.setattr(study_repo, "finish_session", fake_finish)
    return captured


def test_policy_requires_an_attempt_per_advance_and_before_finish():
    assert policy.advance_block_reason([]) != ""
    step_attempt = {"role": "student", "kind": "attempt"}
    step_advance = {"role": "student", "kind": "advance"}
    ai_step = {"role": "ai", "kind": "feedback"}
    assert policy.advance_block_reason([step_attempt]) == ""
    assert policy.advance_block_reason([ai_step, step_attempt, ai_step]) == ""
    assert policy.advance_block_reason([step_attempt, step_advance]) != ""
    assert policy.advance_block_reason([step_attempt, step_advance, step_attempt]) == ""
    assert policy.finish_block_reason([step_attempt, step_advance]) != ""
    assert policy.finish_block_reason([step_attempt, step_advance, step_attempt]) == ""


def test_policy_only_honors_phase_moves_when_verdict_is_correct():
    assert policy.phase_after_attempt("understand", "advance", "partial") == ("understand", "continue", False)
    assert policy.phase_after_attempt("solve", "finish", "incorrect") == ("solve", "continue", False)
    assert policy.phase_after_attempt("understand", "advance", "correct") == ("solve", "advance", True)
    assert policy.phase_after_attempt("solve", "advance", "correct") == ("verify", "advance", True)
    assert policy.phase_after_attempt("verify", "finish", "correct") == ("verify", "finish", False)
    assert policy.phase_after_attempt("verify", "advance", "correct") == ("verify", "continue", False)


def test_study_advance_is_blocked_without_a_fresh_attempt(monkeypatch):
    session = _session("understand")
    captured = _patch_study(monkeypatch, session, steps=[])
    ai = RecordingAi()
    service = InteractiveStudyService(FakeDb(), ai=ai, content=FakeContent())
    with pytest.raises(ValueError, match="请先提交一次当前阶段的作答"):
        service.submit_step(7, 12, {"action": "advance"})
    assert ai.calls == [] and captured["inserted"] == [] and captured["phases"] == []

    steps = [{"role": "student", "kind": "attempt"}, {"role": "student", "kind": "advance"}]
    session["phase"] = "solve"
    captured = _patch_study(monkeypatch, session, steps=steps)
    with pytest.raises(ValueError, match="请先提交一次当前阶段的作答"):
        service.submit_step(7, 12, {"action": "advance"})
    assert ai.calls == []


def test_study_advance_with_attempt_transitions_and_merges_tool_evidence(monkeypatch):
    session = _session("understand")
    steps = [{"role": "student", "kind": "attempt"}]
    captured = _patch_study(monkeypatch, session, steps=steps)
    ai = RecordingAi(
        turn_result={
            "result": {
                "message": "好的，进入尝试求解。",
                "verdict": "",
                "next_action": "continue",
                "hint_level": 0,
            },
            "task_id": 501,
            "provider_source": "official",
            "model": "deepseek-chat",
            "latency_ms": 20,
            "evidence": [{"type": "knowledge_card", "id": 4, "title": "极坐标换元"}],
        }
    )
    service = InteractiveStudyService(FakeDb(), ai=ai, content=FakeContent())
    result = service.submit_step(7, 12, {"action": "advance", "content": "我理解了"})
    assert result["phase"] == "solve" and result["next_action"] == "continue"
    assert captured["phases"] == [(12, "solve")]
    assert captured["inserted"][0][0][2:4] == ("student", "advance")
    assert captured["inserted"][1][0][2:5] == ("ai", "transition", "好的，进入尝试求解。")
    assert result["evidence"] == [{"type": "knowledge_card", "id": 4, "title": "极坐标换元"}]


def test_study_attempt_advance_is_ignored_when_model_verdict_is_not_correct(monkeypatch):
    session = _session("solve")
    captured = {"inserted": [], "phases": [], "finished": []}
    steps = [{"role": "student", "kind": "attempt"}]
    monkeypatch.setattr(study_repo, "get_session", lambda conn, sid, uid=None: dict(session))
    monkeypatch.setattr(study_repo, "list_steps", lambda conn, sid: list(steps))
    monkeypatch.setattr(study_repo, "get_last_student_content", lambda conn, sid: "")
    monkeypatch.setattr(study_repo, "count_attempts", lambda conn, sid: 1)
    monkeypatch.setattr(
        study_repo,
        "insert_step",
        lambda conn, *args, **kwargs: captured["inserted"].append((args, kwargs)) or 1,
    )
    monkeypatch.setattr(
        study_repo, "update_session_phase", lambda conn, sid, phase: captured["phases"].append(phase)
    )
    turn = {
        "message": "还差一点，再检查符号。",
        "verdict": "partial",
        "next_action": "advance",
        "hint_level": 0,
        "mistake_tag": "符号错误",
        "mistake_detail": "漏了负号",
        "knowledge_point": "积分",
        "confidence": "medium",
    }
    ai = RecordingAi(
        turn_result={
            "result": turn,
            "task_id": 502,
            "provider_source": "official",
            "model": "m",
            "latency_ms": 5,
            "evidence": [],
        }
    )
    service = InteractiveStudyService(FakeDb(), ai=ai, content=FakeContent())
    result = service.submit_step(7, 12, {"action": "attempt", "content": "我算到这一步"})
    assert result["phase"] == "solve" and result["next_action"] == "continue"
    assert captured["phases"] == []


def test_finish_requires_an_attempt_after_the_last_advance(monkeypatch):
    session = _session("verify")
    steps = [
        {"role": "student", "kind": "attempt", "content": "第一次作答"},
        {"role": "student", "kind": "advance", "content": "我理解了"},
    ]
    _patch_study(monkeypatch, session, steps=steps)
    ai = RecordingAi()
    service = InteractiveStudyService(FakeDb(), ai=ai, content=FakeContent())
    with pytest.raises(ValueError, match="请先完成一次验证阶段的作答"):
        service.finish_session(7, 12, {"confirm": True})
    assert ai.calls == []

    steps.append({"role": "student", "kind": "attempt", "content": "最终验证作答"})
    captured = _patch_study(monkeypatch, session, steps=steps)
    ai = RecordingAi(
        summary_result={
            "result": {
                "summary": "本次研习已完成验证。",
                "strengths": ["能独立换元"],
                "focus": [],
                "next_steps": ["再练一道"],
            },
            "task_id": 503,
            "provider_source": "official",
            "model": "deepseek-chat",
            "latency_ms": 30,
            "evidence": [{"type": "knowledge_card", "id": 4, "title": "极坐标换元"}],
        }
    )
    service = InteractiveStudyService(FakeDb(), ai=ai, content=FakeContent())
    result = service.finish_session(7, 12, {"confirm": True})
    assert result["status"] == "completed" and result["task_id"] == 503
    assert result["evidence"] == [{"type": "knowledge_card", "id": 4, "title": "极坐标换元"}]
    assert captured["finished"][0][1] == "completed"
    assert captured["inserted"][0][0][2:4] == ("ai", "summary")


class FakeExistingReviewAi:
    def __init__(self, latest):
        self.latest = latest
        self.generate_calls = 0

    def get_latest_weekly_review(self, user_id, submission_id):
        return self.latest

    def generate_weekly_review(self, *args, **kwargs):  # pragma: no cover
        self.generate_calls += 1
        raise AssertionError("an existing review must be reused, not regenerated")


class FakeArchive:
    def __init__(self):
        self.saved = []

    def save_mistakes(self, *args, **kwargs):  # pragma: no cover
        self.saved.append((args, kwargs))

    def list_mistakes(self, user_id, limit=50):
        return [
            {
                "id": 40,
                "error_tag": "漏乘 r",
                "occurrence_count": 1,
                "source_scene": "weekly_practice",
                "source_id": 81,
            }
        ]


def test_weekly_review_post_is_idempotent_and_does_not_inflate_mistakes(monkeypatch):
    row = {
        "id": 81,
        "question_id": 5,
        "student_id": 7,
        "answer_image_urls": [],
        "answer_text": "面积元素写成 dr dθ",
        "submit_time": None,
        "score": None,
        "teacher_comment": None,
        "status": "submitted",
        "question_title": "极坐标",
    }
    monkeypatch.setattr(weekly_repo, "get_student_submission_with_question", lambda conn, sid, uid: dict(row))
    latest = {
        "review": {
            "summary": "已存在的复盘",
            "steps": [],
            "mistakes": [],
            "next_step": "复练",
            "raw_fallback": "",
        },
        "task": {
            "id": 501,
            "provider_source": "official",
            "model": "m",
            "verification_status": "AI_GENERATED",
            "latency_ms": 12,
            "evidence": [],
            "created_at": None,
        },
    }
    ai = FakeExistingReviewAi(latest)
    archive = FakeArchive()
    service = WeeklyPracticeService(FakeDb(), ai=ai, archive=archive)
    first = service.generate_submission_review(7, 81)
    second = service.generate_submission_review(7, 81)
    assert first == second
    assert first["review"]["summary"] == "已存在的复盘" and first["task"]["id"] == 501
    assert len(first["mistakes"]) == 1 and first["mistakes"][0]["occurrence_count"] == 1
    assert ai.generate_calls == 0 and archive.saved == []
