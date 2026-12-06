"""Command line interface.

  python -m appwatch compare --store fixtures/clinic-week --lang en --html reports/report.en.html
  python -m appwatch compare --store fixtures/clinic-week --out-dir reports/
  python -m appwatch list --store fixtures/clinic-week
  python -m appwatch check-catalogue
"""
import argparse
import sys
from pathlib import Path

from .cli_watchdog import add_commands as add_watchdog_commands
from .fixes import FixError
from .tenant import StateError
from .catalogue import CATALOGUE_DIR, CatalogueError, load_catalogue, validate
from .diff import compare
from .i18n import SUPPORTED, Translator
from .render_html import render_html
from .render_text import render_text, to_json
from .report import build_report, fmt_time
from .snapshot import SnapshotError, find_snapshots, latest_pair, load_snapshot

FORBIDDEN_OUTPUT_DIRS = {"dist", "build", "out", "target", "coverage", ".cache"}

EXIT_OK, EXIT_ERROR, EXIT_RISKY = 0, 1, 3


def _check_output_path(path: Path):
    bad = FORBIDDEN_OUTPUT_DIRS.intersection(path.resolve().parts)
    if bad:
        raise SystemExit(f"Refusing to write into a folder named {sorted(bad)[0]!r}: "
                         "on this machine such folders can be wiped. Use reports/ instead.")


def _write(path: Path, text: str):
    _check_output_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def cmd_compare(args) -> int:
    t = Translator(args.lang)
    catalogue = load_catalogue(Path(args.catalogue))
    if args.previous and args.latest:
        prev_dir, latest_dir = Path(args.previous), Path(args.latest)
    elif args.store:
        pair, snaps = latest_pair(args.store)
        if pair is None:
            print(t("cli_need_two", store=args.store, count=len(snaps)), file=sys.stderr)
            return EXIT_ERROR
        prev_dir, latest_dir = pair
    else:
        print("Give --store, or both --previous and --latest.", file=sys.stderr)
        return EXIT_ERROR
    prev, latest = load_snapshot(prev_dir), load_snapshot(latest_dir)
    rep = build_report(compare(prev, latest), catalogue)

    if not args.quiet:
        print(t("cli_comparing", latest=latest_dir.name, previous=prev_dir.name), file=sys.stderr)
        sys.stdout.write(render_text(rep, args.lang))
    if args.html:
        _write(Path(args.html), render_html(rep, args.lang))
        print(t("cli_report_written", path=args.html), file=sys.stderr)
    if args.out_dir:
        out = Path(args.out_dir)
        for lang in SUPPORTED:
            other = "lt" if lang == "en" else "en"
            p = out / f"report.{lang}.html"
            _write(p, render_html(rep, lang, alt_lang_href=f"report.{other}.html"))
            print(Translator(lang)("cli_report_written", path=p), file=sys.stderr)
    if args.json:
        _write(Path(args.json), to_json(rep))
    if args.fail_on_risky and rep.assessment.findings:
        return EXIT_RISKY
    return EXIT_OK


def cmd_list(args) -> int:
    for d in find_snapshots(args.store):
        s = load_snapshot(d)
        flag = " (synthetic)" if s.synthetic else ""
        print(f"{fmt_time(s.captured_at)}  {d.name}  apps-with-access={len(s.apps_with_access())}{flag}")
    return EXIT_OK


def cmd_check_catalogue(args) -> int:
    t = Translator(args.lang)
    try:
        cat = load_catalogue(Path(args.catalogue))
    except CatalogueError as err:
        print(t("cli_catalogue_errors", count=len(err.errors)))
        for e in err.errors:
            print(f"  - {e}")
        return EXIT_ERROR
    print(t("cli_catalogue_ok", perms=len(cat.permissions), apps=len(cat.apps),
            checks=len(cat.consent_checks)))
    return EXIT_OK


def build_parser():
    p = argparse.ArgumentParser(prog="appwatch", description=(
        "Safety score and watchdog for small organisations on Microsoft 365 or Google "
        "Workspace (prototype; works on recorded, made-up data only)."))
    p.add_argument("--lang", choices=SUPPORTED, default="en", help="language for output (en or lt)")
    p.add_argument("--catalogue", default=str(CATALOGUE_DIR), help="catalogue folder")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("compare", help="compare the latest snapshot with the previous one")
    c.add_argument("--store", help="folder with snapshots/ (latest two are compared)")
    c.add_argument("--previous", help="explicit previous snapshot folder")
    c.add_argument("--latest", help="explicit latest snapshot folder")
    c.add_argument("--html", help="write an HTML report in --lang to this file")
    c.add_argument("--out-dir", help="write report.en.html and report.lt.html into this folder")
    c.add_argument("--json", help="write machine-readable results to this file")
    c.add_argument("--quiet", action="store_true", help="no terminal report")
    c.add_argument("--fail-on-risky", action="store_true",
                   help=f"exit with code {EXIT_RISKY} if there are new or widened risky grants")
    c.set_defaults(func=cmd_compare)

    ls = sub.add_parser("list", help="list snapshots in a store")
    ls.add_argument("--store", required=True)
    ls.set_defaults(func=cmd_list)

    cc = sub.add_parser("check-catalogue", help="validate the catalogue files")
    cc.set_defaults(func=cmd_check_catalogue)

    add_watchdog_commands(sub)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (SnapshotError, CatalogueError, StateError, FixError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return EXIT_ERROR
