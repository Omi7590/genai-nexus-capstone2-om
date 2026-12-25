"""Score the agent on our own test set, using the SAME checker the graders use.

    python eval/evaluate.py                      # our test set (eval/test_set.json)
    python eval/evaluate.py --only T01,T05       # some of them
    python eval/evaluate.py --tasks path.json     # another tasks file

This is a thin wrapper around data/score.py: it prepares a fresh database per task, runs the
agent through run_tasks.py, and checks the database, audit log and replies. Reusing score.py
means our local numbers match how the capstone is graded.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCORE = ROOT / "data" / "score.py"
DEFAULT_TASKS = ROOT / "eval" / "test_set.json"


def main(argv: list[str]) -> int:
    if not SCORE.exists():
        print("data/score.py not found. Unzip the ops pack into data/ first.")
        return 2
    args = list(argv)
    if "--tasks" not in args:
        args = ["--tasks", str(DEFAULT_TASKS)] + args
    cmd = [sys.executable, str(SCORE), "--repo", str(ROOT), *args]
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
