from datetime import datetime, timedelta, timezone

from appwatch.diff import Gap, compare
from appwatch.snapshot import load_snapshot
from conftest import WEEK


def dt(s):
    return datetime.fromisoformat(s)


def test_gap_days_for_week_fixture(baseline, later):
    g = compare(baseline, later).gap
    assert g.days == 5
    assert not g.exceeds_free_log_window


def test_gap_counts_calendar_days_in_vilnius():
    # 23:30 and 00:30 local time are on different Vilnius days, 1 hour apart
    g = Gap(dt("2026-12-01T23:30:00+02:00"), dt("2026-12-02T00:30:00+02:00"))
    assert g.days == 1 and g.hours == 1


def test_gap_handles_mixed_offsets():
    # 2026-12-01 21:00Z is 23:00 in Vilnius; 2026-12-02 08:00+02:00 is next day
    g = Gap(dt("2026-12-01T21:00:00+00:00"), dt("2026-12-02T08:00:00+02:00"))
    assert g.days == 1


def test_gap_across_dst_change():
    # Lithuania leaves summer time on 25 Oct 2026
    g = Gap(dt("2026-10-24T09:00:00+03:00"), dt("2026-10-26T09:00:00+02:00"))
    assert g.days == 2


def test_same_day_gap_is_zero():
    g = Gap(dt("2026-12-03T08:00:00+02:00"), dt("2026-12-03T20:00:00+02:00"))
    assert g.days == 0


def test_gap_over_seven_days_flags_log_window():
    start = datetime(2026, 11, 1, 9, tzinfo=timezone(timedelta(hours=2)))
    assert Gap(start, start + timedelta(days=7)).exceeds_free_log_window is False
    assert Gap(start, start + timedelta(days=8)).exceeds_free_log_window is True


def test_compare_uses_previous_snapshot_not_yesterday(snapshot_copy):
    prev = snapshot_copy(WEEK / "2026-11-28T09-00", "p", "2026-11-14T09:00:00+02:00")
    r = compare(load_snapshot(prev), load_snapshot(WEEK / "2026-12-03T09-05"))
    assert r.gap.days == 19 and r.gap.exceeds_free_log_window
