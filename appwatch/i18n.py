"""Tiny i18n layer: JSON locale files, {placeholder} formatting, plural rules."""
import json
from pathlib import Path

from .paths import LOCALES_DIR

SUPPORTED = ("en", "lt")

# Plural categories each language needs (CLDR cardinal rules, integers only).
PLURAL_CATEGORIES = {"en": ("one", "other"), "lt": ("one", "few", "many")}


def plural_category(lang: str, n: int) -> str:
    n = abs(int(n))
    if lang == "lt":
        if n % 10 == 1 and n % 100 not in range(11, 20):
            return "one"
        if n % 10 in range(2, 10) and n % 100 not in range(11, 20):
            return "few"
        return "many"
    return "one" if n == 1 else "other"


def load_locale(lang: str, locales_dir: Path = LOCALES_DIR) -> dict:
    if lang not in SUPPORTED:
        raise ValueError(f"Unsupported language {lang!r}; choose one of {SUPPORTED}")
    with open(Path(locales_dir) / f"{lang}.json", encoding="utf-8") as f:
        return json.load(f)


class Translator:
    def __init__(self, lang: str, locales_dir: Path = LOCALES_DIR):
        self.lang = lang
        self.strings = load_locale(lang, locales_dir)

    def __call__(self, key: str, **kw) -> str:
        value = self.strings[key]  # KeyError on purpose: missing keys are bugs
        if isinstance(value, dict):
            raise TypeError(f"{key} is a plural string; use .plural()")
        return value.format(**kw) if kw else value

    def plural(self, key: str, n: int, **kw) -> str:
        forms = self.strings[key]
        return forms[plural_category(self.lang, n)].format(n=n, **kw)
