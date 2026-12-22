"""Language-aware helpers shared by the text and HTML renderers."""
from dataclasses import dataclass
from datetime import datetime

from . import diff as D
from .catalogue import Catalogue
from .consent import FAIL, evaluate
from .diff import LOCAL_TZ, DiffResult
from .i18n import Translator
from .risk import Assessment, assess


@dataclass
class Report:
    diff: DiffResult
    assessment: Assessment
    consent: list
    catalogue: Catalogue
    generated_at: datetime

    @property
    def consent_failures(self):
        return [c for c in self.consent if c.status == FAIL]


def build_report(diff: DiffResult, catalogue: Catalogue, generated_at: datetime | None = None) -> Report:
    return Report(diff=diff, assessment=assess(diff, catalogue),
                  consent=evaluate(catalogue.consent_checks, diff.latest),
                  catalogue=catalogue,
                  generated_at=generated_at or datetime.now(LOCAL_TZ))


def fmt_time(dt: datetime) -> str:
    return dt.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M")


def gap_heading(t: Translator, gap: D.Gap) -> str:
    if gap.days == 0:
        return t("gap_same_day")
    return t.plural("gap_days", gap.days)


def gap_window(t: Translator, gap: D.Gap) -> str:
    return t("gap_window", previous=fmt_time(gap.previous), latest=fmt_time(gap.latest))


def coverage(t: Translator, access) -> str:
    if access.kind == "application":
        return t("coverage_app_only")
    if access.all_users:
        return t("coverage_all_users")
    return t("coverage_some_users", count=access.user_count)


def change_text(t: Translator, change: D.Change) -> str:
    if change.type in (D.MORE_USERS, D.FEWER_USERS):
        before = t("coverage_all_users") if change.before.all_users else str(change.before.user_count)
        after = t("coverage_all_users") if change.after.all_users else str(change.after.user_count)
        return t(f"change_{change.type}", before=before, after=after)
    return t(f"change_{change.type}")


def publisher_text(t: Translator, app, catalogue: Catalogue) -> str:
    if catalogue.is_microsoft_owned(app):
        return t("publisher_microsoft")
    if app.verified_publisher:
        return t("publisher_verified", name=app.verified_publisher)
    return t("publisher_unverified")


def explain(catalogue: Catalogue, t: Translator, access) -> str:
    entry = catalogue.permission(access.permission)
    if not entry or access.kind not in entry["explain"][t.lang]:
        return t("perm_unknown")
    return entry["explain"][t.lang][access.kind]


def why(catalogue: Catalogue, t: Translator, permission: str) -> str | None:
    entry = catalogue.permission(permission)
    return entry["whyItMatters"][t.lang] if entry else None


def reference(catalogue: Catalogue, permission: str) -> str | None:
    entry = catalogue.permission(permission)
    return entry["reference"] if entry else None


def risk_label(t: Translator, level) -> str:
    return t(f"risk_{level or 'unknown'}")


def fill_consent_link(text: str, t: Translator, html: bool = False) -> str:
    label = t("section_consent_question")
    if html:
        replacement = f'<a href="#consent">{_escape(label)}</a>'
        return text.replace("{consent_link}", replacement)
    return text.replace("{consent_link}", f"“{label}”")


def _escape(s: str) -> str:
    from html import escape
    return escape(s, quote=True)


# Kinds of removal advice. Generic Microsoft-owned apps must not be offered disable/delete.
THIRD_PARTY = "third_party"
MS_ADMIN_TOOL = "microsoft_admin_tool"
MS_OWNED = "microsoft_owned"


def revoke_kind(catalogue: Catalogue, app) -> str:
    if catalogue.is_microsoft_admin_tool(app):
        return MS_ADMIN_TOOL
    if catalogue.is_microsoft_owned(app):
        return MS_OWNED
    return THIRD_PARTY


def revoke_guide(catalogue: Catalogue, t: Translator, app, html: bool = False):
    """Return (kind, heading, steps, advanced) in the report language.

    Generic Microsoft-owned apps get a safety note and no disable/delete steps.
    Allowlisted Microsoft admin/developer tools get cautious, non-disable advice.
    Third-party apps keep disable, then delete, then the consent-settings warning.
    """
    steps = catalogue.revoke["steps"]
    name = app.name
    kind = revoke_kind(catalogue, app)
    if kind == MS_OWNED:
        return kind, t("label_microsoft_leave_alone"), list(steps["microsoft_owned_note"][t.lang]), []
    if kind == MS_ADMIN_TOOL:
        body = [s.replace("{app}", name) for s in steps["microsoft_admin_tool"][t.lang]]
        return kind, t("label_ask_it_helper"), body, []
    out = [s.replace("{app}", name) for s in steps["open"][t.lang]]
    out.extend(steps["disable_signin"][t.lang])
    out.extend(steps["delete_app"][t.lang])
    out.extend(steps["after"][t.lang])  # may contain {consent_link}
    return kind, t("label_revoke"), out, list(steps["advanced"][t.lang])


def revoke_links(catalogue: Catalogue, kind: str = THIRD_PARTY) -> list:
    basis = catalogue.revoke.get("basis", {})
    by_kind = basis.get("urlsByKind") or {}
    if kind in by_kind:
        return list(by_kind[kind])
    return list(basis.get("urls", []))
