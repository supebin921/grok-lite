# grok-lite

A lightweight, **stdlib-only** Python SDK for the xAI Grok API. No third-party
dependencies — just `urllib`, `asyncio`, and `argparse`.

## Install

```bash
pip install .
# or, from a checkout:
pip install -e .
```

Requires Python 3.9+.

## Get an API key

You need an xAI API key from [console.x.ai](https://console.x.ai).
**No key is included in this repository — bring your own.**

```bash
export XAI_API_KEY="xai-..."
```

## Quickstart

```python
from grok_lite import GrokClient

client = GrokClient()  # reads XAI_API_KEY
reply = client.chat("Hello, Grok!")
print(reply)
print(client.usage)
# {'requests': 1, 'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}
```

With a system prompt and options:

```python
reply = client.chat(
    "Explain NSGA-III in one paragraph.",
    system="You are a helpful assistant. Be concise.",
    model="grok-4-1-fast",
    temperature=0.7,
    max_tokens=500,
)
```

Pass a full message list instead of a string:

```python
reply = client.chat([
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello!"},
])
```

## Streaming

```python
for chunk in client.stream("Write a haiku about snowboarding."):
    print(chunk, end="", flush=True)
print()
```

Streaming uses server-sent events (`data: ...` lines, ending in
`data: [DONE]`).

## Async

```python
import asyncio
from grok_lite import AsyncGrokClient

async def main():
    async with AsyncGrokClient() as client:
        reply = await client.achat("Hello!")
        print(reply)
        async for chunk in client.astream("Tell me a joke."):
            print(chunk, end="", flush=True)

asyncio.run(main())
```

The async client runs the sync client in a thread (`asyncio.to_thread`),
so it stays stdlib-only.

## List models

```python
print(client.list_models())
```

## Models

Default model: `grok-4`. Also supported as options: `grok-4-1-fast`,
`grok-4.3`. **Model availability depends on your account / API key** —
if a model returns HTTP 404, check which models your key can access with
`list_models()` and override the default:

```python
client = GrokClient(model="grok-4-1-fast")
```

## CLI

```bash
export XAI_API_KEY="xai-..."

grok-lite chat "Hello, Grok!"
grok-lite chat "Explain NSGA-III" --model grok-4-1-fast --stream
grok-lite chat "Hi" --system "You are a helpful assistant." --temperature 0.5
grok-lite models
```

Usage (requests / tokens) is printed to stderr after each command.

## Error handling

| Situation | Exception | HTTP |
| --- | --- | --- |
| Missing / invalid API key | `AuthenticationError` | 401 |
| No permission | `PermissionError` | 403 |
| Unknown model / endpoint | `ModelNotFoundError` | 404 |
| Rate limited | `RateLimitError` (has `.retry_after`) | 429 |
| Anything else | `APIError` / `GrokError` | — |

```python
from grok_lite import GrokClient, AuthenticationError, RateLimitError

try:
    print(GrokClient().chat("Hello!"))
except AuthenticationError:
    print("Check your XAI_API_KEY.")
except RateLimitError as e:
    print(f"Rate limited; retry after {e.retry_after}s.")
```

**Retries:** 429 and 5xx responses are retried automatically (up to 3
retries) with exponential backoff + jitter, respecting the `Retry-After`
header when present.

**Usage tracking:** every client tracks cumulative `requests`,
`prompt_tokens`, `completion_tokens`, and `total_tokens` in
`client.usage`; the most recent response's usage is in
`client.last_usage`.

**Privacy:** the API key is only ever sent in the `Authorization` header.
It is never logged and never appears in error messages.

## Examples

See [`examples/`](examples/): `basic_chat.py`, `streaming.py`,
`async_chat.py`. Each requires `XAI_API_KEY` to be set.

## Tests

No real network calls — everything is mocked:

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
