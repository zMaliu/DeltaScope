from contextlib import contextmanager

import pytest
from app.core.errors import ConflictError
from app.core.security.passwords import hash_password, verify_password
from app.core.security.tokens import TokenService
from app.modules.identity_access import repository as identity_repo
from app.modules.identity_access.service import IdentityAccessService


class FakeDb:
    def __init__(self, conn=None):
        self.conn = conn or object()

    @contextmanager
    def connection(self):
        yield self.conn

    @contextmanager
    def transaction(self):
        yield self.conn


@pytest.fixture
def service(settings):
    return IdentityAccessService(FakeDb(), TokenService.from_settings(settings), settings)


def test_register_rejects_teacher_role_and_short_password_before_database(service, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("database should not be touched")

    monkeypatch.setattr(identity_repo, "find_user_by_account", fail)
    with pytest.raises(ValueError, match="至少需要 8"):
        service.register_user({"phone": "13900000001", "password": "short"})
    with pytest.raises(ValueError, match="目标角色不合法"):
        service.register_user({"phone": "13900000001", "password": "strong-pass", "role": "teacher"})
    with pytest.raises(ValueError, match="11位手机号"):
        service.register_user({"phone": "12345", "password": "strong-pass"})


def test_register_creates_student_and_conflicts_on_duplicate(service, monkeypatch):
    created = {}

    def fake_create(conn, account, password_hash, nickname, role):
        created.update(account=account, password_hash=password_hash, role=role, nickname=nickname)
        return 11

    monkeypatch.setattr(identity_repo, "find_user_by_account", lambda conn, account: None)
    monkeypatch.setattr(identity_repo, "create_user", fake_create)
    result = service.register_user({"phone": "139-0000-0011", "password": "strong-pass"})
    assert result["user_id"] == 11
    assert result["role"] == "student"
    assert result["phone"] == "13900000011"
    assert created["role"] == "student"
    assert verify_password("strong-pass", created["password_hash"])
    assert service._tokens.verify_token(result["token"])["role"] == "student"

    monkeypatch.setattr(identity_repo, "find_user_by_account", lambda conn, account: {"id": 11})
    with pytest.raises(ConflictError, match="手机号已注册"):
        service.register_user({"phone": "13900000011", "password": "strong-pass"})


def test_admin_logs_in_through_database_identity(service, monkeypatch):
    admin_row = {
        "id": 1,
        "account": "admin",
        "password_hash": hash_password("admin12345"),
        "nickname": "系统管理员",
        "avatar_url": "",
        "role": "admin",
    }
    monkeypatch.setattr(
        identity_repo, "find_user_by_account", lambda conn, account: admin_row if account == "admin" else None
    )
    result = service.login_user({"account": "admin", "password": "admin12345"})
    assert result["role"] == "admin"
    assert result["user_id"] == 1
    payload = service._tokens.verify_token(result["token"])
    assert payload is not None and payload["role"] == "admin" and payload["user_id"] == 1
    with pytest.raises(ValueError, match="手机号或密码错误"):
        service.login_user({"account": "admin", "password": "wrong-password"})
    with pytest.raises(ValueError, match="选择的身份与实际不符"):
        service.login_user({"account": "admin", "password": "admin12345", "role": "student"})


def test_teacher_certification_changes_role_and_returns_replacement_token(service, monkeypatch):
    calls = {}
    user = {"id": 7, "account": "13900000006", "nickname": "同学", "role": "student", "avatar_url": ""}

    def fake_update(conn, user_id, role):
        calls["update"] = (user_id, role)
        return 1

    monkeypatch.setattr(identity_repo, "find_user_by_id", lambda conn, user_id: dict(user))
    monkeypatch.setattr(identity_repo, "update_user_role_by_id", fake_update)
    result = service.select_role(7, "teacher", "gdutmath")
    assert calls["update"] == (7, "teacher")
    assert result["role"] == "teacher"
    assert service._tokens.verify_token(result["token"])["role"] == "teacher"


def test_teacher_certification_rejects_wrong_or_unicode_code_without_server_error(service):
    with pytest.raises(ValueError, match="授权码错误"):
        service.select_role(7, "teacher", "wrong-code")
    with pytest.raises(ValueError, match="授权码错误"):
        service.select_role(7, "teacher", "请输入认证码")


def test_admin_cannot_switch_role_or_be_demoted(service, monkeypatch):
    admin = {"id": 1, "account": "admin", "nickname": "管理员", "role": "admin", "avatar_url": ""}
    monkeypatch.setattr(identity_repo, "find_user_by_id", lambda conn, user_id: dict(admin))
    with pytest.raises(ValueError, match="管理员身份不支持切换"):
        service.select_role(1, "student")
    monkeypatch.setattr(identity_repo, "find_user_by_account", lambda conn, account: dict(admin))
    with pytest.raises(ValueError, match="管理员身份不支持修改"):
        service.revoke_teacher_role("admin")


def test_bootstrap_admin_hashes_password_and_is_idempotent(settings, monkeypatch):
    history = []

    def fake_create(conn, account, password_hash, nickname, role):
        history.append((account, password_hash, nickname, role))
        return 3

    monkeypatch.setattr(identity_repo, "find_user_by_account", lambda conn, account: None)
    monkeypatch.setattr(identity_repo, "create_user", fake_create)
    service = IdentityAccessService(FakeDb(), TokenService.from_settings(settings), settings)
    assert service.bootstrap_admin() == 3
    assert history[0][0] == "admin" and history[0][3] == "admin"
    assert verify_password("admin12345", history[0][1])
    assert history[0][1] != "admin12345"

    monkeypatch.setattr(
        identity_repo,
        "find_user_by_account",
        lambda conn, account: {"id": 3, "role": "admin", "account": "admin"},
    )
    assert service.bootstrap_admin() == 3
    assert len(history) == 1

    monkeypatch.setattr(
        identity_repo,
        "find_user_by_account",
        lambda conn, account: {"id": 4, "role": "student", "account": "admin"},
    )
    with pytest.raises(RuntimeError, match="another role"):
        service.bootstrap_admin()


def test_profile_update_rules(service):
    with pytest.raises(ValueError, match="管理员资料不支持修改"):
        service.update_my_profile(1, "admin", {})
    with pytest.raises(ValueError, match="真实姓名不能为空"):
        service.update_my_profile(2, "student", {"real_name": "", "college": "数院"})
    with pytest.raises(ValueError, match="学院不能为空"):
        service.update_my_profile(2, "student", {"real_name": "张三", "college": ""})
    with pytest.raises(ValueError, match="专业不能为空"):
        service.update_my_profile(2, "student", {"real_name": "张三", "college": "数院"})
