"""Asynchronous client for the xAI Grok API (stdlib only).

The sync :class:`~grok_lite.client.GrokClient` does the HTTP work; this
wrapper runs it in a thread via :func:`asyncio.to_thread`, so no
third-party HTTP library is needed.
"""

import asyncio

from .client import BASE_URL, DEFAULT_MODEL, GrokClient


class AsyncGrokClient:
    """Async Grok client with the same interface as :class:`GrokClient`.

    Example::

        async with AsyncGrokClient() as client:
            reply = await client.achat("Hello, Grok!")
    """

    def __init__(self, api_key=None, base_url=BASE_URL, timeout=60,
                 max_retries=3, model=DEFAULT_MODEL):
        self._client = GrokClient(
            api_key=api_key, base_url=base_url, timeout=timeout,
            max_retries=max_retries, model=model,
        )

    @property
    def usage(self):
        return self._client.usage

    @property
    def request_count(self):
        return self._client.request_count

    @property
    def last_usage(self):
        return self._client.last_usage

    async def achat(self, messages, model=None, temperature=None,
                    max_tokens=None, system=None, **kwargs):
        return await asyncio.to_thread(
            self._client.chat, messages, model=model, temperature=temperature,
            max_tokens=max_tokens, system=system, **kwargs
        )

    async def astream(self, messages, model=None, temperature=None,
                      max_tokens=None, system=None, **kwargs):
        # Collect the streamed chunks in a thread, then yield them here.
        # This keeps the public interface an async generator without
        # requiring a third-party async HTTP library.
        chunks = await asyncio.to_thread(
            lambda: list(self._client.stream(
                messages, model=model, temperature=temperature,
                max_tokens=max_tokens, system=system, **kwargs
            ))
        )
        for chunk in chunks:
            yield chunk

    async def alist_models(self):
        return await asyncio.to_thread(self._client.list_models)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __repr__(self):
        return "AsyncGrokClient(model=%r)" % self._client.model
