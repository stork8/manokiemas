"""The daily watchdog run, simulated over recorded days."""
import pytest

from appwatch import fixes
from appwatch.daily import (NoMoreDays, has_next_check, read_runs, run_next_check,
                            run_until_demo_start)
from appwatch.tenant import StateError, init_workdir, read_json, workdir_states
from appwatch.watchdog import evaluate_workdir

from conftest import WATCHDOG


def test_first_run_saves_baseline(fresh_workdir):
    wd = fresh_workdir()
    with pytest.raises(StateError):
        workdir_states(wd)
    r = run_next_check(wd)
    assert r["first"] is True and r["date"] == "2026-11-30" and r["gapDays"] == 0
    assert (wd / "tenant" / "baseline" / "meta.json").is_file()
    assert read_json(wd / "tenant/latest/meta.json")["capturedAt"] == "2026-11-30T09:00:00+02:00"


def test_off_days_are_caught_up_with_gap(fresh_workdir):
    wd = fresh_workdir()
    runs = [run_next_check(wd) for _ in range(4)]
    r = runs[-1]
    assert r["date"] == "2026-12-05"
    assert r["skippedDays"] == ["2026-12-03", "2026-12-04"] and r["gapDays"] == 3
    assert r["beyondFreeLogWindow"] is False
    kinds = {f.kind for f in evaluate_workdir(wd).open_findings if f.id in r["new"]}
    assert kinds == {"new_app", "new_admin"}   # both happened while the computer was off


def test_long_gap_beyond_seven_days_is_flagged(make_demo):
    wd = make_demo()
    run_next_check(wd)                  # 12-07
    r = run_next_check(wd)              # 12-17 after 9 days off
    assert r["date"] == "2026-12-17" and r["gapDays"] == 10
    assert len(r["skippedDays"]) == 9 and r["beyondFreeLogWindow"] is True
    assert not has_next_check(wd)
    with pytest.raises(NoMoreDays):
        run_next_check(wd)


def test_new_and_gone_between_runs(make_demo):
    wd = make_demo()
    ev = evaluate_workdir(wd)
    f = next(x for x in ev.open_findings if x.kind == "inbox_rule")
    fixes.apply_fix(wd, ev, f.id)
    r = run_next_check(wd)              # 12-07: meeting notes app appears
    assert f.id in r["gone"]
    new = {x.data.get("app") for x in evaluate_workdir(wd).open_findings if x.id in r["new"]}
    assert new == {"MeetingNotes Bot (fictional)"}


def test_fixes_survive_later_days(make_demo):
    wd = make_demo()
    ev = evaluate_workdir(wd)
    f = next(x for x in ev.open_findings if x.kind == "new_app")
    fixes.apply_fix(wd, ev, f.id)
    run_next_check(wd)
    assert f.id not in {x.id for x in evaluate_workdir(wd).open_findings}


def test_unaddressed_new_admin_stays_flagged_on_later_days(make_demo):
    wd = make_demo()
    run_next_check(wd)
    run_next_check(wd)
    assert "new_admin" in {f.kind for f in evaluate_workdir(wd).open_findings}


def test_run_until_demo_start_stops_on_demo_day(fresh_workdir):
    wd = fresh_workdir("google-choir")
    runs = run_until_demo_start(wd)
    assert runs[-1]["date"] == "2026-12-04"
    assert [r["date"] for r in read_runs(wd)] == ["2026-11-30", "2026-12-02", "2026-12-03", "2026-12-04"]


def test_runs_record_demo_only_what_happened_in_both_languages(make_demo):
    r = read_runs(make_demo())[-1]
    assert r["simulated"] is True
    assert all(h["en"] and h["lt"] for h in r["demoOnlyWhatHappened"])


def test_init_refuses_non_synthetic_fixture(tmp_path):
    import shutil
    src = tmp_path / "real"
    shutil.copytree(WATCHDOG / "ms-calm", src)
    meta = read_json(src / "start/meta.json")
    meta["synthetic"] = False
    (src / "start/meta.json").write_text(__import__("json").dumps(meta))
    with pytest.raises(StateError):
        init_workdir(src, tmp_path / "wd")


def test_init_refuses_forbidden_folder_names_and_foreign_folders(tmp_path):
    with pytest.raises(StateError):
        init_workdir(WATCHDOG / "ms-calm", tmp_path / "build" / "wd")
    other = tmp_path / "mine"
    other.mkdir()
    (other / "keep.txt").write_text("x")
    with pytest.raises(StateError):
        init_workdir(WATCHDOG / "ms-calm", other, reset=True)
    assert (other / "keep.txt").exists()


def test_reset_starts_over(make_demo):
    from appwatch.server import prepare_demo
    wd = make_demo()
    ev = evaluate_workdir(wd)
    fixes.apply_fix(wd, ev, next(f.id for f in ev.open_findings if f.kind == "inbox_rule"))
    prepare_demo(wd, "ms-clinic", reset=True)
    assert not (wd / "changes.jsonl").exists()
    assert evaluate_workdir(wd).score.score == 5


def test_gap_message_says_the_change_is_still_seen_only_who_can_be_lost():
    from appwatch.i18n import load_locale
    en, lt = load_locale("en")["wd_gap_beyond_7"], load_locale("lt")["wd_gap_beyond_7"]
    assert "still catch every change" in en and "Only the detail of who did it can be lost" in en
    assert "audit logging" in en
    assert "pastebime kiekvieną pakeitimą" in lt and "kas tai padarė" in lt
    assert "not always who" not in en
