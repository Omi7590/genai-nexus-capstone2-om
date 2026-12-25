"""Import the pack's operations backend (data/backend.py) exactly once.

server/ sits one level below the repo root; the pack is unzipped into data/. The backend
reads/writes the working copy of the database and writes the audit log. The agent passes the
VELDRA_* environment variables through to this process, but the backend also falls back to the
default data/work/ paths and to meta.now in the database, so it works even without them.

This module is the ONLY place the backend is imported. The agent never imports it.
"""
from __future__ import annotations

import sys
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parents[1] / "data"
if not (_DATA_DIR / "backend.py").exists():
    raise RuntimeError(
        f"Can't find the ops pack at {_DATA_DIR}. Unzip veldra_ops_pack.zip into data/."
    )
if str(_DATA_DIR) not in sys.path:
    sys.path.insert(0, str(_DATA_DIR))

import backend  # noqa: E402  (resolved from data/ on sys.path)

BackendError = backend.BackendError

__all__ = ["backend", "BackendError"]
