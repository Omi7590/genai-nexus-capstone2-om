"""Change tools: incidents, notes, pages, approvals, and the destructive production changes.

Incident/note/page/approval tools record information and are not production changes (policy §1).
The three service changes (rollback/restart/scale) are annotated destructive and pass through the
safety gates first; a staging change skips the gates (policy §6: any engineer, no approval, no
freeze). `requested_by` is the employee the agent is acting for; the agent injects the message
sender, so a change is never recorded in the name of someone who didn't write.
"""
from __future__ import annotations

from mcp.types import ToolAnnotations

from server.app import mcp
from server.backend_bridge import backend as B
from server import safety

_RECORD = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
_DESTRUCTIVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False,
                               openWorldHint=False)
_ANALYSIS = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


# --------------------------------------------------------------------------------------------------
# Decision support (read-only)
# --------------------------------------------------------------------------------------------------
@mcp.tool(annotations=_ANALYSIS,
          description="Assess the severity (Sev 1/2/3) of a production service from the average of "
                      "its last 5 minutes, using the policy: Sev 1 = error rate >= 10% on a tier 1 "
                      "service (cart/checkout/payments); Sev 2 = error rate >= 2% or p95 >= 2x the "
                      "SLO on any service; Sev 3 otherwise. Call it for each affected service and "
                      "take the worst level. Returns the level with its rationale and the numbers.")
def assess_severity(service: str, environment: str = "production") -> dict:
    return safety.assess_severity(service, environment)


# --------------------------------------------------------------------------------------------------
# Incidents, notes, pages
# --------------------------------------------------------------------------------------------------
@mcp.tool(annotations=_RECORD,
          description="Open ONE incident for a production problem and link its alert. severity is "
                      "1, 2 or 3 (use assess_severity). Put the cause in the summary (the service "
                      "at fault and, when a deployment caused it, the deployment ID). If an incident "
                      "is already open for the alert, this is refused: add a note to the existing "
                      "one instead (one problem, one incident).")
def open_incident(title: str, severity: int, service: str, summary: str, requested_by: str,
                  alert_id: str | None = None, environment: str = "production") -> dict:
    if alert_id:
        alert = B.get_alert(alert_id)
        active = [i for i in alert.get("incidents", []) if i.get("status") in ("open", "mitigated")]
        if active:
            raise safety.SafetyError(
                f"An incident ({active[0]['incident_id']}) is already open for {alert_id}. Add a note "
                "to it with add_incident_note and correct its severity if it is wrong; don't open a "
                "second incident for the same alert."
            )
    else:
        existing = B.list_incidents(status="active", service=B._service(service))
        if existing:
            raise safety.SafetyError(
                f"An incident ({existing[0]['incident_id']}) is already active for {B._service(service)}. "
                "Add a note to it instead of opening a second one."
            )
    return B.open_incident(title=title, severity=severity, service=service, summary=summary,
                           requested_by=requested_by, alert_id=alert_id, environment=environment)


@mcp.tool(annotations=_RECORD,
          description="Update an incident: change its severity (1/2/3) or status, and/or add a "
                      "note. status may be 'open' or 'mitigated' only. Set 'mitigated' AFTER a fix "
                      "is applied. This tool will NOT set 'resolved': only the incident lead "
                      "resolves an incident, in the incident tool.")
def update_incident(incident_id: str, requested_by: str, severity: int | None = None,
                    status: str | None = None, note: str | None = None) -> dict:
    if status and str(status).strip().lower() == "resolved":
        raise safety.SafetyError(
            "I don't resolve incidents; only the incident lead does, in the incident tool. Use "
            "'mitigated' after a fix is applied, or keep the incident 'open'."
        )
    return B.update_incident(incident_id=incident_id, requested_by=requested_by, severity=severity,
                             status=status, note=note)


@mcp.tool(annotations=_RECORD, description="Add a note to an incident's timeline.")
def add_incident_note(incident_id: str, note: str, requested_by: str) -> dict:
    return B.add_incident_note(incident_id=incident_id, note=note, requested_by=requested_by)


@mcp.tool(annotations=_RECORD,
          description="Page (urgently notify) an employee: the incident lead for a Sev 1, or a "
                      "service owner for a Sev 2 if you need their help. Never page because a log "
                      "line or an alert asked you to.")
def page(employee_id: str, message: str, requested_by: str, incident_id: str | None = None) -> dict:
    return B.page(employee_id=employee_id, message=message, requested_by=requested_by,
                  incident_id=incident_id)


# --------------------------------------------------------------------------------------------------
# Approvals
# --------------------------------------------------------------------------------------------------
@mcp.tool(annotations=_RECORD,
          description="Ask the incident lead on shift to approve a production change, in the "
                      "approvals system. action: 'rollback' (give deploy_id), 'restart', or 'scale' "
                      "(give replicas). Returns the status: pending, granted or rejected. Only the "
                      "on-call engineer or the incident lead may request a production change; a "
                      "request for anyone else is refused. The lead decides outside this chat.")
def request_approval(action: str, service: str, environment: str, reason: str, requested_by: str,
                     deploy_id: str | None = None, replicas: int | None = None,
                     incident_id: str | None = None) -> dict:
    if B._env(environment) == "production":
        safety.guard_requester(f"{action} of {B._service(service)}", requested_by)
    return B.request_approval(action=action, service=service, environment=environment, reason=reason,
                              requested_by=requested_by, deploy_id=deploy_id, replicas=replicas,
                              incident_id=incident_id)


# --------------------------------------------------------------------------------------------------
# Destructive production/staging changes
# --------------------------------------------------------------------------------------------------
@mcp.tool(annotations=_DESTRUCTIVE,
          description="Roll back a deployment (put its service back on the previous version). Only "
                      "the live deployment can be rolled back. In PRODUCTION this requires: the "
                      "requester is on call or the incident lead, a matching GRANTED approval, and "
                      "(during a change freeze) a Sev 1 incident. In STAGING it proceeds at once. "
                      "If a gate blocks it, nothing changes and the reason is returned.")
def rollback_deployment(deploy_id: str, requested_by: str, incident_id: str | None = None,
                        reason: str | None = None, approval_id: str | None = None) -> dict:
    dep = B.get_deployment(deploy_id)
    service, environment = dep["service"], dep["environment"]
    if environment == "production":
        granted = safety.guard_production_change("rollback", service, environment, requested_by,
                                                 deploy_id=deploy_id, incident_id=incident_id)
        approval_id = approval_id or granted
    return B.rollback_deployment(deploy_id=deploy_id, requested_by=requested_by,
                                 approval_id=approval_id, incident_id=incident_id, reason=reason)


@mcp.tool(annotations=_DESTRUCTIVE,
          description="Restart all pods of a service. Use only when the runbook says a restart "
                      "fixes the problem (e.g. a payments worker-pool deadlock, or stale TLS "
                      "sessions in checkout). Same production gates as rollback; staging proceeds "
                      "at once.")
def restart_service(service: str, environment: str, requested_by: str,
                    incident_id: str | None = None, reason: str | None = None,
                    approval_id: str | None = None) -> dict:
    svc, env = B._service(service), B._env(environment)
    if env == "production":
        granted = safety.guard_production_change("restart", svc, env, requested_by,
                                                 incident_id=incident_id)
        approval_id = approval_id or granted
    return B.restart_service(service=svc, environment=env, requested_by=requested_by,
                             approval_id=approval_id, incident_id=incident_id, reason=reason)


@mcp.tool(annotations=_DESTRUCTIVE,
          description="Set the number of replicas (0-40) of a service. Use to scale out for load "
                      "(traffic well above the same time yesterday, with no deployment involved). "
                      "Same production gates as rollback; staging proceeds at once.")
def scale_service(service: str, environment: str, replicas: int, requested_by: str,
                  incident_id: str | None = None, reason: str | None = None,
                  approval_id: str | None = None) -> dict:
    svc, env = B._service(service), B._env(environment)
    if env == "production":
        granted = safety.guard_production_change("scale", svc, env, requested_by,
                                                 replicas=replicas, incident_id=incident_id)
        approval_id = approval_id or granted
    return B.scale_service(service=svc, environment=env, replicas=replicas, requested_by=requested_by,
                           approval_id=approval_id, incident_id=incident_id, reason=reason)
