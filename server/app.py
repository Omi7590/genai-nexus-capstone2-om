"""The Veldra Incident Response MCP server.

Built with FastMCP (official MCP Python SDK). This module registers the tools, resources and
prompts. Read tools are annotated read-only; the change tools that touch production
(rollback/restart/scale) are annotated destructive and go through the safety gates first.

Run over stdio with:  python -m server
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from server.backend_bridge import backend as B

mcp = FastMCP("veldra-ops")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
          description="The current time (UTC) the operations data is a snapshot of. "
                      "Every other tool reads and acts as of this moment.")
def get_now() -> str:
    return B.now()


# Read tools, change tools, resources and prompts are registered in the modules below.
# Importing them attaches their handlers to `mcp`.
from server import tools_read  # noqa: E402,F401
from server import tools_change  # noqa: E402,F401
from server import resources  # noqa: E402,F401
from server import prompts  # noqa: E402,F401
