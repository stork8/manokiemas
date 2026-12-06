from appwatch.diff import compare
from appwatch.risk import assess, is_risky, risk_level
from appwatch.snapshot import load_snapshot
from conftest import WEEK, edit_json
from test_snapshot import INBOX, NEWS

SURVEY = "29eeecd8-1e40-439a-a15b-1952e7171b32"


def test_risk_levels_from_catalogue(catalogue):
    assert risk_level(catalogue, "Mail.Send", "application") == "critical"
    assert risk_level(catalogue, "Mail.Send", "delegated") == "high"
    assert risk_level(catalogue, "User.Read", "delegated") == "low"
    assert risk_level(catalogue, "Made.Up.Permission", "delegated") is None


def test_unknown_permissions_count_as_risky(catalogue):
    assert is_risky(catalogue, "Made.Up.Permission", "delegated")
    assert not is_risky(catalogue, "offline_access", "delegated")
    assert not is_risky(catalogue, "Contacts.Read", "delegated")


def test_week_fixture_flags_new_app_first_then_widened(baseline, later, catalogue):
    a = assess(compare(baseline, later), catalogue)
    assert [f.app.app_id for f in a.findings] == [INBOX, NEWS]
    assert [f.rank for f in a.findings] == [1, 2]
    inbox, news = a.findings
    assert {p.access.permission for p in inbox.permissions} == {"Mail.ReadWrite", "Mail.Send", "Files.ReadWrite.All"}
    assert {p.access.permission for p in inbox.context_permissions} == {"User.Read", "offline_access"}
    assert [p.access.permission for p in news.permissions] == ["Mail.Send"]
    assert inbox.score > news.score
    assert inbox.revoke_routes == ("user_consent",)


def test_low_risk_parts_of_new_app_not_in_other_changes(baseline, later, catalogue):
    a = assess(compare(baseline, later), catalogue)
    assert [(c.type, c.app_id) for c in a.other_changes] == [("removed_app", SURVEY)]


def test_no_findings_when_nothing_changed(quiet_pair, catalogue):
    a = assess(compare(*quiet_pair), catalogue)
    assert a.findings == [] and a.other_changes == []
    assert len(a.inventory) == 5


def test_application_permission_outranks_delegated(snapshot_copy, catalogue):
    prev = snapshot_copy(WEEK / "2026-12-03T09-05", "p")
    new = snapshot_copy(WEEK / "2026-12-03T09-05", "n", "2026-12-04T09:00:00+02:00")
    # Donor CRM (verified publisher) gets application Mail.Send: critical, tenant-wide
    edit_json(new / "appRoleAssignedTo.json", lambda d: d["value"].append({
        "id": "new_SYNTHETIC", "appRoleId": "b633e1c5-b582-4048-a93e-9f11b44c7e96",
        "createdDateTime": "2026-12-04T07:00:00Z", "principalDisplayName": "Donor CRM Connector (fictional)",
        "principalId": "f8f79a87-f775-44b4-a397-58c98f51b0f8", "principalType": "ServicePrincipal",
        "resourceDisplayName": "Microsoft Graph", "resourceId": "82ca708c-5f27-4273-b438-37fe5d30cebd"}))
    a = assess(compare(load_snapshot(prev), load_snapshot(new)), catalogue)
    assert len(a.findings) == 1
    f = a.findings[0]
    assert f.highest_level == "critical"
    assert f.revoke_routes == ("admin_consent",)
    assert f.score >= 40 + 15 + 10


def test_inventory_marks_new_items(baseline, later, catalogue):
    a = assess(compare(baseline, later), catalogue)
    rows = {r.app.app_id: r for r in a.inventory}
    assert rows[INBOX].is_new
    assert not rows[NEWS].is_new
    assert [v.access.permission for v in rows[NEWS].permissions if v.is_new] == ["Mail.Send"]
    assert a.inventory[0].highest_level == "high"
