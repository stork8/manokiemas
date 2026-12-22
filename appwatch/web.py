"""HTML pages for the local watchdog web UI. Plain HTML forms, no JavaScript.

Every string a person reads comes from locales/{en,lt}.json or from the CC BY
catalogue (catalogue/watchdog.json, catalogue/ai-settings.json).
"""
import html
import json
from pathlib import Path
import re
from datetime import datetime
from urllib.parse import quote

from . import changelog
from .checks import CHECKS, FOUND, NOT_CHECKED, OK
from .daily import has_next_check, read_runs
from .icons import svg
from .fixes import HANDLERS, MANUAL_STEPS, level_of, undoable_entries
from .i18n import SUPPORTED, Translator
from .paths import ROOT
from .score import ACKNOWLEDGEABLE, weight_of

e = html.escape


class _Safe(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def fmt(text, data):
    return text.format_map(_Safe({k: v for k, v in (data or {}).items()}))


def local_time(iso: str, lang: str) -> str:
    try:
        dt = datetime.fromisoformat(iso).astimezone(changelog.LOCAL_TZ)
    except (TypeError, ValueError):
        return iso or ""
    return dt.strftime("%Y-%m-%d %H:%M") + (" (Vilnius)" if lang == "en" else " (Vilniaus laiku)")


class Ctx:
    def __init__(self, lang, wd, ai, csrf, workdir=None, evaluation=None, scenarios=(),
                 scenario=None):
        self.lang = lang if lang in SUPPORTED else "en"
        self.t = Translator(self.lang)
        self.wd, self.ai, self.csrf = wd, ai, csrf
        self.workdir, self.ev = workdir, evaluation
        self.scenarios, self.scenario = scenarios, scenario

    def tx(self, obj):
        """Pick this language from a catalogue {en, lt} object."""
        if isinstance(obj, dict):
            return obj.get(self.lang) or obj.get("en") or ""
        return obj or ""

    def url(self, path, **q):
        q = {"lang": self.lang, **q}
        qs = "&".join(f"{k}={quote(str(v))}" for k, v in q.items() if v is not None)
        return f"{path}?{qs}"

    def form(self, action, label, cls="", hidden=None, confirm_box=None, method="post"):
        fields = f'<input type="hidden" name="csrf" value="{e(self.csrf)}">' if method == "post" else ""
        fields += f'<input type="hidden" name="lang" value="{e(self.lang)}">'
        for k, v in (hidden or {}).items():
            fields += f'<input type="hidden" name="{e(k)}" value="{e(str(v))}">'
        box = ""
        if confirm_box:
            box = (f'<label class="confirm"><input type="checkbox" name="understood" value="yes" '
                   f'required> <span>{e(confirm_box)}</span></label>')
        return (f'<form class="inline" method="{method}" action="{e(action)}">{fields}{box}'
                f'<button type="submit" class="{e(cls)}">{e(label)}</button></form>')


# ---- text helpers ---------------------------------------------------------------------

def severity_of(f) -> str:
    """high / medium / low / info, from the example weight (so it moves with the score table)."""
    w = weight_of(f)
    return "high" if w >= 15 else "medium" if w >= 10 else "low" if w > 0 else "info"


def sev_chip(c: Ctx, sev: str) -> str:
    return f'<span class="sev sev-{sev}">{svg("sev-" + sev)}{e(c.t("wd_sev_" + sev))}</span>'


def check_badge(check: str) -> str:
    return f'<span class="badge">{svg("check-" + check)}</span>'


def not_applicable(f) -> bool:
    """A vendor notice the vendor itself says does not apply here (e.g. EEA-only exclusion)."""
    return f.kind == "ai_setting" and not f.data.get("applies", True)


def plain_permissions_text(c: Ctx, d) -> str:
    """The permissions an app can use, in plain words; unknown names are shown as they are."""
    raw = d.get("scopes") or [x for x in (d.get("permissions") or "").split(", ") if x]
    known = c.wd.get("plainPermissions", {})
    return ", ".join(c.tx(known[x]) if x in known else x for x in raw)


def plain_role(c: Ctx, role) -> str:
    gloss = c.wd.get("roleGlosses", {}).get(role)
    return f"{role} ({c.tx(gloss)})" if gloss else str(role)


def finding_line(c: Ctx, f) -> str:
    data = f.data
    if f.kind in ("new_app", "microsoft_app"):
        data = {**data, "permissions": plain_permissions_text(c, data)}
    elif f.kind == "new_admin":
        data = {**data, "role": plain_role(c, data.get("role"))}
    if f.kind == "ai_setting" and c.ai:
        # the vendor's announcement title is English; show our EN/LT catalogue title
        entry = next((x for x in c.ai.get("entries", []) if x["id"] == data.get("ai_id")), None)
        if entry:
            data = {**data, "title": c.tx(entry["title"])}
    return fmt(c.t(f"wd_f_{f.kind}"), data)


def reason_line(c: Ctx, r) -> str:
    worst, n = r.findings[0], len(r.findings)
    if r.check == "mfa":
        if worst.kind in ("secdef_turned_off", "secdef_off"):
            return c.t(f"wd_reason_{worst.kind}")
        return c.t.plural("wd_reason_twosv", n)
    if r.check == "app_consent":
        return c.t("wd_reason_app_consent")
    if r.check == "audit_logging":
        return c.t("wd_reason_audit_logging")
    return c.t.plural(f"wd_reason_{r.check}", n)


def action_label(c: Ctx, f, action) -> str:
    if action == "acknowledge":
        return c.t("wd_btn_ack_ai" if f.kind == "ai_setting" else "wd_btn_ack")
    if action == "simulate_manual_step":
        return c.t("wd_btn_simulate_manual")
    lvl = level_of(action)
    if lvl == 3:
        return c.t("wd_btn_guide")
    title = c.tx(c.wd["fixes"][action]["title"])
    if lvl == 1:
        return c.t("wd_btn_fix1", title=title)
    if not fix_undoable(action):
        return c.t("wd_btn_fix2_noundo", title=title)
    return c.t("wd_btn_fix2", title=title)


def fix_undoable(action) -> bool:
    h = HANDLERS.get(action)
    return True if h is None else h.undoable


def vendor_of(c: Ctx) -> str:
    return "Google" if c.ev and c.ev.latest.provider == "google" else "Microsoft"


def plain_permissions(c: Ctx, scope: str) -> list:
    """Plain-language text for each permission a request names (scopes are joined with ' + ')."""
    known = c.wd.get("consentScopes", {})
    return [c.tx(known[x]) if x in known else x for x in (scope or "").split(" + ") if x]


def action_control(c: Ctx, f, action, primary=True) -> str:
    cls = "" if primary else "secondary"
    if level_of(action) == 2 and not fix_undoable(action):
        cls = (cls + " irreversible").strip()
    if action == "simulate_manual_step":
        return ""  # offered on the guide page only
    if action == "acknowledge":
        return f'<a class="btn {cls}" href="{e(c.url(f"/mark/{f.id}"))}">{e(action_label(c, f, action))}</a>'
    lvl = level_of(action)
    if lvl == 3:
        gid = action.split(":", 1)[1]
        return f'<a class="btn {cls}" href="{e(c.url(f"/guide/{f.id}/{gid}"))}">{e(action_label(c, f, action))}</a>'
    if lvl == 1:
        return f'<a class="btn {cls}" href="{e(c.url(f"/consent/{f.id}/{action}"))}">{e(action_label(c, f, action))}</a>'
    return f'<a class="btn {cls}" href="{e(c.url(f"/confirm/{f.id}/{action}"))}">{e(action_label(c, f, action))}</a>'


def readable_change(c: Ctx, en) -> str:
    """One or two plain sentences under a change-log row (the raw record stays under 'for IT helpers')."""
    t, a = c.t, en.get("action")
    lines = []
    if a == "fix" and en.get("fix") in c.wd["fixes"]:
        lines.append(f'{t("wd_log_what")} {c.tx(c.wd["fixes"][en["fix"]]["does"])}')
        step = en.get("consentStep")
        if step in ("simulated", "not_shown"):
            lines.append(t("wd_log_consent_simulated" if step == "simulated" else "wd_log_consent_not_shown"))
    elif a == "undo":
        lines.append(t("wd_log_undo_text"))
    elif a == "acknowledge":
        lines.append(t("wd_log_ack_text"))
    return "".join(f'<br><span class="note">{e(x)}</span>' for x in lines)


def describe_entry(c: Ctx, entry) -> str:
    a = entry.get("action")
    data = entry.get("data") or {}
    kind = entry.get("kind")
    target = fmt(c.t(f"wd_f_{kind}"), data) if kind else ""
    if a == "fix":
        what = c.tx(c.wd["fixes"][entry["fix"]]["title"])
    elif a == "acknowledge":
        what = c.t("wd_log_ack")
    elif a == "undo":
        what = c.t("wd_log_undo", id=entry.get("undoes", "?"))
    elif a == "manual_step_simulated":
        what = c.t("wd_log_manual")
    else:
        what = a or "?"
    return f"{what}: {target}" if target else what


# ---- layout ---------------------------------------------------------------------------

def layout(c: Ctx, title, body, path="/") -> str:
    t = c.t
    other = "lt" if c.lang == "en" else "en"
    static_note = f" <strong>{e(t('wd_static_copy'))}</strong>" if getattr(c, "static", False) else ""
    meta = c.ev.latest.meta if c.ev else {}
    org = ""
    if meta:
        org = f'<span class="org">{e(meta.get("tenantDisplayName", ""))} · {e(meta.get("edition", ""))}</span>'
    nav = [("/", t("wd_nav_home")), ("/history", t("wd_nav_history")), ("/log", t("wd_nav_log")),
           ("/setup", t("wd_nav_setup")), ("/about", t("wd_nav_about"))]
    links = "".join(
        f'<li><a href="{e(c.url(p))}"{" aria-current=page" if p == path else ""}>{e(n)}</a></li>'
        for p, n in nav)
    static = getattr(c, "static", False)
    if static:
        # a file someone opens from disk: inline the styles, link the other language's file
        css = f"<style>{(Path(__file__).parent / 'static' / 'app.css').read_text(encoding='utf-8')}</style>"
        switch_href = f"score.{other}.html"
    else:
        css = '<link rel="stylesheet" href="/static/app.css">'
        switch_href = f"{path}?lang={other}"
    return f"""<!doctype html>
<html lang="{c.lang}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · appwatch</title>{css}</head>
<body>
<a class="skip" href="#main">{e(t("wd_skip"))}</a>
<div class="demo" role="note">{e(t("wd_demo_banner"))}{static_note}</div>
<header class="top">
  <div><a class="brand" href="{e(c.url('/'))}">appwatch</a> {org}</div>
  <nav aria-label="{e(t('wd_nav_label'))}"><ul>{links}
    <li><a href="{e(switch_href)}" hreflang="{other}" lang="{other}">{e(t("wd_switch_lang"))}</a></li></ul></nav>
</header>
<main id="main">
{body}
</main>
<footer>{e(t("wd_footer_simulated"))}<br>{e(t("footer_licence"))}</footer>
</body></html>
"""


# ---- home -----------------------------------------------------------------------------

def flash_html(c: Ctx, flash) -> str:
    if not flash:
        return ""
    kind, payload = flash
    if kind == "error":
        return f'<div class="flash err" role="alert">{e(payload)}</div>'
    entry = payload
    msg = e(c.t("wd_flash_done", what=describe_entry(c, entry)))
    extra = ""
    if entry.get("url_changed"):
        extra = f'<p><strong>{e(c.t("wd_flash_new_url", url=entry.get("new_url", "")))}</strong></p>'
    if entry.get("action") == "manual_step_simulated":
        extra += f'<p>{e(c.t("wd_flash_manual_note"))}</p>'
    undo = ""
    if entry.get("action") in ("fix", "acknowledge") and entry.get("undoable", True):
        undo = c.form(c.url(f"/undo/{entry['id']}"), c.t("wd_btn_undo"), "secondary")
    elif entry.get("action") == "fix":
        undo = f'<p>{e(c.t("wd_flash_cannot_undo"))}</p>'
    return f'<div class="flash" role="status"><p>{msg}</p>{extra}{undo}</div>'


def home(c: Ctx, flash=None) -> str:
    t, ev = c.t, c.ev
    s = ev.score
    runs = read_runs(c.workdir) if c.workdir else []
    last = runs[-1] if runs else None
    parts = [flash_html(c, flash), f"<h1>{e(t('wd_home_title'))}</h1>"]
    band_txt = t("wd_band_" + s.band)
    parts.append(f'''<section class="hero" aria-label="{e(t('wd_home_title'))}">
  <div class="ring ring-{s.score} ring-{s.band}" role="img" aria-label="{e(t('wd_score_aria', score=s.score, band=band_txt))}">
    <span aria-hidden="true" class="num">{s.score}<small> / 100</small></span></div>
  <div class="hero-text"><p class="band band-{s.band}">{svg("band-" + s.band)}{e(band_txt)}</p>
  <p class="note">{e(t('wd_example_weights'))}</p>''' + (
        f'<p class="note capped">{e(t("wd_band_capped"))}</p>' if s.band_capped else "") + "</div></section>")
    if last:
        line = t("wd_last_check", when=local_time(last["checkedAt"], c.lang))
        parts.append(f"<p>{e(line)}</p>")
        if last.get("skippedDays"):
            parts.append(f'<div class="warnbox">{e(t.plural("wd_gap_note", len(last["skippedDays"]), days=", ".join(last["skippedDays"])))}'
                         + (f'<br><strong>{e(t("wd_gap_beyond_7"))}</strong>' if last.get("beyondFreeLogWindow") else "")
                         + "</div>")
    if not s.reasons:
        parts.append(f'<div class="card">{e(t("wd_all_clear"))}</div>')
    else:
        parts.append(f"<h2>{e(t('wd_reasons_title'))}</h2><ul class='reasons'>")
        for r in s.reasons:
            f = r.findings[0]
            if len(r.findings) == 1:
                ctl = action_control(c, f, f.action)
                more = f'<a href="{e(c.url(f"/f/{f.id}"))}">{e(t("wd_btn_details"))}</a>'
            else:
                ctl = f'<a class="btn" href="{e(c.url("/", _anchor=None))}#check-{r.check}">{e(t("wd_btn_see_all", n=len(r.findings)))}</a>'
                more = ""
            parts.append(f'<li><span class="row">{check_badge(r.check)}<span>'
                         f'<span class="meta"><span class="ded">−{r.deduction}</span> {sev_chip(c, severity_of(f))}</span>'
                         f'{e(reason_line(c, r))}</span></span>'
                         f'<span class="actions">{ctl} {more}</span></li>')
        parts.append("</ul>")
        if s.more_reasons:
            parts.append(f'<p>{e(t.plural("wd_more_reasons", len(s.more_reasons)))}</p>')
    if last and last.get("new") and not last.get("first"):
        new = [f for f in ev.open_findings if f.id in set(last["new"]) and not not_applicable(f)]
        if new:
            parts.append(f"<h2>{e(t('wd_new_since_last'))}</h2><ul>")
            parts += [f'<li><a href="{e(c.url(f"/f/{f.id}"))}">{e(finding_line(c, f))}</a></li>' for f in new]
            parts.append("</ul>")
    recent = undoable_entries(changelog.read_log(c.workdir))[:3] if c.workdir else []
    if recent:
        parts.append(f"<h2>{e(t('wd_recent_title'))}</h2><ul>")
        for en in recent:
            parts.append(f'<li>{e(describe_entry(c, en))} '
                         f'{c.form(c.url("/undo/" + en["id"]), t("wd_btn_undo"), "secondary")}</li>')
        parts.append("</ul>")
    parts.append(checks_section(c))
    parts.append(demo_controls(c))
    return layout(c, t("wd_home_title"), "\n".join(parts), "/")


def checks_section(c: Ctx) -> str:
    t, s = c.t, c.ev.score
    out = [f"<h2>{e(t('wd_all_checks'))}</h2>"]
    ack_ids = {f.id for f in s.acknowledged}
    for r in s.results:
        meta = c.wd["checks"][r.check]
        status = {OK: t("wd_status_ok"), FOUND: t("wd_status_found", n=len(r.findings)),
                  NOT_CHECKED: t("wd_status_not_checked")}[r.status]
        out.append(f'<section class="card" id="check-{r.check}" aria-labelledby="h-{r.check}">'
                   f'<h3 id="h-{r.check}">{svg("check-" + r.check)}{e(c.tx(meta["title"]))} '
                   f'<span class="status-{r.status}">· {e(status)}</span></h3>'
                   f'<p class="note">{e(c.tx(meta["explain"]))}</p>')
        if r.findings:
            out.append("<ul>")
            for f in r.findings:
                w = weight_of(f)
                badge = (f'<span class="tag">{e(t("wd_tag_acknowledged"))}</span>' if f.id in ack_ids
                         else (f'<span class="tag">−{w}</span>' if w else f'<span class="tag">{e(t("wd_tag_info"))}</span>'))
                chip = sev_chip(c, severity_of(f)) if f.id not in ack_ids else ""
                out.append(f'<li>{badge} {chip} <a href="{e(c.url(f"/f/{f.id}"))}">{e(finding_line(c, f))}</a></li>')
            out.append("</ul>")
        if r.note:
            out.append(f'<p class="note">{e(t(r.note))}</p>')
        out.append("</section>")
    return "\n".join(out)


def demo_controls(c: Ctx) -> str:
    t = c.t
    out = [f"<h2>{e(t('wd_demo_title'))}</h2><div class='card'><p>{e(t('wd_demo_explain'))}</p><div class='actions'>"]
    if has_next_check(c.workdir):
        out.append(c.form(c.url("/run-next"), t("wd_btn_run_next")))
    else:
        out.append(f"<p>{e(t('wd_no_more_days'))}</p>")
    out.append(c.form(c.url("/reset"), t("wd_btn_reset"), "secondary",
                      hidden={"scenario": c.scenario or ""}))
    out.append("</div>")
    if c.scenarios:
        opts = "".join(f'<option value="{e(s)}"{" selected" if s == c.scenario else ""}>{e(t("wd_scenario_" + s.replace("-", "_")))}</option>'
                       for s in c.scenarios)
        out.append(f'<form method="post" action="{e(c.url("/reset"))}">'
                   f'<input type="hidden" name="csrf" value="{e(c.csrf)}">'
                   f'<input type="hidden" name="lang" value="{e(c.lang)}">'
                   f'<label for="scenario">{e(t("wd_scenario_label"))}</label> '
                   f'<select id="scenario" name="scenario">{opts}</select> '
                   f'<button type="submit" class="secondary">{e(t("wd_btn_switch_scenario"))}</button></form>')
    out.append("</div>")
    return "\n".join(out)


# ---- finding detail -------------------------------------------------------------------

def _facts(c: Ctx, f) -> str:
    t, d = c.t, f.data
    rows = []
    if f.kind in ("new_app", "microsoft_app"):
        rows += [(t("wd_fact_app"), d.get("app")), (t("wd_fact_publisher"), d.get("publisher")),
                 (t("wd_fact_verified"), t("wd_yes") if d.get("verified") else t("wd_no")),
                 (t("wd_fact_permissions"), plain_permissions_text(c, d)),
                 (t("wd_fact_permissions_raw"), d.get("permissions")),
                 (t("wd_fact_who"), t("wd_fact_everyone") if d.get("everyone") else t.plural("wd_fact_people", d.get("users", 0)))]
    elif f.kind in ("public_share", "public_share_google"):
        rows += [(t("wd_fact_file"), d.get("file")), (t("wd_fact_owner"), d.get("owner")),
                 (t("wd_fact_link_type"), t("wd_link_" + d.get("link_type", "view")))]
    elif f.kind in ("inbox_rule", "smtp_forwarding", "gmail_forwarding"):
        rows += [(t("wd_fact_mailbox"), d.get("mailbox")), (t("wd_fact_targets"), d.get("targets"))]
        if "keeps_copy" in d:
            rows.append((t("wd_fact_keeps_copy"), t("wd_yes") if d.get("keeps_copy") else t("wd_no")))
    elif f.kind == "new_admin":
        rows += [(t("wd_fact_person"), f'{d.get("user")} ({d.get("upn")})'), (t("wd_fact_role"), plain_role(c, d.get("role")))]
    elif f.kind == "ai_setting":
        rows += [(t("wd_fact_mc"), d.get("ai_id"))]
    if not rows:
        return ""
    gloss = f'<p class="note">{e(t("wd_mc_gloss"))}</p>' if f.kind == "ai_setting" else ""
    return ("<table>" + "".join(f"<tr><th scope=row>{e(k)}</th><td>{e(str(v))}</td></tr>" for k, v in rows)
            + "</table>" + gloss)


def _ai_block(c: Ctx, f) -> str:
    t = c.t
    entry = next((x for x in c.ai["entries"] if x["id"] == f.data.get("ai_id")), None)
    if not entry:
        return ""
    from .checks import ai_edition_entry
    ed = ai_edition_entry(entry, f.data.get("edition", ""))
    can = ed.get("canTurnOff", "unclear")
    out = [f"<p>{e(c.tx(entry['what']))}</p>",
           f"<h2>{e(t('wd_ai_can_turn_off', edition=f.data.get('edition', '')))}</h2>",
           f"<p><strong>{e(t('wd_can_' + can.replace('/', '')))}</strong></p>"]
    if ed.get("how"):
        out.append(f"<p>{e(c.tx(ed['how']))}</p>")
    if not f.data.get("applies"):
        out.append(f'<p class="note">{e(t("wd_ai_region_excluded"))}</p>')
    out.append(sources_html(c, entry.get("sources", [])))
    return "\n".join(out)


def sources_html(c: Ctx, urls) -> str:
    if not urls:
        return ""
    lis = "".join(f'<li><a href="{e(u)}" rel="noopener noreferrer">{e(u)}</a></li>' for u in urls)
    return f'<details><summary>{e(c.t("wd_sources"))}</summary><ul>{lis}</ul></details>'


def finding_page(c: Ctx, f) -> str:
    t = c.t
    acked = f in c.ev.acknowledged
    w = weight_of(f)
    parts = [f'<p><a href="{e(c.url("/"))}">← {e(t("wd_back_home"))}</a></p>',
             f'<h1>{svg("check-" + f.check)}{e(finding_line(c, f))}</h1>',
             f'<p class="meta">{sev_chip(c, severity_of(f))}</p>',
             f'<p class="note">{e(c.tx(c.wd["checks"][f.check]["title"]))}'
             + (f' · {e(t("wd_deduction", n=w))}' if w else "") + "</p>",
             f"<h2>{e(t('wd_why_title'))}</h2><p>{e(c.tx(c.wd['kinds'][f.kind]))}</p>",
             _facts(c, f)]
    if f.kind == "ai_setting":
        parts.append(_ai_block(c, f))
    if acked:
        parts.append(f'<div class="card">{e(t("wd_is_acknowledged"))}</div>')
    else:
        parts.append(f"<h2>{e(t('wd_what_now'))}</h2><div class='actions'>")
        parts += [action_control(c, f, a, primary=(i == 0)) for i, a in enumerate(f.actions)]
        parts.append("</div>")
        lvls = sorted({level_of(a) for a in f.actions if level_of(a)})
        parts.append("<ul class='note'>" + "".join(f"<li>{e(t(f'wd_level_{l}_explain'))}</li>" for l in lvls) + "</ul>")
        if any(level_of(a) == 2 and not fix_undoable(a) for a in f.actions):
            parts.append(f'<div class="warnbox irreversible-note"><strong>{e(t("wd_noundo_title"))}.</strong> '
                         f'{e(t("wd_noundo_text"))}</div>')
    return layout(c, finding_line(c, f), "\n".join(parts))


# ---- confirmation (level 2) and guides (level 3) --------------------------------------

def confirm_page(c: Ctx, plan: dict, flash=None) -> str:
    t, f, fix = c.t, plan["finding"], plan["fix"]
    meta = c.wd["fixes"][fix]
    parts = [flash_html(c, flash), f'<p><a href="{e(c.url(f"/f/{f.id}"))}">← {e(t("wd_back"))}</a></p>',
             f"<h1>{e(t('wd_confirm_title', title=c.tx(meta['title'])))}</h1>",
             f"<p><strong>{e(finding_line(c, f))}</strong></p>",
             f"<p>{e(c.tx(meta['does']))}</p>",
             f"<h2>{e(t('wd_staff_title'))}</h2><ul>"]
    parts += [f"<li>{e(x)}</li>" for x in c.tx(meta["staff"])]
    parts.append("</ul>")
    if meta.get("warning"):
        parts.append(f'<div class="warnbox">{e(c.tx(meta["warning"]))}</div>')
    if plan.get("undoable", True):
        parts.append(f"<p>{e(t('wd_can_undo'))}</p>")
    else:
        parts.append(f'<div class="warnbox irreversible-note"><strong>{e(t("wd_noundo_title"))}.</strong> '
                     f'{e(t("wd_noundo_text"))}</div>')
    req = plan.get("request")
    if req:
        parts.append(f'<details><summary>{e(t("wd_tech_details"))}</summary>'
                     + (f'<p><strong>{e(t("wd_roles_title"))}:</strong> {e(c.tx(meta["roles"]))}</p>' if meta.get("roles") else "")
                     + f'<p class="note">{e(t("wd_tech_note"))}</p>'
                     f'<pre>{e(req["method"])} {e(req["path"])}\n{e(json.dumps(req.get("body"), indent=2, ensure_ascii=False))}\n'
                     f'scope: {e(req.get("scope", ""))}</pre></details>')
    parts.append(sources_html(c, meta.get("sources", [])))
    if plan.get("blocked"):
        parts.append(f'<div class="flash err" role="alert">{e(t(plan["blocked"]))}</div>')
        parts.append(f'<p><a class="btn" href="{e(c.url(f"/guide/{f.id}/secdef_with_ca"))}">{e(t("wd_btn_guide"))}</a></p>')
    else:
        parts.append(c.form(c.url(f"/consent/{f.id}/{fix}"), c.tx(meta.get("button")) or t("wd_btn_confirm"), "danger",
                            hidden={"token": plan["token"]}, confirm_box=t("wd_confirm_box"), method="get")
                     + f'<p><a class="btn secondary" href="{e(c.url(f"/f/{f.id}"))}">{e(t("wd_btn_cancel"))}</a></p>')
    return layout(c, t("wd_confirm_title", title=c.tx(meta["title"])), "\n".join(parts))


def consent_page(c: Ctx, plan: dict) -> str:
    """A pretend 'Microsoft/Google will now ask you to sign in and approve' step. Clearly
    labelled as simulated; nothing here contacts any vendor."""
    t, f, fix = c.t, plan["finding"], plan["fix"]
    meta, vendor = c.wd["fixes"][fix], vendor_of(c)
    req = plan.get("request") or {}
    perms = plain_permissions(c, req.get("scope", ""))
    back = c.url(f"/confirm/{f.id}/{fix}") if plan["level"] == 2 else c.url(f"/f/{f.id}")
    hidden = {"consent": "yes"}
    if plan["level"] == 2:
        hidden.update(token=plan["token"], understood="yes")
    parts = [f'<p><a href="{e(back)}">← {e(t("wd_back"))}</a></p>',
             f'<h1>{e(t("wd_consent_title", vendor=vendor))}</h1>',
             f'<div class="simulated-banner" role="note"><strong>{e(t("wd_consent_simulated", vendor=vendor))}</strong></div>',
             f"<p><strong>{e(c.tx(meta['title']))}:</strong> {e(finding_line(c, f))}</p>",
             f'<div class="fake-dialog" role="group" aria-label="{e(t("wd_consent_dialog", vendor=vendor))}">'
             f'<p class="fake-title">{e(t("wd_consent_dialog", vendor=vendor))}</p>'
             f'<p class="note">{e(t("wd_consent_signed_in"))}</p>'
             f'<p>{e(t("wd_consent_wants"))}</p><ul>' + "".join(f"<li>{e(x)}</li>" for x in perms) + "</ul></div>",
             f'<p class="note">{e(t("wd_consent_once"))}</p>']
    if not plan.get("undoable", True):
        parts.append(f'<div class="warnbox irreversible-note"><strong>{e(t("wd_noundo_title"))}.</strong> '
                     f'{e(t("wd_noundo_text"))}</div>')
    parts.append(f'<details><summary>{e(t("wd_tech_details"))}</summary>'
                 f'<p class="note">{e(req.get("scope", ""))}</p></details>')
    parts.append(c.form(c.url(f"/fix/{f.id}/{fix}"), t("wd_consent_approve"),
                        "danger" if plan["level"] == 2 else "", hidden=hidden)
                 + f'<p><a class="btn secondary" href="{e(c.url(f"/f/{f.id}"))}">{e(t("wd_btn_cancel"))}</a></p>')
    return layout(c, t("wd_consent_title", vendor=vendor), "\n".join(parts))


def ack_page(c: Ctx, f) -> str:
    """Short confirmation before a finding is marked as expected / reviewed."""
    t, ai = c.t, f.kind == "ai_setting"
    body = [f'<p><a href="{e(c.url(f"/f/{f.id}"))}">← {e(t("wd_back"))}</a></p>',
            f"<h1>{e(t('wd_ack_title'))}</h1>", f"<p><strong>{e(finding_line(c, f))}</strong></p>",
            f"<p>{e(t('wd_ack_text_ai' if ai else 'wd_ack_text'))}"
            + (f" {e(t('wd_ack_score'))}" if weight_of(f) else "") + "</p>",
            c.form(c.url(f"/ack/{f.id}"), t("wd_btn_ack_ai_yes" if ai else "wd_btn_ack_yes"), "",
                   hidden={"confirmed": "yes"}),
            f'<p><a class="btn secondary" href="{e(c.url(f"/f/{f.id}"))}">{e(t("wd_btn_cancel"))}</a></p>']
    return layout(c, t("wd_ack_title"), "\n".join(body))


def guide_page(c: Ctx, f, gid) -> str:
    t = c.t
    if gid.startswith("ai:"):
        entry = next(x for x in c.ai["entries"] if x["id"] == gid[3:])
        from .checks import ai_edition_entry
        ed = ai_edition_entry(entry, f.data.get("edition", ""))
        g = {"title": entry["title"], "why": entry["what"],
             "steps": {k: [v] for k, v in (ed.get("how") or {"en": "-", "lt": "-"}).items()},
             "link": entry.get("link"), "sources": entry.get("sources", [])}
    else:
        g = c.wd["guides"][gid]
    parts = [f'<p><a href="{e(c.url(f"/f/{f.id}"))}">← {e(t("wd_back"))}</a></p>',
             f"<h1>{e(c.tx(g['title']))}</h1>",
             f"<p><strong>{e(finding_line(c, f))}</strong></p>",
             f"<p>{e(c.tx(g.get('why')))}</p>",
             '<ol class="steps">' + "".join(f"<li>{e(fmt(s, f.data))}</li>" for s in c.tx(g["steps"])) + "</ol>"]
    if g.get("link"):
        parts.append(f'<p><a class="btn" href="{e(g["link"])}" target="_blank" rel="noopener noreferrer">'
                     f'{e(t("wd_btn_open_admin"))}</a> <span class="note">{e(t("wd_opens_vendor"))}</span></p>')
    if g.get("advanced"):
        parts.append(f'<details><summary>{e(t("wd_advanced"))}</summary><pre>{e(fmt(c.tx(g["advanced"]), f.data))}</pre></details>')
    parts.append(sources_html(c, g.get("sources", [])))
    if "simulate_manual_step" in f.actions and f.kind in MANUAL_STEPS:
        parts.append(f'<div class="card"><p>{e(t("wd_simulate_manual_explain"))}</p>'
                     + c.form(c.url(f"/manual/{f.id}"), t("wd_btn_simulate_manual"), "secondary") + "</div>")
    return layout(c, c.tx(g["title"]), "\n".join(parts))


# ---- log, history ---------------------------------------------------------------------

def log_page(c: Ctx, flash=None) -> str:
    t = c.t
    entries = changelog.read_log(c.workdir)
    done = changelog.undone_ids(entries)
    parts = [flash_html(c, flash), f"<h1>{e(t('wd_log_title'))}</h1>", f"<p>{e(t('wd_log_explain'))}</p>"]
    if not entries:
        parts.append(f"<p>{e(t('wd_log_empty'))}</p>")
    else:
        parts.append(f"<table><thead><tr><th>{e(t('wd_col_when'))}</th><th>{e(t('wd_col_what'))}</th>"
                     f"<th>{e(t('wd_col_status'))}</th></tr></thead><tbody>")
        for en in reversed(entries):
            if en["action"] == "failed":
                continue
            if en["id"] in done:
                status = e(t("wd_log_undone"))
            elif en["action"] == "acknowledge" or (en["action"] == "fix" and en.get("undoable", True)):
                status = c.form(c.url("/undo/" + en["id"]), t("wd_btn_undo"), "secondary")
            elif en["action"] == "fix":
                status = e(t("wd_log_no_undo"))
            else:
                status = ""
            lvl = f' <span class="tag">{e(t("wd_level_tag", n=en["level"]))}</span>' if en.get("level") else ""
            details = (f'<details><summary>{e(t("wd_log_details"))}</summary><pre>'
                       f'{e(json.dumps({k: en.get(k) for k in ("id", "before", "after", "request", "consentStep", "simulated") if k in en}, indent=2, ensure_ascii=False))}'
                       f'</pre></details>')
            says = readable_change(c, en)
            extra = f'<br><strong>{e(t("wd_flash_new_url", url=en["new_url"]))}</strong>' if en.get("url_changed") else ""
            parts.append(f"<tr><td>{e(local_time(en['time'], c.lang))}<br><span class='note'>{e(en['id'])}</span></td>"
                         f"<td>{e(describe_entry(c, en))}{lvl}{says}{extra}{details}</td><td>{status}</td></tr>")
        parts.append("</tbody></table>")
    return layout(c, t("wd_log_title"), "\n".join(parts), "/log")


def history_page(c: Ctx) -> str:
    t = c.t
    runs = read_runs(c.workdir)
    parts = [f"<h1>{e(t('wd_history_title'))}</h1>", f"<p>{e(t('wd_history_explain'))}</p>",
             f"<table><thead><tr><th>{e(t('wd_col_day'))}</th><th>{e(t('wd_col_score'))}</th>"
             f"<th>{e(t('wd_col_new'))}</th><th>{e(t('wd_col_notes'))}</th></tr></thead><tbody>"]
    for r in reversed(runs):
        notes = []
        if r.get("first"):
            notes.append(t("wd_hist_first"))
        if r.get("skippedDays"):
            notes.append(t.plural("wd_gap_note", len(r["skippedDays"]), days=", ".join(r["skippedDays"])))
        if r.get("beyondFreeLogWindow"):
            notes.append(t("wd_gap_beyond_7"))
        what = "".join(f"<li>{e(h['date'])}: {e(h.get(c.lang) or h.get('en', ''))}</li>"
                       for h in r.get("demoOnlyWhatHappened", []))
        demo = (f'<details><summary>{e(t("wd_hist_demo_only"))}</summary><ul>{what}</ul></details>'
                if what else "")
        parts.append(f"<tr><td>{e(r['date'])}</td><td>{r['score']}</td><td>{len(r['new'])}</td>"
                     f"<td>{'<br>'.join(e(n) for n in notes)}{demo}</td></tr>")
    parts.append("</tbody></table>")
    return layout(c, t("wd_history_title"), "\n".join(parts), "/history")


# ---- documents (setup guide, about) ---------------------------------------------------

def _inline(text: str) -> str:
    text = e(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|[\w./#-]+)\)",
                  r'<a href="\2" rel="noopener noreferrer">\1</a>', text)
    # bare https links (not already inside a tag or <code>)
    text = re.sub(r'(?<![">/\w])(https://[^\s<]*[^\s<.,;:)])',
                  r'<a href="\1" rel="noopener noreferrer">\1</a>', text)
    return text


def markdown(md: str) -> str:
    """A tiny Markdown subset: headings, paragraphs, lists, code blocks, links."""
    out, para, lst, code = [], [], None, None
    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            out.append(f"<{lst[0]}>" + "".join(f"<li>{_inline(x)}</li>" for x in lst[1]) + f"</{lst[0]}>")
            lst = None
    for line in md.splitlines():
        if code is not None:
            if line.startswith("```"):
                out.append("<pre>" + e("\n".join(code)) + "</pre>")
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("```"):
            flush()
            code = []
            continue
        m = re.match(r"^(#{1,3}) (.*)", line)
        if m:
            flush()
            n = len(m.group(1))
            out.append(f"<h{n}>{_inline(m.group(2))}</h{n}>")
            continue
        m = re.match(r"^\s*(?:(\d+)\.|[-*]) (.*)", line)
        if m:
            if para:
                out.append("<p>" + _inline(" ".join(para)) + "</p>")
                para = []
            tag = "ol" if m.group(1) else "ul"
            if lst and lst[0] != tag:
                flush()
            if not lst:
                lst = (tag, [])
            lst[1].append(m.group(2))
            continue
        if not line.strip():
            flush()
            continue
        if lst and line.startswith("  "):
            lst[1][-1] += " " + line.strip()
            continue
        para.append(line.strip())
    flush()
    return "\n".join(out)


def doc_page(c: Ctx, name: str, path: str) -> str:
    p = ROOT / "docs" / f"{name}.{c.lang}.md"
    body = markdown(p.read_text(encoding="utf-8")) if p.is_file() else f"<p>{e(c.t('wd_doc_missing'))}</p>"
    return layout(c, name, body, path)


def not_found(c: Ctx) -> str:
    return layout(c, c.t("wd_not_found"), f"<h1>{e(c.t('wd_not_found'))}</h1>"
                  f'<p><a href="{e(c.url("/"))}">{e(c.t("wd_back_home"))}</a></p>')


__all__ = ["Ctx", "home", "finding_page", "confirm_page", "guide_page", "log_page",
           "history_page", "doc_page", "not_found", "markdown", "CHECKS", "HANDLERS",
           "ACKNOWLEDGEABLE"]
