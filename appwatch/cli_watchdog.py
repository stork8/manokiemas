"""Command line for the watchdog (all commands work on a local demo work folder).

  python3 -m appwatch serve                       # clickable local web page
  python3 -m appwatch init-demo --scenario ms-clinic --workdir demo-state
  python3 -m appwatch score --workdir demo-state
  python3 -m appwatch run-day --workdir demo-state
  python3 -m appwatch fix <finding-id> [--fix NAME] [--confirm TOKEN] --workdir demo-state
  python3 -m appwatch ack <finding-id> --workdir demo-state
  python3 -m appwatch undo <log-entry-id> --workdir demo-state
  python3 -m appwatch log --workdir demo-state
  python3 -m appwatch export-html --workdir demo-state --out-dir sample-reports/watchdog
"""
import json
import sys
from pathlib import Path

from . import changelog, fixes, web
from .daily import NoMoreDays, run_next_check
from .i18n import SUPPORTED, Translator
from .tenant import StateError, check_dir_name
from .watchdog import evaluate_workdir, load_watchdog_catalogue

DEFAULT_WORKDIR = "demo-state"


def _score_text(ev, lang) -> str:
    t = Translator(lang)
    wd, ai = load_watchdog_catalogue()
    c = web.Ctx(lang, wd, ai, "cli", None, ev)
    s = ev.score
    out = [t("wd_cli_score", score=s.score, band=t("wd_band_" + s.band)), ""]
    if s.band_capped:
        out.insert(1, t("wd_band_capped"))
    for r in s.reasons + s.more_reasons:
        out.append(f"  -{r.deduction:<3} {web.reason_line(c, r)}")
        for f in r.findings:
            acts = ", ".join(f.actions)
            out.append(f"         {f.id}  {web.finding_line(c, f)}  [{acts}]")
    for r in s.not_checked:
        out.append(f"  ?    {c.tx(wd['checks'][r.check]['title'])}: {t(r.note)}")
    for f in s.acknowledged:
        out.append(f"  ok   {f.id}  {web.finding_line(c, f)} ({t('wd_tag_acknowledged')})")
    return "\n".join(out) + "\n"


def cmd_init_demo(args) -> int:
    from .server import prepare_demo
    prepare_demo(args.workdir, args.scenario, reset=args.reset)
    print(Translator(args.lang)("wd_cli_ready", path=args.workdir))
    return 0


def cmd_score(args) -> int:
    ev = evaluate_workdir(args.workdir)
    if args.json:
        s = ev.score
        print(json.dumps({"score": s.score, "band": s.band, "exampleWeights": True,
                          "reasons": [{"check": r.check, "deduction": r.deduction,
                                       "findings": [f.id for f in r.findings]}
                                      for r in s.reasons + s.more_reasons],
                          "notChecked": [r.check for r in s.not_checked]}, indent=2))
    else:
        sys.stdout.write(_score_text(ev, args.lang))
    return 0


def cmd_run_day(args) -> int:
    t = Translator(args.lang)
    try:
        r = run_next_check(args.workdir)
    except NoMoreDays:
        print(t("wd_no_more_days"))
        return 1
    print(t("wd_cli_run", date=r["date"], score=r["score"], new=len(r["new"])))
    if r["skippedDays"]:
        print("  " + t.plural("wd_gap_note", len(r["skippedDays"]), days=", ".join(r["skippedDays"])))
    if r["beyondFreeLogWindow"]:
        print("  " + t("wd_gap_beyond_7"))
    return 0


def cmd_fix(args) -> int:
    t = Translator(args.lang)
    wd, _ = load_watchdog_catalogue()
    ev = evaluate_workdir(args.workdir)
    try:
        entry = fixes.apply_fix(args.workdir, ev, args.finding, args.fix, confirm=args.confirm)
    except fixes.ConfirmationRequired as err:
        p = fixes.plan(args.workdir, ev, args.finding, args.fix)
        meta = wd["fixes"][p["fix"]]
        print(t("wd_staff_title") + ":")
        for line in meta["staff"][args.lang]:
            print(f"  - {line}")
        if meta.get("warning"):
            print("  ! " + meta["warning"][args.lang])
        print(t("wd_cli_confirm_needed", token=err.info["token"]))
        return 2
    except fixes.GuidedOnly as err:
        g = err.info["guide"]
        title = wd["guides"][g]["title"][args.lang] if g in wd["guides"] else g
        print(t("wd_cli_guided", title=title))
        return 2
    except fixes.FixError as err:
        key = err.info.get("reason") or f"wd_err_{err.code}"
        print(t(key) if key in t.strings else err.code, file=sys.stderr)
        return 1
    print(t("wd_flash_done", what=f"{entry['fix']} ({entry['id']})"))
    return 0


def cmd_ack(args) -> int:
    ev = evaluate_workdir(args.workdir)
    entry = fixes.acknowledge(args.workdir, ev, args.finding)
    print(Translator(args.lang)("wd_flash_done", what=f"acknowledge ({entry['id']})"))
    return 0


def cmd_undo(args) -> int:
    t = Translator(args.lang)
    try:
        entry = fixes.undo(args.workdir, args.entry)
    except fixes.FixError as err:
        key = err.info.get("reason") or f"wd_err_{err.code}"
        print(t(key) if key in t.strings else err.code, file=sys.stderr)
        return 1
    print(t("wd_flash_done", what=t("wd_log_undo", id=args.entry) + f" ({entry['id']})"))
    if entry.get("url_changed"):
        print(t("wd_flash_new_url", url=entry["new_url"]))
    return 0


def cmd_log(args) -> int:
    for e in changelog.read_log(args.workdir):
        print(json.dumps(e, ensure_ascii=False, sort_keys=True))
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    check_dir_name(Path(args.workdir))
    serve(args.workdir, args.scenario, args.port)
    return 0


def cmd_export_html(args) -> int:
    out = Path(args.out_dir)
    check_dir_name(out)
    out.mkdir(parents=True, exist_ok=True)
    wd, ai = load_watchdog_catalogue()
    ev = evaluate_workdir(args.workdir)
    for lang in SUPPORTED:
        c = web.Ctx(lang, wd, ai, "static-copy", Path(args.workdir), ev)
        c.static = True
        (out / f"score.{lang}.html").write_text(web.home(c), encoding="utf-8")
        print(Translator(lang)("cli_report_written", path=out / f"score.{lang}.html"))
    return 0


def add_commands(sub, lang_default="en"):
    def wdir(p):
        p.add_argument("--workdir", default=DEFAULT_WORKDIR, help="demo work folder")

    p = sub.add_parser("serve", help="open the clickable local web page (127.0.0.1 only)")
    wdir(p)
    p.add_argument("--scenario", default="ms-clinic")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("init-demo", help="make a demo work folder from a recorded scenario")
    wdir(p)
    p.add_argument("--scenario", default="ms-clinic")
    p.add_argument("--reset", action="store_true")
    p.set_defaults(func=cmd_init_demo)

    p = sub.add_parser("score", help="print the safety score and reasons")
    wdir(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("run-day", help="play the next recorded day and run the daily check")
    wdir(p)
    p.set_defaults(func=cmd_run_day)

    p = sub.add_parser("fix", help="apply a simulated fix (level 2 needs --confirm)")
    wdir(p)
    p.add_argument("finding")
    p.add_argument("--fix", help="which fix, if the finding offers more than one")
    p.add_argument("--confirm", help="confirmation token printed by the first run (level 2)")
    p.set_defaults(func=cmd_fix)

    p = sub.add_parser("ack", help="mark a finding as expected / reviewed (undoable)")
    wdir(p)
    p.add_argument("finding")
    p.set_defaults(func=cmd_ack)

    p = sub.add_parser("undo", help="undo a change from the log")
    wdir(p)
    p.add_argument("entry")
    p.set_defaults(func=cmd_undo)

    p = sub.add_parser("log", help="print the local change log (JSON lines)")
    wdir(p)
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("export-html", help="write static EN + LT copies of the score page")
    wdir(p)
    p.add_argument("--out-dir", required=True)
    p.set_defaults(func=cmd_export_html)


__all__ = ["add_commands", "StateError"]
