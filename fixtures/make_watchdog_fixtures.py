"""Generate SYNTHETIC watchdog fixtures for the fictional "Example Community Clinic".

Two scenarios, each with a `previous/` and a `latest/` tenant state:

  clinic-today  Many things went wrong since the last check (used for the demo):
                a new unverified AI app with mail access, an inbox rule forwarding
                mail outside the org, mailbox SMTP forwarding, a new Global
                Administrator, security defaults switched off, staff allowed to
                consent to apps, two "anyone with the link" shares, and two
                Message Center posts about AI features.
  clinic-calm   A tidy tenant: security defaults on, user consent blocked, no
                forwarding, one public share.

Everything is made up (users, apps, object IDs, rule IDs, links), except public,
well-known Microsoft values copied from Microsoft Learn: the Graph appId, Graph
permission IDs and first-party tenant IDs (see make_fixtures.py), Entra built-in
role template IDs (checked 7 Dec 2026 at
https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/permissions-reference),
and the IDs and titles of two real Message Center posts (MC980252, MC1152323, as
shown on https://mc.merill.net, 7 Dec 2026). Message bodies are not copied.

No network call is made. Run:  python3 fixtures/make_watchdog_fixtures.py
"""
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_fixtures as mf  # noqa: E402  (shared fictional tenant + app builders)

OUT = HERE / "watchdog"
DOMAIN = mf.DOMAIN
U_VOLUNTEER = "5b0f3c1e-7a8d-4f2b-9c6e-1d2a3b4c5d6e"  # made up

USERS = {
    mf.U_ADMIN: ("IT helper (fictional)", f"it-helper@{DOMAIN}"),
    mf.U_COORD: ("Coordinator (fictional)", f"coordinator@{DOMAIN}"),
    mf.U_RECEPTION: ("Reception (fictional)", f"reception@{DOMAIN}"),
    U_VOLUNTEER: ("Weekend volunteer (fictional)", f"volunteer@{DOMAIN}"),
}

# Entra built-in role template IDs (Microsoft Learn, checked 7 Dec 2026)
GLOBAL_ADMIN = "62e90394-69f5-4237-9190-012177145e10"
EXCHANGE_ADMIN = "29232cdf-9323-42fd-ade2-1d097af3e4de"


def user_ref(uid):
    name, upn = USERS[uid]
    return {"@odata.type": "#microsoft.graph.user", "id": uid,
            "displayName": name, "userPrincipalName": upn}


def directory_roles(global_admins, exchange_admins):
    # Shaped like GET /v1.0/directoryRoles?$expand=members (object IDs made up)
    return mf.collection("directoryRoles", [
        {"id": "0b1a2c3d-0000-4000-8000-00000000a001", "displayName": "Global Administrator",
         "roleTemplateId": GLOBAL_ADMIN, "members": [user_ref(u) for u in global_admins]},
        {"id": "0b1a2c3d-0000-4000-8000-00000000a002", "displayName": "Exchange Administrator",
         "roleTemplateId": EXCHANGE_ADMIN, "members": [user_ref(u) for u in exchange_admins]},
    ])


def security_defaults(enabled):
    # Shaped like GET /v1.0/policies/identitySecurityDefaultsEnforcementPolicy
    return {
        "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#policies/identitySecurityDefaultsEnforcementPolicy/$entity",
        "id": "00000000-0000-0000-0000-000000000005",
        "displayName": "Security Defaults",
        "description": "Security defaults is a set of basic identity security mechanisms recommended by Microsoft.",
        "isEnabled": enabled,
    }


def rule(rid, name, enabled, forward_to=(), redirect_to=(), seq=1):
    # Shaped like a Graph v1.0 messageRule
    def addrs(xs):
        return [{"emailAddress": {"name": a, "address": a}} for a in xs]
    actions = {"stopProcessingRules": False}
    if forward_to:
        actions["forwardTo"] = addrs(forward_to)
    if redirect_to:
        actions["redirectTo"] = addrs(redirect_to)
    return {"id": rid, "displayName": name, "sequence": seq, "isEnabled": enabled,
            "hasError": False, "isReadOnly": False, "conditions": {}, "actions": actions}


def message_rules(rules_by_user):
    # Our own wrapper: one GET /users/{id}/mailFolders/inbox/messageRules per mailbox.
    return {"note": "Wrapper written by the tool: one Graph messageRules list per mailbox.",
            "value": [{"userId": uid, "userPrincipalName": USERS[uid][1], "rules": rules}
                      for uid, rules in rules_by_user.items()]}


def mailbox_forwarding(entries):
    # Fields as named in Exchange Online PowerShell Get-Mailbox output (not Graph).
    return {"note": "Shaped like selected Get-Mailbox fields (Exchange Online PowerShell). "
                    "Graph does not expose mailbox SMTP forwarding.",
            "value": [{"UserPrincipalName": USERS[uid][1], "ForwardingSmtpAddress": fwd,
                       "ForwardingAddress": None, "DeliverToMailboxAndForward": keep}
                      for uid, fwd, keep in entries]}


def share(item_id, name, owner_uid, perm_id, link_type, roles):
    return {
        "driveId": f"b!SYNTHETIC-drive-{owner_uid[:8]}",
        "itemId": item_id,
        "name": name,
        "owner": USERS[owner_uid][1],
        "webUrl": f"https://clinic-my.sharepoint.example/personal/{owner_uid[:8]}/{item_id}",
        "permissions": [{
            "id": perm_id, "roles": roles, "hasPassword": False, "expirationDateTime": None,
            "link": {"scope": "anonymous", "type": link_type,
                     "webUrl": f"https://clinic-my.sharepoint.example/:x:/g/SYNTHETIC-{perm_id}"},
        }, {
            "id": f"{perm_id}-owner", "roles": ["owner"],
            "grantedToV2": {"user": {"id": owner_uid, "displayName": USERS[owner_uid][0]}},
        }],
    }


def shared_items(items):
    return {"note": "Our own collection: GET /drives/{drive-id}/items/{item-id}/permissions per "
                    "item. Graph has no single 'list all anonymous links' call; how the real "
                    "tool finds these items is an open design question.",
            "value": items}


def service_messages(msgs):
    # Shaped like GET /v1.0/admin/serviceAnnouncement/messages (body omitted)
    return mf.collection("admin/serviceAnnouncement/messages", [
        {"id": mid, "title": title, "startDateTime": start, "lastModifiedDateTime": start,
         "category": "planForChange", "severity": "normal", "isMajorChange": major,
         "services": services, "tags": [],
         "body": {"contentType": "html", "content": "(body omitted in synthetic fixture)"}}
        for mid, title, start, services, major in msgs])


MC_COPILOT_CHAT = ("MC980252", "Microsoft 365 Copilot Chat rolling out, IT admin resources available",
                   "2025-01-15T00:00:00Z", ["Microsoft 365 Copilot Chat"], False)
MC_COPILOT_APP = ("MC1152323", "Microsoft 365 Copilot Apps installation on devices with Microsoft 365 Apps",
                  "2025-09-12T00:00:00Z", ["Microsoft 365 apps", "Microsoft 365 Copilot Chat"], True)


def new_ai_app(apps):
    sps, grants, assigns = copy.deepcopy(apps)
    sps.append(mf.sp(mf.SP_INBOX, "ea73a628-4a88-4290-9bb0-e09e1f31dd9f",
                     "InboxPilot AI Assistant (fictional)",
                     "09a1ddd7-3533-40fd-9dc4-031efa15e100", "InboxPilot (fictional)"))
    grants.append(mf.grant("Wm2cQ8rT6yHa4Jb0_SYNTHETIC_inbox_recep", mf.SP_INBOX,
                           "User.Read offline_access Mail.ReadWrite Mail.Send",
                           "Principal", mf.U_RECEPTION))
    return sps, grants, assigns


def write_state(scenario, which, captured_at, apps, extra, note):
    d = OUT / scenario / which
    d.mkdir(parents=True, exist_ok=True)
    sps, grants, assigns = apps
    meta = {
        "synthetic": True,
        "note": "SYNTHETIC test data for a fictional organisation. Not from a real tenant.",
        "scenario": note,
        "tenantId": mf.TENANT_ID,
        "tenantDisplayName": mf.TENANT_NAME,
        "primaryDomain": DOMAIN,
        "acceptedDomains": [DOMAIN, "clinic.onmicrosoft.example"],
        "edition": "Microsoft 365 Business Basic (Entra ID Free)",
        "region": "EEA",
        "capturedAt": captured_at,
        "source": "recorded-fixture",
        "toolVersion": "0.2.0",
    }
    files = {
        "meta.json": meta,
        "servicePrincipals.json": mf.collection("servicePrincipals", sps),
        "oauth2PermissionGrants.json": mf.collection("oauth2PermissionGrants", grants),
        "appRoleAssignedTo.json": mf.collection(
            f"servicePrincipals('{mf.SP_GRAPH}')/appRoleAssignedTo", assigns),
        "conditionalAccessPolicies.json": mf.collection("identity/conditionalAccess/policies", []),
        **extra,
    }
    for name, obj in files.items():
        (d / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    base = mf.baseline()
    safe_rules = {
        mf.U_COORD: [rule("AQAAAJ5dZqA=SYN1", "Copy invoices to IT helper", True,
                          forward_to=[f"it-helper@{DOMAIN}"])],
        mf.U_RECEPTION: [rule("AQAAAJ5dZqA=SYN2", "Old holiday forward (switched off)", False,
                              forward_to=["old-temp@holiday.example.net"], seq=1)],
    }
    prev_extra = {
        "authorizationPolicy.json": mf.authorization_policy(legacy_user_consent=True),
        "directoryRoles.json": directory_roles([mf.U_ADMIN], [mf.U_ADMIN]),
        "securityDefaults.json": security_defaults(True),
        "messageRules.json": message_rules(safe_rules),
        "mailboxForwarding.json": mailbox_forwarding([
            (mf.U_ADMIN, None, False), (mf.U_COORD, None, False), (mf.U_RECEPTION, None, False)]),
        "sharedItems.json": shared_items([]),
        "serviceAnnouncementMessages.json": service_messages([MC_COPILOT_CHAT]),
    }
    today_rules = copy.deepcopy(safe_rules)
    today_rules[mf.U_RECEPTION].append(
        rule("AQAAAJ5dZqA=SYN3", "Send everything to my backup", True,
             redirect_to=["reception.backup@mailbox.example.net"], seq=2))
    latest_extra = {
        "authorizationPolicy.json": mf.authorization_policy(legacy_user_consent=True),
        "directoryRoles.json": directory_roles([mf.U_ADMIN, U_VOLUNTEER], [mf.U_ADMIN]),
        "securityDefaults.json": security_defaults(False),
        "messageRules.json": message_rules(today_rules),
        "mailboxForwarding.json": mailbox_forwarding([
            (mf.U_ADMIN, None, False),
            (mf.U_COORD, "smtp:coordinator.home@personal.example.com", True),
            (mf.U_RECEPTION, None, False)]),
        "sharedItems.json": shared_items([
            share("01SYNTHETICITEM0001", "Patient intake form (template).docx", mf.U_RECEPTION,
                  "aTowIy5mfG1lbWJlcnNoaXA", "view", ["read"]),
            share("01SYNTHETICITEM0002", "Volunteer rota 2027.xlsx", mf.U_COORD,
                  "bTowIy5mfG1lbWJlcnNoaXB", "edit", ["write"]),
        ]),
        "serviceAnnouncementMessages.json": service_messages([MC_COPILOT_CHAT, MC_COPILOT_APP]),
    }
    write_state("clinic-today", "previous", "2026-12-05T09:00:00+02:00", base, prev_extra,
                "Two days earlier: tidy-ish baseline.")
    write_state("clinic-today", "latest", "2026-12-07T09:00:00+02:00", new_ai_app(base),
                latest_extra, "Today: many risky changes for the demo.")

    calm_extra = {
        "authorizationPolicy.json": mf.authorization_policy(legacy_user_consent=False,
                                                            users_can_register=False),
        "directoryRoles.json": directory_roles([mf.U_ADMIN], [mf.U_ADMIN]),
        "securityDefaults.json": security_defaults(True),
        "messageRules.json": message_rules(safe_rules),
        "mailboxForwarding.json": mailbox_forwarding([
            (mf.U_ADMIN, None, False), (mf.U_COORD, None, False), (mf.U_RECEPTION, None, False)]),
        "sharedItems.json": shared_items([
            share("01SYNTHETICITEM0003", "Opening hours poster.pdf", mf.U_COORD,
                  "cTowIy5mfG1lbWJlcnNoaXC", "view", ["read"])]),
        "serviceAnnouncementMessages.json": service_messages([MC_COPILOT_APP]),
    }
    write_state("clinic-calm", "previous", "2026-12-06T09:00:00+02:00", base, calm_extra,
                "Yesterday.")
    write_state("clinic-calm", "latest", "2026-12-07T09:00:00+02:00", copy.deepcopy(base),
                copy.deepcopy(calm_extra), "Today: nothing changed.")
    print("Watchdog fixtures written under", OUT)


if __name__ == "__main__":
    main()
