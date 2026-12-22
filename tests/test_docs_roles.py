"""The docs carry the admin roles and the 'simulated sign-in' honesty notes, in both languages."""
from appwatch.paths import ROOT

D = ROOT / "docs"


def read(name):
    return (D / name).read_text(encoding="utf-8")


def test_roles_are_in_the_setup_guide_in_both_languages():
    for name in ("setup-walkthrough.en.md", "setup-walkthrough.lt.md"):
        t = read(name)
        assert "Privileged Role Administrator" in t
        assert "Cloud Application Administrator" in t and "Application Administrator" in t
        assert "Conditional Access Administrator" in t


def test_readme_links_to_the_roles_section_and_the_heading_exists():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "setup-walkthrough.en.md#admin-roles-each-fix-needs-for-it-helpers" in readme
    assert "## Admin roles each fix needs (for IT helpers)" in read("setup-walkthrough.en.md")


def test_what_is_simulated_says_the_sign_in_step_is_a_picture_in_both_languages():
    assert "sign in and approve" in read("what-is-simulated.en.md") and "SIMULATED" in read("what-is-simulated.en.md")
    assert "IMITACIJA" in read("what-is-simulated.lt.md")


def test_readme_levels_match_the_code():
    from appwatch import fixes
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    row1 = next(l for l in readme.splitlines() if l.startswith("| 1 |"))
    assert "Pause an app's sign-in" in row1 and "inbox rule" in row1 and "Gmail" not in row1
    row2 = next(l for l in readme.splitlines() if l.startswith("| 2 |"))
    assert "Gmail auto-forwarding" in row2 and "cannot be undone" in row2
    assert {k for k, h in fixes.HANDLERS.items() if h.level == 1} == {"disable_app_signin", "disable_inbox_rule"}
