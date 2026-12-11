"""Basic chat example. Requires XAI_API_KEY to be set.

Run:  python examples/basic_chat.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from grok_lite import GrokClient

client = GrokClient()  # reads XAI_API_KEY
reply = client.chat("Hello! What can you do?", system="You are a helpful assistant.")
print(reply)
print("Usage:", client.usage)
