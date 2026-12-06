"""Render a self-contained static HTML report (no JavaScript, no external files)."""
from html import escape

from . import report as R
from .consent import FAIL, MISSING, PASS
from .i18n import Translator

CSS = """
:root{--fg:#1b1b1b;--muted:#4a4a4a;--bg:#fff;--line:#d0d0d0;--card:#f7f7f5;
--crit:#8a1414;--high:#a33d00;--med:#6b5800;--low:#2f5d2f;--unk:#4b3f72;--link:#0b4f9c}
*{box-sizing:border-box}
body{font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--fg);
background:var(--bg);margin:0 auto;max-width:60rem;padding:1rem 1.25rem 3rem}
a{color:var(--link)} a:focus,summary:focus{outline:3px solid #f0b400;outline-offset:2px}
.skip{position:absolute;left:-999px} .skip:focus{left:1rem;top:1rem;background:#fff;padding:.5rem}
header{border-bottom:2px solid var(--fg);margin-bottom:1rem}
h1{margin:.2rem 0;font-size:1.8rem} h2{margin-top:2rem;border-bottom:1px solid var(--line)}
h3{margin:.2rem 0 .4rem;font-size:1.2rem}
.tag{color:var(--muted);margin:.2rem 0 .8rem}
.banner{background:#fff4ce;border:2px solid #8a6d00;padding:.6rem .8rem;margin:.8rem 0;font-weight:600}
.note{color:var(--muted);font-size:.92rem}
.warn{background:#fde8e8;border-left:6px solid var(--crit);padding:.6rem .8rem}
.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.6rem;padding:0;list-style:none}
.summary li{background:var(--card);border:1px solid var(--line);padding:.6rem .8rem}
.summary b{display:block;font-size:1.6rem}
.card{border:1px solid var(--line);border-left:8px solid var(--line);background:var(--card);
padding:.8rem 1rem;margin:1rem 0}
.card.critical{border-left-color:var(--crit)} .card.high{border-left-color:var(--high)}
.card.medium{border-left-color:var(--med)} .card.low{border-left-color:var(--low)}
.card.unknown{border-left-color:var(--unk)}
.rank{display:inline-block;background:var(--fg);color:#fff;padding:.05rem .5rem;font-weight:700;margin-right:.4rem}
.badge{display:inline-block;padding:.05rem .45rem;border-radius:3px;color:#fff;font-size:.85rem;font-weight:700}
.badge.critical{background:var(--crit)} .badge.high{background:var(--high)}
.badge.medium{background:var(--med)} .badge.low{background:var(--low)} .badge.unknown{background:var(--unk)}
.new{display:inline-block;border:1px solid var(--fg);font-size:.8rem;padding:0 .3rem;margin-left:.3rem}
.perm{border-top:1px dashed var(--line);padding:.5rem 0}
code{background:#ececec;padding:0 .25rem}
table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border:1px solid var(--line);padding:.4rem .5rem;text-align:left;vertical-align:top}
th{background:#ececec}
ol.steps li{margin:.25rem 0}
.status-pass{color:var(--low);font-weight:700} .status-fail{color:var(--crit);font-weight:700}
.status-missing{color:var(--muted);font-weight:700}
footer{margin-top:2.5rem;border-top:1px solid var(--line);padding-top:.6rem;color:var(--muted);font-size:.9rem}
@media print{.skip{display:none} a{color:inherit}}
"""


def e(s) -> str:
    return escape(str(s), quote=True)


def _level_class(level):
    return level or "unknown"


def _badge(t, level):
    return f'<span class="badge {_level_class(level)}">{e(R.risk_label(t, level))}</span>'


def _permission_block(rep, t, view):
    a = view.access
    ref = R.reference(rep.catalogue, a.permission)
    why = R.why(rep.catalogue, t, a.permission)
    kind = t("kind_application") if a.kind == "application" else t("kind_delegated")
    out = [f'<div class="perm"><p><code>{e(a.permission)}</code> {_badge(t, view.level)} '
           f'<span class="note">({e(kind)})</span></p>',
           f"<p>{e(R.explain(rep.catalogue, t, a))}</p>",
           f'<p class="note"><b>{e(t("label_who"))}:</b> {e(R.coverage(t, a))}</p>']
    if why:
        out.append(f'<p class="note"><b>{e(t("label_why"))}:</b> {e(why)}</p>')
    if ref:
        out.append(f'<p class="note"><a href="{e(ref)}" rel="noopener noreferrer">{e(t("label_reference"))}: {e(a.permission)}</a></p>')
    out.append("</div>")
    return "\n".join(out)


def _finding(rep, t, f):
    level = f.highest_level
    changes = []
    for c in f.changes:
        txt = R.change_text(t, c)
        if txt not in changes:
            changes.append(txt)
    out = [f'<article class="card {_level_class(level)}" aria-labelledby="f{f.rank}">',
           f'<h3 id="f{f.rank}"><span class="rank">{e(f.rank)}</span>{e(f.app.name)} {_badge(t, level)}</h3>',
           f'<p class="note">{e(R.publisher_text(t, f.app, rep.catalogue))} · appId <code>{e(f.app.app_id)}</code></p>',
           f'<p><b>{e(t("label_what_changed"))}:</b></p><ul>'
           + "".join(f"<li>{e(x)}</li>" for x in changes) + "</ul>"]
    if f.known_app:
        out.append(f'<p class="note"><b>{e(t("label_app_note"))}:</b> {e(f.known_app["notes"][t.lang])}</p>')
    for v in f.permissions:
        out.append(_permission_block(rep, t, v))
    if f.context_permissions:
        out.append('<p class="note">' + e(t("label_other_permissions")) + ": " + ", ".join(
            f'<code>{e(v.access.permission)}</code>' for v in f.context_permissions) + "</p>")
    kind, heading, main, advanced = R.revoke_guide(rep.catalogue, t, f.app)
    out.append(f"<h4>{e(heading)}</h4>")
    if kind == R.MS_OWNED:
        out.extend(f"<p>{e(step)}</p>" for step in main)
    else:
        out.append('<ol class="steps">')
        for step in main:
            out.append(f"<li>{R.fill_consent_link(e(step), t, html=True)}</li>")
        out.append("</ol>")
        if advanced:
            out.append('<p class="note"><b>' + e(t("label_advanced")) + ":</b> "
                       + e(" ".join(advanced)) + "</p>")
        out.append('<p class="note">' + " · ".join(
            f'<a href="{e(u)}" rel="noopener noreferrer">{e(t("label_guide"))} {i}</a>'
            for i, u in enumerate(R.revoke_links(rep.catalogue, kind), 1)) + "</p>")
    out.append("</article>")
    return "\n".join(out)



def _consent_section(rep, t, lang):
    parts = [f'<h2 id="consent">{e(t("section_consent_question"))}</h2>',
             f"<p>{e(t('consent_intro'))}</p>",
             f'<table><thead><tr><th scope="col">{e(t("label_status"))}</th>'
             f'<th scope="col">{e(t("section_consent"))}</th></tr></thead><tbody>']
    status_label = {PASS: t("consent_pass"), FAIL: t("consent_fail"), MISSING: t("consent_missing")}
    for r in rep.consent:
        c = r.check
        if r.status == FAIL:
            detail = (f'<p>{e(c["explainFail"][lang])}</p>'
                      f'<p><b>{e(t("label_how_to_fix"))}:</b> {e(c["fix"][lang])}</p>')
        elif r.status == PASS:
            detail = f'<p>{e(c["explainPass"][lang])}</p>'
        else:
            detail = f'<p>{e(t("consent_missing_detail"))}</p>'
        parts.append(
            f'<tr><td class="status-{r.status}">{e(status_label[r.status])}</td>'
            f'<td><b>{e(c["title"][lang])}</b>{detail}'
            f'<p class="note"><a href="{e(c["scubaUrl"])}" rel="noopener noreferrer">'
            f'{e(t("consent_derived_from", policy=c["scubaPolicy"]))}</a></p></td></tr>')
    parts.append("</tbody></table>")
    return parts


def render_html(rep: "R.Report", lang: str, alt_lang_href: str | None = None) -> str:
    t = Translator(lang)
    d, a = rep.diff, rep.assessment
    latest = d.latest
    parts = [f'<!DOCTYPE html>\n<html lang="{e(lang)}">\n<head>\n<meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<meta name="robots" content="noindex">',
             f"<title>{e(t('app_title'))}: {e(latest.tenant_name)}</title>",
             f"<style>{CSS}</style>\n</head>\n<body>",
             f'<a class="skip" href="#do-first">{e(t("skip_link"))}</a>',
             "<header>",
             f"<h1>{e(t('app_title'))}</h1>",
             f'<p class="tag">{e(t("tagline"))}</p>']
    if alt_lang_href:
        other = "lt" if lang == "en" else "en"
        parts.append(f'<p><a href="{e(alt_lang_href)}" hreflang="{other}" lang="{other}">{e(t("lang_switch"))}</a></p>')
    parts.append("</header><main>")
    if latest.synthetic or d.previous.synthetic:
        parts.append(f'<p class="banner" role="note">{e(t("synthetic_banner"))}</p>')
    parts.append(f'<p class="note">{e(t("translation_note"))}</p>')
    parts.append(f'<p><b>{e(t("label_organisation"))}:</b> {e(latest.tenant_name)}<br>'
                 f'<b>{e(t("label_generated"))}:</b> {e(R.fmt_time(rep.generated_at))}</p>')
    parts.append(f'<p class="banner" role="note">{e(t("readonly_line"))}</p>')

    # Gap
    parts.append(f'<h2 id="gap">{e(R.gap_heading(t, d.gap))}</h2>')
    parts.append(f"<p>{e(R.gap_window(t, d.gap))}</p>")
    if d.gap.exceeds_free_log_window:
        parts.append(f'<p class="warn" role="alert">{e(t("gap_over_log_window"))}</p>')

    # Consent settings — near the top ("Can staff connect apps on their own?")
    parts.extend(_consent_section(rep, t, lang))

    # Summary
    parts.append(f'<h2>{e(t("summary_heading"))}</h2><ul class="summary">'
                 f'<li><b>{len(a.findings)}</b>{e(t("summary_risky"))}</li>'
                 f'<li><b>{len(a.other_changes)}</b>{e(t("summary_other"))}</li>'
                 f'<li><b>{len(a.inventory)}</b>{e(t("summary_apps"))}</li>'
                 f'<li><b>{len(rep.consent_failures)}</b>{e(t("summary_consent_fail"))}</li></ul>')

    # Do this first
    parts.append(f'<h2 id="do-first">{e(t("section_do_first"))}</h2>')
    if a.findings:
        parts.append(f"<p>{e(t('do_first_intro'))}</p>")
        parts.extend(_finding(rep, t, f) for f in a.findings)
    else:
        parts.append(f"<p><b>{e(t('no_risky_changes') if d.changes else t('no_changes_at_all'))}</b></p>")

    # Other changes
    if a.other_changes:
        parts.append(f'<h2>{e(t("section_other_changes"))}</h2><table><thead><tr>'
                     f'<th scope="col">{e(t("inv_app"))}</th><th scope="col">{e(t("label_permission"))}</th>'
                     f'<th scope="col">{e(t("label_what_changed"))}</th></tr></thead><tbody>')
        for c in a.other_changes:
            app = latest.apps.get(c.app_id) or d.previous.apps.get(c.app_id)
            name = app.name if app else c.app_id
            parts.append(f"<tr><td>{e(name)}</td><td>{'<code>' + e(c.permission) + '</code>' if c.permission else '—'}</td>"
                         f"<td>{e(R.change_text(t, c))}</td></tr>")
        parts.append("</tbody></table>")

    # Inventory
    parts.append(f'<h2 id="inventory">{e(t("section_inventory"))}</h2><table><thead><tr>'
                 f'<th scope="col">{e(t("inv_app"))}</th><th scope="col">{e(t("inv_publisher"))}</th>'
                 f'<th scope="col">{e(t("inv_permissions"))}</th><th scope="col">{e(t("inv_highest_risk"))}</th></tr></thead><tbody>')
    for row in a.inventory:
        new = f'<span class="new">{e(t("label_new_marker"))}</span>' if row.is_new else ""
        perms = "<br>".join(
            f'<code>{e(v.access.permission)}</code> {_badge(t, v.level)} <span class="note">{e(R.coverage(t, v.access))}</span>'
            + (f'<span class="new">{e(t("label_new_marker"))}</span>' if v.is_new and not row.is_new else "")
            for v in row.permissions)
        publisher = e(R.publisher_text(t, row.app, rep.catalogue))
        if rep.catalogue.is_microsoft_admin_tool(row.app):
            publisher += '<br><span class="note">' + e(t("inv_microsoft_admin_tool_note")) + "</span>"
        elif rep.catalogue.is_microsoft_owned(row.app):
            publisher += '<br><span class="note">' + e(t("inv_microsoft_owned_note")) + "</span>"
        parts.append(f"<tr><td>{e(row.app.name)}{new}</td><td>{publisher}</td>"
                     f"<td>{perms}</td><td>{_badge(t, row.highest_level)}</td></tr>")
    parts.append("</tbody></table>")

    parts.append("</main><footer>"
                 f"<p>{e(t('footer_readonly'))}</p><p>{e(t('footer_not_guarantee'))}</p>"
                 f"<p>{e(t('footer_licence'))} "
                 f'<a href="{e(rep.catalogue.raw["permissions"]["basis"]["url"])}" rel="noopener noreferrer">Microsoft Graph permissions reference</a> · '
                 f'<a href="{e(rep.catalogue.consent_source.get("url", ""))}" rel="noopener noreferrer">CISA ScubaGear</a></p>'
                 "</footer>\n</body>\n</html>\n")
    return "\n".join(parts)
