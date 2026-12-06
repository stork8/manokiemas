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

### Not done / open

- No live sign-in or Graph calls (by design for this phase).
- Admin consent to an unverified multi-tenant app: still unconfirmed, needs a test tenant.
- Lithuanian text not reviewed by a native speaker.
- HTML not yet checked by a person in a browser or with a screen reader.
- No scheduler or notification delivery.
