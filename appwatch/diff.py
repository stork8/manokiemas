"""Compare the latest snapshot with the previous one (whenever that was)."""
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from .snapshot import Access, Snapshot

LOCAL_TZ = ZoneInfo("Europe/Vilnius")
LOG_RETENTION_DAYS_FREE = 7  # Entra ID Free audit-log retention (see README for source)

# Change types
NEW_APP = "new_app"                  # app not present before; each permission listed
ADDED_PERMISSION = "added_permission"
WIDENED_CONSENT = "widened_consent"  # per-user consent became AllPrincipals
MORE_USERS = "more_users"            # more people consented
FEWER_USERS = "fewer_users"
REMOVED_PERMISSION = "removed_permission"
REMOVED_APP = "removed_app"

ADDITIVE = (NEW_APP, ADDED_PERMISSION, WIDENED_CONSENT, MORE_USERS)


@dataclass(frozen=True)
class Gap:
    previous: datetime
    latest: datetime

    @property
    def days(self) -> int:
        """Calendar days between the two snapshots, counted in Europe/Vilnius."""
        return (self.latest.astimezone(LOCAL_TZ).date()
                - self.previous.astimezone(LOCAL_TZ).date()).days

    @property
    def hours(self) -> float:
        return (self.latest - self.previous).total_seconds() / 3600

    @property
    def exceeds_free_log_window(self) -> bool:
        return self.days > LOG_RETENTION_DAYS_FREE


@dataclass(frozen=True)
class Change:
    type: str
    app_id: str
    permission: str | None = None
    kind: str | None = None
    before: Access | None = None
    after: Access | None = None

    @property
    def additive(self):
        return self.type in ADDITIVE


@dataclass
class DiffResult:
    previous: Snapshot
    latest: Snapshot
    gap: Gap
    changes: list = field(default_factory=list)

    @property
    def additive(self):
        return [c for c in self.changes if c.additive]

    @property
    def other(self):
        return [c for c in self.changes if not c.additive]

    @property
    def new_app_ids(self):
        return {c.app_id for c in self.changes if c.type == NEW_APP}


def compare(previous: Snapshot, latest: Snapshot) -> DiffResult:
    if latest.captured_at < previous.captured_at:
        raise ValueError("latest snapshot is older than previous snapshot")
    gap = Gap(previous.captured_at, latest.captured_at)
    prev_apps = set(previous.apps_with_access())
    changes = []

    for key in sorted(latest.access):
        acc = latest.access[key]
        old = previous.access.get(key)
        if acc.app_id not in prev_apps:
            changes.append(Change(NEW_APP, acc.app_id, acc.permission, acc.kind, None, acc))
        elif old is None:
            changes.append(Change(ADDED_PERMISSION, acc.app_id, acc.permission, acc.kind, None, acc))
        elif acc.kind == "delegated":
            if acc.all_users and not old.all_users:
                changes.append(Change(WIDENED_CONSENT, acc.app_id, acc.permission, acc.kind, old, acc))
            elif not acc.all_users and not old.all_users:
                if acc.principals - old.principals:
                    changes.append(Change(MORE_USERS, acc.app_id, acc.permission, acc.kind, old, acc))
                elif old.principals - acc.principals:
                    changes.append(Change(FEWER_USERS, acc.app_id, acc.permission, acc.kind, old, acc))
            elif old.all_users and not acc.all_users:
                changes.append(Change(FEWER_USERS, acc.app_id, acc.permission, acc.kind, old, acc))

    latest_apps = set(latest.apps_with_access())
    for key in sorted(previous.access):
        if key in latest.access:
            continue
        old = previous.access[key]
        if old.app_id in latest_apps:
            changes.append(Change(REMOVED_PERMISSION, old.app_id, old.permission, old.kind, old, None))
    for app_id in sorted(prev_apps - latest_apps):
        changes.append(Change(REMOVED_APP, app_id))
    return DiffResult(previous, latest, gap, changes)
