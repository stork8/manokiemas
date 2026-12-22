import re
from datetime import datetime
from html.parser import HTMLParser

import pytest

from appwatch import diff as D
from appwatch.diff import LOCAL_TZ, compare
from appwatch.i18n import load_locale
from appwatch.render_html import render_html
from appwatch.report import build_report
from appwatch.snapshot import load_snapshot
from conftest import WEEK

FIXED = datetime(2026, 12, 6, 21, 0, tzinfo=LOCAL_TZ)


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.text = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


@pytest.fixture(scope="module")
def week_report(catalogue):
    b = load_snapshot(WEEK / "2026-11-28T09-00")
    l = load_snapshot(WEEK / "2026-12-03T09-05")
    return build_report(compare(b, l), catalogue, generated_at=FIXED)


def parse(html):
    c = Collector()
    c.feed(html)
    return c


@pytest.mark.parametrize("lang", ["en", "lt"])
def test_html_is_self_contained(week_report, lang):
    html = render_html(week_report, lang, alt_lang_href="report.x.html")
    c = parse(html)
    assert "script" not in c.tags
    assert not any(t == "link" for t in c.tags)
    assert not any(t == "img" for t in c.tags)
    assert "<style>" in html
    assert f'<html lang="{lang}">' in html


def test_html_english_content(week_report):
    html = render_html(week_report, "en")
    text = " ".join(parse(html).text)
    assert "Changes since the previous check, 5 days ago" in text
    assert "Synthetic test data" in text
    assert "This kit only reads policy and settings. It changes nothing." in text
    assert "Can staff connect apps on their own?" in text
    assert "InboxPilot AI Assistant (fictional)" in text
    assert "NewsletterSync (fictional)" in text
    assert "Can send email that comes from the real address" in text
    assert "Enabled for users to sign-in?" in text
    assert "MS.AAD.5.2v1" in text
    # Consent question is near the top, before "Do this first". Compare heading
    # positions in the HTML (the skip-link also contains "Do this first").
    html = render_html(week_report, "en")
    assert html.index('id="consent"') < html.index('id="do-first"')
    assert html.index("This kit only reads policy and settings") < html.index('id="consent"')
    assert html.index('id="consent"') < html.index('id="inventory"')
    # The skip-link also mentions "Do this first"; the heading itself comes after consent.
    assert html.index('id="consent">Can staff connect apps on their own?') < html.index('id="do-first">Do this first')
    # InboxPilot is priority 1, before NewsletterSync
    assert text.index("InboxPilot") < text.index("NewsletterSync")
    # All three checks are evaluated (none shows "Not checked") when policy data is present
    assert "This snapshot has no data for this setting." not in text
    # The three checks appear as Fix, not as Not checked
    for policy in ("MS.AAD.5.1v1", "MS.AAD.5.2v1", "MS.AAD.5.3v1"):
        assert policy in text


def test_html_lithuanian_content(week_report):
    text = " ".join(parse(render_html(week_report, "lt")).text)
    assert "prieš 5 dienas" in text
    assert "Pirmiausia padarykite tai" in text
    assert "Gali siųsti laiškus iš tikrojo" in text
    assert "Bandomieji duomenys" in text
    assert "Ši priemonė tik skaito politiką ir nustatymus. Ji nieko nekeičia." in text
    assert "Ar darbuotojai gali patys prijungti programėles?" in text
    html = render_html(week_report, "lt")
    assert html.index('id="consent"') < html.index('id="do-first"')
    assert html.index("Ši priemonė tik skaito politiką ir nustatymus. Ji nieko nekeičia.") < html.index('id="consent"')
    assert 'id="consent">Ar darbuotojai gali patys prijungti programėles?' in html


def test_html_escapes_untrusted_app_names(catalogue, snapshot_copy):
    import json
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "evil")
    sp = json.loads((p / "servicePrincipals.json").read_text(encoding="utf-8"))
    for s in sp["value"]:
        if s["displayName"].startswith("InboxPilot"):
            s["displayName"] = '<script>alert("x")</script>'
    (p / "servicePrincipals.json").write_text(json.dumps(sp), encoding="utf-8")
    rep = build_report(compare(load_snapshot(WEEK / "2026-11-28T09-00"), load_snapshot(p)), catalogue, FIXED)
    html = render_html(rep, "en")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_no_change_report_says_so(catalogue, quiet_pair):
    rep = build_report(compare(*quiet_pair), catalogue, FIXED)
    text = " ".join(parse(render_html(rep, "en")).text)
    assert "Nothing changed since the previous snapshot." in text
    assert "1 day ago" in text


def test_long_gap_warning_shown(catalogue, snapshot_copy):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p", "2026-11-20T09:00:00+02:00")
    rep = build_report(compare(load_snapshot(prev), load_snapshot(WEEK / "2026-12-03T09-05")), catalogue, FIXED)
    html = render_html(rep, "en")
    assert "13 days ago" in html
    assert "kept for only 7 days" in html


def test_dynamic_locale_keys_exist():
    en = load_locale("en")
    for t in (D.NEW_APP, D.ADDED_PERMISSION, D.WIDENED_CONSENT, D.MORE_USERS, D.FEWER_USERS,
              D.REMOVED_PERMISSION, D.REMOVED_APP):
        assert f"change_{t}" in en
    for lvl in ("critical", "high", "medium", "low", "unknown"):
        assert f"risk_{lvl}" in en


def test_render_is_deterministic(week_report):
    assert render_html(week_report, "en") == render_html(week_report, "en")


def test_missing_policy_shows_not_checked(catalogue, snapshot_copy):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    (p / "authorizationPolicy.json").unlink()
    (p / "adminConsentRequestPolicy.json").unlink()
    rep = build_report(compare(load_snapshot(WEEK / "2026-11-28T09-00"), load_snapshot(p)),
                       catalogue, FIXED)
    html = render_html(rep, "en")
    text = " ".join(parse(html).text)
    assert "Can staff connect apps on their own?" in text
    assert text.count("Not checked") == 3
    assert "This snapshot has no data for this setting." in text
