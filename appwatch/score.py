"""The safety score: 100 minus one deduction per check that found something.

THE WEIGHTS ARE EXAMPLE WEIGHTS, NOT RESEARCH. They exist so the prototype can show
how a score with short reasons would feel. Every page that shows a number says so.
A check deducts the weight of its worst open finding (not the sum), so ten public
files do not drown out one new admin.
"""
from dataclasses import dataclass, field

from .checks import CHECKS, FOUND, NOT_CHECKED

EXAMPLE_WEIGHTS = {
    "secdef_turned_off": 20,
    "secdef_off": 15,
    "twosv_turned_off": 20,  # Google: 2-Step Verification no longer enforced for someone
    "twosv_off": 15,
    "new_admin": 15,
    "inbox_rule": 15,
    "smtp_forwarding": 15,
    "gmail_forwarding": 15,
    "new_app_risky": 15,
    "new_app": 10,
    "microsoft_app": 0,      # explained, not alarming
    "audit_off": 10,         # Microsoft: auditing not switched on
    "public_share": 10,
    "public_share_google": 10,
    "user_consent_legacy": 5,
    "user_consent": 3,
    "ai_setting": 5,         # applies here and the org can (or may be able to) turn it off
    "ai_setting_info": 0,    # does not apply in this region, or the edition cannot turn it off
}
MAX_REASONS = 5
BANDS = ((80, "good"), (50, "attention"), (0, "act"))

# Open findings of these kinds are "high risk": while one is open the band can never be
# "good", whatever the number says (a public link or a stray forwarding rule is not
# "looking good"). The number itself is not changed.
HIGH_RISK_KINDS = {"secdef_turned_off", "twosv_turned_off", "new_admin", "inbox_rule",
                   "smtp_forwarding", "gmail_forwarding", "public_share", "public_share_google"}


def is_high_risk(f) -> bool:
    return f.kind in HIGH_RISK_KINDS or (f.kind == "new_app" and bool(f.data.get("risky")))


# Findings a person may mark as "expected / reviewed" (local only, undoable).
ACKNOWLEDGEABLE = {"new_admin", "microsoft_app", "ai_setting"}


def weight_of(f) -> int:
    d = f.data
    if f.kind == "new_app":
        return EXAMPLE_WEIGHTS["new_app_risky" if d.get("risky") else "new_app"]
    if f.kind == "user_consent":
        return EXAMPLE_WEIGHTS["user_consent_legacy" if d.get("legacy") else "user_consent"]
    if f.kind == "ai_setting":
        if d.get("applies") and d.get("can_turn_off") in ("yes", "unclear"):
            return EXAMPLE_WEIGHTS["ai_setting"]
        return EXAMPLE_WEIGHTS["ai_setting_info"]
    return EXAMPLE_WEIGHTS[f.kind]


@dataclass
class Reason:
    check: str
    deduction: int
    findings: list          # open findings for this check, worst first


@dataclass
class ScoreResult:
    score: int
    band: str
    reasons: list           # top MAX_REASONS, biggest deduction first
    more_reasons: list      # the rest with a deduction > 0
    results: list           # CheckResult for every check
    open_findings: list
    acknowledged: list      # findings marked expected/reviewed
    not_checked: list = field(default_factory=list)
    capped_by: list = field(default_factory=list)   # open high-risk findings that capped the band

    @property
    def band_capped(self) -> bool:
        return bool(self.capped_by) and self.score >= BANDS[0][0]


def compute(results, acknowledged_ids=frozenset()) -> ScoreResult:
    order = {c: i for i, c in enumerate(CHECKS)}
    reasons, open_f, acked = [], [], []
    for r in results:
        if r.status != FOUND:
            continue
        mine = []
        for f in r.findings:
            (acked if f.id in acknowledged_ids else mine).append(f)
        open_f += mine
        mine.sort(key=weight_of, reverse=True)
        if mine and weight_of(mine[0]) > 0:
            reasons.append(Reason(r.check, weight_of(mine[0]), mine))
    reasons.sort(key=lambda x: (-x.deduction, order.get(x.check, len(order))))
    score = max(0, 100 - sum(x.deduction for x in reasons))
    band = next(name for floor, name in BANDS if score >= floor)
    high = [f for f in open_f if is_high_risk(f)]
    if high and band == "good":
        band = "attention"
    return ScoreResult(score, band, reasons[:MAX_REASONS], reasons[MAX_REASONS:], results,
                       open_f, acked, [r for r in results if r.status == NOT_CHECKED], high)
