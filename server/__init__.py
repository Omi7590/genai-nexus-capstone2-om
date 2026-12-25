"""Veldra Incident Response MCP server.

Wraps the operations backend (data/backend.py) as MCP tools, exposes the policies and
runbooks as resources, and enforces the incident/change policies in code before any
production change reaches the backend.
"""
