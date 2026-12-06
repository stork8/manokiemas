"""Tenant consent-settings checks. Policy choices derived from CISA ScubaGear (CC0)."""
from dataclasses import dataclass

from .snapshot import Snapshot

PASS, FAIL, MISSING = "pass", "fail", "missing"
LEGACY_USER_CONSENT = "managepermissiongrantsforself.microsoft-user-default-legacy"


@dataclass
class ConsentResult:
    check: dict
    status: str


def _rule(rule: str, snap: Snapshot) -> str:
    ap, acp = snap.authorization_policy, snap.admin_consent_policy
    if rule == "allowedToCreateApps_is_false":
        if not ap or "defaultUserRolePermissions" not in ap:
            return MISSING
        return PASS if ap["defaultUserRolePermissions"].get("allowedToCreateApps") is False else FAIL
    if rule == "user_consent_not_legacy":
        if not ap or "defaultUserRolePermissions" not in ap:
            return MISSING
        assigned = [p.lower() for p in ap["defaultUserRolePermissions"].get("permissionGrantPoliciesAssigned", [])]
        return FAIL if LEGACY_USER_CONSENT in assigned else PASS
    if rule == "admin_consent_workflow_enabled":
        if not acp or "isEnabled" not in acp:
            return MISSING
        return PASS if acp["isEnabled"] is True else FAIL
    raise ValueError(f"unknown rule {rule}")


def evaluate(checks: list, snap: Snapshot) -> list:
    return [ConsentResult(c, _rule(c["rule"], snap)) for c in checks]
