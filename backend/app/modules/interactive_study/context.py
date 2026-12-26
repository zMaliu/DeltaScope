from typing import Any, Dict, List, Optional, Tuple

from app.modules.knowledge_commons.public import KnowledgeCommonsPublicApi
from app.modules.learning_archive.public import LearningArchivePublicApi


def _clip(value: Any, limit: int) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def evidence_mistake(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "personal_mistake",
        "id": int(item["id"]),
        "title": item["error_tag"],
        "error_tag": item["error_tag"],
        "knowledge_point": item.get("knowledge_point") or "",
        "knowledge_point_id": item.get("knowledge_point_id"),
        "occurrence_count": int(item.get("occurrence_count") or 1),
        "confirmation_status": item.get("confirmation_status") or "pending",
        "confidence": item.get("confidence") or "medium",
        "snippet": _clip(item.get("error_detail"), 240),
    }


def gather_context(
    user_id: int,
    node: Dict[str, Any],
    question: Optional[Dict[str, Any]],
    archive: Optional[LearningArchivePublicApi],
    knowledge: Optional[KnowledgeCommonsPublicApi],
) -> Tuple[List[Dict[str, Any]], str]:
    """Assemble real retrieval evidence for a study turn via public module APIs."""
    mistakes: List[Dict[str, Any]] = []
    cards: List[Dict[str, Any]] = []
    if archive is not None:
        mistakes = archive.retrieve_mistakes(user_id, int(node["id"]), str(node.get("name") or ""), limit=6)
    if knowledge is not None:
        cards = knowledge.search_published_cards(str(node.get("name") or ""), 3)
        if not cards and node.get("course"):
            cards = knowledge.search_published_cards(str(node["course"]), 3)
    evidence: List[Dict[str, Any]] = [evidence_mistake(item) for item in mistakes]
    for card in cards:
        evidence.append(
            {
                "type": "knowledge_card",
                "id": int(card["id"]),
                "title": card["title"],
                "knowledge_point": card.get("knowledge_point") or "",
                "version": int(card.get("version") or 1),
                "reason": "作者已确认的公共知识卡",
            }
        )
    if question:
        evidence.append({"type": "weekly_question", "id": int(question["id"]), "title": question["title"]})
    lines: List[str] = []
    if mistakes:
        lines.append("个人错题库真实检索结果（仅当前学生本人；pending/low 只能作不确定线索）：")
        for item in mistakes:
            lines.append(
                f"- 错题#{item['id']}｜错因：{item['error_tag']}｜知识点：{item.get('knowledge_point') or '待归类'}"
                f"｜出现 {int(item.get('occurrence_count') or 1)} 次｜{item.get('confirmation_status') or 'pending'}"
                f"｜模型置信度 {item.get('confidence') or 'medium'}｜说明：{_clip(item.get('error_detail'), 300)}"
            )
    else:
        lines.append("个人错题库：未检索到与当前知识点匹配的记录。")
    if cards:
        lines.append("已发布且作者确认的公共知识卡（仅作参考，不是形式化证明）：")
        for card in cards:
            lines.append(
                f"- 知识卡#{card['id']}《{card['title']}》｜知识点：{card.get('knowledge_point') or '未标注'}"
                f"｜摘要：{_clip(card.get('summary'), 300)}"
            )
    else:
        lines.append("已发布公共知识卡：无可引用的匹配记录。")
    if question:
        lines.append(
            f"关联周题#{question['id']}《{question['title']}》：{_clip(question.get('content'), 1500)}"
        )
    return evidence, "\n".join(lines)
