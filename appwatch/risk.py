"""Turn changes into prioritised findings ("do this first") using the catalogue."""
from dataclasses import dataclass, field

from .catalogue import Catalogue
from .diff import ADDITIVE, NEW_APP, DiffResult
from .snapshot import Access, Snapshot

RISK_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, None: 2}  # None = not in catalogue
RISK_WEIGHT = {"critical": 40, "high": 30, "medium": 15, "low": 5, None: 15}
RISKY_LEVELS = ("high", "critical")

BONUS_APPLICATION = 15   # acts with nobody signed in
BONUS_TENANT_WIDE = 10   # covers everyone (AllPrincipals or application permission)
BONUS_UNVERIFIED = 10    # publisher not verified, and not Microsoft-owned
SCORE_MICROSOFT_OWNED = -20  # still listed and explained, but not treated as alarming
BONUS_NEW_APP = 10       # app appeared since the previous snapshot
BONUS_PERSISTENT = 5     # also holds offline_access next to a high-risk delegated permission


def risk_level(catalogue: Catalogue, permission: str, kind: str):
    """Catalogue risk level, or None when the permission is not in the catalogue."""
    return catalogue.risk_for(permission, kind)


def is_risky(catalogue: Catalogue, permission: str, kind: str) -> bool:
    level = risk_level(catalogue, permission, kind)
    return level is None or level in RISKY_LEVELS


@dataclass
class PermissionView:
    access: Access
    level: str | None            # None means "not in catalogue"
    is_new: bool = False         # added or widened in this comparison
    change_type: str | None = None


@dataclass
class Finding:
    app: object                  # AppInfo
    changes: list
    permissions: list            # PermissionView for changed permissions (risk-sorted)
    context_permissions: list    # app's other current permissions
    score: int = 0
    rank: int = 0
    known_app: dict | None = None
    revoke_routes: tuple = ()    # subset of ("admin_consent", "user_consent")

    @property
    def highest_level(self):
        return max((p.level for p in self.permissions), key=lambda l: RISK_ORDER[l])


@dataclass
class InventoryRow:
    app: object
    permissions: list            # PermissionView, risk-sorted
    is_new: bool
    known_app: dict | None

    @property
    def highest_level(self):
        return max((p.level for p in self.permissions), key=lambda l: RISK_ORDER[l])


@dataclass
class Assessment:
    findings: list = field(default_factory=list)       # risky additive changes, ranked
    other_changes: list = field(default_factory=list)  # everything else
    inventory: list = field(default_factory=list)


def _sort_perms(views):
    return sorted(views, key=lambda v: (-RISK_ORDER[v.level], v.access.kind, v.access.permission))


def _revoke_routes(accesses):
    routes = []
    if any(a.kind == "application" or a.all_users for a in accesses):
        routes.append("admin_consent")
    if any(a.kind == "delegated" and not a.all_users for a in accesses):
        routes.append("user_consent")
    return tuple(routes)


def score_finding(f: Finding, is_new_app: bool, catalogue: Catalogue | None = None) -> int:
    accesses = [p.access for p in f.permissions]
    score = max(RISK_WEIGHT[p.level] for p in f.permissions)
    if any(a.kind == "application" for a in accesses):
        score += BONUS_APPLICATION
    if any(a.kind == "application" or a.all_users for a in accesses):
        score += BONUS_TENANT_WIDE
    microsoft_owned = catalogue.is_microsoft_owned(f.app) if catalogue else False
    if microsoft_owned:
        score += SCORE_MICROSOFT_OWNED
    elif not f.app.verified_publisher:
        score += BONUS_UNVERIFIED
    if is_new_app:
        score += BONUS_NEW_APP
    all_perms = {(p.access.permission, p.access.kind) for p in f.permissions + f.context_permissions}
    has_high_delegated = any(p.level in RISKY_LEVELS and p.access.kind == "delegated" for p in f.permissions)
    if ("offline_access", "delegated") in all_perms and has_high_delegated:
        score += BONUS_PERSISTENT
    return score


def assess(diff: DiffResult, catalogue: Catalogue) -> Assessment:
    latest: Snapshot = diff.latest
    result = Assessment()

    by_app = {}
    for c in diff.changes:
        by_app.setdefault(c.app_id, []).append(c)

    findings = []
    for app_id, changes in by_app.items():
        additive = [c for c in changes if c.type in ADDITIVE]
        risky = [c for c in additive if is_risky(catalogue, c.permission, c.kind)]
        rest = [c for c in changes if c not in risky]
        if not risky:
            result.other_changes.extend(rest)
            continue
        # Non-risky permissions of a new app are shown as context in its finding.
        result.other_changes.extend(c for c in rest if c.type != NEW_APP)
        app = latest.apps[app_id]
        changed_keys = {c.after.key for c in risky}
        perms = _sort_perms([PermissionView(c.after, risk_level(catalogue, c.permission, c.kind),
                                            True, c.type) for c in risky])
        context = _sort_perms([PermissionView(a, risk_level(catalogue, a.permission, a.kind))
                               for a in latest.access.values()
                               if a.app_id == app_id and a.key not in changed_keys])
        f = Finding(app=app, changes=risky, permissions=perms, context_permissions=context,
                    known_app=catalogue.apps.get(app_id),
                    revoke_routes=_revoke_routes([p.access for p in perms]))
        f.score = score_finding(f, any(c.type == NEW_APP for c in risky), catalogue)
        findings.append(f)

    findings.sort(key=lambda f: (-f.score, f.app.name.lower()))
    for i, f in enumerate(findings, 1):
        f.rank = i
    result.findings = findings

    new_keys = {c.after.key: c.type for c in diff.additive}
    for app_id, app in latest.apps_with_access().items():
        views = _sort_perms([PermissionView(a, risk_level(catalogue, a.permission, a.kind),
                                            a.key in new_keys, new_keys.get(a.key))
                             for a in latest.access.values() if a.app_id == app_id])
        result.inventory.append(InventoryRow(app, views, app_id in diff.new_app_ids,
                                             catalogue.apps.get(app_id)))
    result.inventory.sort(key=lambda r: (-RISK_ORDER[r.highest_level], r.app.name.lower()))
    return result
