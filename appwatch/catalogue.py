"""Load and validate the open catalogue (catalogue/*.json, CC BY 4.0)."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import SUPPORTED
from .paths import CATALOGUE_DIR

RISK_LEVELS = ("low", "medium", "high", "critical")
KINDS = ("delegated", "application")
GUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
KNOWN_RULES = ("allowedToCreateApps_is_false", "user_consent_not_legacy",
               "admin_consent_workflow_enabled")
REVOKE_SECTIONS = ("open", "disable_signin", "delete_app", "after", "advanced",
                   "microsoft_owned_note", "microsoft_admin_tool")
KNOWN_ADMIN_TOOL_IDS = {
    "14d82eec-204b-4c2f-b7e8-296a70dab67e",  # Graph Command Line Tools
    "de8bc8b5-d9f9-48b1-a8ad-b748da725064",  # Graph Explorer
}
KNOWN_MS_TENANTS = {
    "f8cdef31-a31e-4b4a-93e4-5f571e91255a",  # Microsoft Services
    "72f988bf-86f1-41af-91ab-2d7cd011db47",  # Microsoft
}


class CatalogueError(ValueError):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class Catalogue:
    permissions: dict          # name -> entry
    apps: dict                 # appId -> entry
    consent_checks: list
    consent_source: dict
    revoke: dict
    risk_levels: dict
    microsoft_tenant_ids: frozenset = frozenset()
    microsoft_tenants: list = field(default_factory=list)
    microsoft_admin_tool_ids: frozenset = frozenset()
    microsoft_admin_tools: list = field(default_factory=list)
    raw: dict = field(default_factory=dict, repr=False)

    def is_microsoft_owned(self, app) -> bool:
        """True if appOwnerOrganizationId is a documented Microsoft first-party tenant."""
        tid = (getattr(app, "app_owner_organization_id", None) or "").lower()
        return tid in self.microsoft_tenant_ids

    def is_microsoft_admin_tool(self, app) -> bool:
        """True if the app is Microsoft-owned and its appId is on the admin-tools allowlist."""
        if not self.is_microsoft_owned(app):
            return False
        return (getattr(app, "app_id", "") or "").lower() in self.microsoft_admin_tool_ids

    def permission(self, name):
        return self.permissions.get(name)

    def risk_for(self, name, kind):
        entry = self.permissions.get(name)
        if not entry:
            return None
        return entry["risk"].get(kind)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _need_langs(obj, where, errors, nested_keys=None):
    if not isinstance(obj, dict):
        errors.append(f"{where}: must be an object with language keys")
        return
    for lang in SUPPORTED:
        val = obj.get(lang)
        if nested_keys:
            if not isinstance(val, dict):
                errors.append(f"{where}.{lang}: missing")
                continue
            for k in nested_keys:
                if not isinstance(val.get(k), str) or not val.get(k).strip():
                    errors.append(f"{where}.{lang}.{k}: missing or empty")
        elif isinstance(val, list):
            if not val or not all(isinstance(s, str) and s.strip() for s in val):
                errors.append(f"{where}.{lang}: empty list or empty step")
        elif not isinstance(val, str) or not val.strip():
            errors.append(f"{where}.{lang}: missing or empty")


def validate(raw: dict) -> list:
    """Return a list of human-readable problems. Empty list means valid."""
    errors = []
    perms = raw.get("permissions", {})
    if perms.get("licence") != "CC-BY-4.0":
        errors.append("permissions.json: licence must be CC-BY-4.0")
    if not perms.get("basis", {}).get("url", "").startswith("https://learn.microsoft.com/"):
        errors.append("permissions.json: basis.url must link to Microsoft Learn")
    for lvl in RISK_LEVELS:
        _need_langs(perms.get("riskLevels", {}).get(lvl), f"riskLevels.{lvl}", errors)
    seen = set()
    for i, p in enumerate(perms.get("permissions", [])):
        where = f"permissions[{i}]({p.get('name', '?')})"
        name = p.get("name")
        if not name:
            errors.append(f"{where}: name missing")
            continue
        if name in seen:
            errors.append(f"{where}: duplicate name")
        seen.add(name)
        kinds = list(p.get("risk", {}).keys())
        if not kinds or any(k not in KINDS for k in kinds):
            errors.append(f"{where}: risk must have delegated and/or application keys")
        for k in kinds:
            if p["risk"][k] not in RISK_LEVELS:
                errors.append(f"{where}: risk.{k} must be one of {RISK_LEVELS}")
            pid = p.get("ids", {}).get(k)
            if not (isinstance(pid, str) and GUID_RE.match(pid)):
                errors.append(f"{where}: ids.{k} must be a GUID")
            if not isinstance(p.get("adminConsentRequired", {}).get(k), bool):
                errors.append(f"{where}: adminConsentRequired.{k} must be true/false")
        if "application" in kinds and p.get("adminConsentRequired", {}).get("application") is not True:
            errors.append(f"{where}: application permissions always need admin consent")
        _need_langs(p.get("explain"), f"{where}.explain", errors, nested_keys=kinds)
        _need_langs(p.get("whyItMatters"), f"{where}.whyItMatters", errors)
        if not str(p.get("reference", "")).startswith("https://learn.microsoft.com/"):
            errors.append(f"{where}: reference must link to Microsoft Learn")

    apps = raw.get("apps", {})
    if apps.get("licence") != "CC-BY-4.0":
        errors.append("apps.json: licence must be CC-BY-4.0")
    for i, a in enumerate(apps.get("apps", [])):
        where = f"apps[{i}]({a.get('name', '?')})"
        if not (isinstance(a.get("appId"), str) and GUID_RE.match(a["appId"])):
            errors.append(f"{where}: appId must be a GUID (apps are matched by appId only)")
        for k in ("name", "publisher", "kind", "source"):
            if not a.get(k):
                errors.append(f"{where}: {k} missing")
        _need_langs(a.get("notes"), f"{where}.notes", errors)

    cs = raw.get("consent", {})
    if cs.get("licence") != "CC-BY-4.0":
        errors.append("consent-settings.json: licence must be CC-BY-4.0")
    if "ScubaGear" not in cs.get("derivedFrom", {}).get("name", ""):
        errors.append("consent-settings.json: derivedFrom must credit ScubaGear")
    for i, c in enumerate(cs.get("checks", [])):
        where = f"checks[{i}]({c.get('id', '?')})"
        if c.get("rule") not in KNOWN_RULES:
            errors.append(f"{where}: unknown rule {c.get('rule')!r}")
        if not str(c.get("scubaPolicy", "")).startswith("MS.AAD."):
            errors.append(f"{where}: scubaPolicy must name a ScubaGear MS.AAD policy")
        if not str(c.get("scubaUrl", "")).startswith("https://github.com/cisagov/ScubaGear"):
            errors.append(f"{where}: scubaUrl must link to ScubaGear")
        for k in ("title", "explainFail", "explainPass", "fix"):
            _need_langs(c.get(k), f"{where}.{k}", errors)

    rv = raw.get("revoke", {})
    if rv.get("licence") != "CC-BY-4.0":
        errors.append("revoke-steps.json: licence must be CC-BY-4.0")
    for s in REVOKE_SECTIONS:
        _need_langs(rv.get("steps", {}).get(s), f"revoke.steps.{s}", errors)

    mt = raw.get("microsoft_tenants", {})
    if mt.get("licence") != "CC-BY-4.0":
        errors.append("microsoft-tenants.json: licence must be CC-BY-4.0")
    ids = set()
    for i, ten in enumerate(mt.get("tenants", [])):
        where = f"microsoft-tenants[{i}]({ten.get('name', '?')})"
        tid = (ten.get("id") or "").lower()
        if not GUID_RE.match(tid):
            errors.append(f"{where}: id must be a GUID")
            continue
        if tid in ids:
            errors.append(f"{where}: duplicate tenant id")
        ids.add(tid)
        if not ten.get("name"):
            errors.append(f"{where}: name missing")
        sources = ten.get("sources") or []
        if not sources:
            errors.append(f"{where}: at least one source is required")
        for j, src in enumerate(sources):
            if not str(src.get("url", "")).startswith("https://learn.microsoft.com/"):
                errors.append(f"{where}.sources[{j}]: url must link to Microsoft Learn")
            if not (src.get("what") or "").strip():
                errors.append(f"{where}.sources[{j}]: what is missing")
    missing = KNOWN_MS_TENANTS - ids
    if missing:
        errors.append("microsoft-tenants.json: missing documented tenant id(s): " + ", ".join(sorted(missing)))

    at = raw.get("microsoft_admin_tools", {})
    if at.get("licence") != "CC-BY-4.0":
        errors.append("microsoft-admin-tools.json: licence must be CC-BY-4.0")
    tool_ids = set()
    for i, tool in enumerate(at.get("apps", [])):
        where = f"microsoft-admin-tools[{i}]({tool.get('name', '?')})"
        aid = (tool.get("appId") or "").lower()
        if not GUID_RE.match(aid):
            errors.append(f"{where}: appId must be a GUID")
            continue
        if aid in tool_ids:
            errors.append(f"{where}: duplicate appId")
        tool_ids.add(aid)
        if not tool.get("name"):
            errors.append(f"{where}: name missing")
        sources = tool.get("sources") or []
        if not sources:
            errors.append(f"{where}: at least one source is required")
        for j, src in enumerate(sources):
            if not str(src.get("url", "")).startswith("https://learn.microsoft.com/"):
                errors.append(f"{where}.sources[{j}]: url must link to Microsoft Learn")
            if not (src.get("what") or "").strip():
                errors.append(f"{where}.sources[{j}]: what is missing")
    missing_tools = KNOWN_ADMIN_TOOL_IDS - tool_ids
    if missing_tools:
        errors.append("microsoft-admin-tools.json: missing documented appId(s): " + ", ".join(sorted(missing_tools)))
    return errors


def load_catalogue(directory: Path = CATALOGUE_DIR, strict: bool = True) -> Catalogue:
    directory = Path(directory)
    raw = {
        "permissions": _read(directory / "permissions.json"),
        "apps": _read(directory / "apps.json"),
        "consent": _read(directory / "consent-settings.json"),
        "revoke": _read(directory / "revoke-steps.json"),
        "microsoft_tenants": _read(directory / "microsoft-tenants.json"),
        "microsoft_admin_tools": _read(directory / "microsoft-admin-tools.json"),
    }
    errors = validate(raw)
    if errors and strict:
        raise CatalogueError(errors)
    return Catalogue(
        permissions={p["name"]: p for p in raw["permissions"].get("permissions", []) if p.get("name")},
        apps={a["appId"]: a for a in raw["apps"].get("apps", []) if a.get("appId")},
        consent_checks=raw["consent"].get("checks", []),
        consent_source=raw["consent"].get("derivedFrom", {}),
        revoke=raw["revoke"],
        risk_levels=raw["permissions"].get("riskLevels", {}),
        microsoft_tenant_ids=frozenset(
            (t.get("id") or "").lower()
            for t in raw.get("microsoft_tenants", {}).get("tenants", [])
            if t.get("id")
        ),
        microsoft_tenants=raw.get("microsoft_tenants", {}).get("tenants", []),
        microsoft_admin_tool_ids=frozenset(
            (t.get("appId") or "").lower()
            for t in raw.get("microsoft_admin_tools", {}).get("apps", [])
            if t.get("appId")
        ),
        microsoft_admin_tools=raw.get("microsoft_admin_tools", {}).get("apps", []),
        raw=raw,
    )
