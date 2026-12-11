"""Synchronous client for the xAI Grok API.

Stdlib only (``urllib``). OpenAI-compatible chat-completions endpoint::

    POST https://api.x.ai/v1/chat/completions

Authentication: ``Authorization: Bearer <XAI_API_KEY>``.
The key is read from the ``XAI_API_KEY`` environment variable unless one is
passed explicitly. It is never logged or included in error messages.
"""

import json
import os
import random
import time
import urllib.error
import urllib.request

from .errors import (
    APIError,
    AuthenticationError,
    GrokError,
    ModelNotFoundError,
    PermissionError,
    RateLimitError,
)

BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"
SUPPORTED_MODELS = ["grok-4", "grok-4-1-fast", "grok-4.3"]
# NOTE: model availability depends on the account / API key. The default can
# always be overridden with ``model=...`` on the client or per call.

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _normalize_messages(messages, system=None):
    """Accept a plain string, or a list of ``{"role": ..., "content": ...}``."""
    if isinstance(messages, str):
        out = []
        if system:
            out.append({"role": "system", "content": system})
        out.append({"role": "user", "content": messages})
        return out
    if system:
        return [{"role": "system", "content": system}] + list(messages)
    return list(messages)


class GrokClient:
    """Synchronous Grok client.

    Example::

        client = GrokClient()  # reads XAI_API_KEY
        reply = client.chat("Hello, Grok!")
        print(reply)
        print(client.usage)  # {"requests": 1, "prompt_tokens": ..., ...}
    """

    def __init__(self, api_key=None, base_url=BASE_URL, timeout=60,
                 max_retries=3, model=DEFAULT_MODEL):
        key = api_key or os.environ.get("XAI_API_KEY")
        if not key:
            raise AuthenticationError(
                "No API key found. Pass api_key=... or set the "
                "XAI_API_KEY environment variable."
            )
        self._api_key = key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.model = model
        self._usage = {
            "requests": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self.last_usage = None

    # -- usage -----------------------------------------------------------
    @property
    def usage(self):
        """Cumulative usage across all calls on this client (a copy)."""
        return dict(self._usage)

    @property
    def request_count(self):
        return self._usage["requests"]

    def _record_usage(self, usage):
        if not usage:
            return
        self.last_usage = dict(usage)
        for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
            if field in usage:
                self._usage[field] += int(usage[field] or 0)

    # -- low-level HTTP --------------------------------------------------
    def _headers(self):
        return {
            "Authorization": "Bearer " + self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    @staticmethod
    def _error_for_status(status, body_text, retry_after=None):
        if status == 401:
            return AuthenticationError(
                "Invalid API key (HTTP 401). Check XAI_API_KEY.", status_code=401
            )
        if status == 403:
            return PermissionError(
                "No permission for this request (HTTP 403).", status_code=403
            )
        if status == 404:
            return ModelNotFoundError(
                "Unknown model or endpoint (HTTP 404).", status_code=404
            )
        if status == 429:
            return RateLimitError(
                "Rate limited (HTTP 429).", status_code=429,
                retry_after=retry_after,
            )
        detail = body_text[:300] if body_text else ""
        return APIError(
            "Grok API error (HTTP %s)%s" % (status, (": " + detail) if detail else ""),
            status_code=status,
        )

    def _backoff_delay(self, attempt, retry_after=None):
        if retry_after is not None:
            try:
                return min(float(retry_after), 60.0)
            except (TypeError, ValueError):
                pass
        # Exponential backoff with jitter: 1s, 2s, 4s, ...
        return (2 ** attempt) + random.uniform(0, 1)

    def _send(self, method, path, payload=None):
        """Send one request, retrying 429 / 5xx. Returns the raw response.

        Retries up to ``max_retries`` times (so at most max_retries + 1
        attempts in total).
        """
        url = self.base_url + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        for key, value in self._headers().items():
            request.add_header(key, value)

        attempt = 0
        while True:
            try:
                return urllib.request.urlopen(request, timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode("utf-8", "replace")
                except Exception:
                    pass
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if exc.code in _RETRYABLE_STATUS and attempt < self.max_retries:
                    time.sleep(self._backoff_delay(attempt, retry_after))
                    attempt += 1
                    continue
                raise self._error_for_status(exc.code, body, retry_after) from exc
            except urllib.error.URLError as exc:
                if attempt < self.max_retries:
                    time.sleep(self._backoff_delay(attempt))
                    attempt += 1
                    continue
                raise GrokError("Network error calling Grok API: %s" % exc) from exc

    @staticmethod
    def _read_json(response):
        raw = response.read()
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        return json.loads(raw) if raw else {}

    # -- public API ------------------------------------------------------
    def chat(self, messages, model=None, temperature=None, max_tokens=None,
             system=None, **kwargs):
        """Send a chat-completion request and return the reply text.

        ``messages`` may be a plain string or a list of message dicts.
        Returns the first choice's message content (a string).
        """
        payload = {
            "model": model or self.model,
            "messages": _normalize_messages(messages, system=system),
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        payload.update(kwargs)

        response = self._send("POST", "/chat/completions", payload)
        data = self._read_json(response)
        self._usage["requests"] += 1
        self._record_usage(data.get("usage"))
        choices = data.get("choices") or []
        if not choices:
            raise APIError("Grok API returned no choices.")
        message = choices[0].get("message") or {}
        return message.get("content") or ""

    def stream(self, messages, model=None, temperature=None, max_tokens=None,
               system=None, **kwargs):
        """Stream a chat completion, yielding content deltas (strings).

        Server-sent events: lines starting with ``data: ``, terminated by
        ``data: [DONE]``. Usage, if the server sends it in a final chunk,
        is recorded on the client.
        """
        payload = {
            "model": model or self.model,
            "messages": _normalize_messages(messages, system=system),
            "stream": True,
        }
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        payload.update(kwargs)

        response = self._send("POST", "/chat/completions", payload)
        self._usage["requests"] += 1
        try:
            for raw_line in response:
                line = raw_line.decode("utf-8", "replace") if isinstance(raw_line, bytes) else raw_line
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[len("data:"):].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                self._record_usage(chunk.get("usage"))
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if content:
                    yield content
        finally:
            try:
                response.close()
            except Exception:
                pass

    def list_models(self):
        """GET /v1/models — return the list of model ids available to the key."""
        response = self._send("GET", "/models")
        data = self._read_json(response)
        self._usage["requests"] += 1
        return [item.get("id") for item in data.get("data", []) if item.get("id")]

    def __repr__(self):
        return "GrokClient(model=%r, base_url=%r)" % (self.model, self.base_url)
