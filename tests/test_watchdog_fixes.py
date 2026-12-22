"""Fix levels, confirmation gating, undo, drift protection and the change log."""
import hashlib

import pytest

from appwatch import changelog, fixes
from appwatch.tenant import read_json, write_json
from appwatch.watchdog import evaluate_workdir

from conftest import WATCHDOG


def finding(wd, kind):
    ev = evaluate_workdir(wd)
    return ev, next(f for f in ev.open_findings if f.kind == kind)


def apply(wd, kind, fix=None):
    ev, f = finding(wd, kind)
    p = fixes.plan(wd, ev, f.id, fix)
    return f, fixes.apply_fix(wd, ev, f.id, fix, confirm=p.get("token"))


def tree_hash(path):
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(path)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


ALL_MS = [("secdef_turned_off", "enable_security_defaults", 2),
          ("new_admin", "remove_admin_role", 2),
          ("inbox_rule", "disable_inbox_rule", 1),
          ("new_app", "disable_app_signin", 1),
          ("new_app", "delete_app", 2),
          ("public_share", "remove_public_share", 2),
          ("user_consent", "block_user_consent", 2)]
ALL_GOOGLE = [("new_admin", "remove_google_admin", 2),
              ("gmail_forwarding", "disable_gmail_forwarding", 2),
              ("public_share_google", "remove_drive_anyone", 2)]


@pytest.mark.parametrize("scenario,kind,fix,level",
                         [("ms-clinic", *x) for x in ALL_MS] + [("google-choir", *x) for x in ALL_GOOGLE])
def test_fix_resolves_logs_and_undo_restores(make_demo, scenario, kind, fix, level):
    wd = make_demo(scenario)
    before_score = evaluate_workdir(wd).score.score
    f, entry = apply(wd, kind, fix)
    assert entry["level"] == level and entry["fix"] == fix and entry["simulated"] is True
    assert entry["before"] != entry["after"]
    assert entry["request"]["method"] in ("PATCH", "DELETE", "POST", "PUT")
    ev = evaluate_workdir(wd)
    assert f.id not in {x.id for x in ev.open_findings}
    log = changelog.read_log(wd)
    assert log[-1]["id"] == entry["id"] and log[-1]["before"] == entry["before"]
    u = fixes.undo(wd, entry["id"])
    assert u["action"] == "undo" and u["undoes"] == entry["id"]
    after = evaluate_workdir(wd)
    assert after.score.score == before_score
    assert kind in {x.kind for x in after.open_findings}


def test_level2_needs_the_right_token(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "secdef_turned_off")
    with pytest.raises(fixes.ConfirmationRequired) as err:
        fixes.apply_fix(wd, ev, f.id)
    token = err.value.info["token"]
    with pytest.raises(fixes.ConfirmationRequired):
        fixes.apply_fix(wd, ev, f.id, confirm="0000000000000000")
    assert changelog.read_log(wd) == []
    assert read_json(wd / "tenant/latest/securityDefaults.json")["isEnabled"] is False
    fixes.apply_fix(wd, ev, f.id, confirm=token)
    assert read_json(wd / "tenant/latest/securityDefaults.json")["isEnabled"] is True


def test_token_is_tied_to_the_state_shown(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "user_consent")
    token = fixes.plan(wd, ev, f.id)["token"]
    # Someone changes the setting between the confirmation screen and the click
    p = wd / "tenant/latest/authorizationPolicy.json"
    doc = read_json(p)
    doc["defaultUserRolePermissions"]["permissionGrantPoliciesAssigned"].append(
        "ManagePermissionGrantsForSelf.microsoft-user-default-low")
    write_json(p, doc)
    with pytest.raises(fixes.ConfirmationRequired):
        fixes.apply_fix(wd, evaluate_workdir(wd), f.id, confirm=token)


def test_level1_needs_no_token(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "inbox_rule")
    assert fixes.plan(wd, ev, f.id).get("token") is None
    fixes.apply_fix(wd, ev, f.id)


def test_level3_is_never_automatic(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "smtp_forwarding")
    with pytest.raises(fixes.GuidedOnly) as err:
        fixes.apply_fix(wd, ev, f.id)
    assert err.value.info["guide"] == "clear_smtp_forwarding"
    assert changelog.read_log(wd) == []


def test_fix_not_offered_for_finding_is_refused(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "inbox_rule")
    with pytest.raises(fixes.NotFixable):
        fixes.apply_fix(wd, ev, f.id, "enable_security_defaults")


def test_unknown_finding(make_demo):
    wd = make_demo()
    with pytest.raises(fixes.NoSuchFinding):
        fixes.apply_fix(wd, evaluate_workdir(wd), "nope-123")


def test_security_defaults_blocked_by_conditional_access(make_demo):
    wd = make_demo()
    p = wd / "tenant/latest/conditionalAccessPolicies.json"
    write_json(p, {"value": [{"id": "ca"}]})
    write_json(wd / "tenant/latest/securityDefaults.json",
               {**read_json(wd / "tenant/latest/securityDefaults.json"), "isEnabled": False})
    # With CA present the check says "not checked", so plan the fix directly on a finding
    # recorded before CA appeared:
    write_json(p, {"value": []})
    ev, f = finding(wd, "secdef_turned_off")
    write_json(p, {"value": [{"id": "ca"}]})
    plan = fixes.plan(wd, ev, f.id)
    assert plan["blocked"] == "wd_blocked_ca"
    with pytest.raises(fixes.Blocked):
        fixes.apply_fix(wd, ev, f.id, confirm=plan["token"])


def test_before_state_is_logged_before_the_change(make_demo, monkeypatch):
    wd = make_demo()
    ev, f = finding(wd, "inbox_rule")
    h = fixes.HANDLERS["disable_inbox_rule"]
    seen = {}

    def boom(d, data, value):
        seen["log"] = changelog.read_log(wd)
        raise OSError("disk full")
    monkeypatch.setattr(h, "write", boom)
    with pytest.raises(OSError):
        fixes.apply_fix(wd, ev, f.id)
    assert seen["log"][-1]["before"] == {"isEnabled": True}


def test_undo_refuses_after_drift(make_demo):
    wd = make_demo()
    f, entry = apply(wd, "inbox_rule")
    p = wd / "tenant/latest/messageRules.json"
    doc = read_json(p)
    for box in doc["value"]:
        for r in box["rules"]:
            if r["id"] == f.data["rule_id"]:
                r["isEnabled"] = True        # someone turned it back on by hand
    write_json(p, doc)
    with pytest.raises(fixes.Drifted):
        fixes.undo(wd, entry["id"])


def test_undo_only_once(make_demo):
    wd = make_demo()
    _, entry = apply(wd, "new_app")
    fixes.undo(wd, entry["id"])
    with pytest.raises(fixes.AlreadyUndone):
        fixes.undo(wd, entry["id"])


def test_undo_of_undo_is_refused(make_demo):
    wd = make_demo()
    _, entry = apply(wd, "new_app")
    u = fixes.undo(wd, entry["id"])
    with pytest.raises(fixes.NotUndoable):
        fixes.undo(wd, u["id"])


def test_public_share_undo_makes_a_new_url(make_demo):
    wd = make_demo()
    f, entry = apply(wd, "public_share")
    old_url = entry["before"]["permission"]["link"]["webUrl"]
    u = fixes.undo(wd, entry["id"])
    assert u["url_changed"] is True and u["old_url"] == old_url and u["new_url"] != old_url
    assert u["request"]["path"].endswith("/createLink")
    urls = [p["link"]["webUrl"] for it in read_json(wd / "tenant/latest/sharedItems.json")["value"]
            for p in it["permissions"] if p.get("link")]
    assert old_url not in urls and u["new_url"] in urls


def test_delete_app_goes_to_recycle_bin_and_restores(make_demo):
    wd = make_demo()
    f, entry = apply(wd, "new_app", "delete_app")
    deleted = read_json(wd / "tenant/latest/deletedItems.json")["value"]
    assert [d["id"] for d in deleted] == [f.data["sp_id"]]
    fixes.undo(wd, entry["id"])
    assert read_json(wd / "tenant/latest/deletedItems.json")["value"] == []
    assert any(s["id"] == f.data["sp_id"] for s in read_json(wd / "tenant/latest/servicePrincipals.json")["value"])


def test_remove_admin_request_uses_ref(make_demo):
    _, entry = apply(make_demo(), "new_admin", "remove_admin_role")
    assert entry["request"]["path"].endswith("/$ref")


def test_block_user_consent_keeps_other_policies(make_demo):
    wd = make_demo()
    p = wd / "tenant/latest/authorizationPolicy.json"
    doc = read_json(p)
    doc["defaultUserRolePermissions"]["permissionGrantPoliciesAssigned"].append(
        "ManagePermissionGrantsForOwnedResource.microsoft-dynamically-managed-permissions-for-team")
    write_json(p, doc)
    _, entry = apply(wd, "user_consent")
    assert entry["after"]["permissionGrantPoliciesAssigned"] == [
        "ManagePermissionGrantsForOwnedResource.microsoft-dynamically-managed-permissions-for-team"]


def test_google_token_revoke_cannot_be_undone(make_demo):
    wd = make_demo("google-choir")
    _, entry = apply(wd, "new_app", "revoke_google_token")
    assert entry["undoable"] is False
    with pytest.raises(fixes.NotUndoable) as err:
        fixes.undo(wd, entry["id"])
    assert err.value.info["reason"] == "wd_undo_impossible_revoke_google_token"
    assert entry not in fixes.undoable_entries(changelog.read_log(wd))


def test_acknowledge_and_undo(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "new_admin")
    before = ev.score.score
    entry = fixes.acknowledge(wd, ev, f.id)
    ev2 = evaluate_workdir(wd)
    assert ev2.score.score == before + 15 and f.id in {x.id for x in ev2.acknowledged}
    with pytest.raises(fixes.AlreadyUndone):
        fixes.acknowledge(wd, ev2, f.id)
    fixes.undo(wd, entry["id"])
    assert evaluate_workdir(wd).score.score == before


def test_acknowledge_not_allowed_for_forwarding(make_demo):
    wd = make_demo()
    ev, f = finding(wd, "inbox_rule")
    with pytest.raises(fixes.NotFixable):
        fixes.acknowledge(wd, ev, f.id)


@pytest.mark.parametrize("scenario,kind", [("ms-clinic", "smtp_forwarding"),
                                           ("google-choir", "twosv_turned_off")])
def test_simulated_manual_step_is_logged_and_not_undoable(make_demo, scenario, kind):
    wd = make_demo(scenario)
    ev, f = finding(wd, kind)
    entry = fixes.simulate_manual_step(wd, ev, f.id)
    assert entry["action"] == "manual_step_simulated"
    assert kind not in {x.kind for x in evaluate_workdir(wd).open_findings}
    with pytest.raises(fixes.NotUndoable):
        fixes.undo(wd, entry["id"])


def test_log_entries_have_ids_times_and_simulated_flag(make_demo):
    wd = make_demo()
    apply(wd, "inbox_rule")
    apply(wd, "new_app")
    log = changelog.read_log(wd)
    assert [e["id"] for e in log] == ["c0001", "c0002"]
    for e in log:
        assert e["simulated"] is True and "+02:00" in e["time"]


def test_recorded_fixtures_are_never_modified(make_demo):
    before = tree_hash(WATCHDOG)
    wd = make_demo()
    for kind, fix, _ in ALL_MS:
        try:
            _, entry = apply(wd, kind, fix)
        except StopIteration:
            continue
    assert tree_hash(WATCHDOG) == before
