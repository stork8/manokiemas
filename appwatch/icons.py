"""Small inline SVG icons: one per check, one per severity, one per band.

Drawn for this project (CC BY 4.0 with the rest of the content). They are inline so the page
needs no image files and no JavaScript, and they are always decorative (aria-hidden): the
meaning is always also in words next to them. Colour comes from CSS (currentColor).
"""

CHECK_ICONS = {
    # a shield with a tick
    "mfa": "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z M9 12l2 2 4-4",
    # a person
    "new_admin": "M12 4a3.5 3.5 0 100 7 3.5 3.5 0 000-7z M5 20c0-4 3-6 7-6s7 2 7 6",
    # an envelope with an arrow leaving it
    "forwarding": "M3 6h14v11H3z M3 7l7 5 7-5 M19 8l3 3-3 3",
    # four tiles (apps)
    "new_app": "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M15 15h4v4h-4z",
    # a globe (open to the world)
    "public_share": "M12 3a9 9 0 100 18 9 9 0 000-18z M3 12h18 M12 3c3 3 3 15 0 18 M12 3c-3 3-3 15 0 18",
    # an open padlock
    "app_consent": "M6 11h12v9H6z M8 11V8a4 4 0 017-2.6",
    # a sparkle
    "ai_settings": "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z",
    # a clipboard with lines
    "audit_logging": "M7 4h10v17H7z M10 8h4 M10 12h4 M10 16h2",
}

SEVERITY_ICONS = {
    # triangle with an exclamation mark
    "high": "M12 3l10 18H2z M12 10v4 M12 17.5v.5",
    # circle with an exclamation mark
    "medium": "M12 3a9 9 0 100 18 9 9 0 000-18z M12 8v5 M12 16v.5",
    # circle with a small dot and line (information)
    "low": "M12 3a9 9 0 100 18 9 9 0 000-18z M12 11v6 M12 7.5v.5",
    # dashed circle
    "info": "M12 3a9 9 0 100 18 9 9 0 000-18z M8 12h8",
    # circle with a tick
    "ok": "M12 3a9 9 0 100 18 9 9 0 000-18z M8 12l3 3 5-6",
}

BAND_ICONS = {
    "good": CHECK_ICONS["mfa"],
    "attention": SEVERITY_ICONS["high"],
    "act": "M8 3h8l5 5v8l-5 5H8l-5-5V8z M9 9l6 6 M15 9l-6 6",   # a stop sign with a cross
}

ALL = {**{f"check-{k}": v for k, v in CHECK_ICONS.items()},
       **{f"sev-{k}": v for k, v in SEVERITY_ICONS.items()},
       **{f"band-{k}": v for k, v in BAND_ICONS.items()}}


def svg(name: str) -> str:
    """Decorative icon by name, e.g. 'check-mfa', 'sev-high', 'band-good'."""
    d = ALL[name]
    return (f'<svg class="icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" '
            f'focusable="false"><path d="{d}"/></svg>')
