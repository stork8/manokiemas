"""Every text the watchdog can show exists in English and Lithuanian, and every
reference between findings, fixes, guides and the catalogue resolves."""
import ast
import json
import re

import pytest

from appwatch import fixes
from appwatch.daily import has_next_check, run_next_check
from appwatch.i18n import load_locale
from appwatch.paths import ROOT
from appwatch.watchdog import evaluate_workdir

EN, LT = load_locale("en"), load_locale("lt")
WD = json.loads((ROOT / "catalogue" / "watchdog.json").read_text(encoding="utf-8"))
AI = json.loads((ROOT / "catalogue" / "ai-settings.json").read_text(encoding="utf-8"))
SCOPES = json.loads((ROOT / "catalogue" / "google-scopes.json").read_text(encoding="utf-8"))
SCENARIOS = sorted(p.name for p in (ROOT / "fixtures" / "watchdog").iterdir() if p.is_dir())
CHECKS = ["mfa", "new_admin", "forwarding", "new_app", "public_share", "app_consent", "ai_settings",
          "audit_logging"]
ERROR_CODES = sorted({cls.code for cls in vars(fixes).values()
                      if isinstance(cls, type) and issubclass(cls, fixes.FixError)})


def both(key):
    assert key in EN and key in LT, key


def bilingual(obj, where):
    assert isinstance(obj, dict) and set(obj) >= {"en", "lt"}, where
    for lang in ("en", "lt"):
        v = obj[lang]
        if isinstance(v, list):
            assert v and all(isinstance(s, str) and s.strip() for s in v), (where, lang)
        else:
            assert isinstance(v, str) and v.strip(), (where, lang)


def all_findings():
    """Play every scenario from its first day to its last and collect every finding."""
    from appwatch.tenant import init_workdir
    import tempfile
    seen = {}
    for sc in SCENARIOS:
        with tempfile.TemporaryDirectory() as tmp:
            wd = init_workdir(ROOT / "fixtures" / "watchdog" / sc, f"{tmp}/w")
            while has_next_check(wd):
                run_next_check(wd)
                for f in (f for r in evaluate_workdir(wd).score.results for f in r.findings):
                    seen.setdefault((sc, f.kind, tuple(f.actions)), f)
    return list(seen.values())


FINDINGS = all_findings()


def test_scenarios_produce_every_kind():
    # secdef_off, twosv_off and microsoft_app need an edited tenant; they are covered
    # in test_watchdog_checks.py.
    rare = {"secdef_off", "twosv_off", "microsoft_app"}
    assert {f.kind for f in FINDINGS} >= set(WD["kinds"]) - rare


# ---- UI strings ------------------------------------------------------------------------

@pytest.mark.parametrize("band", ["good", "attention", "act"])
def test_band_strings(band):
    both(f"wd_band_{band}")


@pytest.mark.parametrize("kind", sorted(WD["kinds"]))
def test_finding_line_strings(kind):
    both(f"wd_f_{kind}")


def test_reason_strings():
    for key in ["wd_reason_secdef_turned_off", "wd_reason_secdef_off", "wd_reason_twosv",
                "wd_reason_app_consent"] + [f"wd_reason_{c}" for c in CHECKS
                                            if c not in ("mfa", "app_consent")]:
        both(key)


@pytest.mark.parametrize("code", ERROR_CODES)
def test_error_strings(code):
    both(f"wd_err_{code}")


def test_misc_dynamic_strings():
    for s in SCENARIOS:
        both("wd_scenario_" + s.replace("-", "_"))
    for k in ["yes", "no", "unclear", "na"]:
        both(f"wd_can_{k}")
    for k in ["view", "edit"]:
        both(f"wd_link_{k}")
    for lvl in (1, 2, 3):
        both(f"wd_level_{lvl}_explain")


def test_not_undoable_fixes_explain_why():
    for name, h in fixes.HANDLERS.items():
        if not h.undoable:
            both(f"wd_undo_impossible_{name}")


def test_every_wd_literal_in_code_exists():
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "appwatch").glob("*.py"))
    for key in set(re.findall(r"""["'](wd_[a-z0-9_]+)["']""", code)):
        if not key.endswith("_"):
            both(key)


def test_blocked_reasons_exist():
    code = (ROOT / "appwatch" / "fixes.py").read_text(encoding="utf-8")
    for key in set(re.findall(r"""["'](wd_blocked_[a-z_]+)["']""", code)):
        both(key)


# ---- catalogue -------------------------------------------------------------------------

@pytest.mark.parametrize("check", CHECKS)
def test_checks_have_text(check):
    bilingual(WD["checks"][check]["title"], check)
    bilingual(WD["checks"][check]["explain"], check)


@pytest.mark.parametrize("kind", sorted(WD["kinds"]))
def test_kinds_have_text(kind):
    bilingual(WD["kinds"][kind], kind)


@pytest.mark.parametrize("fix", sorted(fixes.HANDLERS))
def test_every_fix_has_catalogue_text(fix):
    entry = WD["fixes"][fix]
    bilingual(entry["title"], fix)
    bilingual(entry["does"], fix)
    if fixes.LEVELS[fix] == 2:
        bilingual(entry["staff"], fix)    # the "what changes for your staff" screen
    if "warning" in entry:
        bilingual(entry["warning"], fix)
    assert entry.get("sources"), fix


def test_public_share_fix_warns_about_new_link():
    assert "NEW" in WD["fixes"]["remove_public_share"]["warning"]["en"]
    assert "NAUJ" in WD["fixes"]["remove_public_share"]["warning"]["lt"]


@pytest.mark.parametrize("gid", sorted(WD["guides"]))
def test_guides_have_steps(gid):
    g = WD["guides"][gid]
    bilingual(g["title"], gid)
    bilingual(g["steps"], gid)
    assert len(g["steps"]["en"]) == len(g["steps"]["lt"]), gid


def test_every_action_on_a_finding_resolves():
    ai_ids = {e["id"] for e in AI["entries"]}
    for f in FINDINGS:
        assert f.actions, f.id
        for a in f.actions:
            if a in ("acknowledge", "simulate_manual_step"):
                continue
            if a.startswith("guide:ai:"):
                assert a.split(":", 2)[2] in ai_ids, a
            elif a.startswith("guide:"):
                assert a.split(":", 1)[1] in WD["guides"], a
            else:
                assert a in fixes.HANDLERS, a
        if "acknowledge" in f.actions:
            assert f.kind in fixes.ACKNOWLEDGEABLE, f.kind
        if "simulate_manual_step" in f.actions:
            assert f.kind in fixes.MANUAL_STEPS, f.kind


@pytest.mark.parametrize("entry", AI["entries"], ids=lambda e: e["id"])
def test_ai_entries_bilingual_with_per_plan_answer(entry):
    bilingual(entry["title"], entry["id"])
    bilingual(entry["what"], entry["id"])
    assert entry["sources"]
    assert entry["editions"]
    for ed, row in entry["editions"].items():
        assert row["canTurnOff"] in ("yes", "no", "unclear", "n/a"), (entry["id"], ed)
        bilingual(row["how"], (entry["id"], ed))


def test_fixture_editions_are_in_the_ai_table():
    for sc in SCENARIOS:
        meta = json.loads((ROOT / "fixtures" / "watchdog" / sc / "start" / "meta.json").read_text())
        rows = [e for e in AI["entries"] if e["provider"] == meta["provider"]]
        assert rows and all(meta["edition"] in e["editions"] for e in rows), sc


@pytest.mark.parametrize("scope", sorted(SCOPES["scopes"]))
def test_google_scopes_bilingual(scope):
    s = SCOPES["scopes"][scope]
    assert s["risk"] in ("low", "medium", "high", "critical"), scope
    assert s["en"].strip() and s["lt"].strip(), scope


# ---- docs and safety -------------------------------------------------------------------

@pytest.mark.parametrize("name", ["setup-walkthrough", "what-is-simulated"])
def test_docs_exist_in_both_languages(name):
    en = (ROOT / "docs" / f"{name}.en.md").read_text(encoding="utf-8")
    lt = (ROOT / "docs" / f"{name}.lt.md").read_text(encoding="utf-8")
    assert en.count("\n## ") == lt.count("\n## "), name


def test_setup_walkthrough_states_the_token_model():
    en = (ROOT / "docs" / "setup-walkthrough.en.md").read_text(encoding="utf-8")
    assert "only **read**" in en and "never keeps permission to change" in en
    assert "not built yet" in en


def test_docs_contain_no_secrets():
    # IDs such as Microsoft's published permission GUIDs are public, not secrets.
    pat = re.compile(r"(client_secret\s*[:=]\s*\S|-----BEGIN|eyJ[A-Za-z0-9_-]{20,}|password\s*[:=]\s*\S)", re.I)
    for p in (ROOT / "docs").glob("*.md"):
        assert not pat.search(p.read_text(encoding="utf-8")), p.name


def test_appwatch_imports_no_network_clients():
    banned = {"urllib.request", "http.client", "requests", "httpx", "socket", "ssl", "smtplib",
              "ftplib", "msal", "google", "aiohttp"}
    for p in (ROOT / "appwatch").glob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                assert not any(n == b or n.startswith(b + ".") for b in banned), (p.name, n)
