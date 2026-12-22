import json

import pytest

from appwatch.cli import EXIT_ERROR, EXIT_OK, EXIT_RISKY, main
from conftest import FIX, WEEK


def test_compare_writes_both_reports_and_json(tmp_path, capsys):
    out = tmp_path / "reports"
    rc = main(["compare", "--store", str(FIX / "clinic-week"), "--out-dir", str(out),
               "--json", str(out / "r.json")])
    assert rc == EXIT_OK
    assert (out / "report.en.html").is_file() and (out / "report.lt.html").is_file()
    assert 'href="report.lt.html"' in (out / "report.en.html").read_text(encoding="utf-8")
    data = json.loads((out / "r.json").read_text(encoding="utf-8"))
    assert data["gapDays"] == 5 and data["synthetic"] is True
    assert [f["app"] for f in data["findings"]] == ["InboxPilot AI Assistant (fictional)", "NewsletterSync (fictional)"]
    assert "5 days ago" in capsys.readouterr().out


def test_lang_flag_switches_terminal_output(capsys):
    assert main(["--lang", "lt", "compare", "--store", str(FIX / "clinic-week")]) == EXIT_OK
    assert "Pirmiausia padarykite tai" in capsys.readouterr().out


def test_fail_on_risky_exit_codes():
    assert main(["compare", "--store", str(FIX / "clinic-week"), "--quiet", "--fail-on-risky"]) == EXIT_RISKY
    assert main(["compare", "--store", str(FIX / "clinic-quiet"), "--quiet", "--fail-on-risky"]) == EXIT_OK


def test_explicit_previous_and_latest(capsys):
    rc = main(["compare", "--previous", str(WEEK / "2026-11-28T09-00"),
               "--latest", str(WEEK / "2026-12-03T09-05")])
    assert rc == EXIT_OK


def test_refuses_forbidden_output_folder(tmp_path):
    with pytest.raises(SystemExit):
        main(["compare", "--store", str(FIX / "clinic-week"), "--quiet",
              "--html", str(tmp_path / "dist" / "r.html")])


def test_check_catalogue(capsys):
    assert main(["check-catalogue"]) == EXIT_OK
    assert "Catalogue OK" in capsys.readouterr().out


def test_list_snapshots(capsys):
    assert main(["list", "--store", str(FIX / "clinic-week")]) == EXIT_OK
    out = capsys.readouterr().out
    assert "2026-11-28 09:00" in out and "(synthetic)" in out


def test_store_with_one_snapshot_is_an_error(tmp_path, snapshot_copy):
    snapshot_copy(WEEK / "2026-11-28T09-00", "one/snapshots/a")
    assert main(["compare", "--store", str(tmp_path / "one")]) == EXIT_ERROR
