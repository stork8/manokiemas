"""Catch Lithuanian text that says something different from the English.

This cannot prove a translation is right (a native speaker still has to review it),
but it catches the classic slips: a negation added or lost, a number that differs,
and a few key phrases in the strings people rely on to decide ("what changes for your
staff", undo promises, warnings). Found because one line said "keep access" in English
and "will lose access" in Lithuanian.
"""
import json
import re

import pytest

from appwatch.i18n import load_locale
from appwatch.paths import ROOT

EN, LT = load_locale("en"), load_locale("lt")


def _load(name):
    return json.loads((ROOT / "catalogue" / name).read_text(encoding="utf-8"))


def pairs():
    """Every (label, english, lithuanian) pair the interface or catalogue can show."""
    out = []
    for k in EN:
        if not k.startswith("wd_"):
            continue
        if isinstance(EN[k], dict):
            e = " ".join(EN[k].values())
            l = " ".join(LT[k].values())
            out.append((k, EN[k]["other"], LT[k]["many"]))   # same sentence, plural forms
        else:
            out.append((k, EN[k], LT[k]))

    def walk(path, node):
        if isinstance(node, dict) and set(node) >= {"en", "lt"}:
            e, l = node["en"], node["lt"]
            if isinstance(e, list):
                assert len(e) == len(l), path
                out.extend((f"{path}[{i}]", a, b) for i, (a, b) in enumerate(zip(e, l)))
            else:
                out.append((path, e, l))
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(f"{path}.{k}", v)
    walk("watchdog", _load("watchdog.json"))
    walk("ai", _load("ai-settings.json")["entries"] and {e["id"]: e for e in _load("ai-settings.json")["entries"]})
    for scope, v in _load("google-scopes.json")["scopes"].items():
        out.append((f"scope.{scope}", v["en"], v["lt"]))
    return out


PAIRS = pairs()

EN_NEG = re.compile(r"\b(not|no|never|cannot|nothing|nobody|without|none|neither|nor)\b|n't\b", re.I)

# Lithuanian words that negate. Every word starting with "ne" or "nė" in the text must be
# classified below, so a new one cannot slip through unreviewed.
NEG_LT = {
    "ne", "nei", "nebemažins", "nesakome", "neišbandėme", "nenurodoma", "nesaugomas", "nesikreipia", "netikrinome", "netyrėme", "nėra", "negali", "negalima", "neprivalo", "neprivalomas", "nebeprivalo",
    "nebegalės", "nebe", "nebeveikia", "nebeveiks", "nebepasieks", "nebepersiunčiama",
    "nebesiunčiami", "nebemažina", "nemažina", "nebeliko", "nebeaktualus", "nebuvo", "nedarė",
    "neatšaukiami", "neišbandyta", "neišjunkite", "neišspręsta", "neištrinama", "neištrindamas",
    "nekeičia", "neklausdami", "neleidžia", "neleisti", "nematyti", "nepakeista", "nepaliečiami",
    "nepasikeitė", "nepatikrinta", "nepavyko", "nepašalina", "neprijungs", "neprijungta",
    "neprijungtų", "nebeprijungta", "neprisijungus", "neprisijungęs", "neprisijunkite",
    "neradome", "nerasta", "nerastas", "nereikia", "nesikeičia", "nesiunčiama", "nesiūlomas",
    "nesiūlome", "neskaito", "neskaitomi", "netaikoma", "netaikomas", "neteks", "netenka",
    "netikrinamas", "netikrinta", "neturi", "neturėjo", "neveiks", "neįsigaliojo", "nežino",
    "neaišku", "nesiunčiami", "nebesiunčiami", "nepatvirtinome", "nepatikrinome",
    "nepaaiškinta", "nenaudoti", "neapima", "nepatvirtintas", "nebegalima", "nebevyks",
    "neturėtų", "nebus", "negalėtų", "nematote", "neregistruoja", "nesaugo", "netikrinama",
    "neįjungia", "neįjungtas",
}
# "ne…" words that are not a negation of the sentence (free, unwanted, unexpected, ...).
NOT_NEG_LT = {
    "neapdorotas",   # "raw" (unprocessed), not a negation
    "nes", "neseniai", "net", "new", "nemokamame", "nemokamoje", "nemokamą", "nemokamas",
    "nepageidaujamų", "netikėtas", "nebrangiai", "neatsirado", "nebelėti", "negrįžtamą",
    "nenustatyta", "nepatvirtintų", "nepakitę", "nepavojingi", "nebent", "nemokamai", "nemokama",
}
# English negation with no Lithuanian one, or the reverse, that is correct. Say why.
EXCEPTIONS = {}


def lt_words(text):
    return re.findall(r"[^\W\d_]+", text.lower())


# Words that carry a negative meaning without being a plain negation. They keep honest
# translations from tripping the check (English "stops" is Lithuanian "nebe…", English
# "without" is "be", "off" is "išjungta").
EN_NEG_LIKE = re.compile(
    r"\b(stop|stops|stopped|lose|loses|lost|block|blocks|blocked|off|remove|removes|removed|"
    r"delete|deletes|deleted|unverified|unclear|unable|prevent|prevents|until)\b", re.I)
LT_NEG_LIKE = {"be", "nes"}
LT_NEG_LIKE_PREFIXES = ("išjung", "užblokuo", "pašalin", "ištrin", "netikėt", "nemokam", "nepa")


def lt_words(text):
    return re.findall(r"[^\W\d_]+", text.lower())


def lt_has_negation(text):
    return any(w in NEG_LT for w in lt_words(text))


def lt_has_negation_like(text):
    return any(w in NEG_LT or w in LT_NEG_LIKE or w.startswith(LT_NEG_LIKE_PREFIXES)
               for w in lt_words(text))


def en_has_negation(text):
    return bool(EN_NEG.search(text))


def en_has_negation_like(text):
    return bool(EN_NEG.search(text) or EN_NEG_LIKE.search(text))


def test_every_ne_word_is_classified():
    unknown = set()
    for _, _, l in PAIRS:
        for w in lt_words(l):
            if re.match(r"n[eė]", w) and w not in NEG_LT and w not in NOT_NEG_LT:
                unknown.add(w)
    assert not unknown, (
        "Classify these Lithuanian words as a negation (NEG_LT) or not (NOT_NEG_LT), "
        f"after checking the English meaning: {sorted(unknown)}")


@pytest.mark.parametrize("label,en,lt", PAIRS, ids=[p[0] for p in PAIRS])
def test_negation_matches(label, en, lt):
    """A plain negation on one side needs a negative meaning on the other."""
    if label in EXCEPTIONS:
        return
    msg = f"{label}\nEN: {en}\nLT: {lt}"
    if lt_has_negation(lt):
        assert en_has_negation_like(en), "Lithuanian negates, English does not:\n" + msg
    if en_has_negation(en):
        assert lt_has_negation_like(lt), "English negates, Lithuanian does not:\n" + msg


@pytest.mark.parametrize("label,en,lt", PAIRS, ids=[p[0] for p in PAIRS])
def test_numbers_match(label, en, lt):
    # "2-Step Verification" is a product name; Lithuanian says "dviejų veiksmų".
    nums = lambda t: sorted(re.findall(r"(?<![\w{])\d+(?![\w}])", t.replace("2-Step", "")))  # noqa: E731
    assert nums(en) == nums(lt), f"{label}\nEN: {en}\nLT: {lt}"


# Key phrases for the strings people decide on. (label, English must contain, Lithuanian must contain,
# Lithuanian must NOT contain)
KEY_PHRASES = [
    ("watchdog.fixes.remove_public_share.does", "keep it", "išlaiko", "neteks"),
    ("watchdog.fixes.remove_public_share.warning", "NEW link", "NAUJA nuoroda", None),
    ("watchdog.fixes.remove_public_share.warning", "assume", "Manome", None),
    ("watchdog.fixes.disable_app_signin.does", "new sign-ins", "nauji prisijungimai", None),
    ("watchdog.fixes.disable_app_signin.does", "Nothing is deleted", "Niekas neištrinama", None),
    ("watchdog.fixes.disable_inbox_rule.does", "without deleting", "neištrindamas", None),
    ("watchdog.fixes.revoke_google_token.warning", "cannot be undone", "atšaukti negalima", None),
    ("watchdog.fixes.block_user_consent.does", "keep it", "išlaiko", "netenka"),
    ("watchdog.fixes.delete_app.does", "30 days", "30 dienų", None),
    ("watchdog.fixes.enable_security_defaults.staff[0]", "14 days", "14 dienų", None),
    ("watchdog.fixes.remove_admin_role.does", "stay as they are", "lieka nepakitę", None),
    ("wd_cannot_undo", "cannot be undone", "atšaukti negalima", None),
    ("wd_can_undo", "can undo", "galėsite atšaukti", None),
    ("wd_gap_beyond_7", "who did it", "kas tai padarė", None),
    ("wd_gap_beyond_7", "still catch every change", "pastebime kiekvieną pakeitimą", None),
]


@pytest.mark.parametrize("label,en_has,lt_has,lt_not", KEY_PHRASES,
                         ids=[f"{k[0]}:{k[1]}" for k in KEY_PHRASES])
def test_key_phrases(label, en_has, lt_has, lt_not):
    pair = next(p for p in PAIRS if p[0] == label)
    assert en_has in pair[1], f"English changed: {label}"
    assert lt_has in pair[2], f"Lithuanian lost its key phrase {lt_has!r}: {pair[2]}"
    if lt_not:
        assert lt_not not in pair[2], f"Lithuanian contains {lt_not!r}: {pair[2]}"


def test_the_contradiction_that_was_found_cannot_come_back():
    """Regression: the EN said people inside keep access; the LT said they lose it."""
    does = _load("watchdog.json")["fixes"]["remove_public_share"]["does"]
    assert "keep it" in does["en"] and "neteks" not in does["lt"]
