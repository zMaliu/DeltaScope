import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken


def _fernet(secret: str) -> Fernet:
    if not secret:
        raise ValueError("缺少 AI 配置加密密钥")
    digest = hashlib.sha256(("deltascope:ai-settings:v1:" + secret).encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(secret: str, plaintext: str) -> str:
    return _fernet(secret).encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(secret: str, token: str) -> str:
    try:
        return _fernet(secret).decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("AI 配置密钥无法解密，请重新保存配置") from exc
