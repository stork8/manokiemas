"""Local, append-only change log (JSON Lines) kept in the work folder.

Every simulated change, every undo and every "mark as expected" is written here with
the state before and after, so a person (or the next volunteer) can see what was done.
Nothing is sent anywhere.
"""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOG_NAME = "changes.jsonl"
LOCAL_TZ = ZoneInfo("Europe/Vilnius")


def now_local() -> datetime:
    return datetime.now(LOCAL_TZ).replace(microsecond=0)


def log_path(workdir) -> Path:
    return Path(workdir) / LOG_NAME


def read_log(workdir) -> list:
    p = log_path(workdir)
    if not p.is_file():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def append(workdir, entry: dict, clock=now_local) -> dict:
    entries = read_log(workdir)
    entry = {"id": f"c{len(entries) + 1:04d}", "time": clock().isoformat(), **entry}
    with open(log_path(workdir), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def undone_ids(entries) -> set:
    return {e["undoes"] for e in entries if e.get("action") == "undo" and e.get("undoes")}


def find(entries, entry_id):
    for e in entries:
        if e["id"] == entry_id:
            return e
    return None


def acknowledged_ids(entries) -> set:
    undone = undone_ids(entries)
    return {e["finding"] for e in entries
            if e.get("action") == "acknowledge" and e["id"] not in undone}
