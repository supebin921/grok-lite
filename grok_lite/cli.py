"""Command-line interface for grok-lite.

Usage::

    export XAI_API_KEY=...
    grok-lite chat "Hello, Grok!"
    grok-lite chat "Explain NSGA-III" --model grok-4-1-fast --stream
    grok-lite chat "Hi" --system "You are a helpful assistant."
    grok-lite models
"""

import argparse
import sys

from .client import DEFAULT_MODEL, GrokClient
from .errors import GrokError


def build_parser():
    parser = argparse.ArgumentParser(
        prog="grok-lite",
        description="Lightweight CLI for the xAI Grok API (stdlib only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    chat = sub.add_parser("chat", help="Send a chat message and print the reply.")
    chat.add_argument("prompt", help="Message to send to Grok.")
    chat.add_argument("--model", default=DEFAULT_MODEL,
                      help="Model to use (default: %(default)s).")
    chat.add_argument("--system", default=None,
                      help="Optional system prompt.")
    chat.add_argument("--temperature", type=float, default=None)
    chat.add_argument("--max-tokens", type=int, default=None)
    chat.add_argument("--stream", action="store_true",
                      help="Stream the reply token by token.")

    sub.add_parser("models", help="List model ids available to the API key.")
    return parser


def _print_usage(client):
    usage = client.usage
    print(
        "usage: requests=%d prompt_tokens=%d completion_tokens=%d "
        "total_tokens=%d" % (
            usage["requests"], usage["prompt_tokens"],
            usage["completion_tokens"], usage["total_tokens"],
        ),
        file=sys.stderr,
    )


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        client = GrokClient(model=args.model) if args.command == "chat" else GrokClient()
    except GrokError as exc:
        print("grok-lite: %s" % exc, file=sys.stderr)
        return 1

    try:
        if args.command == "models":
            for model_id in client.list_models():
                print(model_id)
            _print_usage(client)
            return 0

        if args.stream:
            for chunk in client.stream(
                args.prompt, temperature=args.temperature,
                max_tokens=args.max_tokens, system=args.system,
            ):
                print(chunk, end="", flush=True)
            print()
        else:
            reply = client.chat(
                args.prompt, temperature=args.temperature,
                max_tokens=args.max_tokens, system=args.system,
            )
            print(reply)
        _print_usage(client)
        return 0
    except GrokError as exc:
        print("grok-lite: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
