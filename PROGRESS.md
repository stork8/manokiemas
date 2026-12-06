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
