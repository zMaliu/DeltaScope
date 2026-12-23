from typing import Any, Dict, List

from app.core.database import Database
from app.modules.knowledge_commons import repository as repo
from app.modules.learning_archive.public import LearningArchivePublicApi

CHANNELS: List[Dict[str, str]] = [
    {"name": "提问答疑区", "value": "qa", "desc": "发布课程难题、证明卡点和作业思路。"},
    {"name": "学习打卡区", "value": "checkin", "desc": "记录每日学习进度，形成可见学习轨迹。"},
    {"name": "经验分享区", "value": "share", "desc": "沉淀笔记、复习提纲、真题解析和优秀解法。"},
    {"name": "师生指导区", "value": "mentor", "desc": "教师、助教和高年级同学参与专题指导。"},
]
CHANNEL_VALUES = tuple(item["value"] for item in CHANNELS)


class KnowledgeCommonsService:
    def __init__(self, db: Database, learning_archive: LearningArchivePublicApi) -> None:
        self._db = db
        self._learning_archive = learning_archive

    def fetch_forum_home(self, channel: str = "") -> Dict[str, Any]:
        channels = [dict(item) for item in CHANNELS]
        with self._db.connection() as conn:
            posts: List[Dict[str, Any]] = repo.list_forum_posts(conn, channel=channel, limit=20)
        return {"channels": channels, "posts": posts}

    def fetch_forum_post(self, post_id: int) -> Dict[str, Any]:
        with self._db.connection() as conn:
            post = repo.get_forum_post(conn, post_id)
        if not post:
            raise ValueError("帖子不存在或已下架")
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
