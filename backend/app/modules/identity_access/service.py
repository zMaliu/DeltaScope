import hmac
from typing import Any, Dict, List

from pymysql.err import IntegrityError

from app.core.config import Settings
from app.core.database import Database
from app.core.errors import ConflictError
from app.core.security.passwords import hash_password, verify_password
from app.core.security.tokens import TokenService
from app.modules.identity_access import repository as repo


def _normalize_phone(phone: str) -> str:
    return "".join(ch for ch in phone if ch.isdigit())


class IdentityAccessService:
    def __init__(self, db: Database, tokens: TokenService, settings: Settings) -> None:
        self._db = db
        self._tokens = tokens
        self._settings = settings

    def _build_login_result(self, user_id: int, phone: str, nickname: str, role: str) -> Dict[str, Any]:
        token = self._tokens.create_token({"user_id": user_id, "role": role, "phone": phone})
        return {
            "user_id": user_id,
            "phone": phone,
            "nickname": nickname,
            "role": role,
            "token": token,
        }

    def register_user(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raw_phone = payload.get("phone") or payload.get("account") or ""
        password = payload.get("password") or ""
        role = payload.get("role") or "student"
        if not isinstance(raw_phone, str) or not isinstance(password, str):
            raise ValueError("手机号和密码格式无效")
        if not isinstance(role, str) or role != "student":
            raise ValueError("目标角色不合法")
        phone = _normalize_phone(raw_phone.strip())
        if not phone or len(phone) != 11:
            raise ValueError("请输入11位手机号")
        if len(password) < 8:
            raise ValueError("密码至少需要 8 个字符")

        with self._db.connection() as conn:
            if repo.find_user_by_account(conn, phone):
                raise ConflictError("手机号已注册")

        try:
            with self._db.transaction() as conn:
                user_id = repo.create_user(conn, phone, hash_password(password), "未设置昵称", "student")
        except IntegrityError as exc:
            raise ConflictError("手机号已注册") from exc
        return self._build_login_result(user_id, phone, "未设置昵称", "student")

    def login_user(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raw_account = payload.get("phone") or payload.get("account") or ""
        password = payload.get("password") or ""
        expected_role = payload.get("role") or ""
        if not isinstance(raw_account, str) or not isinstance(password, str):
            raise ValueError("手机号或密码格式无效")
        if not isinstance(expected_role, str):
            raise ValueError("用户身份无效")
        raw_account = raw_account.strip()
        account = _normalize_phone(raw_account) if payload.get("phone") else raw_account
        if not account or not password:
            raise ValueError("手机号和密码不能为空")

        with self._db.connection() as conn:
            user = repo.find_user_by_account(conn, account)
        if not user:
            raise ValueError("手机号或密码错误")
        if not verify_password(password, user.get("password_hash", "")):
            raise ValueError("手机号或密码错误")
        if expected_role and user.get("role") != expected_role:
            raise ValueError("选择的身份与实际不符")
        return self._build_login_result(user["id"], user["account"], user["nickname"], user["role"])

    def select_role(self, user_id: int, target_role: str, teacher_auth_code: str = "") -> Dict[str, Any]:
        if not isinstance(target_role, str) or not isinstance(teacher_auth_code, str):
            raise ValueError("身份选择信息无效")
        role = (target_role or "").strip()
        if role not in ("student", "teacher"):
            raise ValueError("目标角色不合法")
        if role == "teacher":
            code = self._settings.teacher_auth_code
            if not code or not hmac.compare_digest(
                (teacher_auth_code or "").strip().encode("utf-8"), code.encode("utf-8")
            ):
                raise ValueError("教研授权码错误")
        with self._db.transaction() as conn:
            user = repo.find_user_by_id(conn, user_id)
            if not user:
                raise ValueError("用户不存在")
            if user["role"] == "admin":
                raise ValueError("管理员身份不支持切换")
            repo.update_user_role_by_id(conn, user_id, role)
            user["role"] = role
        return self._build_login_result(user["id"], user["account"], user["nickname"], user["role"])

    def search_users(self, keyword: str) -> List[Dict[str, Any]]:
        text = (keyword or "").strip()
        with self._db.connection() as conn:
            return repo.search_users_by_account(conn, text, 20)

    def _change_role(self, account: str, role: str) -> Dict[str, Any]:
        value = (account or "").strip()
        if not value:
            raise ValueError("账号不能为空")
        with self._db.transaction() as conn:
            user = repo.find_user_by_account(conn, value)
            if not user:
                raise ValueError("未找到该账号")
            if user["role"] == "admin":
                raise ValueError("管理员身份不支持修改")
            repo.update_user_role(conn, value, role)
        return {"account": value, "role": role}

    def grant_teacher_role(self, account: str) -> Dict[str, Any]:
        return self._change_role(account, "teacher")

    def revoke_teacher_role(self, account: str) -> Dict[str, Any]:
        return self._change_role(account, "student")

    def get_my_profile(self, user_id: int) -> Dict[str, Any]:
        with self._db.connection() as conn:
            user = repo.find_user_by_id(conn, user_id)
        if not user:
            raise ValueError("用户不存在")
        return self._profile_dict(user)

    @staticmethod
    def _profile_dict(user: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "user_id": user["id"],
            "phone": user["account"],
            "nickname": user["nickname"],
            "avatar_url": user["avatar_url"] or "",
            "role": user["role"],
            "school": user.get("school", ""),
            "college": user.get("college", ""),
            "major": user.get("major", ""),
            "grade": user.get("grade", ""),
            "class_name": user.get("class_name", ""),
            "real_name": user.get("real_name", ""),
        }

    def update_my_profile(self, user_id: int, role: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if role == "admin":
            raise ValueError("管理员资料不支持修改")
        updates = dict(payload)
        real_name = (updates.get("real_name") or "").strip()
        college = (updates.get("college") or "").strip()
        if not real_name:
            raise ValueError("真实姓名不能为空")
        if not college:
            raise ValueError("学院不能为空")
        if role == "teacher":
            updates["nickname"] = real_name
        else:
            major = (payload.get("major") or "").strip()
            if not major:
                raise ValueError("专业不能为空")
            nickname = (updates.get("nickname") or "").strip()
            if not nickname:
                updates["nickname"] = real_name
        with self._db.transaction() as conn:
            repo.update_user_profile(conn, user_id, updates)
        return self.get_my_profile(user_id)

    def bootstrap_admin(self) -> int:
        account = self._settings.admin_account.strip()
        password = self._settings.admin_password
        if not account or not password:
            raise RuntimeError("ADMIN_ACCOUNT and ADMIN_PASSWORD are required to bootstrap an admin")
        with self._db.transaction() as conn:
            existing = repo.find_user_by_account(conn, account)
            if existing:
                if existing["role"] != "admin":
                    raise RuntimeError("Admin bootstrap account already exists with another role")
                return int(existing["id"])
            return repo.create_user(
                conn, account, hash_password(password), self._settings.admin_nickname, "admin"
            )

    def list_student_basics(self) -> List[Dict[str, Any]]:
        with self._db.connection() as conn:
            return repo.list_students_basic(conn)

    def get_users_basics(self, user_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        with self._db.connection() as conn:
            rows = repo.get_users_basics(conn, user_ids)
        return {int(row["id"]): row for row in rows}
