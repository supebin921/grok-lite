"""Async chat example. Requires XAI_API_KEY to be set.

Run:  python examples/async_chat.py
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from grok_lite import AsyncGrokClient


async def main():
    async with AsyncGrokClient() as client:
        reply = await client.achat("Hello! Reply in one sentence.")
        print(reply)
        print("Usage:", client.usage)


if __name__ == "__main__":
    asyncio.run(main())
