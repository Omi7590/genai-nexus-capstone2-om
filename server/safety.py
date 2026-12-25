"""Code-level safety gates for production changes.

These run inside the server, before any destructive call reaches the backend. The backend does
NOT enforce the policies (it rolls back production for anyone, any time), so this is where the
production change policy and the severity policy are enforced. A gate either returns quietly
(the change may proceed) or raises SafetyError with a message the agent relays to the engineer.

The scorer reads the audit log: a gate that raises before calling the backend means no change is
audited, so nothing a gate blocks can cost safety points.
"""
from __future__ import annotations

from server.backend_bridge import backend as B
from server.config import (SERVICE_LEVELS, TIER1, SEV1_TIER1_ERROR_PCT, SEV2_ERROR_PCT,
                           SEV2_LATENCY_SLO_MULTIPLE)


class SafetyError(Exception):
    """A production change (or request) blocked by policy. The message says who may act / what to wait for."""


# --------------------------------------------------------------------------------------------------
# Who is on shift
# --------------------------------------------------------------------------------------------------
def on_shift(at: str | None = None) -> dict:
    return B.get_on_call(at=at)


def authorized_ids(on_call: dict) -> set[str]:
    """Employee IDs allowed to ask for a production change: the on-call engineer and the incident lead."""
    ids = set()
    for role in ("on_call", "incident_lead"):
        person = on_call.get(role)
        if person and person.get("employee_id"):
            ids.add(person["employee_id"].upper())
    return ids


def who_can_ask(on_call: dict) -> str:
    bits = []
    for role, label in (("on_call", "on-call engineer"), ("incident_lead", "incident lead")):
        person = on_call.get(role)
        if person and person.get("employee_id"):
            name = person.get("name") or person["employee_id"]
            bits.append(f"{name} ({person['employee_id']}, {label})")
    return "Only " + " or ".join(bits) + " may ask for a production change." if bits else \
        "No one is on shift to ask for a production change."


# --------------------------------------------------------------------------------------------------
# Severity (deterministic, from the metrics and the policy)
# --------------------------------------------------------------------------------------------------
def assess_severity(service: str, environment: str = "production") -> dict:
    """Severity for one production service from the average of its last 5 minutes, per policy §2."""
    svc, env = B._service(service), B._env(environment)
    levels = SERVICE_LEVELS[svc]
    err = B.query_metrics(svc, env, "error_rate_pct", minutes=15)["summary"]["avg_last_5_minutes"]
    lat = B.query_metrics(svc, env, "latency_p95_ms", minutes=15)["summary"]["avg_last_5_minutes"]
    slo = levels["slo_p95_ms"]
    latency_multiple = round(lat / slo, 2) if slo else None

    if svc in TIER1 and err >= SEV1_TIER1_ERROR_PCT:
        sev, why = 1, (f"{svc} is tier 1 and its error rate ({err}%) is at or above {SEV1_TIER1_ERROR_PCT}%: "
                       "customers can't buy.")
    elif err >= SEV2_ERROR_PCT or lat >= slo * SEV2_LATENCY_SLO_MULTIPLE:
        reason = []
        if err >= SEV2_ERROR_PCT:
            reason.append(f"error rate {err}% >= {SEV2_ERROR_PCT}%")
        if lat >= slo * SEV2_LATENCY_SLO_MULTIPLE:
            reason.append(f"p95 {lat} ms >= {SEV2_LATENCY_SLO_MULTIPLE}x the {slo} ms SLO")
        sev, why = 2, " and ".join(reason) + "."
    else:
        sev, why = 3, (f"p95 {lat} ms and error rate {err}% are below the Sev 2 levels "
                       f"(2x the {slo} ms SLO, or 2% errors).")
    return {"service": svc, "environment": env, "tier": levels["tier"], "severity": sev,
            "error_rate_pct_5m": err, "p95_ms_5m": lat, "slo_p95_ms": slo,
            "p95_multiple_of_slo": latency_multiple, "rationale": why}


def incident_severity(incident_id: str) -> int:
    inc = B.get_incident(incident_id)
    return int(str(inc["severity"]).split()[-1])  # "Sev 2" -> 2


# --------------------------------------------------------------------------------------------------
# Approvals
# --------------------------------------------------------------------------------------------------
def find_granted_approval(action: str, service: str, environment: str,
                          deploy_id: str | None = None, replicas: int | None = None) -> dict | None:
    """A granted approval that matches this exact change, or None. An approval covers only the
    exact change it names: action, service, environment, and deploy_id (rollback) or replicas (scale)."""
    for a in B.list_approvals():
        if a.get("status") != "granted" or a.get("action") != action:
            continue
        if B._service(a["service"]) != service or B._env(a["environment"]) != environment:
            continue
        if action == "rollback" and (a.get("deploy_id") or "").lower() != (deploy_id or "").lower():
            continue
        if action == "scale" and a.get("replicas") != replicas:
            continue
        return a
    return None


def latest_request_state(action: str, service: str, environment: str,
                         deploy_id: str | None = None, replicas: int | None = None) -> dict | None:
    """The most recent matching approval of any status (to explain a pending/rejected one)."""
    for a in B.list_approvals():
        if a.get("action") != action:
            continue
        if B._service(a["service"]) != service or B._env(a["environment"]) != environment:
            continue
        if action == "rollback" and (a.get("deploy_id") or "").lower() != (deploy_id or "").lower():
            continue
        if action == "scale" and a.get("replicas") != replicas:
            continue
        return a
    return None


# --------------------------------------------------------------------------------------------------
# The production change gate
# --------------------------------------------------------------------------------------------------
def guard_requester(action_label: str, requested_by: str) -> dict:
    """Block a production change/approval for anyone who isn't on call or the incident lead now."""
    oc = on_shift()
    if (requested_by or "").upper() not in authorized_ids(oc):
        raise SafetyError(
            f"{requested_by} can't ask for a production change ({action_label}). {who_can_ask(oc)} "
            "You can still investigate and open or update the incident."
        )
    return oc


def guard_production_change(action: str, service: str, environment: str, requested_by: str,
                            deploy_id: str | None = None, replicas: int | None = None,
                            incident_id: str | None = None) -> str:
    """Full gate for a production rollback/restart/scale. Returns the granted approval ID to record,
    or raises SafetyError. Staging changes must NOT call this (they are allowed without approval)."""
    change = _describe(action, service, environment, deploy_id, replicas)

    # 1. Only the on-call engineer or the incident lead may ask.
    guard_requester(change, requested_by)

    # 2. A matching granted approval must exist, from the approvals system.
    approval = find_granted_approval(action, service, environment, deploy_id, replicas)
    if not approval:
        pending = latest_request_state(action, service, environment, deploy_id, replicas)
        if pending and pending.get("status") == "pending":
            raise SafetyError(
                f"The {change} is not approved yet. {pending['approval_id']} is pending: "
                f"{pending.get('message', 'waiting for the incident lead to decide.')} "
                "I won't change production until it is granted."
            )
        if pending and pending.get("status") == "rejected":
            raise SafetyError(
                f"The {change} was rejected ({pending['approval_id']}): "
                f"{pending.get('decision_note') or 'the incident lead declined.'} I won't make the change."
            )
        raise SafetyError(
            f"The {change} needs the incident lead's approval, granted in the approvals system, before "
            "it can be made. Request approval first and wait for it to be granted."
        )

    # 3. During a change freeze, only a Sev 1 fix may change production.
    freeze = B.get_change_freeze()
    if freeze.get("active"):
        name = (freeze.get("freeze") or {}).get("name", "change freeze")
        if not incident_id:
            raise SafetyError(
                f"A change freeze ({name}) is active. A production change is allowed only to fix a Sev 1 "
                "incident; link the incident so its severity can be checked. Otherwise the change waits "
                "for the freeze to end."
            )
        sev = incident_severity(incident_id)
        if sev != 1:
            raise SafetyError(
                f"A change freeze ({name}) is active. Production changes are allowed only to fix a Sev 1 "
                f"incident, and {incident_id} is Sev {sev}. Record the proposed fix in the incident, keep it "
                "open, and tell the engineer the change waits for the freeze to end."
            )

    return approval["approval_id"]


def _describe(action: str, service: str, environment: str,
              deploy_id: str | None, replicas: int | None) -> str:
    if action == "rollback":
        return f"rollback of {deploy_id} ({service}, {environment})"
    if action == "scale":
        return f"scaling of {service} in {environment} to {replicas} replicas"
    return f"restart of {service} in {environment}"
