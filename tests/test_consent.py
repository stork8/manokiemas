from appwatch.consent import FAIL, MISSING, PASS, evaluate
from appwatch.snapshot import load_snapshot
from conftest import WEEK, edit_json


def statuses(catalogue, snap):
    return {r.check["scubaPolicy"]: r.status for r in evaluate(catalogue.consent_checks, snap)}


def test_week_fixture_fails_all_three(catalogue, later):
    assert statuses(catalogue, later) == {"MS.AAD.5.1v1": FAIL, "MS.AAD.5.2v1": FAIL, "MS.AAD.5.3v1": FAIL}


def test_quiet_fixture_passes_all_three(catalogue, quiet_pair):
    assert set(statuses(catalogue, quiet_pair[1]).values()) == {PASS}


def test_low_risk_user_consent_counts_as_restricted(catalogue, snapshot_copy):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    edit_json(p / "authorizationPolicy.json", lambda d: d["defaultUserRolePermissions"].update(
        permissionGrantPoliciesAssigned=["ManagePermissionGrantsForSelf.microsoft-user-default-low"]))
    assert statuses(catalogue, load_snapshot(p))["MS.AAD.5.2v1"] == PASS


def test_missing_policy_files_are_reported_not_guessed(catalogue, snapshot_copy):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    (p / "authorizationPolicy.json").unlink()
    (p / "adminConsentRequestPolicy.json").unlink()
    assert set(statuses(catalogue, load_snapshot(p)).values()) == {MISSING}
