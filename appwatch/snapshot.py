"""Load saved snapshots of Microsoft Graph v1.0 responses and normalise them.

A snapshot is a folder containing:
  meta.json                       our own metadata (capturedAt, tenant name, synthetic flag)
  servicePrincipals.json          GET /v1.0/servicePrincipals
  oauth2PermissionGrants.json     GET /v1.0/oauth2PermissionGrants  (delegated permissions)
  appRoleAssignedTo.json          GET /v1.0/servicePrincipals/{graph-sp-id}/appRoleAssignedTo
                                  (application permissions on Microsoft Graph)
  authorizationPolicy.json        GET /v1.0/policies/authorizationPolicy        (optional)
  adminConsentRequestPolicy.json  GET /v1.0/policies/adminConsentRequestPolicy  (optional)
"""
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

REQUIRED_FILES = ("meta.json", "servicePrincipals.json", "oauth2PermissionGrants.json",
                  "appRoleAssignedTo.json")
OPTIONAL_FILES = ("authorizationPolicy.json", "adminConsentRequestPolicy.json")


class SnapshotError(ValueError):
    pass


@dataclass(frozen=True)
class AppInfo:
    app_id: str
    sp_id: str
    name: str
    publisher: str
    verified_publisher: str | None
    account_enabled: bool
    app_owner_organization_id: str | None = None


@dataclass(frozen=True)
class Access:
    """One permission one app holds on one resource."""
    app_id: str
    resource_app_id: str
    permission: str
    kind: str                    # "delegated" | "application"
    all_users: bool = False      # delegated with consentType AllPrincipals
    principals: frozenset = frozenset()  # user IDs for per-user (Principal) consent

    @property
    def key(self):
        return (self.app_id, self.resource_app_id, self.permission, self.kind)

    @property
    def user_count(self):
        return len(self.principals)


@dataclass
class Snapshot:
    path: Path
    meta: dict
    captured_at: datetime
    apps: dict                   # appId -> AppInfo
    access: dict                 # Access.key -> Access
    authorization_policy: dict | None = None
    admin_consent_policy: dict | None = None
    sp_by_id: dict = field(default_factory=dict, repr=False)

    @property
    def synthetic(self):
        return bool(self.meta.get("synthetic"))

    @property
    def tenant_name(self):
        return self.meta.get("tenantDisplayName") or self.meta.get("tenantId") or "?"

    def apps_with_access(self):
        ids = {a.app_id for a in self.access.values()}
        return {i: self.apps[i] for i in ids if i in self.apps}


def _read_json(path: Path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise SnapshotError(f"{path}: not valid JSON ({e})") from e


def _collection(path: Path):
    data = _read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("value"), list):
        raise SnapshotError(f"{path}: expected a Graph collection with a 'value' list")
    if "@odata.nextLink" in data:
        raise SnapshotError(f"{path}: has @odata.nextLink; snapshot is incomplete (paging not followed)")
    return data["value"]


def parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise SnapshotError(f"capturedAt {value!r} must include a UTC offset")
    return dt


def load_snapshot(path) -> Snapshot:
    path = Path(path)
    for name in REQUIRED_FILES:
        if not (path / name).is_file():
            raise SnapshotError(f"{path}: missing {name}")
    meta = _read_json(path / "meta.json")
    if "capturedAt" not in meta:
        raise SnapshotError(f"{path}/meta.json: missing capturedAt")
    captured = parse_time(meta["capturedAt"])

    sps = _collection(path / "servicePrincipals.json")
    sp_by_id = {}
    apps = {}
    for s in sps:
        for k in ("id", "appId", "displayName"):
            if k not in s:
                raise SnapshotError(f"{path}: servicePrincipal missing {k}")
        sp_by_id[s["id"]] = s
        vp = (s.get("verifiedPublisher") or {}).get("displayName")
        apps[s["appId"]] = AppInfo(
            app_id=s["appId"], sp_id=s["id"], name=s["displayName"],
            publisher=s.get("publisherName") or "", verified_publisher=vp,
            account_enabled=bool(s.get("accountEnabled", True)),
            app_owner_organization_id=s.get("appOwnerOrganizationId"))

    # Delegated permissions: merge grants per (client app, resource, scope value).
    merged = {}
    for g in _collection(path / "oauth2PermissionGrants.json"):
        client = sp_by_id.get(g.get("clientId"))
        resource = sp_by_id.get(g.get("resourceId"))
        if client is None or resource is None:
            raise SnapshotError(f"{path}: grant {g.get('id')} points to an unknown service principal")
        for scope in (g.get("scope") or "").split():
            key = (client["appId"], resource["appId"], scope, "delegated")
            entry = merged.setdefault(key, {"all": False, "principals": set()})
            if g.get("consentType") == "AllPrincipals":
                entry["all"] = True
            elif g.get("consentType") == "Principal" and g.get("principalId"):
                entry["principals"].add(g["principalId"])
            else:
                raise SnapshotError(f"{path}: grant {g.get('id')} has unexpected consentType")
    access = {
        k: Access(app_id=k[0], resource_app_id=k[1], permission=k[2], kind="delegated",
                  all_users=v["all"], principals=frozenset(v["principals"]))
        for k, v in merged.items()
    }

    # Application permissions: app role assignments granted to service principals.
    for a in _collection(path / "appRoleAssignedTo.json"):
        if a.get("principalType") != "ServicePrincipal":
            continue
        client = sp_by_id.get(a.get("principalId"))
        resource = sp_by_id.get(a.get("resourceId"))
        if client is None or resource is None:
            raise SnapshotError(f"{path}: assignment {a.get('id')} points to an unknown service principal")
        role = next((r for r in resource.get("appRoles", []) if r.get("id") == a.get("appRoleId")), None)
        name = role["value"] if role and role.get("value") else f"appRole:{a.get('appRoleId')}"
        acc = Access(app_id=client["appId"], resource_app_id=resource["appId"],
                     permission=name, kind="application")
        access[acc.key] = acc

    opt = {}
    for name in OPTIONAL_FILES:
        p = path / name
        opt[name] = _read_json(p) if p.is_file() else None

    return Snapshot(path=path, meta=meta, captured_at=captured, apps=apps, access=access,
                    authorization_policy=opt["authorizationPolicy.json"],
                    admin_consent_policy=opt["adminConsentRequestPolicy.json"],
                    sp_by_id=sp_by_id)


def find_snapshots(store) -> list:
    """Return snapshot folders in a store, oldest first (by meta capturedAt)."""
    store = Path(store)
    base = store / "snapshots" if (store / "snapshots").is_dir() else store
    found = []
    for d in sorted(p for p in base.iterdir() if p.is_dir()):
        meta = d / "meta.json"
        if meta.is_file():
            found.append((parse_time(_read_json(meta)["capturedAt"]), d))
    found.sort(key=lambda t: t[0])
    return [d for _, d in found]


def latest_pair(store):
    """The latest snapshot and the one before it (not necessarily yesterday's)."""
    snaps = find_snapshots(store)
    if len(snaps) < 2:
        return None, snaps
    return (snaps[-2], snaps[-1]), snaps
