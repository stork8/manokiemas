# ManoKiemas

A plain-language security score and watchdog for small organisations on Microsoft 365 Business Basic or Standard and Google Workspace Business Starter.

It is meant for the volunteer, treasurer, or coordinator who looks after the account and has no IT staff.

*The prototype in this repository is called `appwatch`. Its full description follows.*

---

# appwatch: a plain-language safety score and watchdog for small organisations

**Status: working prototype, made-up data only.** appwatch never connects to Microsoft or Google, makes no network calls (the web page listens on 127.0.0.1 only), and has never been run against a real account. Every fix changes local JSON files, not a real tenant. See [what is real and what is not](docs/what-is-simulated.en.md).

appwatch is a free, open tool for small nonprofits, clinics, choirs and community groups on cheap Microsoft 365 or Google Workspace plans. In these groups the "IT admin" is usually a treasurer, coordinator or volunteer, not a security specialist. Once a day, on the organisation's own computer, appwatch checks the account for changes that matter, shows a score with the few reasons that matter most, and offers a safe button for each one.

It watches for:

1. **A new app or AI agent** that can reach email, files or calendars.
2. **Mail forwarded outside** the organisation (inbox rules, mailbox forwarding, Gmail auto-forwarding).
3. **A new admin.**
4. **The second sign-in step turned off** (Microsoft security defaults, Google 2-Step Verification).
5. **Files anyone with the link can open.**
6. **Staff able to connect apps on their own** (Microsoft user-consent setting).
7. **AI features the vendor switched on**, matched to Microsoft Message Center and Google Workspace announcements, with a per-plan answer to "can our plan turn this off?" (yes, with the click path; no; or unclear).
8. **Audit logging switched off** (Microsoft 365). Microsoft's audit log is included in Business plans but may be off by default, and without it nobody can find out afterwards who changed a setting. Guided step only; not checked on Google yet.

Fixes come in three levels:

| Level | What happens | Examples (all simulated) |
|---|---|---|
| 1 | One button, then approve; undo available | Pause an app's sign-in (stops new sign-ins); switch off an inbox rule |
| 2 | Second confirmation, with a "what changes for your staff" screen, then approve | Switch off Gmail auto-forwarding; remove a public link (warns that undo makes a NEW link); turn on security defaults (refused if Conditional Access is in use); stop staff connecting apps; delete an app; remove an admin role; **disconnect a Google app (cannot be undone, shown apart from the undo promise)** |
| 3 | Guided steps with a link, where no safe API exists | Clear mailbox SMTP forwarding; turn on audit logging (Microsoft Purview); review a new admin; enforce Google 2-Step Verification; AI settings |

Levels follow decision.md section 5: only pausing an app and switching off a forwarding rule are level 1. **Every fix goes through a simulated "Microsoft/Google will now ask you to sign in and approve" screen** that names the permission in plain words and is labelled SIMULATED. The demo never contacts Microsoft or Google; a real version would add their own sign-in and approval page. (The command line has no such screen and records that in the log.) Each confirm button names its action, for example "Yes, remove the public link". The IT-helper section of each confirm screen lists the admin role the signed-in person needs; see [the setup guide](docs/setup-walkthrough.en.md#admin-roles-each-fix-needs-for-it-helpers).

Every change goes into a local change log that records the setting **before** the change (written before the change is made), the request a real version would send, and the permission it would need. Undo works once and refuses if the setting was changed again in the meantime.

The score is 100 minus points per problem. **The points are example weights, not research.** They show the idea; they are not a measured risk. The band label never says "Looking good" while a high-risk item (a public link, a forwarding rule, a new admin, security defaults off, a risky new app) is still open, even if the number is 80 or more; the page says so.

## Screenshots

All screenshots are of the real running app (`python3 -m appwatch serve`) on made-up demo data only. No real Microsoft 365 or Google account is connected, and every fix is simulated.

**Microsoft 365 clinic demo (English): score ring, up to five reasons, one button each**
![Score page, clinic on Microsoft 365, English](docs/screenshots/01-score-ms-clinic-en.png)

**Same page in Lithuanian**
![Score page, Lithuanian](docs/screenshots/02-score-ms-clinic-lt.png)

**Confirmation screen with "What changes for your staff" (serious fix, needs a tick box)**
![Confirmation screen listing what changes for staff](docs/screenshots/03-confirm-staff-impact.png)

**Change log with Undo (simulated change)**
![Change log with an Undo button](docs/screenshots/04-change-log-undo.png)

**Google Workspace choir demo**
![Score page, choir on Google Workspace](docs/screenshots/05-score-google-choir.png)

## Try it (about 2 minutes)

Needs Python 3.10 or newer. Uses only the Python standard library.

```bash
cd prototype
python3 -m appwatch serve
# then open http://127.0.0.1:8765/ in a browser
```

The page opens on the made-up "Example Community Clinic" (Microsoft 365 Business Basic) with a score of 5/100. Things to try:

- Click **Switch this app off (you can undo)**: a level-1 fix. A simulated Microsoft sign-in screen shows the permission in plain words; approve it. The score goes up; the item appears under "You recently did", with an Undo button.
- Click **Turn on security defaults…**: a level-2 fix. Read the staff screen (and the admin role under "For IT helpers"), tick the box, confirm, then approve in the simulated sign-in screen.
- Open the new-admin item: **Show me how** (review) is the main button; "Mark as expected" is a quiet secondary button with its own short confirmation.
- Switch to **Clinic on Microsoft 365, tidy** (85/100): one public link is open, so the band says "Needs attention", not "Looking good".
- Open a forwarding item and **Show me how**: the level-3 guide for Exchange mailbox forwarding.
- **Change log**: every change with its before-state, and an Undo button.
- **Run the next daily check** (bottom of the home page): plays the next recorded day. The clinic's next check comes after the computer was off for 10 days, so the page warns that Microsoft's free audit logs (kept 7 days) may no longer cover the gap.
- Under **Organisation** in the demo controls, switch to **Choir on Google Workspace Business Starter** or **Clinic on Microsoft 365, tidy**.
- **Lietuviškai** (top right) switches everything to Lithuanian.
- **Setup guide** and **What is real?** are the two documents below, in both languages.

Start again at any time with "Start the demo again" on the page, or `python3 -m appwatch init-demo --reset`. The demo keeps its state in `demo-state/` (git-ignored).

If you only want to look, open the ready-made pages in [`sample-reports/watchdog/`](sample-reports/watchdog/) (static copies; buttons only work in the live page).

### Command line

```bash
python3 -m appwatch init-demo --scenario ms-clinic --workdir demo-state   # or ms-calm, google-choir
python3 -m appwatch score --workdir demo-state            # add --json, or --lang lt before the command
python3 -m appwatch fix <finding-id> --workdir demo-state  # level 2 prints the staff screen and a token, exit 2
python3 -m appwatch fix <finding-id> --confirm <token> --workdir demo-state
python3 -m appwatch ack <finding-id> --workdir demo-state  # "this is expected" (undoable)
python3 -m appwatch undo <log-entry-id> --workdir demo-state
python3 -m appwatch run-day --workdir demo-state
python3 -m appwatch log --workdir demo-state
python3 -m appwatch export-html --workdir demo-state --out-dir sample-reports/watchdog/ms-clinic
```

## Run the tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Tests block all network access except the loopback address used by the web-page tests. They cover every check on the recorded days and on edited tenants (including audit logging on, off and unreadable), the score, every fix and its undo (including drift and once-only undo), the level-2 confirmation token, the daily run and gap warnings, the web page (CSRF protection, Host check, no scripts, strict Content-Security-Policy), the command line, that every string exists in English and Lithuanian with matching plurals and placeholders, and that every finding's buttons lead to a fix or guide that exists. Further tests: the Lithuanian text keeps the English meaning (key phrases and negations per string, including the old "public link" contradiction), the simulated sign-in step cannot be skipped, fix levels match decision.md section 5, no raw permission names, MC numbers or unexplained roles appear outside the IT-helper sections, the score ring has a text alternative, and the colour pairs meet WCAG contrast.

## Setup and permissions (planned, not built)

The real tool would run as the organisation's own single-tenant app (Microsoft) or Internal app (Google), signed in through the browser. **That setup is the hardest step for a non-specialist** and is the main usability goal for the first year. The step-by-step guide is in [English](docs/setup-walkthrough.en.md) and [Lithuanian](docs/setup-walkthrough.lt.md).

How tokens would work: the daily check runs unattended, so it keeps a **delegated refresh token for read permissions only**, on the organisation's own computer. That read access is standing and local; it never goes to a server we run. **Write access is never stored**: each fix asks the admin to sign in and approve that one change at the moment of the click.

## How it is built

```
fixtures/watchdog/<scenario>/start/   the made-up tenant on its first day (Graph / Google API-shaped JSON)
fixtures/watchdog/<scenario>/days.json   what changes on each later day, and which days the computer is on
appwatch/tenant.py      loads a tenant, applies a day's changes, manages the demo work folder
appwatch/checks.py      the eight checks for Microsoft 365; checks_google.py for Google Workspace
appwatch/score.py       score, bands and the top 5 reasons (example weights)
appwatch/fixes.py       level 1/2/3 fixes, confirmation tokens, acknowledge, undo with drift check
appwatch/changelog.py   the local change log (JSON lines, Europe/Vilnius times)
appwatch/daily.py       the simulated daily run, gap days and the 7-day log warning
appwatch/web.py, server.py   the local web page (http.server, 127.0.0.1 only, no JavaScript)
appwatch/icons.py, static/app.css   inline SVG icons and the CSS-only score ring
catalogue/watchdog.json, ai-settings.json, google-scopes.json   the open catalogue (CC BY 4.0)
locales/en.json, lt.json   interface strings (tools/wd_strings.py is the source for watchdog strings)
```

The earlier app-inventory check (`python3 -m appwatch compare`) is still included; see [docs/app-inventory-check.md](docs/app-inventory-check.md).

## Licences

- Code: **Apache-2.0** ([LICENSE](LICENSE)).
- Catalogue and written content (catalogue/, locales/, docs/, this README): **CC BY 4.0** ([catalogue/LICENSE](catalogue/LICENSE)). See [NOTICE](NOTICE) for sources.
- All fixtures are synthetic: the organisations, people, apps and links are made up.

## What doesn't work yet

- No sign-in, no Microsoft Graph or Google API calls, no stored token, no real scheduler. Only the recorded fixtures work.
- The fixture JSON follows the vendors' documented shapes but was written by hand, so real responses may differ.
- **Delegated access to other people's data is unproven.** An admin's delegated token may not be able to read or change other staff members' inbox rules or files; that may need application permissions or extra mailbox access. On Google, reading another person's Gmail forwarding or Drive files normally needs a service account with domain-wide delegation. Needs a real test tenant.
- Mailbox SMTP forwarding is read from Exchange-shaped data in the fixtures; a real version needs Exchange Online PowerShell for it. That is why its fix is guided only.
- Conditional Access policies are only noticed (security defaults are refused if any exist), not analysed. Whether audit logging is on is checked (from a fixture; reading it for real needs Exchange Online PowerShell, which is untested), but the audit log itself is not read, so "who made this change" is not shown. If the computer was off for more than 7 days the state comparison still catches every change; only the detail of who did it can be lost.
- Google: only super admins (not other admin roles), only auto-forwarding (not filters), and the "staff can connect apps" setting is not checked.
- The "sign in and approve" step is a picture of what a real version would do. The permission texts and the admin roles per fix come from Microsoft's API pages (7 Dec 2026) and were not tried on a real tenant. Roles for Google fixes, and for changing other people's inbox rules and files, are not researched.
- The list of "high-risk" kinds, the severity chips and the weights are example choices, not research.
- The look was checked in headless Chrome and by tests; there has been no screen-reader test and no test with real users.
- Not verified: whether restoring a deleted app brings back its grants; whether Drive or SharePoint keep the same link after undo (the tool assumes a new link); the exact per-plan AI answers marked "unclear".
- The Lithuanian text has not been reviewed by a native speaker. The pages were checked in a headless browser and by tests, not with a screen reader or by a real treasurer.
