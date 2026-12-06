from appwatch import diff as D
from appwatch.diff import compare
from appwatch.snapshot import load_snapshot
from conftest import WEEK, edit_json
from test_snapshot import INBOX, NEWS, ROTA

SURVEY = "29eeecd8-1e40-439a-a15b-1952e7171b32"


def _types(result):
    return {(c.type, c.app_id, c.permission) for c in result.changes}


def test_new_app_detected_with_each_permission(baseline, later):
    r = compare(baseline, later)
    new = {c.permission for c in r.changes if c.type == D.NEW_APP and c.app_id == INBOX}
    assert new == {"User.Read", "offline_access", "Mail.ReadWrite", "Mail.Send", "Files.ReadWrite.All"}


def test_widened_scope_on_existing_app(baseline, later):
    r = compare(baseline, later)
    assert (D.ADDED_PERMISSION, NEWS, "Mail.Send") in _types(r)
    # Unchanged NewsletterSync permissions are not reported
    assert not any(c.app_id == NEWS and c.permission == "Contacts.Read" for c in r.changes)


def test_removed_app_reported_once(baseline, later):
    r = compare(baseline, later)
    removed = [c for c in r.changes if c.app_id == SURVEY]
    assert [c.type for c in removed] == [D.REMOVED_APP]


def test_full_change_set_for_week_fixture(baseline, later):
    r = compare(baseline, later)
    assert len(r.additive) == 6        # 5 new-app permissions + 1 widened
    assert len(r.other) == 1           # removed app


def test_no_change_case(quiet_pair):
    r = compare(*quiet_pair)
    assert r.changes == []
    assert r.gap.days == 1


def test_identical_snapshot_compared_with_itself(later):
    assert compare(later, later).changes == []


def test_user_consent_becoming_tenant_wide_is_widening(snapshot_copy):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")

    def make_all(d):
        for g in d["value"]:
            if g["clientId"] == "0617863a-f1aa-4989-8ad3-f6c96d4861f0":
                g["consentType"], g["principalId"] = "AllPrincipals", None
    edit_json(new / "oauth2PermissionGrants.json", make_all)
    r = compare(load_snapshot(prev), load_snapshot(new))
    assert {c.type for c in r.changes} == {D.WIDENED_CONSENT}
    assert all(c.app_id == NEWS for c in r.changes)


def test_more_users_consenting_is_widening(snapshot_copy):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")

    def add_user(d):
        g = dict(next(x for x in d["value"] if x["clientId"] == "0617863a-f1aa-4989-8ad3-f6c96d4861f0"))
        g["id"], g["principalId"] = "extra_SYNTHETIC", "aaaaaaaa-0000-0000-0000-000000000001"
        d["value"].append(g)
    edit_json(new / "oauth2PermissionGrants.json", add_user)
    r = compare(load_snapshot(prev), load_snapshot(new))
    assert {c.type for c in r.changes} == {D.MORE_USERS}


def test_removed_permission_on_remaining_app(snapshot_copy):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p")
    new = snapshot_copy(WEEK / "2026-11-28T09-00", "n", "2026-11-29T09:00:00+02:00")

    def drop(d):
        for g in d["value"]:
            if g["clientId"] == "a1eed619-2498-496d-b1f2-7031a5c5e7b8":
                g["scope"] = "User.Read offline_access"
    edit_json(new / "oauth2PermissionGrants.json", drop)
    r = compare(load_snapshot(prev), load_snapshot(new))
    assert _types(r) == {(D.REMOVED_PERMISSION, ROTA, "Calendars.ReadWrite")}


def test_reversed_order_is_rejected(baseline, later):
    import pytest
    with pytest.raises(ValueError):
        compare(later, baseline)
