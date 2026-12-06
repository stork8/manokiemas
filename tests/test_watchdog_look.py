"""The look: CSS-only score ring, icons, severity chips. No JavaScript, no inline styles, readable colours."""
import re
from pathlib import Path

import pytest

from appwatch import icons
from appwatch.paths import ROOT
from appwatch.watchdog import evaluate_workdir

CSS = (ROOT / "appwatch" / "static" / "app.css").read_text(encoding="utf-8")
sys_path = str(Path(__file__).parent)
import sys  # noqa: E402
sys.path.insert(0, sys_path)
from test_watchdog_consent import serve  # noqa: E402


def lum(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_ring_has_one_class_per_percent_and_no_script_or_inline_style_is_needed():
    for n in (0, 1, 50, 85, 100):
        assert re.search(rf"\.ring-{n} \{{ --p:{n}; \}}", CSS)
    assert "conic-gradient" in CSS and "calc(var(--p) * 1%)" in CSS


@pytest.mark.parametrize("scenario", ["ms-clinic", "ms-calm", "google-choir"])
def test_home_has_ring_with_text_alternative_icons_and_no_inline_style(tmp_path, scenario):
    with serve(tmp_path, scenario) as (app, get, post):
        for lang in ("en", "lt"):
            _, html, _ = get(f"/?lang={lang}")
            s = evaluate_workdir(app.workdir).score
            assert f'class="ring ring-{s.score} ring-{s.band}" role="img"' in html
            label = re.search(r'role="img" aria-label="([^"]+)"', html).group(1)
            assert str(s.score) in label and "100" in label
            assert "style=" not in html and "<script" not in html.lower() and "onclick" not in html.lower()
            svgs = re.findall(r"<svg[^>]*>", html)
            assert svgs and all('aria-hidden="true"' in x and 'focusable="false"' in x for x in svgs)
            # meaning is never only an icon or a colour: severity and band are also words
            assert re.search(r'class="sev sev-(high|medium|low|info)">.*?</svg>[^<]+</span>', html) or not s.reasons


def test_every_check_and_severity_and_band_has_an_icon():
    from appwatch.checks import CHECKS
    assert set(CHECKS) <= set(icons.CHECK_ICONS)
    assert {"high", "medium", "low", "info", "ok"} <= set(icons.SEVERITY_ICONS)
    assert set(icons.BAND_ICONS) == {"good", "attention", "act"}
    assert len(set(icons.SEVERITY_ICONS.values())) == len(icons.SEVERITY_ICONS)   # shapes differ, not only colours


def test_severity_labels_exist_in_both_languages():
    import json
    for lang in ("en", "lt"):
        d = json.loads((ROOT / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
        assert all(d[f"wd_sev_{k}"] for k in ("high", "medium", "low", "info"))


@pytest.mark.parametrize("fg,bg,minimum", [
    ("#ffffff", "#0f2b3a", 4.5),   # score number on the dark card
    ("#d3e3ec", "#0f2b3a", 4.5),   # small text on the dark card
    ("#7ee8b4", "#0f2b3a", 4.5), ("#ffd98a", "#0f2b3a", 4.5), ("#ffa3a3", "#0f2b3a", 4.5),   # band labels
    ("#3ddc97", "#0f2b3a", 3.0), ("#ffc857", "#0f2b3a", 3.0), ("#ff7a7a", "#0f2b3a", 3.0),   # ring colours
    ("#2c4a5c", "#0f2b3a", 1.3),   # the empty part of the ring (decorative; the number says the rest)
    ("#a3141c", "#ffffff", 4.5), ("#8a5a00", "#ffffff", 4.5), ("#0b4ea2", "#ffffff", 4.5),   # chips on white
    ("#1e6b33", "#ffffff", 4.5), ("#4a4a4a", "#ffffff", 4.5),
    ("#ffffff", "#0b4ea2", 4.5), ("#ffffff", "#a3141c", 4.5),   # button text
])
def test_colour_contrast(fg, bg, minimum):
    assert ratio(fg, bg) >= minimum, (fg, bg, ratio(fg, bg))
    # the colours used in the CSS file are the ones tested here
    assert fg.lower() in CSS.lower() or fg.lower() == "#ffffff"


def test_chip_colours_also_work_on_the_soft_card_background():
    assert ratio("#a3141c", "#f3f4f6") >= 4.5 and ratio("#0b4ea2", "#f3f4f6") >= 4.5
