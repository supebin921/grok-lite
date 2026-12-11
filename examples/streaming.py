"""Streaming chat example. Requires XAI_API_KEY to be set.

Run:  python examples/streaming.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from grok_lite import GrokClient

client = GrokClient()
for chunk in client.stream("Write a one-sentence summary of NSGA-III."):
    print(chunk, end="", flush=True)
print()
print("Usage:", client.usage)
