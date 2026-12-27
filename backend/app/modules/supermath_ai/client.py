import ipaddress
import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit, urlunsplit

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class ProviderConfig:
    source: str
    base_url: str
    api_key: str
    model: str


class UpstreamError(Exception):
    """上游 AI 服务调用失败（对外映射为可读错误，不携带密钥/原始响应）。"""


class UpstreamTimeoutError(UpstreamError):
    pass


@dataclass
class CompletionResult:
    """One chat-completions reply, including optional tool calls and usage."""

    content: str
    latency_ms: int
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    finish_reason: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_content: str = ""

    def assistant_message(self) -> Dict[str, Any]:
        """Rebuild the assistant turn exactly as it must be sent back when tools are used."""
        message: Dict[str, Any] = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            message["tool_calls"] = self.tool_calls
        if self.reasoning_content:
            message["reasoning_content"] = self.reasoning_content
        return message


def _as_int(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def _normalize_tool_calls(raw_calls: Any) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []
    if not isinstance(raw_calls, list):
        return calls
    for item in raw_calls:
        if not isinstance(item, dict):
            continue
        function = item.get("function")
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        arguments = function.get("arguments")
        if not isinstance(arguments, str):
            arguments = json.dumps(arguments if arguments is not None else {}, ensure_ascii=False)
        calls.append(
            {
                "id": str(item.get("id") or f"call_{len(calls)}"),
                "type": "function",
                "function": {"name": name.strip(), "arguments": arguments},
            }
        )
    return calls


def normalize_base_url(raw: str, allow_private: bool = False) -> str:
    value = (raw or "").strip()
    if not value:
        raise ValueError("API Base URL 不能为空")
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("API Base URL 必须以 http:// 或 https:// 开头")
    if parsed.scheme == "http" and not allow_private:
        raise ValueError(
            "API Base URL 必须使用 HTTPS（本地或自建服务需管理员开启 AI_ALLOW_PRIVATE_BASE_URL）"
        )
    if not parsed.hostname:
        raise ValueError("API Base URL 缺少有效主机名")
    if parsed.username or parsed.password:
        raise ValueError("API Base URL 不能包含用户名或密码")
    if parsed.query or parsed.fragment:
        raise ValueError("API Base URL 不能包含查询参数或片段")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("API Base URL 端口无效") from exc
    host = parsed.hostname
    netloc = f"[{host}]" if ":" in host else host
    if port:
        netloc += f":{port}"
    return urlunsplit((parsed.scheme, netloc, parsed.path.rstrip("/"), "", ""))


def ensure_host_allowed(base_url: str, allow_private: bool, trusted_hosts: Tuple[str, ...] = ()) -> None:
    if allow_private:
        return
    parsed = urlsplit(base_url)
    host = parsed.hostname or ""
    if host.lower() in {item.strip().lower() for item in trusted_hosts if item.strip()}:
        return
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UpstreamError("无法解析 AI API 域名，请检查 Base URL 或网络") from exc
    if not infos:
        raise UpstreamError("无法解析 AI API 域名，请检查 Base URL")
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            raise UpstreamError("AI API 域名解析结果无效")
        if not ip.is_global:
            raise UpstreamError("AI API 地址不允许指向内网、本地或保留地址")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OpenAICompatibleClient:
    """OpenAI-compatible chat completions client (non-streaming, no redirects, bounded response)."""

    def __init__(
        self,
        timeout_seconds: int = 30,
        allow_private_base_url: bool = False,
        trusted_hosts: Tuple[str, ...] = (),
    ) -> None:
        self._timeout = max(1, int(timeout_seconds))
        self._allow_private = allow_private_base_url
        self._trusted_hosts = tuple(trusted_hosts)

    def complete(
        self,
        config: ProviderConfig,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
    ) -> CompletionResult:
        """POST one chat-completions request; supports tool_calls and usage accounting."""
        try:
            base_url = normalize_base_url(config.base_url, self._allow_private)
        except ValueError as exc:
            raise UpstreamError(str(exc)) from exc
        ensure_host_allowed(base_url, self._allow_private, self._trusted_hosts)
        url = base_url + "/chat/completions"
        payload: Dict[str, Any] = {
            "model": config.model,
            "messages": messages,
            "temperature": 0.2,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        request = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer " + config.api_key,
            },
        )
        start = time.monotonic()
        try:
            opener = urllib.request.build_opener(_NoRedirect)
            with opener.open(request, timeout=self._timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise UpstreamError("AI 服务认证失败，请检查 API Key") from exc
            if exc.code == 429:
                raise UpstreamError("AI 服务请求过于频繁或额度不足") from exc
            raise UpstreamError(f"AI 服务返回错误（HTTP {exc.code}）") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise UpstreamTimeoutError("AI 服务连接超时") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise UpstreamTimeoutError("AI 服务连接超时") from exc
            raise UpstreamError("无法连接 AI 服务，请检查 Base URL 或网络") from exc
        except OSError as exc:
            raise UpstreamError("无法连接 AI 服务，请检查 Base URL 或网络") from exc
        latency_ms = int((time.monotonic() - start) * 1000)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise UpstreamError("AI 服务响应过大")
        try:
            body = json.loads(raw.decode("utf-8"))
            choice = body["choices"][0]
            message = choice["message"]
            if not isinstance(message, dict):
                raise TypeError("message must be an object")
        except (ValueError, TypeError, KeyError, IndexError, UnicodeDecodeError) as exc:
            raise UpstreamError("AI 服务返回格式无法解析") from exc
        content = message.get("content")
        content_text = content.strip() if isinstance(content, str) else ""
        tool_calls = _normalize_tool_calls(message.get("tool_calls"))
        if not content_text and not tool_calls:
            raise UpstreamError("AI 服务未返回有效内容")
        usage = body.get("usage") if isinstance(body, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        reasoning = message.get("reasoning_content")
        return CompletionResult(
            content=content_text,
            latency_ms=latency_ms,
            tool_calls=tool_calls,
            finish_reason=str(choice.get("finish_reason") or ""),
            prompt_tokens=_as_int(usage.get("prompt_tokens")),
            completion_tokens=_as_int(usage.get("completion_tokens")),
            reasoning_content=reasoning if isinstance(reasoning, str) else "",
        )

    def chat(
        self,
        config: ProviderConfig,
        messages: List[Dict[str, Any]],
        max_tokens: Optional[int] = None,
    ) -> Tuple[str, int]:
        """Single-step text completion kept for callers that do not use tools."""
        result = self.complete(config, messages, max_tokens=max_tokens)
        if result.tool_calls or not result.content:
            raise UpstreamError("AI 服务未返回有效内容")
        return result.content, result.latency_ms
