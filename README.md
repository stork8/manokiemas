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

Fixes come in three levels:

| Level | What happens | Examples (all simulated) |
|---|---|---|
| 1 | One click, with undo | Switch off an app's sign-in; switch off an inbox rule; switch off Gmail auto-forwarding |
| 2 | Second confirmation, with a "what changes for your staff" screen | Remove a public link (warns that undo makes a NEW link); turn on security defaults (refused if Conditional Access is in use); stop staff connecting apps; delete an app; remove an admin role |
| 3 | Guided steps with a link, where no safe API exists | Clear mailbox SMTP forwarding (Exchange admin centre or Exchange Online PowerShell); enforce Google 2-Step Verification; AI settings |

Every change goes into a local change log that records the setting **before** the change (written before the change is made), the request a real version would send, and the permission it would need. Undo works once and refuses if the setting was changed again in the meantime.

The score is 100 minus points per problem. **The points are example weights, not research.** They show the idea; they are not a measured risk.

## Try it (about 2 minutes)

Needs Python 3.10 or newer. Uses only the Python standard library.

```bash
cd prototype
python3 -m appwatch serve
# then open http://127.0.0.1:8765/ in a browser
```

The page opens on the made-up "Example Community Clinic" (Microsoft 365 Business Basic) with a score of 15/100. Things to try:

- Click **Switch this app off (you can undo)**: a level-1 fix. The score goes up; the item appears under "You recently did", with an Undo button.
- Click **Turn on security defaults…**: a level-2 fix. Read the staff screen, tick the box, confirm.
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

Tests block all network access except the loopback address used by the web-page tests. They cover every check on the recorded days and on edited tenants, the score, every fix and its undo (including drift and once-only undo), the level-2 confirmation token, the daily run and gap warnings, the web page (CSRF protection, Host check, no scripts, strict Content-Security-Policy), the command line, that every string exists in English and Lithuanian with matching plurals and placeholders, and that every finding's buttons lead to a fix or guide that exists.

## Setup and permissions (planned, not built)

The real tool would run as the organisation's own single-tenant app (Microsoft) or Internal app (Google), signed in through the browser. **That setup is the hardest step for a non-specialist** and is the main usability goal for the first year. The step-by-step guide is in [English](docs/setup-walkthrough.en.md) and [Lithuanian](docs/setup-walkthrough.lt.md).

How tokens would work: the daily check runs unattended, so it keeps a **delegated refresh token for read permissions only**, on the organisation's own computer. That read access is standing and local; it never goes to a server we run. **Write access is never stored**: each fix asks the admin to sign in and approve that one change at the moment of the click.

## How it is built

```
fixtures/watchdog/<scenario>/start/   the made-up tenant on its first day (Graph / Google API-shaped JSON)
fixtures/watchdog/<scenario>/days.json   what changes on each later day, and which days the computer is on
appwatch/tenant.py      loads a tenant, applies a day's changes, manages the demo work folder
appwatch/checks.py      the seven checks for Microsoft 365; checks_google.py for Google Workspace
appwatch/score.py       score, bands and the top 5 reasons (example weights)
appwatch/fixes.py       level 1/2/3 fixes, confirmation tokens, acknowledge, undo with drift check
appwatch/changelog.py   the local change log (JSON lines, Europe/Vilnius times)
appwatch/daily.py       the simulated daily run, gap days and the 7-day log warning
appwatch/web.py, server.py   the local web page (http.server, 127.0.0.1 only, no JavaScript)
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
- Conditional Access policies are only noticed (security defaults are refused if any exist), not analysed. Audit logs are not read, so "who made this change" is not shown.
- Google: only super admins (not other admin roles), only auto-forwarding (not filters), and the "staff can connect apps" setting is not checked.
- Not verified: whether restoring a deleted app brings back its grants; whether Drive or SharePoint keep the same link after undo (the tool assumes a new link); the exact per-plan AI answers marked "unclear".
- The Lithuanian text has not been reviewed by a native speaker. The pages were checked in a headless browser and by tests, not with a screen reader or by a real treasurer.
