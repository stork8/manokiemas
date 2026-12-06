"""Tenant consent-settings checks. Policy choices derived from CISA ScubaGear (CC0)."""
from dataclasses import dataclass

from .snapshot import Snapshot

PASS, FAIL, MISSING = "pass", "fail", "missing"
LEGACY_USER_CONSENT = "managepermissiongrantsforself.microsoft-user-default-legacy"

# Graph v1.0 stores the assigned user-consent policies on
# defaultUserRolePermissions.permissionGrantPoliciesAssigned
# (https://learn.microsoft.com/en-us/graph/api/resources/defaultuserrolepermissions?view=graph-rest-1.0).
# The beta API uses the sibling name permissionGrantPolicyIdsAssignedToDefaultUserRole
# on authorizationPolicy itself
# (https://learn.microsoft.com/en-us/graph/api/resources/authorizationpolicy?view=graph-rest-beta).
# We accept both so a snapshot taken from either API still evaluates.
V1_GRANT_POLICIES = "permissionGrantPoliciesAssigned"
BETA_GRANT_POLICIES = "permissionGrantPolicyIdsAssignedToDefaultUserRole"


@dataclass
class ConsentResult:
    check: dict
    status: str


def assigned_grant_policies(ap: dict) -> list | None:
    """Return the assigned user-consent policy IDs, or None if neither field is present."""
    if not ap:
        return None
    durp = ap.get("defaultUserRolePermissions") or {}
    if V1_GRANT_POLICIES in durp:
        return list(durp.get(V1_GRANT_POLICIES) or [])
    if BETA_GRANT_POLICIES in ap:
        return list(ap.get(BETA_GRANT_POLICIES) or [])
    if BETA_GRANT_POLICIES in durp:
        return list(durp.get(BETA_GRANT_POLICIES) or [])
    return None


def _rule(rule: str, snap: Snapshot) -> str:
    ap, acp = snap.authorization_policy, snap.admin_consent_policy
    if rule == "allowedToCreateApps_is_false":
        if not ap or not isinstance(ap.get("defaultUserRolePermissions"), dict):
            return MISSING
        if "allowedToCreateApps" not in ap["defaultUserRolePermissions"]:
            return MISSING
        return PASS if ap["defaultUserRolePermissions"].get("allowedToCreateApps") is False else FAIL
    if rule == "user_consent_not_legacy":
        assigned = assigned_grant_policies(ap) if ap else None
        if assigned is None:
            return MISSING
        return FAIL if LEGACY_USER_CONSENT in [p.lower() for p in assigned] else PASS
    if rule == "admin_consent_workflow_enabled":
        if not acp or "isEnabled" not in acp:
            return MISSING
        return PASS if acp["isEnabled"] is True else FAIL
    raise ValueError(f"unknown rule {rule}")


def evaluate(checks: list, snap: Snapshot) -> list:
    return [ConsentResult(c, _rule(c["rule"], snap)) for c in checks]
