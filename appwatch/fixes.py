"""Simulated fixes, in three levels, with saved before-state, undo and a local log.

  Level 1  one click, with undo, low staff impact:
             disable_app_signin, disable_inbox_rule            (Microsoft 365)
             disable_gmail_forwarding                          (Google Workspace)
  Level 2  a "what changes for your staff" screen and a second confirmation:
             remove_public_share, enable_security_defaults, block_user_consent,
             delete_app, remove_admin_role                     (Microsoft 365)
             remove_drive_anyone, remove_google_admin,
             revoke_google_token (cannot be undone)            (Google Workspace)
  Level 3  guided steps with a link to the admin page; never automatic.

Also: "acknowledge" (mark a finding as expected; local only, undoable) and
"simulate_manual_step" (DEMO ONLY: pretend the person followed a level-3 guide in
the admin console, so the next screen shows the result; logged as such).

PROTOTYPE: every fix edits the JSON files of the simulated tenant (work folder,
tenant/latest/). No Microsoft or Google API is called; no real tenant is touched.
Each log entry records the request a real version would send (method, path, body,
scope) so a reviewer can check it against the vendor's documentation.

Safety rules enforced here (and tested):
  * the before-state is written to the log before anything changes;
  * level 2 needs a confirmation token tied to the exact state shown on the
    confirmation screen; a stale or made-up token does not apply;
  * level 3 is never automatic;
  * undo refuses if the setting changed since the fix ("drift"), and runs once only.
"""
import copy
import hashlib
import json
from pathlib import Path

from . import changelog
from .score import ACKNOWLEDGEABLE
from .tenant import read_json, write_json

USER_CONSENT_PREFIX = "managepermissiongrantsforself."
GOOGLE_DIR = "https://admin.googleapis.com/admin/directory/v1"


class FixError(Exception):
    code = "fix_error"

    def __init__(self, message="", **info):
        super().__init__(message or self.code)
        self.info = info


class NoSuchFinding(FixError):
    code = "no_such_finding"


class NotFixable(FixError):
    code = "not_fixable"


class GuidedOnly(FixError):
    code = "guided_only"


class ConfirmationRequired(FixError):
    code = "confirmation_required"


class Blocked(FixError):
    code = "blocked"


class NoSuchEntry(FixError):
    code = "no_such_entry"


class NotUndoable(FixError):
    code = "not_undoable"


class AlreadyUndone(FixError):
    code = "already_undone"


class Drifted(FixError):
    code = "drifted"


def _match(items, **kv):
    for it in items:
        if all(it.get(k) == v for k, v in kv.items()):
            return it
    raise Drifted("not found", where=kv)


class Handler:
    """One kind of fix. read() and write() work on the simulated tenant folder."""
    level = 1
    undoable = True
    files = ()

    def read(self, d: Path, data):
        raise NotImplementedError

    def write(self, d: Path, data, value):
        raise NotImplementedError

    def target(self, before):
        raise NotImplementedError

    def request(self, data, value, undo=False):
        raise NotImplementedError

    def blocked(self, d: Path, data):
        return None

    def undo_value(self, before, data, entries):
        """Value that undo writes back. Usually exactly the before-state."""
        return copy.deepcopy(before), {}


def _doc(d, name):
    return read_json(Path(d) / name)


class DisableAppSignIn(Handler):
    files = ("servicePrincipals.json",)

    def read(self, d, data):
        return {"accountEnabled": _match(_doc(d, self.files[0])["value"], id=data["sp_id"])
                .get("accountEnabled")}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        _match(doc["value"], id=data["sp_id"])["accountEnabled"] = value["accountEnabled"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"accountEnabled": False}

    def request(self, data, value, undo=False):
        return {"method": "PATCH", "path": f"/servicePrincipals/{data['sp_id']}",
                "body": value, "scope": "Application.ReadWrite.All"}


class DisableInboxRule(Handler):
    files = ("messageRules.json",)

    def _rule(self, doc, data):
        box = _match(doc["value"], userId=data["user_id"])
        return _match(box.get("rules", []), id=data["rule_id"])

    def read(self, d, data):
        return {"isEnabled": self._rule(_doc(d, self.files[0]), data).get("isEnabled")}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        self._rule(doc, data)["isEnabled"] = value["isEnabled"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"isEnabled": False}

    def request(self, data, value, undo=False):
        return {"method": "PATCH",
                "path": f"/users/{data['user_id']}/mailFolders/inbox/messageRules/{data['rule_id']}",
                "body": value, "scope": "MailboxSettings.ReadWrite"}


class _PermissionList(Handler):
    """Shared logic: a permission object that is present (dict) or removed (None)."""
    level = 2
    list_file = ""

    def _perms(self, doc, data):
        raise NotImplementedError

    def read(self, d, data):
        doc = _doc(d, self.list_file)
        for p in self._perms(doc, data):
            if p.get("id") == data["permission_id"]:
                return {"permission": p}
        return {"permission": None}

    def write(self, d, data, value):
        doc = _doc(d, self.list_file)
        perms = self._perms(doc, data)
        keep = [p for p in perms if p.get("id") != data["permission_id"]]
        if value["permission"] is not None:
            keep.insert(0, value["permission"])
        perms[:] = keep
        write_json(Path(d) / self.list_file, doc)

    def target(self, before):
        return {"permission": None}


class RemovePublicShare(_PermissionList):
    list_file = "sharedItems.json"
    files = (list_file,)

    def _perms(self, doc, data):
        item = _match(doc["value"], driveId=data["drive_id"], itemId=data["item_id"])
        return item.setdefault("permissions", [])

    def request(self, data, value, undo=False):
        base = f"/drives/{data['drive_id']}/items/{data['item_id']}"
        if undo:
            return {"method": "POST", "path": f"{base}/createLink",
                    "body": {"type": data.get("link_type", "view"), "scope": "anonymous"},
                    "scope": "Files.ReadWrite.All"}
        return {"method": "DELETE", "path": f"{base}/permissions/{data['permission_id']}",
                "body": None, "scope": "Files.ReadWrite.All"}

    def undo_value(self, before, data, entries):
        # A deleted sharing link cannot come back with the same URL. Undo makes a NEW
        # anyone-with-the-link permission; people holding the old link stay locked out.
        n = sum(1 for x in entries if x.get("action") == "undo"
                and x.get("fix") == "remove_public_share") + 1
        old = before["permission"]
        new_url = f"{old['link']['webUrl']}-NEWLINK{n}"
        new = {**old, "id": f"{old['id']}-new{n}", "link": {**old["link"], "webUrl": new_url}}
        return {"permission": new}, {"url_changed": True, "old_url": old["link"]["webUrl"],
                                     "new_url": new_url}

    def write(self, d, data, value):
        # After an undo the permission has a new id; remove it by the new id next time.
        super().write(d, data, value)


class RemoveDriveAnyone(_PermissionList):
    list_file = "driveFiles.json"
    files = (list_file,)

    def _perms(self, doc, data):
        return _match(doc["value"], id=data["file_id"]).setdefault("permissions", [])

    def request(self, data, value, undo=False):
        base = f"https://www.googleapis.com/drive/v3/files/{data['file_id']}/permissions"
        if undo:
            return {"method": "POST", "path": base,
                    "body": {"type": "anyone", "role": value["permission"]["role"]},
                    "scope": "https://www.googleapis.com/auth/drive"}
        return {"method": "DELETE", "path": f"{base}/{data['permission_id']}", "body": None,
                "scope": "https://www.googleapis.com/auth/drive"}


class EnableSecurityDefaults(Handler):
    level = 2
    files = ("securityDefaults.json",)

    def read(self, d, data):
        return {"isEnabled": _doc(d, self.files[0]).get("isEnabled")}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        doc["isEnabled"] = value["isEnabled"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"isEnabled": True}

    def blocked(self, d, data):
        p = Path(d) / "conditionalAccessPolicies.json"
        if p.is_file() and read_json(p).get("value"):
            return "wd_blocked_ca"
        return None

    def request(self, data, value, undo=False):
        return {"method": "PATCH", "path": "/policies/identitySecurityDefaultsEnforcementPolicy",
                "body": value, "scope": "Policy.Read.All + Policy.ReadWrite.ConditionalAccess"}


class BlockUserConsent(Handler):
    level = 2
    files = ("authorizationPolicy.json",)

    def read(self, d, data):
        dur = _doc(d, self.files[0]).get("defaultUserRolePermissions") or {}
        return {"permissionGrantPoliciesAssigned": list(dur.get("permissionGrantPoliciesAssigned") or [])}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        doc.setdefault("defaultUserRolePermissions", {})["permissionGrantPoliciesAssigned"] = \
            value["permissionGrantPoliciesAssigned"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"permissionGrantPoliciesAssigned": [
            p for p in before["permissionGrantPoliciesAssigned"]
            if not p.lower().startswith(USER_CONSENT_PREFIX)]}

    def request(self, data, value, undo=False):
        return {"method": "PATCH", "path": "/policies/authorizationPolicy",
                "body": {"defaultUserRolePermissions": value},
                "scope": "Policy.ReadWrite.Authorization"}


class DeleteApp(Handler):
    """Delete the app's service principal. Microsoft keeps it in a recycle bin for 30 days.

    The simulation moves the service principal, its delegated grants and its app-role
    assignments into deletedItems.json, and undo moves them back. Whether a real restore
    brings back the consent grants is [unverified].
    """
    level = 2
    files = ("servicePrincipals.json", "oauth2PermissionGrants.json", "appRoleAssignedTo.json",
             "deletedItems.json")

    def read(self, d, data):
        present = any(s["id"] == data["sp_id"] for s in _doc(d, self.files[0])["value"])
        return {"present": present}

    def write(self, d, data, value):
        d = Path(d)
        sps, grants, assigns, deleted = (_doc(d, n) for n in self.files)
        sp_id = data["sp_id"]
        if value["present"] is False:
            sp = _match(sps["value"], id=sp_id)
            mine_g = [g for g in grants["value"] if g.get("clientId") == sp_id]
            mine_a = [a for a in assigns["value"] if a.get("principalId") == sp_id]
            sps["value"].remove(sp)
            grants["value"] = [g for g in grants["value"] if g not in mine_g]
            assigns["value"] = [a for a in assigns["value"] if a not in mine_a]
            deleted["value"].append({**sp, "deletedDateTime": "simulated",
                                     "_simulatedGrants": mine_g, "_simulatedAssignments": mine_a})
        else:
            rec = _match(deleted["value"], id=sp_id)
            deleted["value"].remove(rec)
            g, a = rec.pop("_simulatedGrants", []), rec.pop("_simulatedAssignments", [])
            rec.pop("deletedDateTime", None)
            sps["value"].append(rec)
            grants["value"] += g
            assigns["value"] += a
        for name, doc in zip(self.files, (sps, grants, assigns, deleted)):
            write_json(d / name, doc)

    def target(self, before):
        return {"present": False}

    def request(self, data, value, undo=False):
        if undo:
            return {"method": "POST", "path": f"/directory/deletedItems/{data['sp_id']}/restore",
                    "body": None, "scope": "Application.ReadWrite.All"}
        return {"method": "DELETE", "path": f"/servicePrincipals/{data['sp_id']}", "body": None,
                "scope": "Application.ReadWrite.All"}


class RemoveAdminRole(Handler):
    level = 2
    files = ("directoryRoles.json",)

    def _role(self, doc, data):
        return _match(doc["value"], roleTemplateId=data["role_template_id"])

    def read(self, d, data):
        role = self._role(_doc(d, self.files[0]), data)
        for m in role.get("members", []):
            if m.get("id") == data["user_id"]:
                return {"member": m}
        return {"member": None}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        role = self._role(doc, data)
        role["members"] = [m for m in role.get("members", []) if m.get("id") != data["user_id"]]
        if value["member"] is not None:
            role["members"].append(value["member"])
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"member": None}

    def request(self, data, value, undo=False):
        # Note the /$ref: without it, Graph may delete the user object itself
        # (https://learn.microsoft.com/en-us/graph/api/directoryrole-delete-member).
        role = f"/directoryRoles(roleTemplateId='{data['role_template_id']}')/members"
        if undo:
            return {"method": "POST", "path": f"{role}/$ref",
                    "body": {"@odata.id": f"https://graph.microsoft.com/v1.0/directoryObjects/{data['user_id']}"},
                    "scope": "RoleManagement.ReadWrite.Directory"}
        return {"method": "DELETE", "path": f"{role}/{data['user_id']}/$ref", "body": None,
                "scope": "RoleManagement.ReadWrite.Directory"}


class RevokeGoogleToken(Handler):
    level = 2
    undoable = False   # the person has to connect the app again themselves
    files = ("tokens.json",)

    def _row(self, doc, data):
        return _match(doc["value"], userKey=data["user_key"])

    def read(self, d, data):
        for t in self._row(_doc(d, self.files[0]), data).get("items", []):
            if t.get("clientId") == data["client_id"]:
                return {"token": t}
        return {"token": None}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        row = self._row(doc, data)
        row["items"] = [t for t in row.get("items", []) if t.get("clientId") != data["client_id"]]
        if value["token"] is not None:
            row["items"].append(value["token"])
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"token": None}

    def request(self, data, value, undo=False):
        return {"method": "DELETE",
                "path": f"{GOOGLE_DIR}/users/{data['user_key']}/tokens/{data['client_id']}",
                "body": None, "scope": "https://www.googleapis.com/auth/admin.directory.user.security"}


class DisableGmailForwarding(Handler):
    level = 2   # decision.md section 5: only app sign-in and inbox rules are level 1
    files = ("gmailForwarding.json",)

    def read(self, d, data):
        row = _match(_doc(d, self.files[0])["value"], user=data["mailbox"])
        return {"autoForwarding": row.get("autoForwarding")}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        _match(doc["value"], user=data["mailbox"])["autoForwarding"] = value["autoForwarding"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"autoForwarding": {**(before["autoForwarding"] or {}), "enabled": False}}

    def request(self, data, value, undo=False):
        return {"method": "PUT",
                "path": f"https://gmail.googleapis.com/gmail/v1/users/{data['mailbox']}/settings/autoForwarding",
                "body": value["autoForwarding"],
                "scope": "https://www.googleapis.com/auth/gmail.settings.sharing"}


class RemoveGoogleAdmin(Handler):
    level = 2
    files = ("users.json",)

    def read(self, d, data):
        return {"isAdmin": _match(_doc(d, self.files[0])["users"], primaryEmail=data["user_key"])
                .get("isAdmin")}

    def write(self, d, data, value):
        doc = _doc(d, self.files[0])
        _match(doc["users"], primaryEmail=data["user_key"])["isAdmin"] = value["isAdmin"]
        write_json(Path(d) / self.files[0], doc)

    def target(self, before):
        return {"isAdmin": False}

    def request(self, data, value, undo=False):
        return {"method": "POST", "path": f"{GOOGLE_DIR}/users/{data['user_key']}/makeAdmin",
                "body": {"status": value["isAdmin"]},
                "scope": "https://www.googleapis.com/auth/admin.directory.user"}


HANDLERS = {
    "disable_app_signin": DisableAppSignIn(),
    "disable_inbox_rule": DisableInboxRule(),
    "disable_gmail_forwarding": DisableGmailForwarding(),
    "remove_public_share": RemovePublicShare(),
    "enable_security_defaults": EnableSecurityDefaults(),
    "block_user_consent": BlockUserConsent(),
    "delete_app": DeleteApp(),
    "remove_admin_role": RemoveAdminRole(),
    "remove_drive_anyone": RemoveDriveAnyone(),
    "remove_google_admin": RemoveGoogleAdmin(),
    "revoke_google_token": RevokeGoogleToken(),
}
LEVELS = {k: h.level for k, h in HANDLERS.items()}

# DEMO ONLY: what "following the guide in the admin console" would change.
MANUAL_STEPS = {
    "smtp_forwarding": ("mailboxForwarding.json", "value", "UserPrincipalName", "mailbox",
                        {"ForwardingSmtpAddress": None, "DeliverToMailboxAndForward": False}),
    "twosv_off": ("users.json", "users", "primaryEmail", "user", {"isEnforcedIn2Sv": True}),
    "twosv_turned_off": ("users.json", "users", "primaryEmail", "user", {"isEnforcedIn2Sv": True}),
    # a flat document: no list_key
    "audit_off": ("auditConfig.json", None, None, None, {"UnifiedAuditLogIngestionEnabled": True}),
}


def level_of(action) -> int | None:
    if not action:
        return None
    if action.startswith("guide:"):
        return 3
    return LEVELS.get(action)


def _latest(workdir) -> Path:
    return Path(workdir) / "tenant" / "latest"


def confirmation_token(finding_id, fix, before) -> str:
    """Tied to the finding and the exact before-state shown on the confirmation screen."""
    raw = json.dumps({"finding": finding_id, "fix": fix, "before": before}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _find(evaluation, finding_id):
    for f in evaluation.open_findings + evaluation.acknowledged:
        if f.id == finding_id:
            return f
    raise NoSuchFinding(finding_id)


def _pick(f, fix):
    if fix is None:
        fix = next((a for a in f.actions if a in HANDLERS), None) or f.action
    if fix not in f.actions:
        raise NotFixable(f"{fix} is not offered for this finding")
    return fix


def plan(workdir, evaluation, finding_id, fix=None) -> dict:
    """What would happen if this fix ran. Changes nothing."""
    f = _find(evaluation, finding_id)
    fix = _pick(f, fix)
    level = level_of(fix)
    out = {"finding": f, "level": level, "fix": fix}
    if fix in HANDLERS:
        h, d = HANDLERS[fix], _latest(workdir)
        before = h.read(d, f.data)
        after = h.target(before)
        out.update(before=before, after=after, request=h.request(f.data, after),
                   blocked=h.blocked(d, f.data), undoable=h.undoable)
        if level == 2:
            out["token"] = confirmation_token(f.id, fix, before)
    return out


def apply_fix(workdir, evaluation, finding_id, fix=None, confirm=None,
              clock=changelog.now_local, consent_step="not_shown") -> dict:
    """consent_step records how the pretend vendor sign-in was handled: "simulated" when the
    web page showed it, "not_shown" for the command line (which has no sign-in step)."""
    p = plan(workdir, evaluation, finding_id, fix)
    f, fix, level = p["finding"], p["fix"], p["level"]
    if level == 3:
        raise GuidedOnly(finding_id, guide=fix.split(":", 1)[1])
    if fix not in HANDLERS:
        raise NotFixable(finding_id)
    if p["blocked"]:
        raise Blocked(p["blocked"], reason=p["blocked"])
    if level == 2 and confirm != p["token"]:
        raise ConfirmationRequired(finding_id, token=p["token"])
    # Save the before-state in the log first, then change the simulated tenant.
    entry = changelog.append(workdir, {
        "action": "fix", "fix": fix, "level": level, "finding": f.id, "kind": f.kind,
        "data": f.data, "before": p["before"], "after": p["after"], "request": p["request"],
        "undoable": p["undoable"], "consentStep": consent_step, "simulated": True}, clock)
    h = HANDLERS[fix]
    h.write(_latest(workdir), f.data, p["after"])
    if h.read(_latest(workdir), f.data) != p["after"]:
        changelog.append(workdir, {"action": "failed", "of": entry["id"], "simulated": True}, clock)
        raise FixError("write did not take effect")
    return entry


def acknowledge(workdir, evaluation, finding_id, clock=changelog.now_local) -> dict:
    f = _find(evaluation, finding_id)
    if f.kind not in ACKNOWLEDGEABLE or "acknowledge" not in f.actions:
        raise NotFixable(finding_id)
    if f in evaluation.acknowledged:
        raise AlreadyUndone(finding_id)
    return changelog.append(workdir, {
        "action": "acknowledge", "finding": f.id, "kind": f.kind, "data": f.data,
        "before": {"acknowledged": False}, "after": {"acknowledged": True},
        "request": None, "simulated": True, "local_only": True}, clock)


def simulate_manual_step(workdir, evaluation, finding_id, clock=changelog.now_local) -> dict:
    """DEMO ONLY: pretend the person followed the guided steps in the admin console."""
    f = _find(evaluation, finding_id)
    if "simulate_manual_step" not in f.actions or f.kind not in MANUAL_STEPS:
        raise NotFixable(finding_id)
    name, list_key, match_key, data_key, changes = MANUAL_STEPS[f.kind]
    path = _latest(workdir) / name
    doc = read_json(path)
    row = doc if list_key is None else _match(doc[list_key], **{match_key: f.data[data_key]})
    before = {k: row.get(k) for k in changes}
    entry = changelog.append(workdir, {
        "action": "manual_step_simulated", "finding": f.id, "kind": f.kind, "data": f.data,
        "before": before, "after": changes, "request": None, "simulated": True,
        "note": "Demo only: stands in for a person doing the guided steps in the admin console."},
        clock)
    row.update(changes)
    write_json(path, doc)
    return entry


def undo(workdir, entry_id, clock=changelog.now_local) -> dict:
    entries = changelog.read_log(workdir)
    e = changelog.find(entries, entry_id)
    if e is None:
        raise NoSuchEntry(entry_id)
    if e["action"] not in ("fix", "acknowledge"):
        raise NotUndoable(entry_id, reason="wd_undo_not_tool")
    if entry_id in changelog.undone_ids(entries):
        raise AlreadyUndone(entry_id)
    if e["action"] == "acknowledge":
        return changelog.append(workdir, {
            "action": "undo", "undoes": entry_id, "finding": e["finding"], "kind": e["kind"],
            "before": e["after"], "after": e["before"], "request": None, "simulated": True,
            "local_only": True}, clock)
    h = HANDLERS[e["fix"]]
    if not h.undoable:
        raise NotUndoable(entry_id, reason=f"wd_undo_impossible_{e['fix']}")
    d, data = _latest(workdir), e["data"]
    current = h.read(d, data)
    if current != e["after"]:
        raise Drifted(entry_id, current=current, expected=e["after"])
    restore, extra = h.undo_value(e["before"], data, entries)
    entry = changelog.append(workdir, {
        "action": "undo", "undoes": entry_id, "fix": e["fix"], "level": e["level"],
        "finding": e["finding"], "kind": e["kind"], "data": data, "before": current,
        "after": restore, "request": h.request(data, restore, undo=True), "simulated": True,
        **extra}, clock)
    h.write(d, data, restore)
    return entry


def undoable_entries(entries) -> list:
    """Log entries that can still be undone, newest first."""
    done = changelog.undone_ids(entries)
    out = []
    for e in reversed(entries):
        if e["id"] in done:
            continue
        if e["action"] == "acknowledge" or (e["action"] == "fix" and e.get("undoable", True)):
            out.append(e)
    return out
