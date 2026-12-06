"""Plain-text terminal output and a JSON export."""
import json

from . import report as R
from .consent import FAIL
from .i18n import Translator


def render_text(rep: "R.Report", lang: str) -> str:
    t = Translator(lang)
    d, a = rep.diff, rep.assessment
    lines = [f"== {t('app_title')}: {d.latest.tenant_name} =="]
    if d.latest.synthetic or d.previous.synthetic:
        lines.append(f"!! {t('synthetic_banner')}")
    lines += ["", t("readonly_line"), "", R.gap_heading(t, d.gap), R.gap_window(t, d.gap)]
    if d.gap.exceeds_free_log_window:
        lines.append(f"!! {t('gap_over_log_window')}")
    lines += ["", f"-- {t('section_consent_question')} --"]
    for r in rep.consent:
        mark = {"pass": "OK ", "fail": "FIX", "missing": "?? "}[r.status]
        lines.append(f"  [{mark}] {r.check['title'][lang]} ({r.check['scubaPolicy']})")
        if r.status == FAIL:
            lines.append(f"        {t('label_how_to_fix')}: {r.check['fix'][lang]}")
        elif r.status == "missing":
            lines.append(f"        {t('consent_missing_detail')}")
    lines += ["",
              f"{t('summary_risky')}: {len(a.findings)}",
              f"{t('summary_other')}: {len(a.other_changes)}",
              f"{t('summary_apps')}: {len(a.inventory)}",
              f"{t('summary_consent_fail')}: {len(rep.consent_failures)}",
              "", f"-- {t('section_do_first')} --"]
    if not a.findings:
        lines.append(t("no_risky_changes") if d.changes else t("no_changes_at_all"))
    for f in a.findings:
        lines.append(f"[{f.rank}] {f.app.name} ({R.risk_label(t, f.highest_level)}) - {R.publisher_text(t, f.app, rep.catalogue)}")
        seen = []
        for c in f.changes:
            txt = R.change_text(t, c)
            if txt not in seen:
                seen.append(txt)
                lines.append(f"    * {txt}")
        for v in f.permissions:
            lines.append(f"    - {v.access.permission} [{R.risk_label(t, v.level)}] {R.explain(rep.catalogue, t, v.access)}")
            lines.append(f"      {t('label_who')}: {R.coverage(t, v.access)}")
        kind, heading, main, advanced = R.revoke_guide(rep.catalogue, t, f.app)
        lines.append(f"    {heading}:")
        if kind == R.MS_OWNED:
            for step in main:
                lines.append(f"      {step}")
        else:
            for i, step in enumerate(main, 1):
                lines.append(f"      {i}. {R.fill_consent_link(step, t, html=False)}")
            if advanced:
                lines.append(f"      {t('label_advanced')}: " + " ".join(advanced))
            for u in R.revoke_links(rep.catalogue, kind):
                lines.append(f"      {t('label_guide')}: {u}")
    ms_rows = [r for r in a.inventory
               if rep.catalogue.is_microsoft_owned(r.app)]
    if ms_rows:
        lines += ["", f"-- {t('section_microsoft_apps')} --"]
        for r in ms_rows:
            note = (t("inv_microsoft_admin_tool_note")
                    if rep.catalogue.is_microsoft_admin_tool(r.app)
                    else t("inv_microsoft_owned_note"))
            lines.append(f"  {r.app.name} - {R.publisher_text(t, r.app, rep.catalogue)}. {note}")
    if a.other_changes:
        lines += ["", f"-- {t('section_other_changes')} --"]
        for c in a.other_changes:
            app = d.latest.apps.get(c.app_id) or d.previous.apps.get(c.app_id)
            perm = f" {c.permission}" if c.permission else ""
            lines.append(f"  {app.name if app else c.app_id}{perm}: {R.change_text(t, c)}")
    lines += ["", t("footer_readonly"), t("readonly_line")]
    return "\n".join(lines) + "\n"


def to_json(rep: "R.Report") -> str:
    d, a = rep.diff, rep.assessment
    data = {
        "tenant": d.latest.tenant_name,
        "synthetic": d.latest.synthetic,
        "previous": d.gap.previous.isoformat(),
        "latest": d.gap.latest.isoformat(),
        "gapDays": d.gap.days,
        "gapExceedsFreeLogWindow": d.gap.exceeds_free_log_window,
        "findings": [{
            "rank": f.rank, "score": f.score, "appId": f.app.app_id, "app": f.app.name,
            "verifiedPublisher": f.app.verified_publisher,
            "highestRisk": f.highest_level, "revokeRoutes": list(f.revoke_routes),
            "changes": [{"type": c.type, "permission": c.permission, "kind": c.kind} for c in f.changes],
        } for f in a.findings],
        "otherChanges": [{"type": c.type, "appId": c.app_id, "permission": c.permission, "kind": c.kind}
                         for c in a.other_changes],
        "consentSettings": [{"id": r.check["id"], "scubaPolicy": r.check["scubaPolicy"], "status": r.status}
                            for r in rep.consent],
        "inventory": [{"appId": r.app.app_id, "app": r.app.name, "highestRisk": r.highest_level,
                       "permissions": [{"name": v.access.permission, "kind": v.access.kind,
                                        "risk": v.level, "allUsers": v.access.all_users,
                                        "users": v.access.user_count} for v in r.permissions]}
                      for r in a.inventory],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
