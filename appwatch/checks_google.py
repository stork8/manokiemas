"""Google Workspace versions of the checks (Business Starter path).

Reads the Admin SDK Directory API users and tokens, Gmail auto-forwarding settings and
Drive file permissions, as recorded in the synthetic google-choir fixture. Whether
every Starter or Nonprofits domain exposes all of this to an Internal app is
[unverified] (see decision.md section 2).
"""
from .checks import (APP_CONSENT, FORWARDING, FOUND, NEW_ADMIN, NEW_APP, NOT_CHECKED, OK,
                     PUBLIC_SHARE, SECURITY_DEFAULTS, CheckResult, Finding, external, fid)
from .tenant import TenantState

RISKY = ("high", "critical")


def _users(state):
    doc = state.get("users.json")
    return None if doc is None else {u["primaryEmail"]: u for u in doc.get("users", [])}


def check_two_step(prev: TenantState, cur: TenantState) -> CheckResult:
    now, before = _users(cur), _users(prev) or {}
    if now is None:
        return CheckResult(SECURITY_DEFAULTS, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for email, u in sorted(now.items()):
        if u.get("suspended") or u.get("isEnforcedIn2Sv"):
            continue
        was = (before.get(email) or {}).get("isEnforcedIn2Sv") is True
        kind = "twosv_turned_off" if was else "twosv_off"
        findings.append(Finding(fid(kind, email), SECURITY_DEFAULTS, kind,
                                ["guide:enforce_2sv_google", "simulate_manual_step"],
                                {"user": email, "enrolled": bool(u.get("isEnrolledIn2Sv"))}))
    return CheckResult(SECURITY_DEFAULTS, FOUND if findings else OK, findings)


def check_new_admins(prev: TenantState, cur: TenantState) -> CheckResult:
    now, before = _users(cur), _users(prev)
    if now is None or before is None:
        return CheckResult(NEW_ADMIN, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for email, u in sorted(now.items()):
        if u.get("isAdmin") and not (before.get(email) or {}).get("isAdmin"):
            findings.append(Finding(fid("new_admin", email), NEW_ADMIN, "new_admin",
                                    ["acknowledge", "remove_google_admin"],
                                    {"user": u.get("name", {}).get("fullName") or email,
                                     "upn": email, "role": "Super Admin", "user_key": email}))
    return CheckResult(NEW_ADMIN, FOUND if findings else OK, findings, "wd_note_google_roles")


def check_forwarding(prev: TenantState, cur: TenantState) -> CheckResult:
    doc = cur.get("gmailForwarding.json")
    if doc is None:
        return CheckResult(FORWARDING, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for row in doc.get("value", []):
        af = row.get("autoForwarding") or {}
        if af.get("enabled") and external([af.get("emailAddress", "")], cur.accepted_domains):
            findings.append(Finding(fid("gmail_forwarding", row["user"]), FORWARDING,
                                    "gmail_forwarding", ["disable_gmail_forwarding"],
                                    {"mailbox": row["user"], "targets": af["emailAddress"],
                                     "keeps_copy": af.get("disposition") == "leaveInInbox"}))
    return CheckResult(FORWARDING, FOUND if findings else OK, findings, "wd_note_gmail_filters")


def _tokens(state):
    doc = state.get("tokens.json")
    if doc is None:
        return None
    return {(row["userKey"], t["clientId"]): t
            for row in doc.get("value", []) for t in row.get("items", [])}


def scope_risk(scopes_catalogue: dict, scope: str):
    e = (scopes_catalogue.get("scopes") or {}).get(scope)
    return e["risk"] if e else None


def check_new_apps(prev: TenantState, cur: TenantState, scopes_catalogue: dict) -> CheckResult:
    now, before = _tokens(cur), _tokens(prev)
    if now is None or before is None:
        return CheckResult(NEW_APP, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for (user, client), t in sorted(now.items()):
        if (user, client) in before:
            continue
        levels = [scope_risk(scopes_catalogue, s) for s in t.get("scopes", [])]
        risky = any(l is None or l in RISKY for l in levels)
        short = [s.rsplit("/", 1)[-1] for s in t.get("scopes", [])]
        findings.append(Finding(
            fid("new_app", user, client), NEW_APP, "new_app", ["revoke_google_token"],
            {"app": t.get("displayText") or client, "publisher": "?", "client_id": client,
             "user_key": user, "permissions": ", ".join(short), "risky": risky,
             "verified": False, "everyone": False, "users": 1, "scopes": t.get("scopes", [])}))
    return CheckResult(NEW_APP, FOUND if findings else OK, findings)


def check_public_files(prev: TenantState, cur: TenantState) -> CheckResult:
    doc = cur.get("driveFiles.json")
    if doc is None:
        return CheckResult(PUBLIC_SHARE, NOT_CHECKED, note="wd_note_missing_data")
    findings = []
    for f in doc.get("value", []):
        for p in f.get("permissions", []):
            if p.get("type") == "anyone":
                findings.append(Finding(
                    fid("public_share", f["id"], p.get("id")), PUBLIC_SHARE, "public_share_google",
                    ["remove_drive_anyone"],
                    {"file": f.get("name") or "?",
                     "owner": ((f.get("owners") or [{}])[0]).get("emailAddress", "?"),
                     "link_type": "edit" if p.get("role") in ("writer", "fileOrganizer",
                                                               "organizer") else "view",
                     "file_id": f["id"], "permission_id": p.get("id"),
                     "url": f.get("webViewLink")}))
    return CheckResult(PUBLIC_SHARE, FOUND if findings else OK, findings,
                       "wd_note_drive_partial")


__all__ = ["check_two_step", "check_new_admins", "check_forwarding", "check_new_apps",
           "check_public_files", "APP_CONSENT"]
