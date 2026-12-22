"""The watchdog checks. Each compares the latest tenant state with the previous one
(or reads the latest state alone) and returns findings in plain data.

Text shown to people lives in locales/ (short lines) and catalogue/watchdog.json
(explanations, staff impact, guided steps), in English and Lithuanian.
"""
import hashlib
from dataclasses import dataclass, field

from .catalogue import Catalogue
from .consent import assigned_grant_policies
from .tenant import TenantState

# Checks, in the order they are shown when weights tie.
SECURITY_DEFAULTS = "mfa"   # Microsoft: security defaults; Google: 2-Step Verification
NEW_ADMIN = "new_admin"
FORWARDING = "forwarding"
NEW_APP = "new_app"
PUBLIC_SHARE = "public_share"
APP_CONSENT = "app_consent"
AI_SETTINGS = "ai_settings"
AUDIT_LOGGING = "audit_logging"
CHECKS = (SECURITY_DEFAULTS, NEW_ADMIN, FORWARDING, NEW_APP, PUBLIC_SHARE, APP_CONSENT,
          AI_SETTINGS, AUDIT_LOGGING)

OK, FOUND, NOT_CHECKED = "ok", "found", "not_checked"

# Entra built-in roles we treat as "admin" (template IDs from Microsoft Learn,
# https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/permissions-reference,
# checked 7 Dec 2026). Not a complete list of privileged roles.
ADMIN_ROLE_TEMPLATES = {
    "62e90394-69f5-4237-9190-012177145e10": "Global Administrator",
    "e8611ab8-c189-46e8-94e1-60213ab1f814": "Privileged Role Administrator",
    "7be44c8a-adaf-4e2a-84d6-ab2649e08a13": "Privileged Authentication Administrator",
    "194ae4cb-b126-40b2-bd5b-6091b380977d": "Security Administrator",
    "b1be1c3e-b65d-4f19-8427-f6fa0d97feb9": "Conditional Access Administrator",
    "29232cdf-9323-42fd-ade2-1d097af3e4de": "Exchange Administrator",
    "f28a1f50-f6e7-4571-818b-6a12f2af6b6c": "SharePoint Administrator",
    "fe930be7-5e62-47db-91af-98c3a49a38b1": "User Administrator",
    "9b895d92-2cd3-44c7-9d02-a6ac2d5ea5c3": "Application Administrator",
    "158c047a-c907-4556-b7ef-446551a6b5f7": "Cloud Application Administrator",
    "d2562ede-74db-457e-a7b6-544e236ebb61": "AI Administrator",
}

RISKY_LEVELS = ("high", "critical")
USER_CONSENT_PREFIX = "managepermissiongrantsforself."
LEGACY_USER_CONSENT = "managepermissiongrantsforself.microsoft-user-default-legacy"


@dataclass
class Finding:
    id: str            # stable and URL-safe
    check: str
    kind: str          # which text and weight to use
    actions: list      # first is the main button: fix id, "acknowledge", "guide:<id>"
    data: dict = field(default_factory=dict)

    @property
    def action(self):
        return self.actions[0] if self.actions else None


@dataclass
class CheckResult:
    check: str
    status: str
    findings: list = field(default_factory=list)
    note: str | None = None    # locale key explaining "not checked"


def fid(kind, *parts):
    h = hashlib.sha1("|".join([kind, *map(str, parts)]).encode()).hexdigest()[:10]
    return f"{kind.replace('_', '-')}-{h}"


def domain_of(addr: str) -> str:
    return addr.rsplit("@", 1)[-1].lower().strip() if "@" in addr else ""


# --- 1. Security defaults (MFA for everyone) -----------------------------------------

def check_security_defaults(prev: TenantState, cur: TenantState) -> CheckResult:
    sd = cur.get("securityDefaults.json")
    if sd is None or "isEnabled" not in sd:
        return CheckResult(SECURITY_DEFAULTS, NOT_CHECKED, note="wd_note_missing_data")
    if sd["isEnabled"] is True:
        return CheckResult(SECURITY_DEFAULTS, OK)
    ca = (cur.get("conditionalAccessPolicies.json") or {}).get("value")
    if ca:
        # Security defaults cannot be on while Conditional Access is used; MFA may be
        # enforced there instead. We do not read Conditional Access policies yet.
        return CheckResult(SECURITY_DEFAULTS, NOT_CHECKED, note="wd_note_ca_in_use")
    before = (prev.get("securityDefaults.json") or {}).get("isEnabled")
    kind = "secdef_turned_off" if before is True else "secdef_off"
    return CheckResult(SECURITY_DEFAULTS, FOUND, [Finding(
        fid(kind, cur.meta.get("tenantId")), SECURITY_DEFAULTS, kind,
        ["enable_security_defaults"], {})])


# --- 2. New admin ---------------------------------------------------------------------

def _admins(state: TenantState):
    out = {}
    for role in (state.get("directoryRoles.json") or {}).get("value", []):
        tid = (role.get("roleTemplateId") or "").lower()
        if tid not in ADMIN_ROLE_TEMPLATES:
            continue
        for m in role.get("members", []):
            out[(tid, m.get("id"))] = (role.get("displayName") or ADMIN_ROLE_TEMPLATES[tid], m)
    return out


def check_new_admins(prev: TenantState, cur: TenantState) -> CheckResult:
    if prev.get("directoryRoles.json") is None or cur.get("directoryRoles.json") is None:
        return CheckResult(NEW_ADMIN, NOT_CHECKED, note="wd_note_missing_data")
    before, now = _admins(prev), _admins(cur)
    findings = []
    for key in sorted(set(now) - set(before)):
        role, m = now[key]
        findings.append(Finding(
            fid("new_admin", *key), NEW_ADMIN, "new_admin",
            ["guide:review_new_admin", "remove_admin_role", "acknowledge"],
            {"user": m.get("displayName") or "?", "upn": m.get("userPrincipalName") or "?",
             "role": role, "user_id": m.get("id"), "role_template_id": key[0]}))
    return CheckResult(NEW_ADMIN, FOUND if findings else OK, findings)


# --- 3. Mail forwarded outside the organisation ---------------------------------------

def external(addresses, domains):
    return [a for a in addresses if a and domain_of(a) and domain_of(a) not in domains]


def check_forwarding(prev: TenantState, cur: TenantState) -> CheckResult:
    rules, mbx = cur.get("messageRules.json"), cur.get("mailboxForwarding.json")
    if rules is None and mbx is None:
        return CheckResult(FORWARDING, NOT_CHECKED, note="wd_note_missing_data")
    domains = cur.accepted_domains
    findings = []
    for box in (rules or {}).get("value", []):
        for r in box.get("rules", []):
            if not r.get("isEnabled"):
                continue
            acts = r.get("actions") or {}
            addrs = [x.get("emailAddress", {}).get("address", "")
                     for k in ("forwardTo", "redirectTo", "forwardAsAttachmentTo")
                     for x in (acts.get(k) or [])]
            ext = external(addrs, domains)
            if ext:
                findings.append(Finding(
                    fid("inbox_rule", box.get("userId"), r.get("id")), FORWARDING, "inbox_rule",
                    ["disable_inbox_rule"],
                    {"mailbox": box.get("userPrincipalName") or "?", "user_id": box.get("userId"),
                     "rule_id": r.get("id"), "rule": r.get("displayName") or "?",
                     "targets": ", ".join(ext)}))
    for m in (mbx or {}).get("value", []):
        fwd = (m.get("ForwardingSmtpAddress") or "")
        addr = fwd.split(":", 1)[1] if fwd.lower().startswith("smtp:") else fwd
        if external([addr], domains):
            findings.append(Finding(
                fid("smtp_forwarding", m.get("UserPrincipalName"), addr), FORWARDING,
                "smtp_forwarding", ["guide:clear_smtp_forwarding", "simulate_manual_step"],
                {"mailbox": m.get("UserPrincipalName") or "?", "targets": addr,
                 "keeps_copy": bool(m.get("DeliverToMailboxAndForward"))}))
    note = None
    if rules is None or mbx is None:
        note = "wd_note_partial_forwarding"
    return CheckResult(FORWARDING, FOUND if findings else OK, findings, note)


# --- 4. New apps and AI agents with access --------------------------------------------

def check_new_apps(prev: TenantState, cur: TenantState, catalogue: Catalogue) -> CheckResult:
    before = set(prev.snapshot.apps_with_access())
    now = cur.snapshot.apps_with_access()
    findings = []
    for app_id in sorted(set(now) - before):
        app = now[app_id]
        if not app.account_enabled:
            continue  # already switched off
        perms = sorted({a.permission for a in cur.snapshot.access.values() if a.app_id == app_id})
        levels = [catalogue.risk_for(a.permission, a.kind)
                  for a in cur.snapshot.access.values() if a.app_id == app_id]
        risky = any(l is None or l in RISKY_LEVELS for l in levels)
        users = set()
        everyone = False
        for a in cur.snapshot.access.values():
            if a.app_id == app_id:
                users |= set(a.principals)
                everyone = everyone or a.all_users or a.kind == "application"
        data = {"app": app.name, "publisher": app.publisher, "sp_id": app.sp_id,
                "app_id": app.app_id, "permissions": ", ".join(perms), "risky": risky,
                "verified": bool(app.verified_publisher), "everyone": everyone,
                "users": len(users)}
        if catalogue.is_microsoft_owned(app):
            findings.append(Finding(fid("microsoft_app", app_id), NEW_APP, "microsoft_app",
                                    ["acknowledge"], data))
        else:
            findings.append(Finding(fid("new_app", app_id), NEW_APP, "new_app",
                                    ["disable_app_signin", "delete_app"], data))
    return CheckResult(NEW_APP, FOUND if findings else OK, findings)


# --- 5. Files shared with "anyone with the link" --------------------------------------

def check_public_shares(prev: TenantState, cur: TenantState) -> CheckResult:
    items = cur.get("sharedItems.json")
    if items is None:
        return CheckResult(PUBLIC_SHARE, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for it in items.get("value", []):
        for p in it.get("permissions", []):
            link = p.get("link") or {}
            if link.get("scope") == "anonymous":
                findings.append(Finding(
                    fid("public_share", it.get("driveId"), it.get("itemId"), p.get("id")),
                    PUBLIC_SHARE, "public_share", ["remove_public_share"],
                    {"file": it.get("name") or "?", "owner": it.get("owner") or "?",
                     "link_type": link.get("type") or "view", "drive_id": it.get("driveId"),
                     "item_id": it.get("itemId"), "permission_id": p.get("id"),
                     "url": link.get("webUrl")}))
    return CheckResult(PUBLIC_SHARE, FOUND if findings else OK, findings,
                       "wd_note_shares_partial")


# --- 6. Can staff connect apps on their own? ------------------------------------------

def check_app_consent(prev: TenantState, cur: TenantState) -> CheckResult:
    assigned = assigned_grant_policies(cur.get("authorizationPolicy.json") or {})
    if assigned is None:
        return CheckResult(APP_CONSENT, NOT_CHECKED, note="wd_note_missing_data")
    self_policies = [p for p in assigned if p.lower().startswith(USER_CONSENT_PREFIX)]
    if not self_policies:
        return CheckResult(APP_CONSENT, OK)
    legacy = any(p.lower() == LEGACY_USER_CONSENT for p in self_policies)
    return CheckResult(APP_CONSENT, FOUND, [Finding(
        fid("user_consent", cur.meta.get("tenantId")), APP_CONSENT, "user_consent",
        ["block_user_consent"], {"legacy": legacy, "policies": ", ".join(self_policies)})])


# --- 7. AI and data-sharing changes ---------------------------------------------------

def ai_edition_entry(entry: dict, edition: str) -> dict:
    """What the catalogue says this edition can do about an AI change."""
    return (entry.get("editions") or {}).get(edition) or entry.get("otherEditions") or {
        "canTurnOff": "unclear"}


def check_ai_settings(prev: TenantState, cur: TenantState, ai_catalogue: dict) -> CheckResult:
    name = ("serviceAnnouncementMessages.json" if cur.provider == "microsoft"
            else "announcements.json")
    msgs = cur.get(name)
    if msgs is None:
        return CheckResult(AI_SETTINGS, NOT_CHECKED, note="wd_note_missing_data")
    entries = {e["id"]: e for e in ai_catalogue.get("entries", [])
               if e.get("provider") == cur.provider}
    region, edition = cur.meta.get("region"), cur.meta.get("edition", "")
    findings = []
    for m in msgs.get("value", []):
        e = entries.get(m.get("id"))
        if not e:
            continue
        applies = region not in (e.get("excludesRegions") or [])
        ed = ai_edition_entry(e, edition)
        findings.append(Finding(
            fid("ai_setting", m.get("id")), AI_SETTINGS, "ai_setting",
            [f"guide:ai:{e['id']}", "acknowledge"],
            {"ai_id": e["id"], "title": m.get("title") or "?", "applies": applies,
             "can_turn_off": ed.get("canTurnOff", "unclear"), "edition": edition}))
    return CheckResult(AI_SETTINGS, FOUND if findings else OK, findings, "wd_note_ai_partial")


# --- 8. Is audit logging on? ------------------------------------------------------------

def check_audit_logging(prev: TenantState, cur: TenantState) -> CheckResult:
    """Microsoft does not switch auditing on by default for Business Basic, Standard or
    Premium (https://learn.microsoft.com/en-us/purview/audit-log-enable-disable).
    The setting is UnifiedAuditLogIngestionEnabled from Exchange Online PowerShell
    (Get-AdminAuditLogConfig); whether a single delegated sign-in can read it from
    Graph is [unverified]. Turning it on is a guided step: level 3."""
    doc = cur.get("auditConfig.json")
    if doc is None or "UnifiedAuditLogIngestionEnabled" not in doc:
        return CheckResult(AUDIT_LOGGING, NOT_CHECKED, note="wd_note_missing_data")
    if doc["UnifiedAuditLogIngestionEnabled"] is True:
        return CheckResult(AUDIT_LOGGING, OK, note="wd_note_audit_partial")
    return CheckResult(AUDIT_LOGGING, FOUND, [Finding(
        fid("audit_off", cur.meta.get("tenantId")), AUDIT_LOGGING, "audit_off",
        ["guide:turn_on_audit", "simulate_manual_step"], {})], "wd_note_audit_partial")


def run_checks(prev: TenantState, cur: TenantState, catalogue: Catalogue, ai_catalogue: dict,
               google_scopes: dict | None = None):
    if cur.provider == "google":
        from . import checks_google as g
        return [
            g.check_two_step(prev, cur),
            g.check_new_admins(prev, cur),
            g.check_forwarding(prev, cur),
            g.check_new_apps(prev, cur, google_scopes or {}),
            g.check_public_files(prev, cur),
            CheckResult(APP_CONSENT, NOT_CHECKED, note="wd_note_google_consent"),
            check_ai_settings(prev, cur, ai_catalogue),
            CheckResult(AUDIT_LOGGING, NOT_CHECKED, note="wd_note_google_audit"),
        ]
    return [
        check_security_defaults(prev, cur),
        check_new_admins(prev, cur),
        check_forwarding(prev, cur),
        check_new_apps(prev, cur, catalogue),
        check_public_shares(prev, cur),
        check_app_consent(prev, cur),
        check_ai_settings(prev, cur, ai_catalogue),
        check_audit_logging(prev, cur),
    ]
