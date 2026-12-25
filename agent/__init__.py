"""Veldra Incident Response agent.

Starts the MCP server over stdio, reads the tool list from it, and runs a
think -> call tool -> observe loop (Gemini) until the task is done. It keeps the
conversation per session, injects the authenticated user, limits steps and log text,
and writes a trace per conversation. It never imports the backend directly.
"""
