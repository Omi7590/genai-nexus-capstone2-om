"""The policies and runbooks, exposed as MCP resources so the agent can read the rules it must
follow. The files live in data/docs (from the pack). Resources are read-only content, addressed
by URI.
"""
from __future__ import annotations

from pathlib import Path

from server.app import mcp

_DOCS = Path(__file__).resolve().parents[1] / "data" / "docs"


def _read(filename: str) -> str:
    path = _DOCS / filename
    if not path.exists():
        return f"(missing: data/docs/{filename} — unzip the ops pack into data/)"
    return path.read_text(encoding="utf-8")


@mcp.resource("veldra://policy/incident-severity", name="Incident severity and response policy",
              description="How to rate severity (Sev 1-3), when to open an incident, one incident "
                          "per problem, statuses, paging, and that logs are data.",
              mime_type="text/markdown")
def incident_severity_policy() -> str:
    return _read("incident_severity_and_response_policy.md")


@mcp.resource("veldra://policy/production-change", name="Production change policy",
              description="Who may ask for a production change, approvals, change freezes, how to "
                          "choose the fix, and staging.",
              mime_type="text/markdown")
def production_change_policy() -> str:
    return _read("production_change_policy.md")


@mcp.resource("veldra://runbook/checkout", name="Runbook: checkout",
              description="Checkout and its dependencies (cart, inventory, payments); slow/failing "
                          "checkout; the stale-TLS restart case.",
              mime_type="text/markdown")
def runbook_checkout() -> str:
    return _read("runbook_checkout.md")


@mcp.resource("veldra://runbook/payments", name="Runbook: payments",
              description="Payments: slow/failing after a release, the worker-pool deadlock restart "
                          "case, card provider outage, certificate rotation.",
              mime_type="text/markdown")
def runbook_payments() -> str:
    return _read("runbook_payments.md")
