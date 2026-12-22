"""Each watchdog check, on the recorded scenarios and on small edits of them."""
import json

import pytest

from appwatch import checks
from appwatch.tenant import apply_event, load_state, read_json, write_json
from appwatch.watchdog import evaluate_workdir


def by_check(ev, name):
    return next(r for r in ev.score.results if r.check == name)


def kinds(result):
    return sorted(f.kind for f in result.findings)


def edit(workdir, file, fn):
    p = workdir / "tenant" / "latest" / file
    doc = read_json(p)
    fn(doc)
    write_json(p, doc)


# --- Microsoft 365 ---------------------------------------------------------------------

def test_clinic_demo_day_finds_every_kind(make_demo):
    ev = evaluate_workdir(make_demo("ms-clinic"))
    assert kinds(by_check(ev, "mfa")) == ["secdef_turned_off"]
    assert kinds(by_check(ev, "new_admin")) == ["new_admin"]
    assert kinds(by_check(ev, "forwarding")) == ["inbox_rule", "smtp_forwarding"]
    assert kinds(by_check(ev, "new_app")) == ["new_app"]
    assert kinds(by_check(ev, "public_share")) == ["public_share", "public_share"]
    assert kinds(by_check(ev, "app_consent")) == ["user_consent"]
    assert kinds(by_check(ev, "ai_settings")) == ["ai_setting", "ai_setting"]


def test_calm_scenario_is_mostly_ok(make_demo):
    ev = evaluate_workdir(make_demo("ms-calm"))
    for name in ("mfa", "new_admin", "forwarding", "new_app", "app_consent"):
        assert by_check(ev, name).status == checks.OK, name
    assert kinds(by_check(ev, "public_share")) == ["public_share"]


def test_security_defaults_off_but_never_on_is_secdef_off(make_demo):
    wd = make_demo()
    edit(wd, "../baseline/securityDefaults.json", lambda d: d.update(isEnabled=False))
    ev = evaluate_workdir(wd)
    assert kinds(by_check(ev, "mfa")) == ["secdef_off"]


def test_conditional_access_in_use_means_not_checked(make_demo):
    wd = make_demo()
    edit(wd, "conditionalAccessPolicies.json", lambda d: d["value"].append({"id": "ca1"}))
    r = by_check(evaluate_workdir(wd), "mfa")
    assert r.status == checks.NOT_CHECKED and r.note == "wd_note_ca_in_use"


def test_missing_file_is_not_checked_never_ok(make_demo):
    wd = make_demo()
    (wd / "tenant" / "latest" / "securityDefaults.json").unlink()
    (wd / "tenant" / "latest" / "sharedItems.json").unlink()
    ev = evaluate_workdir(wd)
    assert by_check(ev, "mfa").status == checks.NOT_CHECKED
    assert by_check(ev, "public_share").status == checks.NOT_CHECKED
    assert by_check(ev, "mfa") in ev.score.not_checked


def test_new_admin_only_privileged_roles(make_demo):
    wd = make_demo()
    edit(wd, "directoryRoles.json", lambda d: d["value"].append({
        "id": "x", "displayName": "Directory Readers",
        "roleTemplateId": "88d8e3e3-8f55-4a1e-953a-9b9898b8876b",
        "members": [{"id": "u9", "displayName": "Reader", "userPrincipalName": "r@clinic.example.org"}]}))
    r = by_check(evaluate_workdir(wd), "new_admin")
    assert [f.data["upn"] for f in r.findings] == ["volunteer@clinic.example.org"]
    assert r.findings[0].data["role"] == "Global Administrator"


def test_internal_and_disabled_rules_are_not_flagged(make_demo):
    ev = evaluate_workdir(make_demo())
    rules = [f for f in by_check(ev, "forwarding").findings if f.kind == "inbox_rule"]
    assert [f.data["rule"] for f in rules] == ["Send everything to my backup"]


def test_forward_to_accepted_domain_is_not_external(make_demo):
    wd = make_demo()
    edit(wd, "mailboxForwarding.json", lambda d: d["value"][1].update(
        ForwardingSmtpAddress="smtp:it-helper@clinic.onmicrosoft.example"))
    r = by_check(evaluate_workdir(wd), "forwarding")
    assert kinds(r) == ["inbox_rule"]


def test_new_app_data_and_risk(make_demo):
    f = by_check(evaluate_workdir(make_demo()), "new_app").findings[0]
    assert f.data["app"].startswith("InboxPilot")
    assert f.data["risky"] is True and f.data["verified"] is False
    assert f.actions == ["disable_app_signin", "delete_app"]


def test_microsoft_owned_new_app_is_explained_not_switched_off(make_demo):
    wd = make_demo()
    edit(wd, "servicePrincipals.json", lambda d: [
        s.update(appOwnerOrganizationId="f8cdef31-a31e-4b4a-93e4-5f571e91255a")
        for s in d["value"] if s["displayName"].startswith("InboxPilot")])
    f = by_check(evaluate_workdir(wd), "new_app").findings[0]
    assert f.kind == "microsoft_app" and f.actions == ["acknowledge"]


def test_disabled_new_app_is_not_a_finding(make_demo):
    wd = make_demo()
    edit(wd, "servicePrincipals.json", lambda d: [
        s.update(accountEnabled=False) for s in d["value"] if s["displayName"].startswith("InboxPilot")])
    assert by_check(evaluate_workdir(wd), "new_app").status == checks.OK


def test_only_anonymous_links_are_public(make_demo):
    ev = evaluate_workdir(make_demo())
    files = sorted(f.data["file"] for f in by_check(ev, "public_share").findings)
    assert files == ["Patient intake form (template).docx", "Volunteer rota 2027.xlsx"]
    edit_types = {f.data["file"]: f.data["link_type"] for f in by_check(ev, "public_share").findings}
    assert edit_types["Volunteer rota 2027.xlsx"] == "edit"


def test_user_consent_legacy_flag(make_demo):
    f = by_check(evaluate_workdir(make_demo()), "app_consent").findings[0]
    assert f.data["legacy"] is True


def test_user_consent_low_risk_policy_still_found_but_not_legacy(make_demo):
    wd = make_demo()
    edit(wd, "authorizationPolicy.json", lambda d: d["defaultUserRolePermissions"].update(
        permissionGrantPoliciesAssigned=["ManagePermissionGrantsForSelf.microsoft-user-default-low"]))
    f = by_check(evaluate_workdir(wd), "app_consent").findings[0]
    assert f.data["legacy"] is False


def test_ai_eea_exclusion_and_edition_table(make_demo):
    ev = evaluate_workdir(make_demo())
    ai = {f.data["ai_id"]: f.data for f in by_check(ev, "ai_settings").findings}
    assert ai["MC1152323"]["applies"] is False          # not in the EEA
    assert ai["MC1152323"]["can_turn_off"] == "n/a"     # Business Basic: no desktop apps
    assert ai["MC980252"]["applies"] is True
    assert ai["MC980252"]["can_turn_off"] == "unclear"


def test_ai_edition_changes_answer(make_demo):
    wd = make_demo()
    edit(wd, "meta.json", lambda d: d.update(edition="Microsoft 365 Business Standard", region="US"))
    ai = {f.data["ai_id"]: f.data for f in by_check(evaluate_workdir(wd), "ai_settings").findings}
    assert ai["MC1152323"]["applies"] is True and ai["MC1152323"]["can_turn_off"] == "yes"


def test_finding_ids_are_stable_and_url_safe(make_demo):
    a = evaluate_workdir(make_demo("ms-clinic", "a"))
    b = evaluate_workdir(make_demo("ms-clinic", "b"))
    ids_a = [f.id for f in a.open_findings]
    assert ids_a == [f.id for f in b.open_findings]
    assert all(all(ch.isalnum() or ch == "-" for ch in i) for i in ids_a)
    assert len(set(ids_a)) == len(ids_a)


# --- Google Workspace ------------------------------------------------------------------

def test_google_choir_demo_day(make_demo):
    ev = evaluate_workdir(make_demo("google-choir"))
    assert kinds(by_check(ev, "mfa")) == ["twosv_turned_off"]
    assert kinds(by_check(ev, "new_admin")) == ["new_admin"]
    assert kinds(by_check(ev, "forwarding")) == ["gmail_forwarding"]
    assert kinds(by_check(ev, "new_app")) == ["new_app"]
    assert kinds(by_check(ev, "public_share")) == ["public_share_google"]
    assert by_check(ev, "app_consent").status == checks.NOT_CHECKED
    assert sorted(f.data["ai_id"] for f in by_check(ev, "ai_settings").findings) == [
        "gwu-2025-01-gemini-in-business", "gwu-2025-10-gemini-in-chrome"]


def test_google_token_risk_uses_scope_catalogue(make_demo):
    f = by_check(evaluate_workdir(make_demo("google-choir")), "new_app").findings[0]
    assert f.data["app"] == "NoteGenie AI (fictional)"
    assert f.data["risky"] is True
    assert "gmail.readonly" in f.data["permissions"]


def test_google_gemini_chrome_can_turn_off_on_starter(make_demo):
    ai = {f.data["ai_id"]: f.data for f in
          by_check(evaluate_workdir(make_demo("google-choir")), "ai_settings").findings}
    assert ai["gwu-2025-10-gemini-in-chrome"]["can_turn_off"] == "yes"
    assert ai["gwu-2025-01-gemini-in-business"]["can_turn_off"] == "unclear"


def test_apply_event_rejects_unknown_ops(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps({"value": []}))
    with pytest.raises(ValueError):
        apply_event(tmp_path, {"op": "delete", "file": "x.json", "path": ["value"]})
    apply_event(tmp_path, {"op": "append", "file": "x.json", "path": ["value"], "value": 1})
    assert read_json(tmp_path / "x.json") == {"value": [1]}


def test_load_state_google_has_no_snapshot(make_demo):
    st = load_state(make_demo("google-choir") / "tenant" / "latest")
    assert st.provider == "google" and st.snapshot is None


def test_google_person_never_enforced_is_twosv_off(make_demo):
    wd = make_demo("google-choir")
    edit(wd, "users.json", lambda d: d["users"].append(
        {"primaryEmail": "newsinger@choir.example.org", "isEnforcedIn2Sv": False,
         "isEnrolledIn2Sv": False, "suspended": False, "isAdmin": False}))
    r = by_check(evaluate_workdir(wd), "mfa")
    f = next(f for f in r.findings if f.data["user"] == "newsinger@choir.example.org")
    assert f.kind == "twosv_off"
    assert f.actions == ["guide:enforce_2sv_google", "simulate_manual_step"]


# --- Is audit logging on? --------------------------------------------------------------

def test_audit_off_in_clinic_is_a_level_3_guided_finding(make_demo):
    ev = evaluate_workdir(make_demo("ms-clinic"))
    r = by_check(ev, "audit_logging")
    assert kinds(r) == ["audit_off"]
    f = r.findings[0]
    assert f.actions == ["guide:turn_on_audit", "simulate_manual_step"]
    from appwatch.fixes import level_of
    assert level_of(f.actions[0]) == 3


def test_audit_on_in_calm_is_ok(make_demo):
    assert by_check(evaluate_workdir(make_demo("ms-calm")), "audit_logging").status == checks.OK


def test_audit_missing_file_is_not_checked_never_ok(make_demo):
    wd = make_demo("ms-clinic")
    (wd / "tenant" / "latest" / "auditConfig.json").unlink()
    r = by_check(evaluate_workdir(wd), "audit_logging")
    assert r.status == checks.NOT_CHECKED and not r.findings


def test_audit_not_checked_on_google(make_demo):
    r = by_check(evaluate_workdir(make_demo("google-choir")), "audit_logging")
    assert r.status == checks.NOT_CHECKED and r.note == "wd_note_google_audit"


def test_audit_off_costs_example_weight_10_and_pretend_steps_clear_it(make_demo):
    from appwatch import fixes
    wd = make_demo("ms-clinic")
    ev = evaluate_workdir(wd)
    before = ev.score.score
    f = by_check(ev, "audit_logging").findings[0]
    assert any(r.check == "audit_logging" and r.deduction == 10
               for r in ev.score.reasons + ev.score.more_reasons)
    fixes.simulate_manual_step(wd, ev, f.id)
    ev2 = evaluate_workdir(wd)
    assert by_check(ev2, "audit_logging").status == checks.OK
    assert ev2.score.score == before + 10


def test_audit_guide_names_the_real_steps():
    import json
    from appwatch.paths import ROOT
    g = json.loads((ROOT / "catalogue" / "watchdog.json").read_text(encoding="utf-8"))["guides"]["turn_on_audit"]
    text = " ".join(g["steps"]["en"]) + g["advanced"]["en"]
    assert "Start recording user and admin activity" in text
    assert "Set-AdminAuditLogConfig -UnifiedAuditLogIngestionEnabled $true" in text
    assert "Audit Logs" in text
    assert "180 days" in g["why"]["en"]
