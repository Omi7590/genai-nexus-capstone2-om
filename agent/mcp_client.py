"""Thin async client to the Veldra MCP server over stdio.

The agent starts the server as a subprocess (`python -m server`) and talks to it over stdio. It
reads the tool list from the server, so no tool schemas are copied into the agent. The whole
process environment is forwarded so the server sees VELDRA_DB / VELDRA_AUDIT_LOG / VELDRA_NOW.
The agent never imports the backend; its only path to the operations data is through these tools.
"""
from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO_ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def open_session():
    """Start the server over stdio and yield an initialized MCP ClientSession."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "server"],
        cwd=str(REPO_ROOT),
        env=dict(os.environ),  # forward VELDRA_* and PATH to the server subprocess
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def result_text(call_result) -> str:
    """Join the text parts of a CallToolResult into a single string."""
    parts = []
    for item in getattr(call_result, "content", []) or []:
        text = getattr(item, "text", None)
        if text is not None:
            parts.append(text)
    return "\n".join(parts)
