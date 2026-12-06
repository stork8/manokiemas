# Progress log

All times Europe/Vilnius.

## 2026-12-06

- **21:00** Started after Critic signed off `decision.md`. Read sections 1–9 and the two amendments
  (catalogue written from the Graph permissions reference, not copied; compare with the previous
  snapshot and state the gap in days). Chose Python 3 standard library + pytest; catalogue as JSON.
- **21:00–21:05** Checked sources on Microsoft Learn / GitHub (6 Dec 2026): Graph permission IDs and
  "admin consent required" flags; Graph Explorer and Graph Command Line Tools appIds; Entra revoke and
  disable-sign-in steps; ScubaGear MS.AAD.5.1–5.3 and its CC0 licence; `defaultUserRolePermissions`.
- **21:01** `git init`; synthetic fixtures generator (`fixtures/make_fixtures.py`): fictional "Example
  Community Clinic", scenarios `clinic-week` (5-day gap, new unverified app with Mail.ReadWrite /
  Mail.Send / Files.ReadWrite.All, NewsletterSync widened with Mail.Send, one app removed) and
  `clinic-quiet` (no change).
- **21:02–21:06** Catalogue (12 permissions EN+LT, 3 Microsoft apps, 3 ScubaGear-derived consent checks,
  revoke steps), locales EN/LT, and the `appwatch` package: snapshot loader, diff with Vilnius
  calendar-day gap, risk ranking, consent checks, text/JSON/HTML renderers, CLI.
- **21:07** First end-to-end run works on `clinic-week` and `clinic-quiet`.
- **Finding:** `GET /policies/authorizationPolicy` needs `Policy.Read.All` (per Microsoft's API page);
  the agreed scopes (`Directory.Read.All`, `Application.Read.All`) don't cover consent checks 5.1/5.2.
  Written up in `docs/sign-in-design.md`. Needs a decision.
- **21:09** Tests written: 97 pass. Checked that the tests catch bugs by breaking the gap calculation
  (13 failures) and deleting one LT key (2 failures), then restoring.
- **21:10** Tried to screenshot the HTML report with headless Chrome for a visual check; Chrome hung
  and wrote no file. HTML is checked by tests only, not visually.
- **21:15** README, NOTICE, licences (Apache-2.0 root, CC BY 4.0 in `catalogue/`), fixtures README,
  sign-in design note (MSAL interactive + PKCE + localhost, never device code). Sample reports
  generated into `sample-reports/`.


- **21:16–21:20** Follow-up agreed with Critic: add `Policy.Read.All` as a third delegated read-only
  scope (still one admin-consent click). Updated `docs/sign-in-design.md` and the README so the
  earlier "scope gap / decision needed" wording is gone. Added a `Policy.Read.All` catalogue entry
  (own words, link to the reference). Regenerated fixtures so both clinic-week and clinic-quiet
  snapshots include Graph v1.0-shaped `authorizationPolicy` (with
  `defaultUserRolePermissions.permissionGrantPoliciesAssigned`) and `adminConsentRequestPolicy`
  (with a reviewer on the tightened quiet-scenario policy). The loader also accepts the beta field
  name `permissionGrantPolicyIdsAssignedToDefaultUserRole` if a later snapshot uses it; fixtures
  stay on the v1.0 name. All three consent checks now evaluate when policy data is present (week:
  three FIX; quiet: three OK) and show "Not checked" only when the policy file or field is missing
  — both paths are tested. The question "Can staff connect apps on their own?" / "Ar darbuotojai
  gali patys prijungti programėles?" sits near the top of the EN and LT reports, with a clear line
  that the kit only reads policy and settings and changes nothing. Sample reports regenerated.
  Tests: 101 passed.


- **21:20–21:25** Two credibility fixes from Critic after reading the English report.
  1) Microsoft first-party apps are now detected by `appOwnerOrganizationId` against a sourced
     list in `catalogue/microsoft-tenants.json`: `f8cdef31-…` (Microsoft Services) and
     `72f988bf-…` (Microsoft). Both IDs are documented on Microsoft Learn (checked 6 Dec 2026).
     Matching apps show “Made by Microsoft” / “Sukurta „Microsoft“”, not an unverified warning.
     Grants are still listed and explained; the priority score subtracts 20 so they are not
     treated as alarming. Detection is never by display name. Fixtures: Microsoft Graph uses the
     Services tenant; Graph Command Line Tools uses the Microsoft tenant listed for that app.
     The list is not claimed complete; IDs were not confirmed on a live tenant.
  2) Removal steps rewritten. Main path is now: reversible disable of “Enabled for users to
     sign-in?”, then Delete on the same Properties page (with a 30-day recycle bin and a link to
     Microsoft Learn). Staff can re-approve unless consent settings are fixed (link to that
     section). PowerShell/Graph is only an optional advanced note. First-party Microsoft apps
     cannot be deleted from the admin centre (documented); the report says so instead of offering
     Delete. Official docs say removing the service principal takes away the app's access after
     consent; they do not use the exact sentence “this deletes all of its grants”.
  Sample reports regenerated. Tests: 113 passed.


- **21:25–21:31** Safety fix from Critic: do not tell admins to turn off sign-in for Microsoft-owned
  apps by default (disabling the wrong first-party service principal can break email, Teams or
  sign-in). Three paths, in EN and LT:
  1) Generic Microsoft-owned apps: the report explains the grant only. No disable or delete steps.
     A short note says these are Microsoft's own services and switching them off can break email or
     sign-in. Grounded in official docs that tokens are not issued when “Enabled for users to
     sign-in?” is No; there is no formal Learn article titled as a blanket “do not disable
     first-party apps” rule, and Outlook/Teams breakage was not reproduced here.
  2) Microsoft-owned admin or developer tools, from a small sourced allowlist in
     `catalogue/microsoft-admin-tools.json` (matched by `appId` *and* a Microsoft owner tenant):
     Microsoft Graph Command Line Tools (`14d82eec-…`) and Graph Explorer (`de8bc8b5-…`), both
     documented on Microsoft Learn (checked 6 Dec 2026). Advice is “Ask your IT helper first” /
     “Pirmiausia pasitarkite su IT pagalbininku”: review who uses it, remove the user's or tenant's
     delegated grant, or set “Assignment required?”. Tenant-wide disable of sign-in is not the
     default advice (the text says not to set it to No). Microsoft Graph PowerShell is noted as
     sharing the Command Line Tools application ID; official Graph PowerShell authentication docs
     do not state that ID, so the alias is unverified there.
  3) Third-party apps are unchanged: reversible disable, then delete the enterprise app, then the
     consent-settings warning. PowerShell remains optional advanced.
  Tests cover all three paths (generic Microsoft-owned, allowlisted admin tool, third-party).
  Sample reports regenerated (clinic-week inventory shows the cautious note on Graph Command Line
  Tools; the generic leave-alone path is covered by tests, not by the week fixtures, which have no
  non-allowlisted Microsoft-owned client). Tests: 120 passed.

### Not done / open

- No live sign-in or Graph calls (by design for this phase). The three-scope design
  (`Directory.Read.All`, `Application.Read.All`, `Policy.Read.All`) is agreed but untested on a
  real tenant.
- Admin consent to an unverified multi-tenant app: still unconfirmed, needs a test tenant.
- Lithuanian text not reviewed by a native speaker.
- HTML not yet checked by a person in a browser or with a screen reader.
- No scheduler or notification delivery.
- Microsoft first-party tenant list may be incomplete; IDs not confirmed on a live tenant.
- Delete / disable-sign-in steps (third-party path) not clicked through on a live tenant. Effect
  on existing tokens after deletion not verified here.
- Admin-tools allowlist is short and may be incomplete. Graph PowerShell sharing the Command
  Line Tools application ID is not stated on the official Graph PowerShell authentication page.
  Assignment-required and grant-revocation steps not clicked through on a live tenant.

## 2026-12-07: watchdog rebuild (decision.md v2)

Scout's new `decision.md` (score + watchdog, three fix levels, Microsoft and Google) replaced the app-inventory decision. Pijus asked for the full product, not an MVP, still on local fixtures only. decision.md was not edited.

- **00:07** Synthetic watchdog fixtures for Microsoft 365 (`18b0d70`).
- **00:20** Engine: day-by-day timelines with "computer off" days, baseline from the first check, seven checks for Microsoft and five plus AI for Google, example-weight score with top-5 reasons, fix levels 1–3, acknowledge, undo with drift check, local change log with before-state written first (`f32d03d`).
- **00:25** Local web page on 127.0.0.1 (stdlib `http.server`, no JavaScript, strict CSP, CSRF token, Host check) and CLI commands (`661b4f8`).
- **00:27–00:32** Tests for checks, score, fixes, daily run, web page, CLI, and EN/LT completeness of every string and catalogue entry (`8ae8fad`, `15913d2`, `ef8a181`, `874a869`).
- **00:30** Setup walkthrough and "what is real" pages in English and Lithuanian, including the stored-read-token model (`cf0cb77`).
- **00:32–00:36** Checked the pages in headless Chrome (screenshots, not a person): fixed the confirm-page layout and the English confirm title; AI items now show the EN/LT catalogue title; static exports inline their CSS and open from disk; sample pages for the three scenarios (`f97d47d`, `3ab0fc5`, `8940e93`).
- **00:37** New README; the earlier app-inventory README moved to `docs/app-inventory-check.md`; version 0.2.0 (`bde6be7`).
- Tests: 326 passed (includes the 120 earlier app-inventory tests).

Sources checked on Microsoft Learn and Google support (7 Dec 2026): permission scopes for each Graph request in the log (messageRule update, security-defaults PATCH, servicePrincipal update, authorizationPolicy, permission delete, directoryRole member `/$ref`), admin role template IDs, security defaults vs Conditional Access, Set-Mailbox forwarding parameters, Message Center MC980252 and MC1152323, Gemini per-edition controls and Gemini in Chrome.

### Not done / open (watchdog)

- No sign-in, Graph or Google API calls, stored token or real scheduler. Everything runs on hand-written fixtures.
- Delegated access to other staff members' mail rules and files is unproven (may need application permissions; Google needs domain-wide delegation for Gmail settings and other users' Drive files). Needs a test tenant.
- Not verified: deleted-app restore bringing back grants; link URL after undoing a share removal (treated as a new URL); MC980252 "can Business Basic unpin Copilot Chat" (Learn page is inconsistent, marked unclear); Gemini off switch on Business Starter (marked unclear).
- Not checked: Conditional Access detail, audit logs ("who did it"), Google non-super-admin roles, Gmail filters, Google third-party app access setting.
- Lithuanian text not reviewed by a native speaker; no screen-reader or real-user test.
- Product name is still "appwatch" (placeholder).

## 2026-12-07: fixes after Fellowship Critic's prototype review

Critic's notes: `/workspace/mozilla-fellowship/research/critic-prototype-review.md`. All fixes are on fixtures only; `decision.md` was not edited (Critic is taking the section 10 point to Scout). Small local commits; nothing pushed.

| # | Item | Done | Commit |
|---|---|---|---|
| 1 | LT `remove_public_share.does` contradicted EN ("neteks" = will lose it, EN says they keep it). Fixed; every LT string re-read against EN (4 more slips fixed: "susiteikti", "pašto dėžutė įsilaužiama", cancel/undo wording, `wd_can_no`). New `tests/test_meaning_parity.py` checks negations both ways, key phrases per string, and the old contradiction. | yes | `593adc7` |
| 2 | "Is audit logging on?" check (Microsoft; fixture `auditConfig.json`); level-3 guide to Purview; `wd_gap_beyond_7` now says changes are still caught and only "who did it" can be lost. Google: not checked. | yes | `9b7211e` |
| 4, 6, 11 | Simulated "Microsoft/Google will now ask you to sign in and approve" step before every fix, plain-language permission, labelled SIMULATED, cannot be skipped. Gmail forwarding moved to level 2 (decision.md section 5: level 1 is only app sign-in and inbox rules). `revoke_google_token` (no undo) has its own button style, warning box and label, and no undo promise. Confirm buttons name the action ("Yes, remove the public link"). Required Entra roles on the confirm screen's IT-helper part and in the setup guide. | yes | `6af8458` |
| 5, 10 | New-admin row: Review is primary, "Remove admin role" next, "Mark as expected" last and quiet, with a short confirmation page. AI rows: guide first. Band capped to "Needs attention" while a high-risk item is open (number unchanged, page explains it). | yes | `71e83e0` |
| 7, 8 | Plain names for permissions and roles in the main UI (raw names under "For IT helpers"), one-line explanation of MC numbers, Conditional Access wording, change log in sentences with the raw record under "For IT helpers". Notices that do not apply (MC1152323 in the EEA) are not listed under "New since last check". | yes | `a1a886f` |
| 3 | Dark score card with a CSS-only ring (no JavaScript, no inline styles: one class per percent), inline SVG icons per check, severity and band, severity chips with words, text alternative on the ring, contrast tests. | yes | `22824e0` |
| 9 | Google gaps left as documented. | left as is | – |
| docs | README, what-is-simulated (EN, LT), setup guide (EN, LT; new roles table), fixtures README, three sample pages regenerated. | yes | this entry's commit |

Overclaims reworded: `disable_app_signin` stops new sign-ins and says we have not confirmed what happens to access already held; the old public link coming back is "assumed, not confirmed"; "one click" became "one button, then approve" with a note that a real version adds Microsoft/Google's own sign-in.

Visual check: headless Chrome screenshots of the clinic home page, the consent page, the tidy clinic (85/100, band capped) and a static sample page opened from disk. Not checked with a screen reader or real users.

Facts checked on Microsoft Learn (7 Dec 2026): audit log is included in Business plans but off by default for some; Privileged Role Administrator is the least privileged role for authorizationPolicy update and for removing a directory role member; service principal update/delete roles; security defaults need at least Conditional Access Administrator.

Tests: 1267 passed (was 326 before the Critic review work).

### Still not fixed or not verified

- No real sign-in, API call or token: the "sign in and approve" screen is a picture. Entra roles come from Microsoft's pages and were not tried on a tenant; Google admin roles are not researched.
- Reading `UnifiedAuditLogIngestionEnabled` for real needs Exchange Online PowerShell; untested.
- High-risk list, severity cut-offs and weights are example choices, not research.
- Lithuanian is checked by tests and re-reading, not by a native speaker. No screen-reader test.
- The command line has no sign-in step (the log records `consentStep: not_shown`).
