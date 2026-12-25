"""Chat with the agent from the terminal:  python chat.py --user <employee ID>

Each line you type is sent as a message from that employee into one conversation. Type 'exit'
or Ctrl-C to quit. The agent decides what to investigate and whether a change is allowed.
"""
from __future__ import annotations

import argparse
import uuid

from agent.core import respond


def main() -> None:
    ap = argparse.ArgumentParser(description="Chat with the Veldra incident response agent.")
    ap.add_argument("--user", required=True, help="employee ID you are writing as, e.g. E1071")
    ap.add_argument("--session", default=None, help="session id (default: a fresh random one)")
    args = ap.parse_args()

    session_id = args.session or f"chat-{uuid.uuid4().hex[:8]}"
    print(f"Conversation {session_id} as {args.user}. Type 'exit' to quit.\n")
    while True:
        try:
            message = input(f"{args.user}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not message:
            continue
        if message.lower() in ("exit", "quit"):
            break
        reply = respond(session_id, args.user, message)
        print(f"\nagent> {reply}\n")


if __name__ == "__main__":
    main()
