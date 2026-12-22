"""Generate SYNTHETIC watchdog fixtures for the fictional "Example Community Clinic".

Each scenario is a TIMELINE: a starting tenant state (`start/`) plus `days.json`,
a list of days. On each day some changes happen in the (fictional) tenant, and the
org's computer either runs the daily check or is switched off. The watchdog replays
the days in order (see appwatch/daily.py).

  ms-clinic    "Example Community Clinic" on Microsoft 365 Business Basic.
  ms-calm      The same clinic, tidy, where almost nothing happens.
  google-choir "Example Community Choir" on Google Workspace Business Starter
               (see make_google_fixtures.py).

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


def audit_config(enabled):
    # Shaped like Get-AdminAuditLogConfig in Exchange Online PowerShell (not a Graph response).
    return {"UnifiedAuditLogIngestionEnabled": enabled}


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


def new_ai_app_event():
    return [
        {"op": "append", "file": "servicePrincipals.json", "path": ["value"],
         "value": mf.sp(mf.SP_INBOX, "ea73a628-4a88-4290-9bb0-e09e1f31dd9f",
                        "InboxPilot AI Assistant (fictional)",
                        "09a1ddd7-3533-40fd-9dc4-031efa15e100", "InboxPilot (fictional)")},
        {"op": "append", "file": "oauth2PermissionGrants.json", "path": ["value"],
         "value": mf.grant("Wm2cQ8rT6yHa4Jb0_SYNTHETIC_inbox_recep", mf.SP_INBOX,
                           "User.Read offline_access Mail.ReadWrite Mail.Send",
                           "Principal", mf.U_RECEPTION)},
    ]


SP_MEETNOTES = "6c1d2e3f-4a5b-4c6d-8e7f-90a1b2c3d4e5"  # made up


def meeting_notes_app_event():
    return [
        {"op": "append", "file": "servicePrincipals.json", "path": ["value"],
         "value": mf.sp(SP_MEETNOTES, "7d2e3f4a-5b6c-4d7e-8f90-a1b2c3d4e5f6",
                        "MeetingNotes Bot (fictional)", "8e3f4a5b-6c7d-4e8f-90a1-b2c3d4e5f6a7",
                        "MeetingNotes Inc (fictional)",
                        verified={"displayName": "MeetingNotes Inc (fictional)",
                                  "verifiedPublisherId": "9100003",
                                  "addedDateTime": "2025-05-01T08:00:00Z"})},
        {"op": "append", "file": "oauth2PermissionGrants.json", "path": ["value"],
         "value": mf.grant("Qa7bRc8dSe9fTg0h_SYNTHETIC_notes_coord", SP_MEETNOTES,
                           "User.Read Calendars.ReadWrite", "Principal", mf.U_COORD)},
    ]


def ev(op, file, path, value=None):
    e = {"op": op, "file": file, "path": path}
    if value is not None or op == "set":
        e["value"] = value
    return e


def day(date, run=True, events=(), en="", lt=""):
    return {"date": date, "machineOn": run, "events": list(events),
            "whatHappened": {"en": en, "lt": lt}}


def write_start(scenario, apps, extra, meta_extra=None):
    d = OUT / scenario / "start"
    d.mkdir(parents=True, exist_ok=True)
    sps, grants, assigns = apps
    meta = {
        "synthetic": True,
        "note": "SYNTHETIC test data for a fictional organisation. Not from a real tenant.",
        "provider": "microsoft",
        "tenantId": mf.TENANT_ID,
        "tenantDisplayName": mf.TENANT_NAME,
        "primaryDomain": DOMAIN,
        "acceptedDomains": [DOMAIN, "clinic.onmicrosoft.example"],
        "edition": "Microsoft 365 Business Basic",
        "region": "EEA",
        "capturedAt": "set by the daily run",
        "source": "recorded-fixture",
        "toolVersion": "0.2.0",
        **(meta_extra or {}),
    }
    files = {
        "meta.json": meta,
        "servicePrincipals.json": mf.collection("servicePrincipals", sps),
        "oauth2PermissionGrants.json": mf.collection("oauth2PermissionGrants", grants),
        "appRoleAssignedTo.json": mf.collection(
            f"servicePrincipals('{mf.SP_GRAPH}')/appRoleAssignedTo", assigns),
        "conditionalAccessPolicies.json": mf.collection("identity/conditionalAccess/policies", []),
        "deletedItems.json": mf.collection("directory/deletedItems/microsoft.graph.servicePrincipal", []),
        **extra,
    }
    for name, obj in files.items():
        (d / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_days(scenario, days, demo_day):
    d = OUT / scenario
    obj = {"synthetic": True, "timezone": "Europe/Vilnius", "checkTime": "09:00",
           "demoStartsAfter": demo_day, "days": days}
    (d / "days.json").write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")


def clinic_start():
    safe_rules = {
        mf.U_COORD: [rule("AQAAAJ5dZqA=SYN1", "Copy invoices to IT helper", True,
                          forward_to=[f"it-helper@{DOMAIN}"])],
        mf.U_RECEPTION: [rule("AQAAAJ5dZqA=SYN2", "Old holiday forward (switched off)", False,
                              forward_to=["old-temp@holiday.example.net"], seq=1)],
    }
    return {
        "authorizationPolicy.json": mf.authorization_policy(legacy_user_consent=True),
        "directoryRoles.json": directory_roles([mf.U_ADMIN], [mf.U_ADMIN]),
        "securityDefaults.json": security_defaults(True),
        "auditConfig.json": audit_config(False),   # not on by default for Business Basic
        "messageRules.json": message_rules(safe_rules),
        "mailboxForwarding.json": mailbox_forwarding([
            (mf.U_ADMIN, None, False), (mf.U_COORD, None, False), (mf.U_RECEPTION, None, False)]),
        "sharedItems.json": shared_items([
            {**share("01SYNTHETICITEM0001", "Patient intake form (template).docx", mf.U_RECEPTION,
                     "aTowIy5mfG1lbWJlcnNoaXA", "view", ["read"]), "permissions": [
                {"id": "aTowIy5mfG1lbWJlcnNoaXA-owner", "roles": ["owner"],
                 "grantedToV2": {"user": {"id": mf.U_RECEPTION, "displayName": "Reception (fictional)"}}}]},
            {**share("01SYNTHETICITEM0002", "Volunteer rota 2027.xlsx", mf.U_COORD,
                     "bTowIy5mfG1lbWJlcnNoaXB", "edit", ["write"]), "permissions": [
                {"id": "bTowIy5mfG1lbWJlcnNoaXB-owner", "roles": ["owner"],
                 "grantedToV2": {"user": {"id": mf.U_COORD, "displayName": "Coordinator (fictional)"}}}]},
        ]),
        "serviceAnnouncementMessages.json": service_messages([MC_COPILOT_CHAT]),
    }


def anon_link(perm_id, link_type, roles):
    return {"id": perm_id, "roles": roles, "hasPassword": False, "expirationDateTime": None,
            "link": {"scope": "anonymous", "type": link_type,
                     "webUrl": f"https://clinic-my.sharepoint.example/:x:/g/SYNTHETIC-{perm_id}"}}


def main():
    base = mf.baseline()
    item = lambda iid: {"itemId": iid}  # noqa: E731
    user = lambda uid: {"userId": uid}  # noqa: E731
    write_start("ms-clinic", base, clinic_start())
    days = [
        day("2026-11-30", en="First check: the watchdog saves today's settings as the starting point.",
            lt="Pirmas patikrinimas: šiandienos nustatymai išsaugomi kaip atskaitos taškas."),
        day("2026-12-01", en="Nothing changed.", lt="Niekas nepasikeitė."),
        day("2026-12-02", events=[ev("append", "messageRules.json",
                                     ["value", user(mf.U_RECEPTION), "rules"],
                                     rule("AQAAAJ5dZqA=SYN3", "Send everything to my backup", True,
                                          redirect_to=["reception.backup@mailbox.example.net"], seq=2))],
            en="Reception made an inbox rule that sends all mail to an outside address.",
            lt="Registratūra sukūrė pašto taisyklę, kuri visus laiškus siunčia išorės adresu."),
        day("2026-12-03", run=False, events=new_ai_app_event(),
            en="Computer off. Reception connected an AI email assistant from an unverified publisher.",
            lt="Kompiuteris išjungtas. Registratūra prijungė DI pašto asistentą iš nepatvirtinto leidėjo."),
        day("2026-12-04", run=False, events=[ev("append", "directoryRoles.json",
                                                ["value", {"roleTemplateId": GLOBAL_ADMIN}, "members"],
                                                user_ref(U_VOLUNTEER))],
            en="Computer off. A weekend volunteer was made a Global Administrator.",
            lt="Kompiuteris išjungtas. Savaitgalio savanoris tapo visuotiniu administratoriumi."),
        day("2026-12-05", en="Check runs again after two days off and catches up.",
            lt="Patikrinimas vėl veikia po dviejų dienų pertraukos ir pasiveja."),
        day("2026-12-06", events=[
            ev("set", "securityDefaults.json", ["isEnabled"], False),
            ev("set", "mailboxForwarding.json",
               ["value", {"UserPrincipalName": f"coordinator@{DOMAIN}"}, "ForwardingSmtpAddress"],
               "smtp:coordinator.home@personal.example.com"),
            ev("set", "mailboxForwarding.json",
               ["value", {"UserPrincipalName": f"coordinator@{DOMAIN}"}, "DeliverToMailboxAndForward"],
               True),
            ev("append", "sharedItems.json", ["value", item("01SYNTHETICITEM0001"), "permissions"],
               anon_link("aTowIy5mfG1lbWJlcnNoaXA", "view", ["read"])),
            ev("append", "sharedItems.json", ["value", item("01SYNTHETICITEM0002"), "permissions"],
               anon_link("bTowIy5mfG1lbWJlcnNoaXB", "edit", ["write"])),
            ev("append", "serviceAnnouncementMessages.json", ["value"],
               service_messages([MC_COPILOT_APP])["value"][0]),
        ], en="Security defaults were switched off; the coordinator's mailbox forwards to a home "
              "address; two files got 'anyone with the link' sharing; Microsoft posted about the "
              "Copilot app.",
            lt="Išjungti numatytieji saugos nustatymai; koordinatoriaus pašto dėžutė persiunčia laiškus "
               "į asmeninį adresą; du failai bendrinami „bet kam, turinčiam nuorodą“; „Microsoft“ "
               "paskelbė apie „Copilot“ programėlę."),
        day("2026-12-07", events=meeting_notes_app_event(),
            en="The coordinator connected a meeting-notes app (verified publisher, calendar access).",
            lt="Koordinatorius prijungė susitikimų užrašų programėlę (patvirtintas leidėjas, prieiga "
               "prie kalendoriaus)."),
        *[day(f"2026-12-{d:02d}", run=False, en="Computer off (holiday).",
              lt="Kompiuteris išjungtas (atostogos).") for d in range(8, 17)],
        day("2026-12-17", en="Back after 10 days off. Longer than Microsoft keeps sign-in and audit "
                             "logs on the free tier (7 days).",
            lt="Grįžta po 10 dienų pertraukos. Tai ilgiau, nei „Microsoft“ nemokamame plane saugo "
               "prisijungimo ir audito žurnalus (7 dienas)."),
    ]
    write_days("ms-clinic", days, demo_day="2026-12-06")

    calm = clinic_start()
    calm["authorizationPolicy.json"] = mf.authorization_policy(legacy_user_consent=False,
                                                               users_can_register=False)
    calm["auditConfig.json"] = audit_config(True)
    write_start("ms-calm", base, calm)
    write_days("ms-calm", [
        day("2026-12-05", en="First check.", lt="Pirmas patikrinimas."),
        day("2026-12-06", en="Nothing changed.", lt="Niekas nepasikeitė."),
        day("2026-12-07", events=[
            ev("append", "sharedItems.json", ["value", item("01SYNTHETICITEM0002"), "permissions"],
               anon_link("cTowIy5mfG1lbWJlcnNoaXC", "view", ["read"]))],
            en="The rota got a view-only 'anyone with the link' share.",
            lt="Grafikas bendrinamas „bet kam, turinčiam nuorodą“ (tik peržiūra)."),
    ], demo_day="2026-12-07")
    print("Watchdog fixtures written under", OUT)


if __name__ == "__main__":
    main()
