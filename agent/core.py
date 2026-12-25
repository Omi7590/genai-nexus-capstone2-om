"""The agent entry point used by chat.py and run_tasks.py.

`respond(session_id, user, message)` sends one message from employee `user` into the
conversation `session_id` and returns the agent's reply as text. A new `session_id` starts a
new conversation. The full think -> call tool -> observe loop is implemented in a later commit.
"""
from __future__ import annotations


def respond(session_id: str, user: str, message: str) -> str:
    """Send one message into a conversation and return the reply. (Implemented in a later commit.)"""
    raise NotImplementedError("The agent loop is implemented in the 'agent loop' commit.")
