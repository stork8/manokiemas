import json

import pytest

from appwatch.snapshot import SnapshotError, find_snapshots, latest_pair, load_snapshot
from conftest import FIX, WEEK, edit_json

INBOX = "ea73a628-4a88-4290-9bb0-e09e1f31dd9f"
NEWS = "32d960b9-56da-4660-82db-9b0b4b16f87f"
DONOR = "b5c93eac-565b-4ebc-ac86-8652ea2e5bee"
ROTA = "c75c9288-a5fa-4445-8083-4ff2bc88e136"
GRAPH = "00000003-0000-0000-c000-000000000000"


def test_fixtures_are_marked_synthetic():
    for meta in FIX.glob("*/snapshots/*/meta.json"):
        m = json.loads(meta.read_text(encoding="utf-8"))
        assert m["synthetic"] is True
        assert "synthetic" in m["tenantDisplayName"].lower()
        assert m["primaryDomain"].endswith("example.org")


def test_fixture_files_look_like_graph_v1_collections():
    for f in FIX.glob("*/snapshots/*/*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        if f.name == "meta.json":
            continue
        assert data["@odata.context"].startswith("https://graph.microsoft.com/v1.0/$metadata#")
        if f.name in ("servicePrincipals.json", "oauth2PermissionGrants.json", "appRoleAssignedTo.json"):
            assert isinstance(data["value"], list)


def test_delegated_grants_are_normalised(baseline):
    key = (NEWS, GRAPH, "Contacts.Read", "delegated")
    acc = baseline.access[key]
    assert acc.all_users is False and acc.user_count == 1
    rota = baseline.access[(ROTA, GRAPH, "Calendars.ReadWrite", "delegated")]
    assert rota.all_users is True


def test_application_permissions_resolved_from_app_roles(baseline):
    acc = baseline.access[(DONOR, GRAPH, "Sites.Read.All", "application")]
    assert acc.kind == "application"


def test_unknown_app_role_is_kept_not_dropped(snapshot_copy):
    p = snapshot_copy(WEEK / "2026-11-28T09-00", "s")
    edit_json(p / "appRoleAssignedTo.json",
              lambda d: d["value"][0].update(appRoleId="11111111-2222-3333-4444-555555555555"))
    snap = load_snapshot(p)
    assert any(a.permission == "appRole:11111111-2222-3333-4444-555555555555" for a in snap.access.values())


def test_apps_with_access_excludes_graph_resource(baseline):
    assert GRAPH not in baseline.apps_with_access()
    assert len(baseline.apps_with_access()) == 5


def test_find_snapshots_orders_by_captured_at_not_folder_name(tmp_path, snapshot_copy):
    store = tmp_path / "store" / "snapshots"
    store.mkdir(parents=True)
    a = snapshot_copy(WEEK / "2026-11-28T09-00", "store/snapshots/zzz", "2026-11-01T08:00:00+02:00")
    b = snapshot_copy(WEEK / "2026-12-03T09-05", "store/snapshots/aaa", "2026-11-20T08:00:00+02:00")
    assert find_snapshots(tmp_path / "store") == [a, b]
    pair, _ = latest_pair(tmp_path / "store")
    assert pair == (a, b)


def test_latest_pair_needs_two(tmp_path, snapshot_copy):
    snapshot_copy(WEEK / "2026-11-28T09-00", "one/snapshots/x")
    pair, snaps = latest_pair(tmp_path / "one")
    assert pair is None and len(snaps) == 1


@pytest.mark.parametrize("missing", ["meta.json", "servicePrincipals.json", "oauth2PermissionGrants.json"])
def test_missing_file_is_an_error(snapshot_copy, missing):
    p = snapshot_copy(WEEK / "2026-11-28T09-00", "s")
    (p / missing).unlink()
    with pytest.raises(SnapshotError):
        load_snapshot(p)


def test_paged_response_is_rejected_as_incomplete(snapshot_copy):
    p = snapshot_copy(WEEK / "2026-11-28T09-00", "s")
    edit_json(p / "oauth2PermissionGrants.json",
              lambda d: d.update({"@odata.nextLink": "https://graph.microsoft.com/v1.0/next"}))
    with pytest.raises(SnapshotError, match="nextLink"):
        load_snapshot(p)


def test_captured_at_needs_offset(snapshot_copy):
    p = snapshot_copy(WEEK / "2026-11-28T09-00", "s", "2026-11-28T09:00:00")
    with pytest.raises(SnapshotError):
        load_snapshot(p)


def test_dangling_grant_reference_is_an_error(snapshot_copy):
    p = snapshot_copy(WEEK / "2026-11-28T09-00", "s")
    edit_json(p / "oauth2PermissionGrants.json",
              lambda d: d["value"][0].update(clientId="99999999-9999-9999-9999-999999999999"))
    with pytest.raises(SnapshotError):
        load_snapshot(p)
