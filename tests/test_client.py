"""Tests for grok-lite. No real network calls are made.

Run:  python3 -m unittest discover -s tests -v
"""

import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

from grok_lite import (
    AsyncGrokClient,
    AuthenticationError,
    GrokClient,
    RateLimitError,
)

FAKE_KEY = "test-api-key"


class FakeResponse:
    """Minimal stand-in for urllib's HTTPResponse."""

    def __init__(self, payload=None, lines=None):
        self._payload = payload
        self._lines = lines or []
        self.closed = False

    def read(self):
        if self._payload is None:
            return b""
        return json.dumps(self._payload).encode("utf-8")

    def __iter__(self):
        return iter(self._lines)

    def close(self):
        self.closed = True


def chat_payload(content="Hello there!", usage=None):
    return {
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "usage": usage or {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }


def http_error(url, code):
    return urllib.error.HTTPError(url, code, "error", hdrs={}, fp=io.BytesIO(b"{}"))


class ClientTestCase(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"XAI_API_KEY": FAKE_KEY})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_missing_api_key_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(AuthenticationError):
                GrokClient()

    def test_chat_request_url_headers_body(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["auth"] = request.get_header("Authorization")
            captured["content_type"] = request.get_header("Content-type")
            captured["body"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse(chat_payload())

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            client = GrokClient()
            reply = client.chat("hi", temperature=0.5, max_tokens=100)

        self.assertEqual(reply, "Hello there!")
        self.assertEqual(captured["url"], "https://api.x.ai/v1/chat/completions")
        self.assertEqual(captured["auth"], "Bearer " + FAKE_KEY)
        self.assertEqual(captured["content_type"], "application/json")
        self.assertEqual(captured["body"]["model"], "grok-4")
        self.assertEqual(captured["body"]["messages"], [{"role": "user", "content": "hi"}])
        self.assertEqual(captured["body"]["temperature"], 0.5)
        self.assertEqual(captured["body"]["max_tokens"], 100)
        # The API key must never appear in the request body.
        self.assertNotIn(FAKE_KEY, json.dumps(captured["body"]))

    def test_chat_string_and_system_prompt(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["body"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse(chat_payload())

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            GrokClient().chat("hi", system="Be brief.")

        self.assertEqual(captured["body"]["messages"], [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "hi"},
        ])

    def test_usage_tracking(self):
        with patch("urllib.request.urlopen",
                   return_value=FakeResponse(chat_payload())):
            client = GrokClient()
            client.chat("hi")
            client.chat("hi again")

        self.assertEqual(client.usage["requests"], 2)
        self.assertEqual(client.usage["prompt_tokens"], 20)
        self.assertEqual(client.usage["completion_tokens"], 10)
        self.assertEqual(client.usage["total_tokens"], 30)
        self.assertEqual(client.last_usage["total_tokens"], 15)

    def test_retry_on_429_then_success(self):
        calls = {"n": 0}

        def fake_urlopen(request, timeout=None):
            calls["n"] += 1
            if calls["n"] == 1:
                raise http_error("https://api.x.ai/v1/chat/completions", 429)
            return FakeResponse(chat_payload())

        with patch("urllib.request.urlopen", side_effect=fake_urlopen), \
                patch("time.sleep") as sleep:
            reply = GrokClient().chat("hi")

        self.assertEqual(reply, "Hello there!")
        self.assertEqual(calls["n"], 2)
        sleep.assert_called_once()

    def test_429_eventually_raises_rate_limit_error(self):
        with patch("urllib.request.urlopen",
                   side_effect=http_error("https://api.x.ai/v1/chat/completions", 429)), \
                patch("time.sleep"):
            with self.assertRaises(RateLimitError):
                GrokClient(max_retries=2).chat("hi")

    def test_401_raises_authentication_error(self):
        with patch("urllib.request.urlopen",
                   side_effect=http_error("https://api.x.ai/v1/chat/completions", 401)):
            with self.assertRaises(AuthenticationError):
                GrokClient().chat("hi")

    def test_stream_parsing_including_done(self):
        lines = [
            b": keep-alive\n",
            b"\n",
            b'data: {"choices": [{"delta": {"content": "Hello "}}]}\n',
            b'data: {"choices": [{"delta": {"content": "there!"}}]}\n',
            b"data: [DONE]\n",
            b'data: {"choices": [{"delta": {"content": "too late"}}]}\n',
        ]
        with patch("urllib.request.urlopen",
                   return_value=FakeResponse(lines=lines)):
            chunks = list(GrokClient().stream("hi"))

        self.assertEqual(chunks, ["Hello ", "there!"])

    def test_list_models(self):
        payload = {"data": [{"id": "grok-4"}, {"id": "grok-4-1-fast"}]}
        with patch("urllib.request.urlopen",
                   return_value=FakeResponse(payload)):
            models = GrokClient().list_models()
        self.assertEqual(models, ["grok-4", "grok-4-1-fast"])


class AsyncClientTestCase(unittest.IsolatedAsyncioTestCase):
    async def test_achat_uses_sync_client_in_thread(self):
        with patch.dict(os.environ, {"XAI_API_KEY": FAKE_KEY}), \
                patch("urllib.request.urlopen",
                      return_value=FakeResponse(chat_payload())):
            async with AsyncGrokClient() as client:
                reply = await client.achat("hi")
        self.assertEqual(reply, "Hello there!")

    async def test_astream(self):
        lines = [
            b'data: {"choices": [{"delta": {"content": "a"}}]}\n',
            b'data: {"choices": [{"delta": {"content": "b"}}]}\n',
            b"data: [DONE]\n",
        ]
        with patch.dict(os.environ, {"XAI_API_KEY": FAKE_KEY}), \
                patch("urllib.request.urlopen",
                      return_value=FakeResponse(lines=lines)):
            async with AsyncGrokClient() as client:
                chunks = [c async for c in client.astream("hi")]
        self.assertEqual(chunks, ["a", "b"])


if __name__ == "__main__":
    unittest.main()
