"""Local web UI: python -m appwatch serve

Binds to 127.0.0.1 only. Uses the standard library http.server; no JavaScript.

Safety for a tool that runs on someone's own computer:
  * listens on 127.0.0.1, never on the network;
  * rejects requests whose Host header is not 127.0.0.1/localhost on our port
    (stops DNS-rebinding pages from driving it);
  * every POST needs a per-run random token (stops other websites from submitting
    forms to it);
  * strict Content-Security-Policy, no scripts, no outside resources;
  * level-2 fixes also need the confirmation token and the "I have read what changes
    for staff" box.

In this prototype the "tenant" is the work folder of a recorded scenario. Nothing is
sent to Microsoft or Google.
"""
import secrets
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import changelog, fixes, web
from .daily import NoMoreDays, run_next_check, run_until_demo_start
from .paths import ROOT
from .tenant import init_workdir, is_workdir
from .watchdog import evaluate_workdir, load_watchdog_catalogue

FIXTURES = ROOT / "fixtures" / "watchdog"
STATIC = Path(__file__).resolve().parent / "static"
CSP = ("default-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; "
       "frame-ancestors 'none'; base-uri 'none'")


def scenarios():
    return sorted(p.name for p in FIXTURES.iterdir() if (p / "days.json").is_file())


def prepare_demo(workdir, scenario, reset=False):
    """Make the work folder for a scenario and play the days up to its demo day."""
    if scenario not in scenarios():
        raise ValueError(f"unknown scenario {scenario!r}")
    init_workdir(FIXTURES / scenario, workdir, reset=reset)
    run_until_demo_start(workdir)
    (Path(workdir) / "SCENARIO").write_text(scenario, encoding="utf-8")


class App:
    def __init__(self, workdir, scenario="ms-clinic", port=8765):
        self.workdir = Path(workdir)
        self.port = port
        self.csrf = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.wd, self.ai = load_watchdog_catalogue()
        if not is_workdir(self.workdir):
            prepare_demo(self.workdir, scenario)

    @property
    def scenario(self):
        p = self.workdir / "SCENARIO"
        return p.read_text(encoding="utf-8").strip() if p.is_file() else None

    def ctx(self, lang, with_eval=True):
        ev = evaluate_workdir(self.workdir) if with_eval else None
        return web.Ctx(lang, self.wd, self.ai, self.csrf, self.workdir, ev, scenarios(),
                       self.scenario)


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "appwatch"
        sys_version = ""

        def log_message(self, fmt, *args):  # keep the terminal quiet
            pass

        def _host_ok(self):
            host = (self.headers.get("Host") or "").lower()
            return host in {f"127.0.0.1:{app.port}", f"localhost:{app.port}"}

        def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _redirect(self, location):
            self._send(303, "", extra={"Location": location})

        def _lang(self, q):
            lang = (q.get("lang") or ["en"])[0]
            return lang if lang in ("en", "lt") else "en"

        def do_GET(self):
            if not self._host_ok():
                return self._send(421, "Wrong host", "text/plain; charset=utf-8")
            u = urlparse(self.path)
            q = parse_qs(u.query)
            lang = self._lang(q)
            parts = [p for p in u.path.split("/") if p]
            try:
                if u.path == "/static/app.css":
                    return self._send(200, (STATIC / "app.css").read_bytes(), "text/css; charset=utf-8")
                if u.path == "/setup":
                    return self._send(200, web.doc_page(app.ctx(lang), "setup-walkthrough", "/setup"))
                if u.path == "/about":
                    return self._send(200, web.doc_page(app.ctx(lang), "what-is-simulated", "/about"))
                c = app.ctx(lang)
                flash = None
                if "done" in q:
                    entry = changelog.find(changelog.read_log(app.workdir), q["done"][0])
                    flash = ("done", entry) if entry else None
                if "error" in q:
                    key = q["error"][0]
                    flash = ("error", c.t(key) if key.startswith("wd_") and key in c.t.strings else key)
                if u.path == "/":
                    return self._send(200, web.home(c, flash))
                if u.path == "/log":
                    return self._send(200, web.log_page(c, flash))
                if u.path == "/history":
                    return self._send(200, web.history_page(c))
                if len(parts) == 2 and parts[0] == "f":
                    f = self._finding(c, parts[1])
                    return self._send(200, web.finding_page(c, f)) if f else self._404(c)
                if len(parts) == 3 and parts[0] == "confirm":
                    plan = fixes.plan(app.workdir, c.ev, parts[1], parts[2])
                    if plan["level"] != 2:
                        return self._404(c)
                    return self._send(200, web.confirm_page(c, plan, flash))
                if len(parts) == 2 and parts[0] == "mark":
                    f = self._finding(c, parts[1])
                    ok = f and f in c.ev.open_findings and "acknowledge" in f.actions
                    return self._send(200, web.ack_page(c, f)) if ok else self._404(c)
                if len(parts) == 3 and parts[0] == "consent":
                    plan = fixes.plan(app.workdir, c.ev, parts[1], parts[2])
                    if plan["level"] not in (1, 2) or plan.get("blocked"):
                        return self._404(c)
                    if plan["level"] == 2:
                        if (q.get("understood") or [None])[0] != "yes":
                            return self._redirect(f"/confirm/{parts[1]}/{parts[2]}?lang={lang}&error=wd_err_tick_box")
                        if not secrets.compare_digest((q.get("token") or [""])[0], plan["token"]):
                            return self._redirect(f"/confirm/{parts[1]}/{parts[2]}?lang={lang}&error=wd_err_stale")
                    return self._send(200, web.consent_page(c, plan))
                if len(parts) == 3 and parts[0] == "guide":
                    f = self._finding(c, parts[1])
                    gid = parts[2]
                    if not f or not (f"guide:{gid}" in f.actions or gid == "secdef_with_ca"):
                        return self._404(c)
                    return self._send(200, web.guide_page(c, f, gid))
                return self._404(c)
            except fixes.FixError:
                return self._404(app.ctx(lang))

        def _finding(self, c, fid):
            for f in c.ev.open_findings + c.ev.acknowledged:
                if f.id == fid:
                    return f
            return None

        def _404(self, c):
            return self._send(404, web.not_found(c))

        def do_POST(self):
            if not self._host_ok():
                return self._send(421, "Wrong host", "text/plain; charset=utf-8")
            n = int(self.headers.get("Content-Length") or 0)
            if n > 10_000:
                return self._send(413, "Too large", "text/plain; charset=utf-8")
            form = parse_qs(self.rfile.read(n).decode("utf-8"))
            get = lambda k: (form.get(k) or [None])[0]  # noqa: E731
            if not secrets.compare_digest(get("csrf") or "", app.csrf):
                return self._send(403, "Missing or wrong form token. Reload the page.",
                                  "text/plain; charset=utf-8")
            lang = get("lang") if get("lang") in ("en", "lt") else "en"
            parts = [p for p in urlparse(self.path).path.split("/") if p]
            with app.lock:
                try:
                    ev = evaluate_workdir(app.workdir)
                    if len(parts) == 3 and parts[0] == "fix":
                        fid, fix = parts[1], parts[2]
                        if fixes.level_of(fix) == 2 and get("understood") != "yes":
                            return self._redirect(f"/confirm/{fid}/{fix}?lang={lang}&error=wd_err_tick_box")
                        if get("consent") != "yes":
                            # the pretend sign-in step is part of every fix; go through it
                            nxt = "confirm" if fixes.level_of(fix) == 2 else "consent"
                            return self._redirect(f"/{nxt}/{fid}/{fix}?lang={lang}")
                        entry = fixes.apply_fix(app.workdir, ev, fid, fix, confirm=get("token"),
                                                consent_step="simulated")
                        return self._redirect(f"/?lang={lang}&done={entry['id']}")
                    if len(parts) == 2 and parts[0] == "ack":
                        if get("confirmed") != "yes":
                            return self._redirect(f"/mark/{parts[1]}?lang={lang}")
                        entry = fixes.acknowledge(app.workdir, ev, parts[1])
                        return self._redirect(f"/?lang={lang}&done={entry['id']}")
                    if len(parts) == 2 and parts[0] == "manual":
                        entry = fixes.simulate_manual_step(app.workdir, ev, parts[1])
                        return self._redirect(f"/?lang={lang}&done={entry['id']}")
                    if len(parts) == 2 and parts[0] == "undo":
                        fixes.undo(app.workdir, parts[1])
                        return self._redirect(f"/log?lang={lang}")
                    if parts == ["run-next"]:
                        run_next_check(app.workdir)
                        return self._redirect(f"/?lang={lang}")
                    if parts == ["reset"]:
                        sc = get("scenario") or app.scenario or "ms-clinic"
                        if sc not in scenarios():
                            return self._send(400, "Unknown scenario", "text/plain; charset=utf-8")
                        prepare_demo(app.workdir, sc, reset=True)
                        return self._redirect(f"/?lang={lang}")
                except fixes.ConfirmationRequired:
                    return self._redirect(f"/confirm/{parts[1]}/{parts[2]}?lang={lang}&error=wd_err_stale")
                except fixes.FixError as err:
                    reason = err.info.get("reason") or f"wd_err_{err.code}"
                    return self._redirect(f"/?lang={lang}&error={reason}")
                except NoMoreDays:
                    return self._redirect(f"/?lang={lang}&error=wd_no_more_days")
            return self._send(404, "Not found", "text/plain; charset=utf-8")

    return Handler


def serve(workdir, scenario="ms-clinic", port=8765, open_message=print):
    app = App(workdir, scenario, port)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    open_message(f"appwatch is running at http://127.0.0.1:{port}/  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


__all__ = ["serve", "App", "make_handler", "prepare_demo", "scenarios", "shutil"]
