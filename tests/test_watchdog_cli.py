"""The watchdog command line, end to end on a demo work folder."""
import json

import pytest

from appwatch.cli import main


def score_json(wd, capsys):
    capsys.readouterr()
    assert main(["score", "--workdir", str(wd), "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def finding(data, check):
    return next(r for r in data["reasons"] if r["check"] == check)["findings"][0]


@pytest.fixture
def wd(tmp_path, capsys):
    w = tmp_path / "demo"
    assert main(["init-demo", "--scenario", "ms-clinic", "--workdir", str(w)]) == 0
    capsys.readouterr()
    return w


def test_init_and_score(wd, capsys):
    data = score_json(wd, capsys)
    assert data["score"] == 15 and data["exampleWeights"] is True
    assert {r["check"] for r in data["reasons"]} >= {"mfa", "forwarding", "new_app"}


def test_score_text_in_lithuanian(wd, capsys):
    assert main(["--lang", "lt", "score", "--workdir", str(wd)]) == 0
    out = capsys.readouterr().out
    assert "Saugumo balas: 15/100" in out and "Pavyzdiniai svoriai" in out


def test_level_1_fix_and_undo(wd, capsys):
    fid = finding(score_json(wd, capsys), "new_app")
    assert main(["fix", fid, "--workdir", str(wd)]) == 0
    after = score_json(wd, capsys)
    assert fid not in [f for r in after["reasons"] for f in r["findings"]]
    entry = [json.loads(l) for l in (wd / "changes.jsonl").read_text().splitlines()][-1]
    assert entry["action"] == "fix" and entry["fix"] == "disable_app_signin"
    assert main(["undo", entry["id"], "--workdir", str(wd)]) == 0
    assert score_json(wd, capsys)["score"] == 15
    capsys.readouterr()
    assert main(["undo", entry["id"], "--workdir", str(wd)]) == 1   # only once
    assert "already" in capsys.readouterr().err


def test_level_2_needs_the_token(wd, capsys):
    fid = finding(score_json(wd, capsys), "public_share")
    assert main(["fix", fid, "--workdir", str(wd)]) == 2
    out = capsys.readouterr().out
    assert "NEW link" in out
    token = out.strip().split()[-1].strip(".")
    assert main(["fix", fid, "--workdir", str(wd), "--confirm", "0000000000000000"]) == 2
    capsys.readouterr()
    assert main(["fix", fid, "--workdir", str(wd), "--confirm", token]) == 0
    assert len((wd / "changes.jsonl").read_text().splitlines()) == 1


def test_level_3_is_guided_only(wd, capsys):
    data = score_json(wd, capsys)
    smtp = next(f for r in data["reasons"] for f in r["findings"] if f.startswith("smtp-forwarding-"))
    assert main(["fix", smtp, "--workdir", str(wd)]) == 2
    assert "Exchange" in capsys.readouterr().out
    assert not (wd / "changes.jsonl").exists() or not (wd / "changes.jsonl").read_text().strip()


def test_run_day_reports_the_long_gap(wd, capsys):
    assert main(["run-day", "--workdir", str(wd)]) == 0
    out = capsys.readouterr().out
    assert "2026-12-07" in out
    assert main(["run-day", "--workdir", str(wd)]) == 0
    out = capsys.readouterr().out
    assert "2026-12-17" in out and "7 days" in out
    assert main(["run-day", "--workdir", str(wd)]) == 1


def test_export_html_both_languages(wd, tmp_path, capsys):
    out = tmp_path / "export"
    assert main(["export-html", "--workdir", str(wd), "--out-dir", str(out)]) == 0
    en = (out / "score.en.html").read_text(encoding="utf-8")
    lt = (out / "score.lt.html").read_text(encoding="utf-8")
    assert "<script" not in en and 'lang="lt"' in lt
    assert "example weights" in en.lower()
    assert "<style>" in en and 'href="score.lt.html"' in en   # opens from disk


@pytest.mark.parametrize("bad", ["dist", "build", "out", "target", ".cache"])
def test_refuses_forbidden_folder_names(tmp_path, bad, capsys):
    rc = main(["init-demo", "--workdir", str(tmp_path / bad / "demo")])
    assert rc != 0
    assert not (tmp_path / bad / "demo").exists()


def test_log_prints_json_lines(wd, capsys):
    fid = finding(score_json(wd, capsys), "new_app")
    main(["fix", fid, "--workdir", str(wd)])
    capsys.readouterr()
    assert main(["log", "--workdir", str(wd)]) == 0
    lines = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert lines[0]["simulated"] is True and lines[0]["request"]["scope"]
