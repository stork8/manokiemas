"""Generate the SYNTHETIC Google Workspace timeline "google-choir".

"Example Community Choir (synthetic)" on Google Workspace Business Starter. Users,
apps, client IDs, file IDs and links are made up. Shapes follow the documented
Admin SDK Directory API (users, tokens), Gmail API (settings.autoForwarding) and
Drive API v3 (files, permissions) resources, written by hand, not recorded.

Google has no API equivalent of Microsoft's Message Center feed that we found; the
AI announcements file is our own list of public Google Workspace Updates posts
(real URLs, checked 7 Dec 2026).

Run:  python3 fixtures/make_google_fixtures.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_watchdog_fixtures import OUT, day, ev, write_days  # noqa: E402

DOMAIN = "choir.example.org"


def u(uid, name, email, admin=False, enrolled=True, enforced=True):
    return {"kind": "admin#directory#user", "id": uid, "primaryEmail": email,
            "name": {"fullName": name}, "isAdmin": admin, "isDelegatedAdmin": False,
            "isEnrolledIn2Sv": enrolled, "isEnforcedIn2Sv": enforced, "suspended": False}


USERS = [
    u("100000000000000000001", "Choir chair (fictional)", f"chair@{DOMAIN}", admin=True),
    u("100000000000000000002", "Treasurer (fictional)", f"treasurer@{DOMAIN}"),
    u("100000000000000000003", "Librarian (fictional)", f"music@{DOMAIN}"),
]


def token(client_id, name, scopes):
    return {"kind": "admin#directory#token", "clientId": client_id, "displayText": name,
            "scopes": scopes, "anonymous": False, "nativeApp": False}


def drive_file(fid, name, owner):
    return {"kind": "drive#file", "id": fid, "name": name,
            "owners": [{"emailAddress": owner}],
            "webViewLink": f"https://docs.google.example/d/{fid}/view",
            "permissions": [{"kind": "drive#permission", "id": f"perm-owner-{fid}",
                             "type": "user", "role": "owner", "emailAddress": owner}]}


ANYONE = lambda role: {"kind": "drive#permission", "id": "anyoneWithLink",  # noqa: E731
                       "type": "anyone", "role": role, "allowFileDiscovery": False}


def main():
    d = OUT / "google-choir" / "start"
    d.mkdir(parents=True, exist_ok=True)
    files = {
        "meta.json": {
            "synthetic": True,
            "note": "SYNTHETIC test data for a fictional organisation. Not from a real account.",
            "provider": "google", "tenantId": "C0SYNTHETIC", "tenantDisplayName":
            "Example Community Choir (synthetic)", "primaryDomain": DOMAIN,
            "acceptedDomains": [DOMAIN], "edition": "Google Workspace Business Starter",
            "region": "EEA", "capturedAt": "set by the daily run", "source": "recorded-fixture",
            "toolVersion": "0.2.0"},
        "users.json": {"kind": "admin#directory#users", "users": USERS},
        "tokens.json": {"note": "Wrapper: one Directory API tokens.list per user.", "value": [
            {"userKey": f"chair@{DOMAIN}", "items": [
                token("111111111111-synthetic.apps.googleusercontent.example", "Choir Rota (fictional)",
                      ["openid", "https://www.googleapis.com/auth/userinfo.email",
                       "https://www.googleapis.com/auth/calendar"])]},
            {"userKey": f"treasurer@{DOMAIN}", "items": []},
            {"userKey": f"music@{DOMAIN}", "items": []}]},
        "gmailForwarding.json": {"note": "Wrapper: Gmail users.settings.getAutoForwarding per user.",
                                 "value": [{"user": x["primaryEmail"],
                                            "autoForwarding": {"enabled": False}} for x in USERS]},
        "driveFiles.json": {"note": "Wrapper: Drive files with their permissions lists.", "value": [
            drive_file("1SYNTHETICfileMembers", "Members and phone numbers.xlsx", f"treasurer@{DOMAIN}"),
            drive_file("1SYNTHETICfileScores", "Christmas concert scores.pdf", f"music@{DOMAIN}")]},
        "announcements.json": {"note": "Our own list of public Google Workspace Updates posts.",
                               "value": [{
                                   "id": "gwu-2025-01-gemini-in-business",
                                   "title": "Gemini AI included in Google Workspace Business plans",
                                   "published": "2025-01-15",
                                   "url": "https://knowledge.workspace.google.com/admin/generative-ai/workspace-with-gemini/manage-access-to-gemini-features-in-workspace-services"}]},
    }
    for name, obj in files.items():
        (d / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    tre = {"userKey": f"treasurer@{DOMAIN}"}
    days = [
        day("2026-11-30", en="First check: today's settings are saved as the starting point.",
            lt="Pirmas patikrinimas: šiandienos nustatymai išsaugomi kaip atskaitos taškas."),
        day("2026-12-02", events=[ev("append", "tokens.json", ["value", tre, "items"], token(
            "222222222222-synthetic.apps.googleusercontent.example", "NoteGenie AI (fictional)",
            ["openid", "https://www.googleapis.com/auth/userinfo.email",
             "https://www.googleapis.com/auth/gmail.readonly",
             "https://www.googleapis.com/auth/drive"]))],
            en="The treasurer connected an AI note-taking app that can read all mail and all Drive files.",
            lt="Iždininkas prijungė DI užrašų programėlę, kuri gali skaityti visus laiškus ir visus "
               "„Drive“ failus."),
        day("2026-12-03", events=[
            ev("set", "gmailForwarding.json", ["value", {"user": f"treasurer@{DOMAIN}"},
                                               "autoForwarding"],
               {"enabled": True, "emailAddress": "treasurer.home@personal.example.com",
                "disposition": "leaveInInbox"}),
            ev("set", "users.json", ["users", {"primaryEmail": f"music@{DOMAIN}"}, "isAdmin"], True),
        ], en="The treasurer's mail is now auto-forwarded to a personal address; the librarian was "
              "made a super admin.",
            lt="Iždininko laiškai automatiškai persiunčiami į asmeninį adresą; bibliotekininkas tapo "
               "pagrindiniu administratoriumi."),
        day("2026-12-04", events=[
            ev("set", "users.json", ["users", {"primaryEmail": f"music@{DOMAIN}"}, "isEnforcedIn2Sv"],
               False),
            ev("append", "driveFiles.json", ["value", {"id": "1SYNTHETICfileMembers"}, "permissions"],
               ANYONE("reader")),
            ev("append", "announcements.json", ["value"], {
                "id": "gwu-2025-10-gemini-in-chrome",
                "title": "Use the Gemini in Chrome AI browsing assistant, now generally available",
                "published": "2025-10-02",
                "url": "https://workspaceupdates.googleblog.com/2025/10/use-gemini-in-chrome-ai-browsing-assistant.html"}),
        ], en="2-Step Verification is no longer enforced for the librarian; the members list is "
              "shared with anyone who has the link; Google turned on Gemini in Chrome.",
            lt="Bibliotekininkui nebeprivaloma dviejų veiksmų patvirtinimas; narių sąrašas bendrinamas "
               "su visais, turinčiais nuorodą; „Google“ įjungė „Gemini“ naršyklėje „Chrome“."),
        day("2026-12-05", en="Nothing changed.", lt="Niekas nepasikeitė."),
    ]
    write_days("google-choir", days, demo_day="2026-12-04")
    print("Google fixtures written under", OUT / "google-choir")


if __name__ == "__main__":
    main()
