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


def test_beta_grant_policy_field_is_accepted(catalogue, snapshot_copy):
    """Beta API uses permissionGrantPolicyIdsAssignedToDefaultUserRole on authorizationPolicy."""
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")

    def switch(d):
        ids = d["defaultUserRolePermissions"].pop("permissionGrantPoliciesAssigned")
        d["permissionGrantPolicyIdsAssignedToDefaultUserRole"] = ids
    edit_json(p / "authorizationPolicy.json", switch)
    assert statuses(catalogue, load_snapshot(p))["MS.AAD.5.2v1"] == FAIL

    # empty list on the beta field means user consent is restricted -> pass
    edit_json(p / "authorizationPolicy.json",
              lambda d: d.update(permissionGrantPolicyIdsAssignedToDefaultUserRole=[]))
    assert statuses(catalogue, load_snapshot(p))["MS.AAD.5.2v1"] == PASS


def test_missing_grant_policy_field_is_not_checked(catalogue, snapshot_copy):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    edit_json(p / "authorizationPolicy.json",
              lambda d: d["defaultUserRolePermissions"].pop("permissionGrantPoliciesAssigned"))
    st = statuses(catalogue, load_snapshot(p))
    assert st["MS.AAD.5.2v1"] == MISSING
    assert st["MS.AAD.5.1v1"] == FAIL   # still evaluable from allowedToCreateApps


def test_partial_missing_authorization_policy_leaves_admin_workflow_evaluable(catalogue, snapshot_copy):
    p = snapshot_copy(WEEK / "2026-12-03T09-05", "s")
    (p / "authorizationPolicy.json").unlink()
    st = statuses(catalogue, load_snapshot(p))
    assert st["MS.AAD.5.1v1"] == MISSING
    assert st["MS.AAD.5.2v1"] == MISSING
    assert st["MS.AAD.5.3v1"] == FAIL
