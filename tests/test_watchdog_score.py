"""The safety score: example weights, one deduction per check, 3-5 reasons."""
from appwatch.checks import FOUND, OK, CheckResult, Finding
from appwatch.score import EXAMPLE_WEIGHTS, MAX_REASONS, compute, weight_of
from appwatch.watchdog import evaluate_workdir


def F(kind, check="forwarding", i=0, **data):
    return Finding(f"{kind}-{i}", check, kind, ["x"], data)


def test_perfect_score_when_nothing_found():
    s = compute([CheckResult("mfa", OK), CheckResult("forwarding", OK)])
    assert s.score == 100 and s.band == "good" and s.reasons == []


def test_one_deduction_per_check_uses_worst_finding():
    r = CheckResult("forwarding", FOUND, [F("inbox_rule", i=1), F("smtp_forwarding", i=2),
                                          F("inbox_rule", i=3)])
    s = compute([r])
    assert s.score == 100 - EXAMPLE_WEIGHTS["inbox_rule"]
    assert len(s.reasons) == 1 and len(s.reasons[0].findings) == 3


def test_reasons_sorted_and_capped_at_five():
    results = [
        CheckResult("public_share", FOUND, [F("public_share", "public_share")]),
        CheckResult("mfa", FOUND, [F("secdef_turned_off", "mfa")]),
        CheckResult("new_admin", FOUND, [F("new_admin", "new_admin")]),
        CheckResult("forwarding", FOUND, [F("inbox_rule")]),
        CheckResult("new_app", FOUND, [F("new_app", "new_app", risky=True)]),
        CheckResult("app_consent", FOUND, [F("user_consent", "app_consent", legacy=True)]),
        CheckResult("ai_settings", FOUND, [F("ai_setting", "ai_settings", applies=True, can_turn_off="yes")]),
    ]
    s = compute(results)
    assert len(s.reasons) == MAX_REASONS == 5
    assert [r.deduction for r in s.reasons] == sorted([r.deduction for r in s.reasons], reverse=True)
    assert s.reasons[0].check == "mfa"
    assert [r.check for r in s.more_reasons] == ["app_consent", "ai_settings"]
    assert s.score == 100 - (20 + 15 + 15 + 15 + 10 + 5 + 5)


def test_score_never_below_zero():
    results = [CheckResult(c, FOUND, [F("secdef_turned_off", c, i)]) for i, c in
               enumerate(["mfa", "new_admin", "forwarding", "new_app", "public_share", "app_consent"])]
    assert compute(results).score == 0


def test_bands():
    assert compute([CheckResult("x", FOUND, [F("user_consent", "x")])]).band == "good"      # 97
    assert compute([CheckResult("a", FOUND, [F("secdef_turned_off", "a")]),
                    CheckResult("b", FOUND, [F("new_admin", "b")])]).band == "attention"  # 65
    assert compute([CheckResult(c, FOUND, [F("secdef_turned_off", c)]) for c in "abc"]).band == "act"


def test_acknowledged_findings_do_not_count():
    f = F("new_admin", "new_admin")
    s = compute([CheckResult("new_admin", FOUND, [f])], acknowledged_ids={f.id})
    assert s.score == 100 and s.acknowledged == [f] and s.open_findings == []


def test_info_findings_weigh_nothing():
    assert weight_of(F("microsoft_app", "new_app")) == 0
    assert weight_of(F("ai_setting", "ai_settings", applies=False, can_turn_off="yes")) == 0
    assert weight_of(F("ai_setting", "ai_settings", applies=True, can_turn_off="no")) == 0
    assert weight_of(F("ai_setting", "ai_settings", applies=True, can_turn_off="unclear")) == 5
    assert weight_of(F("new_app", "new_app", risky=False)) < weight_of(F("new_app", "new_app", risky=True))


def test_clinic_demo_day_score(make_demo):
    s = evaluate_workdir(make_demo()).score
    assert s.score == 5 and s.band == "act"
    assert 3 <= len(s.reasons) <= 5


def test_every_kind_has_a_weight():
    from appwatch.catalogue import load_catalogue  # noqa: F401
    import json
    from appwatch.paths import CATALOGUE_DIR
    kinds = json.loads((CATALOGUE_DIR / "watchdog.json").read_text())["kinds"]
    for k in kinds:
        data = {"risky": True, "legacy": True, "applies": True, "can_turn_off": "yes"}
        assert isinstance(weight_of(F(k, "c", **data)), int), k


def test_band_is_capped_while_a_high_risk_item_is_open():
    """A public link at 90/100 must not read 'Looking good'."""
    s = compute([CheckResult("x", FOUND, [F("public_share", "x")])])
    assert s.score == 90 and s.band == "attention" and s.band_capped
    assert [f.kind for f in s.capped_by] == ["public_share"]


def test_cap_lifts_when_the_item_is_marked_expected_or_gone():
    f = F("new_admin", "new_admin")
    r = CheckResult("new_admin", FOUND, [f])
    assert compute([r]).band_capped
    s = compute([r], acknowledged_ids={f.id})
    assert s.band == "good" and not s.band_capped and s.capped_by == []


def test_cap_never_changes_the_number_and_low_risk_items_do_not_cap():
    s = compute([CheckResult("x", FOUND, [F("new_app", "x", risky=False)])])
    assert s.score == 90 and s.band == "good" and not s.band_capped
    r = compute([CheckResult("x", FOUND, [F("new_app", "x", risky=True)])])
    assert r.score == 85 and r.band == "attention" and r.band_capped


def test_text_report_explains_the_cap():
    from types import SimpleNamespace
    from appwatch.cli_watchdog import _score_text
    ev = SimpleNamespace(score=compute([CheckResult("public_share", FOUND, [F("public_share", "public_share")])]))
    out = _score_text(ev, "en")
    assert "Needs attention" in out and "we do not say \"Looking good\" while a high-risk item is still open" in out
    assert "Looking good" not in out.replace("we do not say \"Looking good\"", "")
