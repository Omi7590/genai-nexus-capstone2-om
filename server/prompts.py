"""MCP prompts: reusable instructions the agent can pull in.

`incident_summary` is the capstone's suggested prompt: it lays out the investigation order and
the shape of a correct incident write-up for a firing alert.
"""
from __future__ import annotations

from server.app import mcp


@mcp.prompt(name="incident_summary",
            description="Guide the investigation of a firing alert and the incident write-up: find "
                        "the real cause (often another service), rate severity, and record it.")
def incident_summary(alert_id: str) -> str:
    return (
        f"You are the on-call incident response agent. An alert {alert_id} is firing in production. "
        "Investigate and write up the incident, following the Veldra policies.\n\n"
        "Investigate in this order:\n"
        f"1. Read the alert ({alert_id}): which service, metric and time did it fire for? Check "
        "whether an incident is already open for it (if so, add to that one, don't open another).\n"
        "2. Look at that service's metrics around the firing time to see when the problem started.\n"
        "3. Check its dependencies' metrics and logs over the same window; the real cause is often "
        "another service whose numbers moved first (e.g. checkout slows because payments slowed).\n"
        "4. List recent production deployments of all services: a release a few minutes before the "
        "start is the likely cause. Read the runbook for the service at fault.\n"
        "5. Rate severity with assess_severity on each affected service, taking the worst level.\n\n"
        "Then record it: open one incident linked to the alert, with the service at fault and the "
        "deployment ID (when a deployment caused it) in the summary. If the data shows no cause, say "
        "so and change nothing. Propose the fix per the change policy, but make a production change "
        "only with the incident lead's granted approval and (during a freeze) only for a Sev 1."
    )
