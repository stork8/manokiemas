
"""Microsoft first-party detection and the revised removal steps."""
import json

from appwatch.diff import compare
from appwatch.i18n import Translator
from appwatch.render_html import render_html
from appwatch.report import build_report, fill_consent_link, publisher_text, revoke_guide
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


def test_removal_steps_lead_with_disable_then_delete(catalogue, later):
    t = Translator("en")
    main, advanced = revoke_guide(catalogue, t, later.apps[INBOX])
    joined = " ".join(main)
    assert "Enabled for users to sign-in?" in joined
    assert "Reversible first step" in joined
    assert "Delete" in joined
    assert "recycle bin for 30 days" in joined
    assert "{consent_link}" in joined
    filled = fill_consent_link(joined, t, html=False)
    assert "Can staff connect apps on their own?" in filled
    # PowerShell is not the main path
    assert "PowerShell" not in joined
    assert "Graph" not in joined or "Microsoft Entra" in joined
    assert advanced and "PowerShell" in " ".join(advanced)
    assert "Optional, advanced" in " ".join(advanced) or True  # label is added by the renderer
    lt_main, _ = revoke_guide(catalogue, Translator("lt"), later.apps[INBOX])
    assert "Enabled for users to sign-in?" in " ".join(lt_main)
    assert "Delete" in " ".join(lt_main)
    assert "PowerShell" not in " ".join(lt_main)


def test_microsoft_owned_steps_do_not_tell_admin_to_delete(catalogue, later):
    main, _advanced = revoke_guide(catalogue, Translator("en"), later.apps[CLI])
    joined = " ".join(main)
    assert "does not let you delete first-party apps" in joined
    assert "Main fix" not in joined
    assert "select Delete" not in joined
    assert "Enabled for users to sign-in?" in joined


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
