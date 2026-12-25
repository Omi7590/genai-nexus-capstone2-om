"""Start the MCP server over stdio:  python -m server"""
from __future__ import annotations

from server.app import mcp

if __name__ == "__main__":
    mcp.run()
