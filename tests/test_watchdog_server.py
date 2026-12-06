"""The local web UI, driven over HTTP on 127.0.0.1."""
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from appwatch.server import App, make_handler


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@pytest.fixture
def site(tmp_path):
    app = App(tmp_path / "demo", "ms-clinic", port=0)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    app.port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{app.port}"
    opener = urllib.request.build_opener(NoRedirect)

    def get(path, headers=None):
        req = urllib.request.Request(base + path, headers=headers or {})
        try:
            with opener.open(req) as r:
                return r.status, r.read().decode(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), dict(e.headers)

    def post(path, **form):
        data = urllib.parse.urlencode(form).encode()
        req = urllib.request.Request(base + path, data=data, method="POST")
        try:
            with opener.open(req) as r:
                return r.status, r.headers.get("Location", "")
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location", "")

    yield app, get, post
    httpd.shutdown()
    httpd.server_close()


def link(html, pattern):
    m = re.search(pattern, html)
    assert m, pattern
    return m.group(0)


@pytest.mark.parametrize("path", ["/", "/?lang=lt", "/log", "/history", "/setup", "/about",
                                  "/setup?lang=lt", "/about?lang=lt"])
def test_pages_render(site, path):
    _, get, _ = site
    code, html, headers = get(path)
    assert code == 200
    lang = "lt" if "lang=lt" in path else "en"
    assert f'<html lang="{lang}">' in html
    assert "script" not in html.lower()
    assert "default-src 'none'" in headers["Content-Security-Policy"]


def test_home_shows_score_reasons_and_example_weight_note(site):
    _, get, _ = site
    _, html, _ = get("/")
    assert 'class="num">5<' in html
    assert html.count('class="ded"') == 5
    assert "example weights" in html
    _, lt, _ = get("/?lang=lt")
    assert "pavyzdiniai" in lt.lower()


def test_wrong_host_is_rejected(site):
    _, get, _ = site
    code, _, _ = get("/", headers={"Host": "evil.example"})
    assert code == 421


def test_post_needs_csrf_token(site):
    app, get, post = site
    _, html, _ = get("/")
    fix = link(html, r"/consent/new-app-[a-z0-9]+/disable_app_signin").replace("/consent/", "/fix/")
    assert post(fix, lang="en", consent="yes")[0] == 403
    assert post(fix, lang="en", csrf="wrong", consent="yes")[0] == 403
    code, loc = post(fix, lang="en", csrf=app.csrf, consent="yes")
    assert code == 303 and "done=c0001" in loc


def test_level2_flow_needs_box_and_token(site):
    app, get, post = site
    _, html, _ = get("/")
    confirm = link(html, r"/confirm/secdef-turned-off-[a-z0-9]+/enable_security_defaults")
    code, page, _ = get(confirm)
    assert code == 200 and "What changes for your staff" in page and "14 days" in page
    token = re.search(r'name="token" value="([0-9a-f]+)"', page).group(1)
    fix = confirm.replace("/confirm/", "/fix/")
    assert "error=wd_err_tick_box" in post(fix, lang="en", csrf=app.csrf, token=token, consent="yes")[1]
    assert "error=wd_err_stale" in post(fix, lang="en", csrf=app.csrf, token="bad", understood="yes",
                                        consent="yes")[1]
    code, loc = post(fix, lang="en", csrf=app.csrf, token=token, understood="yes", consent="yes")
    assert "done=" in loc
    _, html2, _ = get("/")
    assert 'class="num">25<' in html2


def test_confirm_page_lt_has_staff_section(site):
    _, get, _ = site
    _, html, _ = get("/?lang=lt")
    confirm = link(html, r"/confirm/secdef-turned-off-[a-z0-9]+/enable_security_defaults")
    _, page, _ = get(confirm + "?lang=lt")
    assert "Kas pasikeis jūsų darbuotojams" in page


def test_public_share_confirm_warns_new_url(site):
    _, get, _ = site
    _, html, _ = get("/")
    fid = link(html, r"/f/public-share-[a-z0-9]+")
    _, detail, _ = get(fid)
    confirm = link(detail, r"/confirm/public-share-[a-z0-9]+/remove_public_share")
    _, page, _ = get(confirm)
    assert "NEW link" in page


def test_guide_page_and_simulated_manual_step(site):
    app, get, post = site
    _, html, _ = get("/")
    fid = link(html, r"/f/smtp-forwarding-[a-z0-9]+")
    _, detail, _ = get(fid)
    guide = link(detail, r"/guide/smtp-forwarding-[a-z0-9]+/clear_smtp_forwarding")
    code, page, _ = get(guide)
    assert code == 200 and "Recipients &gt; Mailboxes" in page and "admin.exchange.microsoft.com" in page
    manual = link(page, r"/manual/smtp-forwarding-[a-z0-9]+")
    assert "done=" in post(manual, lang="en", csrf=app.csrf)[1]


def test_unknown_guide_for_finding_is_404(site):
    _, get, _ = site
    _, html, _ = get("/")
    fid = link(html, r"/f/inbox-rule-[a-z0-9]+")[3:]
    assert get(f"/guide/{fid}/clear_smtp_forwarding")[0] == 404


def test_undo_from_log(site):
    app, get, post = site
    _, html, _ = get("/")
    fix = link(html, r"/consent/new-app-[a-z0-9]+/disable_app_signin").replace("/consent/", "/fix/")
    post(fix, lang="en", csrf=app.csrf, consent="yes")
    _, log, _ = get("/log")
    assert "/undo/c0001" in log
    code, loc = post("/undo/c0001", lang="en", csrf=app.csrf)
    assert code == 303 and loc.endswith("/log?lang=en")
    _, log2, _ = get("/log")
    assert "Undone" in log2
    assert "error=" in post("/undo/c0001", lang="en", csrf=app.csrf)[1]


def test_ack_needs_a_short_confirmation_and_is_not_the_main_button(site):
    app, get, post = site
    _, html, _ = get("/")
    assert "/ack/new-admin" not in html and "/mark/new-admin" not in html   # home shows Review
    fid = link(get("/")[1], r"/f/new-admin-[a-z0-9]+")
    _, detail, _ = get(fid)
    assert detail.index("/guide/new-admin") < detail.index("/confirm/new-admin") < detail.index("/mark/new-admin")
    assert 'class="btn secondary" href="/mark/' in detail
    mark = link(detail, r"/mark/new-admin-[a-z0-9]+")
    code, page, _ = get(mark)
    assert code == 200 and "Mark this as expected?" in page and "Yes, mark as expected" in page
    assert "It will stop lowering your score." in page
    ack = mark.replace("/mark/", "/ack/")
    code, loc = post(ack, lang="en", csrf=app.csrf)        # without the confirmation step
    assert code == 303 and loc.startswith("/mark/new-admin")
    assert "done=" in post(ack, lang="en", csrf=app.csrf, confirmed="yes")[1]
    _, html2, _ = get("/")
    assert 'class="num">20<' in html2


def test_home_primary_button_for_new_admin_is_review(site):
    _, get, _ = site
    _, html, _ = get("/")
    assert "Review this person's access" in html or "/guide/new-admin" in html


def test_run_next_and_history(site):
    app, get, post = site
    assert post("/run-next", lang="en", csrf=app.csrf)[0] == 303
    _, hist, _ = get("/history")
    assert "2026-12-07" in hist
    post("/run-next", lang="en", csrf=app.csrf)
    _, home, _ = get("/")
    assert "7 days" in home
    assert "error=wd_no_more_days" in post("/run-next", lang="en", csrf=app.csrf)[1]


def test_switch_scenario_and_reject_unknown(site):
    app, get, post = site
    assert post("/reset", lang="en", csrf=app.csrf, scenario="google-choir")[0] == 303
    _, html, _ = get("/")
    assert "Google Workspace Business Starter" in html
    assert post("/reset", lang="en", csrf=app.csrf, scenario="../../etc")[0] == 400


def test_static_css_and_404(site):
    _, get, _ = site
    code, css, headers = get("/static/app.css")
    assert code == 200 and headers["Content-Type"].startswith("text/css")
    assert get("/f/does-not-exist")[0] == 404
    assert get("/confirm/x/y")[0] == 404


def test_server_binds_loopback_only():
    import inspect
    from appwatch import server
    src = inspect.getsource(server.serve)
    assert '("127.0.0.1", port)' in src


def test_ai_item_title_is_translated(make_demo):
    from appwatch import web
    from appwatch.watchdog import evaluate_workdir, load_watchdog_catalogue
    wd, ai = load_watchdog_catalogue()
    ev = evaluate_workdir(make_demo("google-choir"))
    f = next(f for f in ev.score.open_findings if f.kind == "ai_setting")
    lt = web.finding_line(web.Ctx("lt", wd, ai, "x", None, ev), f)
    entry = next(e for e in ai["entries"] if e["id"] == f.data["ai_id"])
    assert entry["title"]["lt"] in lt
