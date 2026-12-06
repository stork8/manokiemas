import json
import re

import pytest

from appwatch.i18n import PLURAL_CATEGORIES, SUPPORTED, Translator, load_locale, plural_category
from appwatch.paths import ROOT

PLACEHOLDER = re.compile(r"\{(\w+)\}")


def test_every_key_in_both_languages():
    en, lt = load_locale("en"), load_locale("lt")
    assert set(en) == set(lt), set(en) ^ set(lt)


@pytest.mark.parametrize("lang", SUPPORTED)
def test_no_empty_strings_and_plurals_complete(lang):
    for key, value in load_locale(lang).items():
        if isinstance(value, dict):
            assert set(value) == set(PLURAL_CATEGORIES[lang]), key
            assert all(v.strip() for v in value.values()), key
        else:
            assert value.strip(), key


def test_placeholders_match_between_languages():
    en, lt = load_locale("en"), load_locale("lt")
    for key in en:
        e_vals = en[key].values() if isinstance(en[key], dict) else [en[key]]
        l_vals = lt[key].values() if isinstance(lt[key], dict) else [lt[key]]
        e_ph = set().union(*(set(PLACEHOLDER.findall(v)) for v in e_vals))
        l_ph = set().union(*(set(PLACEHOLDER.findall(v)) for v in l_vals))
        assert e_ph == l_ph, key


def test_all_keys_used_in_code_exist():
    code = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "appwatch").glob("*.py"))
    used = set(re.findall(r"""\bt\(\s*["']([a-z_]+)["']""", code))
    used |= set(re.findall(r"""\.plural\(\s*["']([a-z_]+)["']""", code))
    en = load_locale("en")
    # Keys built at run time (e.g. t("wd_band_" + band)) are checked in test_watchdog_i18n.py
    used = {k for k in used if not k.endswith("_")}
    assert used, "found no translation calls"
    assert used <= set(en), used - set(en)


@pytest.mark.parametrize("n,cat", [(1, "one"), (2, "few"), (5, "few"), (9, "few"), (10, "many"),
                                   (11, "many"), (12, "many"), (19, "many"), (20, "many"),
                                   (21, "one"), (22, "few"), (111, "many")])
def test_lithuanian_plural_rules(n, cat):
    assert plural_category("lt", n) == cat


def test_plural_rendering():
    assert Translator("en").plural("gap_days", 1).endswith("1 day ago")
    assert Translator("en").plural("gap_days", 5).endswith("5 days ago")
    assert Translator("lt").plural("gap_days", 5).endswith("5 dienas")
    assert Translator("lt").plural("gap_days", 21).endswith("21 dieną")
    assert Translator("lt").plural("gap_days", 10).endswith("10 dienų")


def test_unsupported_language():
    with pytest.raises(ValueError):
        Translator("de")
