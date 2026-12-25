"""Per-conversation trace. Every message, tool call (its arguments, result and how long it took)
and reply is recorded, so a conversation can be debugged and shown in the viva.

One JSON file per session at traces/<session_id>.json, rewritten after each turn.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

_TRACE_DIR = Path(__file__).resolve().parents[1] / "traces"


class Tracer:
    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self.path = _TRACE_DIR / f"{_safe(session_id)}.json"
        self.events: list[dict] = []
        if self.path.exists():
            try:
                self.events = json.loads(self.path.read_text(encoding="utf-8")).get("events", [])
            except Exception:
                self.events = []

    def event(self, kind: str, **fields) -> None:
        self.events.append({"ts": _now_ms(), "kind": kind, **fields})

    def tool_call(self, name: str, args: dict, ok: bool, result: str, ms: float) -> None:
        self.event("tool_call", tool=name, args=args, ok=ok, duration_ms=round(ms, 1),
                   result=_clip(result, 2000))

    def flush(self) -> None:
        _TRACE_DIR.mkdir(parents=True, exist_ok=True)
        payload = {"session_id": self.session_id, "events": self.events}
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _clip(text: str, n: int) -> str:
    text = str(text)
    return text if len(text) <= n else text[:n] + f"... [+{len(text) - n} chars]"


def _safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in str(name))
