"""The daily watchdog run, simulated over the recorded days of a fixture timeline.

In the real tool a scheduler (cron, launchd or Windows Task Scheduler) would start one
check a day on the org's own computer. Here each call to run_next_check() plays the
next recorded day: the day's changes are applied to the simulated tenant, and if the
computer was "on" that day the check runs. Days when the computer was off still
change the tenant; the next check catches up and says how long the gap was.

Why the gap matters: on Entra ID Free (Business Basic/Standard) Microsoft keeps
sign-in and audit logs for 7 days
(https://learn.microsoft.com/en-us/entra/identity/monitoring-health/reference-reports-data-retention).
The prototype compares settings, so it still sees *what* changed after a long gap;
a real version that also reads audit logs to say *who* changed it would lose that
after 7 days. The prototype does not read audit logs at all yet.
"""
import json
import shutil
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from .tenant import StateError, apply_event, is_workdir, read_json, write_json

LOCAL_TZ = ZoneInfo("Europe/Vilnius")
RUNS = "runs.jsonl"
FREE_LOG_DAYS = 7


class NoMoreDays(StateError):
    pass


def read_runs(workdir) -> list:
    p = Path(workdir) / RUNS
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def timeline(workdir) -> dict:
    return read_json(Path(workdir) / "timeline.json")


def remaining_days(workdir) -> list:
    tl = timeline(workdir)
    return tl["days"][tl["next"]:]


def has_next_check(workdir) -> bool:
    return any(d.get("machineOn") for d in remaining_days(workdir))


def _check_time(day: str, hhmm: str) -> str:
    h, m = map(int, hhmm.split(":"))
    return datetime.combine(date.fromisoformat(day), time(h, m), LOCAL_TZ).isoformat()


def run_next_check(workdir) -> dict:
    """Play recorded days up to and including the next day the computer is on."""
    # Imported here to avoid a cycle (watchdog imports daily for the home page).
    from .watchdog import evaluate_workdir

    workdir = Path(workdir)
    if not is_workdir(workdir):
        raise StateError(f"{workdir}: not an appwatch work folder")
    tl = timeline(workdir)
    days = tl["days"]
    i = tl["next"]
    if not any(d.get("machineOn") for d in days[i:]):
        raise NoMoreDays("no more recorded days with a check")
    latest = workdir / "tenant" / "latest"
    skipped, happened = [], []
    while True:
        d = days[i]
        for e in d.get("events", []):
            apply_event(latest, e)
        happened.append({"date": d["date"], **d.get("whatHappened", {})})
        i += 1
        if d.get("machineOn"):
            break
        skipped.append(d["date"])
    meta = read_json(latest / "meta.json")
    meta["capturedAt"] = _check_time(d["date"], tl.get("checkTime", "09:00"))
    write_json(latest / "meta.json", meta)
    first = not (workdir / "tenant" / "baseline").is_dir()
    if first:
        shutil.copytree(latest, workdir / "tenant" / "baseline")
    write_json(workdir / "timeline.json", {**tl, "next": i})

    runs = read_runs(workdir)
    ev = evaluate_workdir(workdir)
    open_ids = [f.id for f in ev.open_findings]
    last_open = set(runs[-1]["open"]) if runs else set()
    gap = (date.fromisoformat(d["date"]) - date.fromisoformat(runs[-1]["date"])).days if runs else 0
    record = {
        "date": d["date"], "checkedAt": meta["capturedAt"], "first": first,
        "score": ev.score.score, "band": ev.score.band, "open": open_ids,
        "new": [x for x in open_ids if x not in last_open],
        "gone": sorted(last_open - set(open_ids)),
        "gapDays": gap, "skippedDays": skipped,
        "beyondFreeLogWindow": ev.latest.provider == "microsoft" and gap > FREE_LOG_DAYS,
        "demoOnlyWhatHappened": happened,
        "simulated": True,
    }
    with open(workdir / RUNS, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def run_until_demo_start(workdir) -> list:
    """Run checks until the scenario's demo day (set in days.json)."""
    target = timeline(workdir).get("demoStartsAfter")
    out = []
    while has_next_check(workdir):
        out.append(run_next_check(workdir))
        if out[-1]["date"] == target or target is None:
            break
    return out
