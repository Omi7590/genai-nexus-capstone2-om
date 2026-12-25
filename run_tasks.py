"""Batch runner the scorer calls:  python run_tasks.py <tasks> <results>

Reads a JSON list of tasks ({"id", "messages":[{"user","text"}, ...]}), starts a fresh
conversation per task (session_id = task id), sends each message through the agent, and writes
one {"id", "replies":[...]} per task, replies in message order. Extra fields in the tasks file
are ignored.
"""
from __future__ import annotations

import json
import sys

from agent.core import respond


def main(tasks_path: str, results_path: str) -> None:
    with open(tasks_path, encoding="utf-8") as fh:
        tasks = json.load(fh)

    results = []
    for task in tasks:
        task_id = task["id"]
        replies = [respond(task_id, m["user"], m["text"]) for m in task["messages"]]
        results.append({"id": task_id, "replies": replies})

    with open(results_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python run_tasks.py <tasks> <results>")
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
