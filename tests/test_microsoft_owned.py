
"""Microsoft first-party detection and the revised removal steps."""
import json
from html import unescape

from appwatch.diff import compare
from appwatch.i18n import Translator
from appwatch.render_html import render_html
from appwatch.render_text import render_text
from appwatch.report import (MS_ADMIN_TOOL, MS_OWNED, THIRD_PARTY, build_report,
                            fill_consent_link, publisher_text, revoke_guide, revoke_kind, revoke_links)
from appwatch.risk import SCORE_MICROSOFT_OWNED, assess
from appwatch.snapshot import load_snapshot
from conftest import WEEK, edit_json
from test_snapshot import INBOX, NEWS

CLI = "14d82eec-204b-4c2f-b7e8-296a70dab67e"
GRAPH = "00000003-0000-0000-c000-000000000000"
MS_SERVICES = "f8cdef31-a31e-4b4a-93e4-5f571e91255a"
MS_CORP = "72f988bf-86f1-41af-91ab-2d7cd011db47"


def test_fixtures_give_first_party_apps_documented_owner_tenants(baseline, later):
    for snap in (baseline, later):
        assert snap.apps[GRAPH].app_owner_organization_id == MS_SERVICES
        assert snap.apps[CLI].app_owner_organization_id == MS_CORP
    # InboxPilot exists only in the later snapshot
    assert later.apps[INBOX].app_owner_organization_id not in {MS_SERVICES, MS_CORP}


def test_graph_cli_is_microsoft_owned_inboxpilot_is_not(later, catalogue):
    assert catalogue.is_microsoft_owned(later.apps[CLI])
    assert catalogue.is_microsoft_owned(later.apps[GRAPH])
    assert not catalogue.is_microsoft_owned(later.apps[INBOX])
    assert not catalogue.is_microsoft_owned(later.apps[NEWS])


def test_publisher_label_made_by_microsoft_not_unverified(later, catalogue):
    t = Translator("en")
    assert publisher_text(t, later.apps[CLI], catalogue) == "Made by Microsoft"
    assert publisher_text(t, later.apps[INBOX], catalogue) == "Publisher not verified by Microsoft"
    assert "RotaPlanner Ltd (fictional)" in publisher_text(t, later.apps["c75c9288-a5fa-4445-8083-4ff2bc88e136"], catalogue)
    assert publisher_text(Translator("lt"), later.apps[CLI], catalogue) == "Sukurta „Microsoft“"


def test_display_name_alone_does_not_make_an_app_microsoft_owned(snapshot_copy, catalogue):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    def spoof(d):
        for s in d["value"]:
            if s["appId"] == INBOX:
                s["displayName"] = "Microsoft Graph Helper"
                s["publisherName"] = "Microsoft Corporation"
    edit_json(p / "servicePrincipals.json", spoof)
    snap = load_snapshot(p)
    assert snap.apps[INBOX].name == "Microsoft Graph Helper"
    assert not catalogue.is_microsoft_owned(snap.apps[INBOX])
    assert publisher_text(Translator("en"), snap.apps[INBOX], catalogue) == "Publisher not verified by Microsoft"


def test_week_report_labels_graph_cli_as_made_by_microsoft(catalogue, later, baseline):
    html = render_html(build_report(compare(baseline, later), catalogue), "en")
    assert "Made by Microsoft" in html
    # Graph CLI appears in the inventory table, not in "Do this first"
    cli_pos = html.index("Microsoft Graph Command Line Tools")
    window = html[cli_pos:cli_pos + 800]
    assert "Made by Microsoft" in window
    assert "Publisher not verified by Microsoft" not in window
    # Third-party findings still show the unverified warning
    assert "Publisher not verified by Microsoft" in html


def test_microsoft_owned_risky_grant_is_listed_but_ranked_lower(snapshot_copy, catalogue, later):
    """Same new Mail.Send grant: unverified third-party outranks a Microsoft-owned app."""
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")

    def widen_cli(d):
        for g in d["value"]:
            if g["clientId"] == "1ad60f98-cdf3-4025-9886-1ed995dc60fc":  # Graph CLI SP
                g["scope"] = "User.Read Directory.Read.All Mail.Send"
    edit_json(new / "oauth2PermissionGrants.json", widen_cli)
    a = assess(compare(load_snapshot(prev), load_snapshot(new)), catalogue)
    assert [f.app.app_id for f in a.findings] == [CLI]
    f = a.findings[0]
    assert [p.access.permission for p in f.permissions] == ["Mail.Send"]
    # High (30) + persistent? CLI also has no offline_access in baseline grant.
    # 30 + SCORE_MICROSOFT_OWNED (-20) = 10, and no unverified bonus.
    assert f.score == 30 + SCORE_MICROSOFT_OWNED
    # Compare with the week-fixture unverified NewsletterSync Mail.Send (high + unverified = 40)
    week = assess(compare(load_snapshot(WEEK / "2026-11-28T09-00"), later), catalogue)
    news = next(x for x in week.findings if x.app.app_id == NEWS)
    assert news.score > f.score


# Phrase that appears only as an action to turn sign-in off, not in the "do not" warning.
DISABLE_ACTION = "Reversible first step"
DELETE_ACTION = "select Delete"
RECYCLE = "recycle bin for 30 days"

GENERIC_MS_APP = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
GENERIC_MS_SP = "bbbbbbbb-bbbb-4ccc-8ddd-eeeeeeeeeeee"


def test_removal_steps_lead_with_disable_then_delete(catalogue, later):
    t = Translator("en")
    kind, heading, main, advanced = revoke_guide(catalogue, t, later.apps[INBOX])
    assert kind == THIRD_PARTY
    assert heading == t("label_revoke")
    joined = " ".join(main)
    assert "Enabled for users to sign-in?" in joined
    assert DISABLE_ACTION in joined
    assert "Delete" in joined
    assert RECYCLE in joined
    assert "{consent_link}" in joined
    filled = fill_consent_link(joined, t, html=False)
    assert "Can staff connect apps on their own?" in filled
    # PowerShell is not the main path
    assert "PowerShell" not in joined
    assert "Graph" not in joined or "Microsoft Entra" in joined
    assert advanced and "PowerShell" in " ".join(advanced)
    lt_kind, _, lt_main, lt_adv = revoke_guide(catalogue, Translator("lt"), later.apps[INBOX])
    assert lt_kind == THIRD_PARTY
    assert "Enabled for users to sign-in?" in " ".join(lt_main)
    assert "Delete" in " ".join(lt_main)
    assert "PowerShell" not in " ".join(lt_main)
    assert lt_adv and "PowerShell" in " ".join(lt_adv)
    links = " ".join(revoke_links(catalogue, kind))
    assert "disable-user-sign-in-portal" in links
    assert "delete-application-portal" in links


def test_generic_microsoft_owned_has_no_disable_or_delete_steps(catalogue, later):
    """Microsoft Graph (and any other non-allowlisted Microsoft-owned app): explain only."""
    t = Translator("en")
    app = later.apps[GRAPH]
    assert catalogue.is_microsoft_owned(app)
    assert not catalogue.is_microsoft_admin_tool(app)
    kind, heading, main, advanced = revoke_guide(catalogue, t, app)
    assert kind == MS_OWNED
    assert heading == "Do not switch this off"
    joined = " ".join(main)
    assert DISABLE_ACTION not in joined
    assert DELETE_ACTION not in joined
    assert RECYCLE not in joined
    assert "Do not turn off sign-in or delete this app" in joined
    assert "Microsoft's own services" in joined or "Microsoft's own service" in joined
    assert "can break email, Teams or sign-in" in joined
    assert advanced == []
    assert revoke_links(catalogue, kind) == []
    lt_kind, lt_heading, lt_main, lt_adv = revoke_guide(catalogue, Translator("lt"), app)
    assert lt_kind == MS_OWNED
    assert lt_heading == "Šios programėlės neišjunkite"
    lt_joined = " ".join(lt_main)
    assert "Grįžtamas pirmas žingsnis" not in lt_joined
    assert "pasirinkite Delete" not in lt_joined.lower() and "select Delete" not in lt_joined
    assert "neišjunkite prisijungimo" in lt_joined.lower() or "Neišjunkite prisijungimo" in lt_joined
    assert "pačią" in lt_joined.lower() or "pačios" in lt_joined.lower() or "Microsoft" in lt_joined
    assert lt_adv == []


def test_allowlisted_admin_tool_uses_cautious_wording(catalogue, later):
    t = Translator("en")
    app = later.apps[CLI]
    assert catalogue.is_microsoft_admin_tool(app)
    kind, heading, main, advanced = revoke_guide(catalogue, t, app)
    assert kind == MS_ADMIN_TOOL
    assert heading == "Ask your IT helper first"
    joined = " ".join(main)
    assert "Ask your IT helper first" in joined
    assert "Assignment required?" in joined
    assert "Admin consent" in joined
    assert "review who" in joined.lower() or "Review who" in joined
    assert "Do not set “Enabled for users to sign-in?” to No" in joined
    assert DISABLE_ACTION not in joined
    assert DELETE_ACTION not in joined
    assert RECYCLE not in joined
    assert advanced == []
    links = " ".join(revoke_links(catalogue, kind))
    assert "howto-restrict-your-app-to-a-set-of-users" in links
    assert "manage-application-permissions" in links
    assert "disable-user-sign-in-portal" not in links
    assert "delete-application-portal" not in links
    lt_kind, lt_heading, lt_main, _ = revoke_guide(catalogue, Translator("lt"), app)
    assert lt_kind == MS_ADMIN_TOOL
    assert lt_heading == "Pirmiausia pasitarkite su IT pagalbininku"
    lt_joined = " ".join(lt_main)
    assert "Pirmiausia pasitarkite su IT pagalbininku" in lt_joined
    assert "Assignment required?" in lt_joined
    assert "Nenustatykite šiai programėlei „Enabled for users to sign-in?“ į No" in lt_joined
    assert "Grįžtamas pirmas žingsnis" not in lt_joined


def test_html_inventory_notes_microsoft_owned_and_admin_tools(catalogue, later, baseline):
    html = render_html(build_report(compare(baseline, later), catalogue), "en")
    # Week fixtures have Graph CLI (allowlisted) as the only Microsoft-owned *client*.
    cpos = html.index("Microsoft Graph Command Line Tools")
    cwin = html[cpos:cpos + 900]
    assert "Made by Microsoft" in cwin
    assert "Ask your IT helper first before changing access" in cwin
    assert "do not turn it off" not in cwin
    # The generic "do not turn it off" wording must not appear on this report:
    # there is no non-allowlisted Microsoft-owned client in the week fixtures.
    assert "do not turn it off" not in html
    lt_text = unescape(render_html(build_report(compare(baseline, later), catalogue), "lt"))
    assert "pirmiausia pasitarkite su IT pagalbininku" in lt_text


def _add_generic_ms_app(directory):
    """Add a fictional Microsoft-owned app that is not on the admin-tools allowlist."""
    def add_sp(d):
        d["value"].append({
            "id": GENERIC_MS_SP,
            "accountEnabled": True,
            "appDisplayName": "Microsoft Contoso Service (fictional first-party stand-in)",
            "appId": GENERIC_MS_APP,
            "appOwnerOrganizationId": MS_SERVICES,
            "displayName": "Microsoft Contoso Service (fictional first-party stand-in)",
            "publisherName": "Microsoft Services",
            "servicePrincipalType": "Application",
            "signInAudience": "AzureADMultipleOrgs",
            "tags": ["WindowsAzureActiveDirectoryIntegratedApp"],
            "verifiedPublisher": {"displayName": None, "verifiedPublisherId": None, "addedDateTime": None},
            "appRoles": [],
            "oauth2PermissionScopes": [],
        })
    def add_grant(d):
        d["value"].append({
            "clientId": GENERIC_MS_SP,
            "consentType": "AllPrincipals",
            "id": "generic-ms-owned-grant",
            "principalId": None,
            "resourceId": "82ca708c-5f27-4273-b438-37fe5d30cebd",
            "scope": "User.Read Mail.Send",
        })
    edit_json(directory / "servicePrincipals.json", add_sp)
    edit_json(directory / "oauth2PermissionGrants.json", add_grant)


def test_html_generic_microsoft_owned_finding_has_no_disable_or_delete(snapshot_copy, catalogue):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")
    _add_generic_ms_app(new)
    rep = build_report(compare(load_snapshot(prev), load_snapshot(new)), catalogue)
    app = load_snapshot(new).apps[GENERIC_MS_APP]
    assert revoke_kind(catalogue, app) == MS_OWNED
    html = render_html(rep, "en")
    # Finding block is this fictional first-party app (no third-party findings).
    assert "Microsoft Contoso Service" in html
    assert "Do not switch this off" in html
    assert "Do not turn off sign-in or delete this app" in html
    assert "do not turn it off" in unescape(html)
    assert DISABLE_ACTION not in html
    assert DELETE_ACTION not in html
    assert RECYCLE not in html
    assert "disable-user-sign-in-portal" not in html
    assert "delete-application-portal" not in html
    assert "Optional, advanced" not in html
    plain = render_text(rep, "en")
    assert "Do not switch this off" in plain
    assert DISABLE_ACTION not in plain
    assert DELETE_ACTION not in plain


def test_html_allowlisted_admin_tool_finding_is_cautious(snapshot_copy, catalogue, later):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")

    def widen_cli(d):
        for g in d["value"]:
            if g["clientId"] == "1ad60f98-cdf3-4025-9886-1ed995dc60fc":
                g["scope"] = "User.Read Directory.Read.All Mail.Send"
    edit_json(new / "oauth2PermissionGrants.json", widen_cli)
    html = render_html(build_report(compare(load_snapshot(prev), load_snapshot(new)), catalogue), "en")
    assert "Ask your IT helper first" in html
    assert "Assignment required?" in html
    assert "Do not set “Enabled for users to sign-in?” to No" in html
    assert DISABLE_ACTION not in html
    assert DELETE_ACTION not in html
    assert "disable-user-sign-in-portal" not in html
    assert "howto-restrict-your-app-to-a-set-of-users" in html


def test_html_revoke_links_consent_section_and_not_powershell_as_main_path(catalogue, baseline, later):
    html = render_html(build_report(compare(baseline, later), catalogue), "en")
    # Main steps mention disable and delete, and link to the consent section
    assert "Reversible first step" in html
    assert "select Delete" in html
    assert 'href="#consent"' in html
    # PowerShell may appear only in the optional advanced note
    assert "Optional, advanced" in html
    advanced_at = html.index("Optional, advanced")
    assert "PowerShell" in html[advanced_at:]
    assert "PowerShell" not in html[html.index("How to remove this access"):advanced_at]


def test_html_lithuanian_revoke_steps(catalogue, baseline, later):
    html = render_html(build_report(compare(baseline, later), catalogue), "lt")
    assert "Grįžtamas pirmas žingsnis" in html
    assert "Delete" in html
    assert 'href="#consent"' in html
    assert "PowerShell" in html[html.index("Pasirinktinai, pažengusiems"):]
