from typing import Any, Dict, Type

from flask import request
from pydantic import BaseModel


def json_object() -> Dict[str, Any]:
    payload = request.get_json(silent=False)
    if not isinstance(payload, dict):
        raise ValueError("请求内容必须是 JSON 对象")
    return payload


def validated_json(model: Type[BaseModel]) -> Dict[str, Any]:
    return model(**json_object()).dict()


def ok(data: Any = None) -> Dict[str, Any]:
    return {"code": 0, "data": data}
