"""Plain language in the main UI, readable change log, notices that do not apply."""
import html as H
import re
import sys
from pathlib import Path

import pytest

from appwatch import fixes, web
from appwatch.server import App, run_next_check
from appwatch.watchdog import evaluate_workdir

sys.path.insert(0, str(Path(__file__).parent))
from test_watchdog_consent import serve  # noqa: E402

SCOPE = re.compile(r"\b[A-Z][A-Za-z]+\.(?:Read|ReadWrite|Send)[A-Za-z.]*\b|offline_access|googleapis\.com/auth|\bMC\d{4,}")
GLOBAL = re.compile(r"Global Administrator(?! \()")
CA = re.compile(r"(?<!\()Conditional Access(?! Administrator)(?!\))")


def main_text(html: str) -> str:
    """The page without the parts that are for IT helpers."""
    html = re.sub(r"<details>.*?</details>", "", html, flags=re.S)
    html = re.sub(r"<tr>(?:(?!</tr>).)*IT helpers(?:(?!</tr>).)*</tr>", "", html, flags=re.S)
    # the MC number row is allowed: it is explained right under the table (see the MC test below)
    html = re.sub(r"<tr>(?:(?!</tr>).)*Microsoft notice number(?:(?!</tr>).)*</tr>", "", html, flags=re.S)
    return H.unescape(re.sub(r"<[^>]+>", " ", html))


def pages(get, app):
    ev = evaluate_workdir(app.workdir)
    urls = ["/", "/?lang=lt", "/log"] + [f"/f/{f.id}" for f in ev.open_findings]
    for u in urls:
        yield u, get(u)[1]


@pytest.mark.parametrize("scenario", ["ms-clinic", "google-choir"])
def test_main_ui_has_no_raw_scope_names_or_mc_ids(tmp_path, scenario):
    with serve(tmp_path, scenario) as (app, get, post):
        for _ in range(3):
            post("/run-next", lang="en", csrf=app.csrf)
        for u, html in pages(get, app):
            text = main_text(html)
            assert not SCOPE.search(text), (u, SCOPE.search(text).group(0))
            assert not GLOBAL.search(text), u
            assert not CA.search(text), (u, text[CA.search(text).start() - 40:CA.search(text).end() + 40])


def test_roles_and_permissions_come_with_a_plain_explanation(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        _, home, _ = get("/")
        assert "Global Administrator (can change everything in your account)" in home
        assert "read, change and delete email" in home and "send email as the person" in home
        ev = evaluate_workdir(app.workdir)
        f = next(x for x in ev.open_findings if x.kind == "new_app")
        _, page, _ = get(f"/f/{f.id}")
        assert "Technical names (for IT helpers)" in page and "Mail.ReadWrite" in page
        _, lt, _ = get(f"/f/{f.id}?lang=lt")
        assert "skaityti, keisti ir trinti laiškus" in lt


def test_mc_id_is_explained_on_the_notice_page(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        ev = evaluate_workdir(app.workdir)
        f = next(x for x in ev.open_findings if x.kind == "ai_setting" and x.data["applies"])
        _, page, _ = get(f"/f/{f.id}")
        assert "Microsoft notice number" in page and f.data["ai_id"] in page
        assert "Microsoft's own reference number" in H.unescape(page)
        assert f.data["ai_id"] not in main_text(get("/")[1])


def test_every_plain_name_exists_for_every_permission_the_catalogue_knows():
    import json
    from appwatch.paths import ROOT
    wd = json.loads((ROOT / "catalogue" / "watchdog.json").read_text(encoding="utf-8"))
    plain = wd["plainPermissions"]
    ms = json.loads((ROOT / "catalogue" / "permissions.json").read_text(encoding="utf-8"))["permissions"]
    g = json.loads((ROOT / "catalogue" / "google-scopes.json").read_text(encoding="utf-8"))["scopes"]
    from appwatch.checks import ADMIN_ROLE_TEMPLATES
    assert {p["name"] for p in ms} <= set(plain)
    assert set(g) <= set(plain)
    assert set(ADMIN_ROLE_TEMPLATES.values()) | {"Super Admin"} <= set(wd["roleGlosses"])
    for v in list(plain.values()) + list(wd["roleGlosses"].values()):
        assert v["en"] and v["lt"]


def test_change_log_reads_as_sentences_with_raw_record_for_it_helpers(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        ev = evaluate_workdir(app.workdir)
        f = next(x for x in ev.open_findings if x.kind == "new_app")
        post(f"/fix/{f.id}/disable_app_signin", lang="en", csrf=app.csrf, consent="yes")
        _, log, _ = get("/log")
        text = main_text(log)
        assert "What it does:" in text and "Sign-in step: simulated in this demo." in text
        assert '"before"' not in text and "{" not in text
        assert "For IT helpers: raw record" in log and '"before"' in H.unescape(log)
        post("/undo/c0001", lang="en", csrf=app.csrf)
        assert "The earlier setting was put back." in get("/log")[1]


def test_notice_that_does_not_apply_is_not_listed_as_new(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        ev = evaluate_workdir(app.workdir)
        notice = next(x for x in ev.open_findings if x.kind == "ai_setting" and not x.data["applies"])
        _, home, _ = get("/")
        new_part = home.split("New since the last check")[1].split("Everything we check")[0]
        assert "MC1152323" not in new_part and "installs itself" not in new_part
        # still listed under "Everything we check", marked for information
        assert "installs itself on Windows" in home.split("Everything we check")[1]
        assert web.not_applicable(notice)
