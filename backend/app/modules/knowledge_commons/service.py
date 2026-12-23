from typing import Any, Dict, List, Optional

from app.core.database import Database
from app.core.errors import ApiError, AuthorizationError
from app.modules.knowledge_commons import repository as repo
from app.modules.knowledge_commons.schemas import CardUpdateRequest
from app.modules.learning_archive.public import LearningArchivePublicApi
from app.modules.supermath_ai.public import SuperMathAiPublicApi

CHANNELS: List[Dict[str, str]] = [
    {"name": "提问答疑区", "value": "qa", "desc": "发布课程难题、证明卡点和作业思路。"},
    {"name": "学习打卡区", "value": "checkin", "desc": "记录每日学习进度，形成可见学习轨迹。"},
    {"name": "经验分享区", "value": "share", "desc": "沉淀笔记、复习提纲、真题解析和优秀解法。"},
    {"name": "师生指导区", "value": "mentor", "desc": "教师、助教和高年级同学参与专题指导。"},
]
CHANNEL_VALUES = tuple(item["value"] for item in CHANNELS)


def _text(value: Any, limit: int = 4000) -> str:
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:limit]


def _string_list(value: Any, limit: int = 12) -> List[str]:
    if not isinstance(value, list):
        return []
    cleaned: List[str] = []
    for item in value:
        text = _text(item, 64)
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= limit:
            break
    return cleaned


def _as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


class KnowledgeCommonsService:
    def __init__(
        self,
        db: Database,
        learning_archive: LearningArchivePublicApi,
        ai: Optional[SuperMathAiPublicApi] = None,
    ) -> None:
        self._db = db
        self._learning_archive = learning_archive
        self._ai = ai

    def fetch_forum_home(self, channel: str = "") -> Dict[str, Any]:
        channels = [dict(item) for item in CHANNELS]
        with self._db.connection() as conn:
            posts: List[Dict[str, Any]] = repo.list_forum_posts(conn, channel=channel, limit=20)
        for post in posts:
            if not post.get("author_name"):
                post["author_name"] = f"同学 #{post['author_id']}" if post.get("author_id") else "观微元示例"
        return {"channels": channels, "posts": posts}

    def fetch_forum_post(self, post_id: int, viewer_id: Optional[int] = None) -> Dict[str, Any]:
        with self._db.connection() as conn:
            post = repo.get_forum_post(conn, post_id)
            if not post:
                raise ValueError("帖子不存在或已下架")
            replies = repo.list_replies(conn, post_id)
            card = repo.get_card_by_source(conn, post_id)
        if not post.get("author_name"):
            post["author_name"] = f"同学 #{post['author_id']}" if post.get("author_id") else "观微元示例"
        for reply in replies:
            if not reply.get("author_name"):
                reply["author_name"] = f"同学 #{reply['author_id']}"
        post["replies"] = replies
        post["knowledge_card"] = None
        if card and (
            card["status"] == "published"
            or (viewer_id is not None and int(card["author_id"]) == int(viewer_id))
        ):
            post["knowledge_card"] = {
                "id": card["id"],
                "title": card["title"],
                "status": card["status"],
                "version": card["version"],
                "verification_status": card["verification_status"],
                "updated_at": card["updated_at"],
            }
        return post

    def publish_forum_post(self, user_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        title = (payload.get("title") or "").strip()
        content = (payload.get("content") or "").strip()
        channel = (payload.get("channel") or "qa").strip()
        course = (payload.get("course") or "").strip()
        if channel not in CHANNEL_VALUES:
            raise ValueError("论坛分区不合法")
        if len(title) < 4:
            raise ValueError("标题至少 4 个字")
        if len(content) < 4:
            raise ValueError("内容至少 4 个字")
        with self._db.transaction() as conn:
            post_id = repo.create_forum_post(
                conn,
                user_id,
                {
                    "title": title[:128],
                    "content": content,
                    "channel": channel,
                    "course": course[:64],
                },
            )
            self._learning_archive.record_activity(user_id, "forum_post", "forum_post", post_id, conn=conn)
        return {"post_id": post_id}

    def add_reply(self, user_id: int, post_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        content = " ".join(str(payload.get("content") or "").split())
        if not content:
            raise ValueError("回复内容不能为空")
        if len(content) > 2000:
            raise ValueError("回复最多 2000 字")
        with self._db.transaction() as conn:
            post = repo.get_forum_post(conn, post_id)
            if not post:
                raise ValueError("帖子不存在或已下架")
            reply_id = repo.create_reply(conn, post_id, user_id, content)
            self._learning_archive.record_activity(user_id, "forum_reply", "forum_reply", reply_id, conn=conn)
        return {"reply_id": reply_id}

    def _require_ai(self) -> SuperMathAiPublicApi:
        if self._ai is None:
            raise ApiError("AI 服务尚未装配", status_code=503, code=503)
        return self._ai

    @staticmethod
    def _fields_from_ai(data: Dict[str, Any], post: Dict[str, Any], raw_content: str) -> Dict[str, Any]:
        content = _text(data.get("content"), 20000) or raw_content.strip()[:20000]
        if not content:
            content = post["content"]
        title = _text(data.get("title"), 128) or post["title"][:128]
        if len(title) < 4:
            title = (title + " · 知识卡")[:128]
        summary = _text(data.get("summary"), 500) or content.replace("\n", " ")[:160]
        knowledge_point = _text(data.get("knowledge_point"), 128) or "待归类"
        course = _text(data.get("course"), 64) or str(post.get("course") or "")[:64]
        return {
            "title": title,
            "summary": summary,
            "content": content[:20000],
            "course": course,
            "knowledge_point": knowledge_point,
            "tags": _string_list(data.get("tags"), 10),
        }

    def _decorate(self, card: Dict[str, Any], viewer_id: Optional[int]) -> Dict[str, Any]:
        with self._db.connection() as conn:
            related_posts = repo.get_posts_by_ids(conn, card.get("related_post_ids") or [])
        card["related_posts"] = related_posts
        if not card.get("author_name"):
            card["author_name"] = f"同学 #{card['author_id']}"
        card["is_owner"] = viewer_id is not None and int(card["author_id"]) == int(viewer_id)
        return card

    def _get_owned(self, conn: Any, user_id: int, card_id: int) -> Dict[str, Any]:
        card = repo.get_card(conn, card_id)
        if not card:
            raise ValueError("知识卡不存在")
        if int(card["author_id"]) != int(user_id):
            raise AuthorizationError("仅原作者可以编辑或确认知识卡")
        return card

    def organize_post(self, user_id: int, post_id: int) -> Dict[str, Any]:
        ai = self._require_ai()
        with self._db.connection() as conn:
            post = repo.get_forum_post(conn, post_id)
            if not post:
                raise ValueError("帖子不存在或已下架")
            if not post.get("author_id") or int(post["author_id"]) != int(user_id):
                raise AuthorizationError("仅原作者可以将讨论整理为知识卡")
            replies = repo.list_replies(conn, post_id)
            existing = repo.get_card_by_source(conn, post_id)
        if existing and existing["status"] == "published":
            raise ValueError("该讨论已发布知识卡，请先退回或直接修订已发布版本")
        source_refs: List[Dict[str, Any]] = [
            {
                "type": "forum_post",
                "id": int(post["id"]),
                "author_id": int(post["author_id"]),
                "author_name": post.get("author_name") or f"同学 #{post['author_id']}",
            }
        ]
        for reply in replies:
            source_refs.append(
                {
                    "type": "forum_reply",
                    "id": int(reply["id"]),
                    "author_id": int(reply["author_id"]),
                    "author_name": reply.get("author_name") or f"同学 #{reply['author_id']}",
                }
            )
        knowledge_points = [str(node["name"]) for node in self._learning_archive.list_knowledge_points()]
        reply_lines = (
            "\n".join(f"回复#{item['id']}：{item['content']}" for item in replies)
            or "暂无回复，仅基于原帖整理。"
        )
        system_prompt = (
            "你是观微元 SuperMath AI 的智库共研整理助手。把学生讨论整理为可复用但尚未确认的知识卡草稿。"
            "只能提炼给定帖子与回复中的内容，不编造推导或补充未出现的结论；区分共识与未解决的分歧。"
            "卡片正文使用清晰的小标题或步骤，保留前提条件和易错点。内容无论多正确都只是 AI 整理，"
            "不得声称经过 Lean 形式化验证、教师审核或作者确认。"
            "只输出一个合法 JSON 对象，不要使用 Markdown 代码块，字段为："
            '{"title":"4到128字标题","summary":"一句话摘要","content":"结构化正文","knowledge_point":"主要知识点",'
            '"course":"课程","tags":["标签"],"keywords":["用于检索相似帖的关键词"]}。'
        )
        user_prompt = (
            f"帖子#{post['id']}｜标题：{post['title']}｜频道：{post['channel']}｜课程：{post['course'] or '未填写'}\n"
            f"原帖正文：\n{post['content']}\n\n讨论回复：\n{reply_lines}\n\n"
            f"知识点词表：{'、'.join(knowledge_points) or '无'}\n请整理为知识卡草稿。"
        )
        result = ai.run_task(
            user_id,
            scene="knowledge_commons",
            task_type="organize",
            source_type="forum_post",
            source_id=post_id,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expects_json=True,
            evidence=source_refs,
            request_excerpt=post["title"],
        )
        raw_data = _as_dict(result.get("data"))
        fields = self._fields_from_ai(raw_data, post, result.get("content") or "")
        keywords = _string_list(raw_data.get("keywords"), 8)
        search_terms = keywords + [fields["knowledge_point"], post.get("course") or ""]
        with self._db.connection() as conn:
            related = repo.search_related_posts(conn, search_terms, post_id, 4)
        fields["related_post_ids"] = [int(item["id"]) for item in related]
        fields["source_refs"] = source_refs
        fields["source_post_id"] = post_id
        fields["ai_task_id"] = int(result["task_id"])
        with self._db.transaction() as conn:
            current = repo.get_card_by_source(conn, post_id)
            if current and current["status"] == "published":
                raise ValueError("该讨论已发布知识卡，请先退回或直接修订已发布版本")
            if current:
                version = int(current["version"]) + 1
                repo.update_card_draft(conn, int(current["id"]), fields, version, int(result["task_id"]))
                card_id = int(current["id"])
            else:
                version = 1
                card_id = repo.create_card(conn, user_id, fields)
            repo.insert_card_revision(conn, card_id, version, fields, "ai_draft", user_id)
        return self.fetch_card(user_id, card_id)

    def fetch_card(self, viewer_id: int, card_id: int) -> Dict[str, Any]:
        with self._db.connection() as conn:
            card = repo.get_card(conn, card_id)
            if not card:
                raise ValueError("知识卡不存在")
            if card["status"] != "published" and int(card["author_id"]) != int(viewer_id):
                raise ValueError("知识卡不存在或尚未发布")
            revisions = repo.list_card_revisions(conn, card_id)
        card = self._decorate(card, viewer_id)
        card["revisions"] = revisions
        return card

    def list_cards(
        self, user_id: int, scope: str = "public", keyword: str = "", course: str = ""
    ) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            if scope == "mine":
                cards = repo.list_my_cards(conn, user_id)
            else:
                cards = repo.list_public_cards(conn, keyword=keyword.strip(), course=course.strip(), limit=30)
        return [self._decorate(card, user_id) for card in cards if card]

    def update_card(self, user_id: int, card_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = CardUpdateRequest(**payload)
        fields = {
            "title": request.title,
            "summary": request.summary,
            "content": request.content,
            "course": request.course,
            "knowledge_point": request.knowledge_point,
            "tags": _string_list(request.tags, 12),
        }
        if len(fields["title"]) < 4:
            raise ValueError("知识卡标题至少 4 个字")
        if len(fields["content"]) < 4:
            raise ValueError("知识卡正文至少 4 个字")
        with self._db.transaction() as conn:
            card = self._get_owned(conn, user_id, card_id)
            version = int(card["version"]) + 1
            published = card["status"] == "published"
            status = "published" if published else "draft"
            verification = "AUTHOR_CONFIRMED" if published else "AI_GENERATED"
            repo.update_card_fields(conn, card_id, fields, version, status, verification)
            repo.insert_card_revision(conn, card_id, version, fields, "author_edit", user_id)
        return self.fetch_card(user_id, card_id)

    def confirm_card(self, user_id: int, card_id: int) -> Dict[str, Any]:
        with self._db.transaction() as conn:
            card = self._get_owned(conn, user_id, card_id)
            if card["status"] != "published":
                fields = {
                    "title": card["title"],
                    "summary": card["summary"],
                    "content": card["content"],
                    "course": card["course"],
                    "knowledge_point": card["knowledge_point"],
                    "tags": card["tags"],
                }
                version = int(card["version"]) + 1
                repo.update_card_fields(conn, card_id, fields, version, "published", "AUTHOR_CONFIRMED")
                repo.insert_card_revision(conn, card_id, version, fields, "author_confirm", user_id)
        return self.fetch_card(user_id, card_id)

    def reject_card(self, user_id: int, card_id: int) -> Dict[str, Any]:
        with self._db.transaction() as conn:
            card = self._get_owned(conn, user_id, card_id)
            if card["status"] != "rejected":
                fields = {
                    "title": card["title"],
                    "summary": card["summary"],
                    "content": card["content"],
                    "course": card["course"],
                    "knowledge_point": card["knowledge_point"],
                    "tags": card["tags"],
                }
                version = int(card["version"]) + 1
                repo.update_card_fields(conn, card_id, fields, version, "rejected", "AI_GENERATED")
                repo.insert_card_revision(conn, card_id, version, fields, "author_reject", user_id)
        return self.fetch_card(user_id, card_id)

    def search_published_cards(self, query: str = "", limit: int = 3) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.search_published_cards(conn, query=query, limit=limit)
