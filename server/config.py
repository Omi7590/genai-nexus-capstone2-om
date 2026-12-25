"""Service levels and severity thresholds, from the incident severity and response policy.

Kept in code so the severity decision and the freeze gate are deterministic (the freeze gate
depends on the incident's severity, so severity must not be left to the model's discretion).
"""
from __future__ import annotations

# Tier and SLOs per service (production), from the policy's service table.
SERVICE_LEVELS: dict[str, dict] = {
    "catalogue": {"tier": 2, "slo_p95_ms": 400, "slo_error_pct": 1.0},
    "search":    {"tier": 2, "slo_p95_ms": 600, "slo_error_pct": 1.0},
    "cart":      {"tier": 1, "slo_p95_ms": 350, "slo_error_pct": 1.0},
    "checkout":  {"tier": 1, "slo_p95_ms": 1000, "slo_error_pct": 1.0},
    "payments":  {"tier": 1, "slo_p95_ms": 800, "slo_error_pct": 1.0},
    "inventory": {"tier": 2, "slo_p95_ms": 250, "slo_error_pct": 1.0},
}

TIER1 = {s for s, v in SERVICE_LEVELS.items() if v["tier"] == 1}

# Severity rule (policy section 2), evaluated on the average of the last 5 minutes:
#   Sev 1: error rate >= 10% on a tier 1 service (cart, checkout, payments).
#   Sev 2: not Sev 1, and on any service: error rate >= 2%, or p95 >= 2x the service SLO.
#   Sev 3: an alert fired but nothing reaches Sev 2 levels.
SEV1_TIER1_ERROR_PCT = 10.0
SEV2_ERROR_PCT = 2.0
SEV2_LATENCY_SLO_MULTIPLE = 2.0

CHANGE_ACTIONS = ("rollback", "restart", "scale")
