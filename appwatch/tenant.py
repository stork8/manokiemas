"""Tenant state for the watchdog: one folder of recorded JSON per check.

Microsoft 365 state folders hold the app snapshot files read by snapshot.py plus:

  directoryRoles.json                 GET /directoryRoles?$expand=members
  securityDefaults.json               GET /policies/identitySecurityDefaultsEnforcementPolicy
  conditionalAccessPolicies.json      GET /identity/conditionalAccess/policies
  messageRules.json                   our wrapper: inbox messageRules per mailbox
  mailboxForwarding.json              Get-Mailbox fields (Exchange Online PowerShell)
  sharedItems.json                    our wrapper: driveItem permissions per item
  serviceAnnouncementMessages.json    GET /admin/serviceAnnouncement/messages
  deletedItems.json                   GET /directory/deletedItems/microsoft.graph.servicePrincipal
  auditConfig.json                    Get-AdminAuditLogConfig (Exchange Online PowerShell, not Graph)

Google Workspace state folders hold users.json, tokens.json, gmailForwarding.json,
driveFiles.json and announcements.json (see fixtures/make_google_fixtures.py).

Every extra file is optional. A missing file makes its check say "not checked", never
"fine". The watchdog never talks to Microsoft or Google: in this prototype the tenant
is a folder of JSON, changed only by the recorded timeline and by simulated fixes.
"""
import copy
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from .snapshot import Snapshot, load_snapshot

EXTRA_FILES = (
    "authorizationPolicy.json", "directoryRoles.json", "securityDefaults.json",
    "conditionalAccessPolicies.json", "messageRules.json", "mailboxForwarding.json",
    "sharedItems.json", "serviceAnnouncementMessages.json", "deletedItems.json", "auditConfig.json",
    # Google Workspace
    "users.json", "tokens.json", "gmailForwarding.json", "driveFiles.json", "announcements.json",
)
PROVIDERS = ("microsoft", "google")

FORBIDDEN_DIR_NAMES = {"dist", "build", "out", "target", "coverage", ".cache"}


class StateError(ValueError):
    pass


def read_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


@dataclass
class TenantState:
    path: Path
    meta: dict
    snapshot: Snapshot | None   # Microsoft app snapshot; None for Google
    files: dict                 # file name -> parsed JSON (only files that exist)

    @property
    def provider(self):
        return self.meta.get("provider", "microsoft")

    @property
    def accepted_domains(self):
        doms = self.meta.get("acceptedDomains") or [self.meta.get("primaryDomain", "")]
        return {d.lower() for d in doms if d}

    def get(self, name):
        return self.files.get(name)


def load_state(path) -> TenantState:
    path = Path(path)
    if not path.is_dir():
        raise StateError(f"{path}: not a folder")
    meta = read_json(path / "meta.json")
    provider = meta.get("provider", "microsoft")
    if provider not in PROVIDERS:
        raise StateError(f"{path}: unknown provider {provider!r}")
    snap = load_snapshot(path) if provider == "microsoft" else None
    files = {n: read_json(path / n) for n in EXTRA_FILES if (path / n).is_file()}
    return TenantState(path, meta, snap, files)


def check_dir_name(path: Path):
    bad = FORBIDDEN_DIR_NAMES.intersection(Path(path).resolve().parts)
    if bad:
        raise StateError(f"Refusing to use a folder named {sorted(bad)[0]!r}: on this machine "
                         "such folders can be wiped. Use demo-state/ instead.")


# ---- timeline events: small, generic edits to the JSON files -------------------------

def _step(node, key, create=False):
    if isinstance(key, dict):
        for item in node:
            if all(item.get(k) == v for k, v in key.items()):
                return item
        raise StateError(f"no list item matches {key}")
    if isinstance(key, int):
        return node[key]
    if create and key not in node:
        node[key] = {}
    return node[key]


def apply_event(state_dir, event):
    """Apply one recorded change ("append" or "set") to a state folder."""
    path = Path(state_dir) / event["file"]
    doc = read_json(path)
    *parents, last = event["path"]
    node = doc
    for key in parents:
        node = _step(node, key)
    if event["op"] == "append":
        _step(node, last).append(copy.deepcopy(event["value"]))
    elif event["op"] == "set":
        node[last] = copy.deepcopy(event["value"])
    else:
        raise StateError(f"unknown event op {event['op']!r}")
    write_json(path, doc)


# ---- the work folder ------------------------------------------------------------------

def read_timeline(fixture):
    fixture = Path(fixture)
    tl = read_json(fixture / "days.json")
    meta = read_json(fixture / "start" / "meta.json")
    if tl.get("synthetic") is not True or meta.get("synthetic") is not True:
        raise StateError(f"{fixture}: only synthetic fixtures may be used in this prototype "
                         "(days.json and start/meta.json must say synthetic: true)")
    return tl


def init_workdir(fixture, workdir, reset=False) -> Path:
    """Copy a recorded scenario into a working folder. Nothing runs yet.

    Layout:
      WORKDIR          marker, so --reset never deletes a folder we did not make
      timeline.json    the recorded days and which day comes next
      tenant/latest/   the simulated tenant. Recorded changes are applied to it when a
                       daily check runs (changes on days the computer was off are
                       applied at the next check); simulated fixes change it at once.
      tenant/baseline/ copy of the tenant at the first check ("new" means "not there
                       when you started watching")
      changes.jsonl    every simulated change, undo and "mark as expected"
      runs.jsonl       one line per daily check
    """
    fixture, workdir = Path(fixture), Path(workdir)
    check_dir_name(workdir)
    if not (fixture / "start").is_dir():
        raise StateError(f"{fixture}: missing start/ folder")
    tl = read_timeline(fixture)
    if workdir.exists():
        if not reset:
            raise StateError(f"{workdir} already exists; pass --reset to start again")
        if not (workdir / "WORKDIR").is_file():
            raise StateError(f"{workdir} exists but was not made by appwatch; not deleting it")
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    shutil.copytree(fixture / "start", workdir / "tenant" / "latest")
    write_json(workdir / "timeline.json", {**tl, "fixture": str(fixture), "next": 0})
    (workdir / "WORKDIR").write_text(
        f"Made by appwatch from {fixture}. Simulated tenant; safe to delete.\n", encoding="utf-8")
    return workdir


def is_workdir(workdir) -> bool:
    return (Path(workdir) / "WORKDIR").is_file()


def workdir_states(workdir):
    """(baseline, latest) as seen by the watchdog's first and latest check."""
    workdir = Path(workdir)
    if not is_workdir(workdir):
        raise StateError(f"{workdir}: not an appwatch work folder (run init-demo first)")
    if not (workdir / "tenant" / "baseline").is_dir():
        raise StateError(f"{workdir}: no check has run yet")
    return load_state(workdir / "tenant" / "baseline"), load_state(workdir / "tenant" / "latest")
