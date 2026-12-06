"""Fix levels (decision.md section 5), the simulated sign-in step, confirm-button labels and roles."""
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

import pytest

from appwatch import changelog, fixes
from appwatch.watchdog import evaluate_workdir
from appwatch.paths import ROOT
from appwatch.server import App, make_handler

WD = json.loads((ROOT / "catalogue" / "watchdog.json").read_text(encoding="utf-8"))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@contextmanager
def serve(tmp_path, scenario):
    app = App(tmp_path / "demo", scenario, port=0)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    app.port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{app.port}"
    opener = urllib.request.build_opener(NoRedirect)

    def get(path):
        try:
            with opener.open(base + path) as r:
                return r.status, r.read().decode(), r.headers.get("Location", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), e.headers.get("Location", "")

    def post(path, **form):
        req = urllib.request.Request(base + path, urllib.parse.urlencode(form).encode())
        try:
            with opener.open(req) as r:
                return r.status, r.headers.get("Location", "")
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location", "")
    try:
        yield app, get, post
    finally:
        httpd.shutdown()
        httpd.server_close()


def fid(app, kind):
    return next(f.id for f in evaluate_workdir(app.workdir).open_findings if f.kind == kind)


def find(html, pattern):
    m = re.search(pattern, html)
    assert m, pattern
    return m.group(0)


# ---- levels ----------------------------------------------------------------------------

def test_only_app_signin_and_inbox_rule_are_level_1():
    """decision.md section 5: level 1 = pause an app's sign-in, switch off a forwarding rule."""
    one = {k for k, h in fixes.HANDLERS.items() if h.level == 1}
    assert one == {"disable_app_signin", "disable_inbox_rule"}


def test_gmail_forwarding_is_level_2_with_staff_text():
    assert fixes.HANDLERS["disable_gmail_forwarding"].level == 2
    assert WD["fixes"]["disable_gmail_forwarding"]["staff"]["en"]


def test_only_revoke_google_token_has_no_undo():
    assert [k for k, h in fixes.HANDLERS.items() if not h.undoable] == ["revoke_google_token"]


# ---- catalogue: button labels, roles, plain permissions -----------------------------------

def test_every_fix_has_a_named_confirm_button_and_a_role_note():
    for k in fixes.HANDLERS:
        m = WD["fixes"][k]
        assert m["button"]["en"].startswith("Yes, ") and m["button"]["lt"].startswith("Taip, "), k
        assert m["roles"]["en"] and m["roles"]["lt"], k
    assert WD["fixes"]["remove_public_share"]["button"]["en"] == "Yes, remove the public link"


def test_required_entra_roles_are_documented():
    f = WD["fixes"]
    assert "Privileged Role Administrator" in f["block_user_consent"]["roles"]["en"]
    assert "Privileged Role Administrator" in f["remove_admin_role"]["roles"]["en"]
    for k in ("disable_app_signin", "delete_app"):
        assert "Cloud Application Administrator" in f[k]["roles"]["en"]
        assert "Application Administrator" in f[k]["roles"]["en"]
    assert "Conditional Access Administrator" in f["enable_security_defaults"]["roles"]["en"]


def test_every_requested_scope_has_a_plain_language_text():
    known = WD["consentScopes"]
    src = (ROOT / "appwatch" / "fixes.py").read_text(encoding="utf-8")
    used = set(re.findall(r'"scope": "([^"]+)"', src)) - {"anonymous"}
    parts = {p for u in used for p in u.split(" + ")}
    assert len(parts) >= 10
    assert parts <= set(known), parts - set(known)
    for v in known.values():
        assert v["en"] and v["lt"]


# ---- the web flow ----------------------------------------------------------------------------

def test_level_1_goes_through_simulated_sign_in_and_cannot_skip_it(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        _, home, _ = get("/")
        consent = find(home, r"/consent/new-app-[a-z0-9]+/disable_app_signin")
        code, page, _ = get(consent)
        assert code == 200
        assert "Microsoft will now ask you to sign in and approve" in page
        assert "SIMULATED" in page and "never contacts Microsoft" in page
        assert "Approve (simulated)" in page and "Application.ReadWrite.All" in page
        assert "Change or delete the apps connected to your organisation" in page
        fix = consent.replace("/consent/", "/fix/")
        # posting without having approved sends you to the sign-in step, changes nothing
        code, loc = post(fix, lang="en", csrf=app.csrf)
        assert code == 303 and loc.startswith("/consent/new-app-")
        assert changelog.read_log(app.workdir) == []
        code, loc = post(fix, lang="en", csrf=app.csrf, consent="yes")
        assert "done=" in loc
        assert changelog.read_log(app.workdir)[-1]["consentStep"] == "simulated"


def test_level_2_confirm_then_sign_in_then_apply(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        confirm = f"/confirm/{fid(app, 'public_share')}/remove_public_share"
        _, page, _ = get(confirm)
        assert "Yes, remove the public link" in page
        assert 'method="get"' in page and "/consent/public-share-" in page
        token = re.search(r'name="token" value="([0-9a-f]+)"', page).group(1)
        # roles are in the IT-helper section of the confirm screen
        assert "Admin role needed (for IT helpers)" in page
        base = confirm.replace("/confirm/", "/consent/")
        assert "error=wd_err_tick_box" in get(f"{base}?lang=en&token={token}")[2]
        assert "error=wd_err_stale" in get(f"{base}?lang=en&token=bad&understood=yes")[2]
        code, step, _ = get(f"{base}?lang=en&token={token}&understood=yes")
        assert code == 200 and "Files.ReadWrite.All" in step
        assert "Read, change and delete files in OneDrive and SharePoint" in step
        assert changelog.read_log(app.workdir) == []


def test_confirm_page_shows_roles_for_it_helpers(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        _, home, _ = get("/")
        confirm = find(home, r"/confirm/secdef-turned-off-[a-z0-9]+/enable_security_defaults")
        _, page, _ = get(confirm)
        assert "At least Conditional Access Administrator" in page
        confirm = f"/confirm/{fid(app, 'user_consent')}/block_user_consent"
        _, page, _ = get(confirm)
        assert "Privileged Role Administrator" in page
        assert page.index("Privileged Role Administrator") > page.index("<details>")


def test_revoke_google_token_is_visually_separate_from_the_undo_promise(tmp_path):
    with serve(tmp_path, "google-choir") as (app, get, post):
        _, home, _ = get("/")
        ev = evaluate_workdir(app.workdir)
        f = next(x for x in ev.open_findings if "revoke_google_token" in x.actions)
        _, detail, _ = get(f"/f/{f.id}")
        assert "irreversible" in detail and "(cannot be undone)" in detail
        assert "This cannot be undone" in detail
        _, confirm, _ = get(f"/confirm/{f.id}/revoke_google_token")
        assert "irreversible-note" in confirm and "You can undo this afterwards" not in confirm
        assert "Yes, disconnect this app (cannot be undone)" in confirm
        _, consent, _ = get(f"/consent/{f.id}/revoke_google_token?token="
                            + re.search(r'name="token" value="([0-9a-f]+)"', confirm).group(1)
                            + "&understood=yes")
        assert "Google will now ask you to sign in and approve" in consent
        assert "irreversible-note" in consent
        assert "admin.directory.user.security" in consent


def test_lithuanian_consent_page(tmp_path):
    with serve(tmp_path, "ms-clinic") as (app, get, post):
        _, home, _ = get("/?lang=lt")
        consent = find(home, r"/consent/new-app-[a-z0-9]+/disable_app_signin")
        _, page, _ = get(consent + "?lang=lt")
        assert "IMITACIJA" in page and "Pritarti (imitacija)" in page
        assert "dabar paprašys jūsų prisijungti ir pritarti" in page


def test_cli_apply_records_that_no_sign_in_step_was_shown(make_demo):
    wd = make_demo("ms-clinic")
    ev = evaluate_workdir(wd)
    f = next(x for x in ev.open_findings if x.actions[0] == "disable_app_signin")
    entry = fixes.apply_fix(wd, ev, f.id)
    assert entry["consentStep"] == "not_shown"
