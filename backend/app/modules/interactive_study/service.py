from typing import Any, Dict


class InteractiveStudyService:
    """交互研习业务接口骨架。

    当前仅定义会话/步骤/结束接口与模块边界；三阶段引导、RAG、Lean 局部检查、
    学习档案回写等具体实现按 product/modules/interactive-study.md 分阶段落地。
    """

    def create_session(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("交互研习会话能力尚未实现")

    def get_session(self, user_id: int, session_id: int) -> Dict[str, Any]:
        raise NotImplementedError("交互研习会话能力尚未实现")

    def submit_step(self, user_id: int, session_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("交互研习步骤能力尚未实现")

    def finish_session(self, user_id: int, session_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("交互研习结束能力尚未实现")
