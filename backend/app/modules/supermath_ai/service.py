from typing import Any, Dict


class SuperMathAiService:
    """SuperMath AI 业务接口骨架。

    当前仅定义接口与模块边界；任务路由、LLM/OCR/RAG/Lean 调用、验证状态与学习记忆等
    具体实现按 product/modules/supermath-ai.md 分阶段落地。
    """

    def create_task(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("SuperMath AI 任务能力尚未实现")

    def get_task(self, user_id: int, task_id: int) -> Dict[str, Any]:
        raise NotImplementedError("SuperMath AI 任务能力尚未实现")
