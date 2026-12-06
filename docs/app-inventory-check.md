# The earlier app-inventory check (`appwatch compare`)

This was the first version of the prototype (before the watchdog decision of 7 Dec 2026). It still works and its tests still run. The main README now describes the watchdog.

## Which apps can reach your organisation's email and files?

**Status: prototype, runs on synthetic recorded data only.** It does not sign in to Microsoft 365 and
makes no network calls. Nothing has been tested against a real tenant.

appwatch is a free, open, **read-only** check for small nonprofits, clinics and community groups that
use Microsoft 365 and whose "IT admin" is a coordinator, treasurer or part-time volunteer, not a
security specialist.

It answers three questions in plain English and Lithuanian:

1. **What changed since the last check?** It compares the latest saved snapshot of your tenant's app
   permissions with the previous one (whenever that was taken) and says how many days the gap covers.
2. **What does it mean?** Each new or widened permission is explained from an open catalogue: what the
   app can now do, whose data it covers, a risk level, and a "do this first" order.
3. **What do I do?** For third-party apps, click-by-click steps in the Microsoft Entra admin centre to turn off sign-in and remove the access. Microsoft-owned apps are explained, not switched off; a short allowlist of Microsoft admin or developer tools gets cautious advice instead.

It also answers **"Can staff connect apps on their own?"** by checking three tenant settings
(derived from CISA ScubaGear) and lists every app that currently has access. The kit only reads
policy and settings; it changes nothing.

## Why not just use the admin console?

The Entra admin centre already shows the **raw list** of enterprise apps and their permissions for free.
We don't claim novelty on listing. What it doesn't give a non-specialist:

- **Meaning.** It shows `Mail.ReadWrite`; we say "can read, change and delete email in this person's
  mailbox", in English and Lithuanian.
- **Action.** A "start here" order (a new, unverified app that can send mail comes first) and revoke
  steps written for a non-specialist.
- **Change alerts.** It doesn't tell you what changed since you last looked. We compare snapshots.
- **A lasting local record.** On Entra ID Free (which comes with Business Basic, the current nonprofit
  grant), audit logs are kept for only 7 days
  ([Microsoft Entra data retention](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/reference-reports-data-retention)).
  An organisation that checks monthly loses the record. appwatch keeps its own snapshots on your
  machine, so the history outlasts that window.

Microsoft's own app inventory with alerts (app governance) needs a Defender for Cloud Apps or E5-class
licence ([Microsoft Learn](https://learn.microsoft.com/en-us/defender-cloud-apps/app-governance-get-started)),
which small organisations on Business Basic don't have.

## Run it (about 1 minute)

Needs Python 3.10 or newer. The tool uses only the standard library.

```bash
cd prototype
# Compare the two snapshots in the "week" scenario, print the report, write EN + LT HTML reports
python3 -m appwatch compare --store fixtures/clinic-week --out-dir reports
# Open reports/report.en.html (or report.lt.html) in any browser.

# Same in Lithuanian in the terminal
python3 -m appwatch --lang lt compare --store fixtures/clinic-week

# The no-change scenario
python3 -m appwatch compare --store fixtures/clinic-quiet

# Other commands
python3 -m appwatch list --store fixtures/clinic-week     # list snapshots
python3 -m appwatch check-catalogue                        # validate the catalogue
python3 -m appwatch compare --store fixtures/clinic-week --json reports/result.json --quiet
python3 -m appwatch compare --store fixtures/clinic-week --quiet --fail-on-risky; echo $?   # 3 = risky changes
```

Ready-made reports are in [`sample-reports/`](../sample-reports/) if you just want to look.

## Run the tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Tests cover: snapshot loading and Graph-shape checks, the diff logic (new app, widened scope, consent
widened to all users, more users, removed permission/app, no change), gap days (Vilnius calendar days,
mixed offsets, daylight-saving change, over-7-days warning), risk flagging and ranking, the consent
settings checks, catalogue loading and schema validation, EN/LT string completeness (every key in both,
plural forms, matching placeholders), the HTML render (self-contained, escaped, both languages), and
the CLI. Tests block network access.

## How it works

```
fixtures/<store>/snapshots/<time>/   saved Graph v1.0 JSON (servicePrincipals, oauth2PermissionGrants,
                                     appRoleAssignedTo, two policy objects, meta.json)
        │  appwatch/snapshot.py      normalise into "app X holds permission P (delegated/application),
        ▼                            for all users / N users / app-only"
appwatch/diff.py                     latest vs previous snapshot, gap in days (Europe/Vilnius)
appwatch/risk.py                     look up each permission in catalogue/, flag high/critical or unknown,
                                     score and rank per app ("do this first")
appwatch/consent.py                  tenant consent settings (ScubaGear MS.AAD.5.1-5.3)
appwatch/render_text.py, render_html.py   terminal, JSON, and static HTML (no JavaScript, no external files)
locales/en.json, locales/lt.json     all interface strings; --lang en|lt
catalogue/                           the open catalogue (CC BY 4.0), data only
```

Priority score (first draft): catalogue risk weight (critical 40, high 30, medium 15, low 5,
not-in-catalogue 15), plus 15 if the app acts with nobody signed in, 10 if it covers everyone, 10 if the
publisher is unverified and the app is not Microsoft-owned, 10 if the app is new, 5 if it also holds
`offline_access` next to a high-risk delegated permission. Microsoft-owned apps are still listed and
explained, but 20 points are subtracted so they are not treated as alarming.

## The catalogue: the shared, reusable part

[`catalogue/`](../catalogue/) is plain JSON under **CC BY 4.0**, so any tool can reuse or translate it.
Seeded with: Mail.Read, Mail.ReadWrite, Mail.Send, Files.Read.All, Files.ReadWrite.All, Sites.Read.All,
offline_access, User.Read, Contacts.Read, Calendars.ReadWrite (plus Directory.Read.All,
Application.Read.All and Policy.Read.All); three well-known Microsoft apps; the two documented Microsoft
first-party tenant IDs; three consent-settings checks; revoke steps.

- Explanations are **our own words**, based on the
  [Microsoft Graph permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference).
  Microsoft's text is not copied (its licence for this use is unconfirmed); entries link to it.
- The consent-settings checks are **derived from [CISA ScubaGear](https://github.com/cisagov/ScubaGear)**
  (CC0 / public domain), policies MS.AAD.5.1v1, 5.2v1, 5.3v1. Wording is ours.


## Microsoft first-party apps

First-party Microsoft apps (for example Microsoft Graph Command Line Tools) often have no
verified-publisher badge, so a naive check would call them "Publisher not verified". This kit instead
looks at `servicePrincipal.appOwnerOrganizationId` and compares it with a short list in
[`catalogue/microsoft-tenants.json`](../catalogue/microsoft-tenants.json), never with the display name
(anyone can name an app "Microsoft …").

The two IDs in that list are documented on Microsoft Learn (checked 6 Dec 2026):

- `f8cdef31-a31e-4b4a-93e4-5f571e91255a` — Microsoft Services. Microsoft Learn describes this as the
  Microsoft services / first-party-app tenant and shows filtering first-party service principals on it
  ([service principal creation logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/understand-service-principal-creation-with-new-audit-log-properties),
  [Office 365 Conditional Access reference](https://learn.microsoft.com/en-us/entra/identity/conditional-access/reference-office-365-application-contents),
  [verify first-party apps](https://learn.microsoft.com/en-us/troubleshoot/entra/entra-id/governance/verify-first-party-apps-sign-in),
  [app governance FAQ](https://learn.microsoft.com/en-us/defender-cloud-apps/app-governance-faq)).
- `72f988bf-86f1-41af-91ab-2d7cd011db47` — Microsoft. The same verify-first-party-apps page lists
  Microsoft Graph Command Line Tools and Graph Explorer as Microsoft tenant-owned applications under
  this ID (the table is "some, but not all"). Azure CLI docs also call it the Microsoft tenant
  ([Azure CLI Graph migration](https://learn.microsoft.com/en-us/cli/azure/microsoft-graph-migration)).

Matching apps are labelled **Made by Microsoft** / **Sukurta „Microsoft“**. Their grants are still
listed and explained, at a lower priority score. This list is not claimed to be complete, and the IDs
have not been confirmed against a live tenant in this prototype (see limits below).

The kit does **not** tell an admin to turn off sign-in or delete a Microsoft-owned app by default.
Official documentation says that setting “Enabled for users to sign-in?” to No means tokens are not
issued for that application
([disable user sign-in](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/disable-user-sign-in-portal);
[application properties](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/application-properties)).
Doing that to the wrong first-party service principal can break email, Teams or sign-in for the whole
organisation. Microsoft first-party apps also cannot be deleted from the admin centre
([verify first-party apps](https://learn.microsoft.com/en-us/troubleshoot/entra/entra-id/governance/verify-first-party-apps-sign-in);
[unable to delete an application](https://learn.microsoft.com/en-us/troubleshoot/entra/entra-id/app-integration/unable-delete-app)).

A short, data-driven allowlist of Microsoft **admin or developer tools** is in
[`catalogue/microsoft-admin-tools.json`](../catalogue/microsoft-admin-tools.json), matched by `appId`
*and* a Microsoft owner tenant, never by display name. The list currently includes Microsoft Graph
Command Line Tools (`14d82eec-204b-4c2f-b7e8-296a70dab67e`) and Graph Explorer
(`de8bc8b5-d9f9-48b1-a8ad-b748da725064`), both documented on the verify-first-party-apps page. The
same application ID is widely used as the default public client for Microsoft Graph PowerShell; that
alias is noted in the catalogue, but official Graph PowerShell authentication docs do not state the
ID (see limits).

## Removing access

Advice depends on who owns the app:

**Third-party apps** keep this order:

1. A reversible first step: in the Entra admin centre, open the app, go to Properties, set
   “Enabled for users to sign-in?” to No, and Save
   ([Microsoft Learn](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/disable-user-sign-in-portal)).
2. The main fix, on the same Properties page: Delete, then Yes. Official guidance is that, to take
   away an app’s access after consent, an admin must remove its service principal (the enterprise app)
   ([delete an enterprise application](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/delete-application-portal);
   [remove an application](https://learn.microsoft.com/en-us/entra/identity-platform/howto-remove-app)).
   The deleted app stays in a recycle bin for 30 days.
3. A warning that staff can approve the app again unless the consent settings are also fixed, with a
   link to that section of the report.

PowerShell or Microsoft Graph appears only as an optional “advanced” note on third-party apps.

**Microsoft-owned apps (default):** the report explains the grant and adds a short note that these are
Microsoft's own services and that switching them off can break email or sign-in. It shows no disable
or delete steps.

**Microsoft-owned admin or developer tools (allowlist only):** the report says “Ask your IT helper
first”, then suggests reviewing who uses the tool and removing the user's or tenant's delegated grant,
or setting “Assignment required?” to Yes
([restrict an app to a set of users](https://learn.microsoft.com/en-us/entra/identity-platform/howto-restrict-your-app-to-a-set-of-users);
[application properties](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/application-properties);
[manage application permissions](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/manage-application-permissions)).
It does not recommend turning off sign-in tenant-wide. The admin centre can revoke a tenant-wide
(admin) grant; official docs say a person's own approval cannot be removed from the User consent tab.

## Sign-in (not built)

There is no live sign-in. The agreed design is in [`docs/sign-in-design.md`](sign-in-design.md):
MSAL interactive browser sign-in with PKCE and a `http://localhost` redirect, **never device code**
(device-code phishing is the Storm-2372 attack on NGOs), with three delegated read-only scopes
(`Directory.Read.All`, `Application.Read.All`, `Policy.Read.All`). All three still need only one
admin-consent click. The kit only reads policy and settings; it changes nothing.

## Licences

- Code: **Apache-2.0** ([LICENSE](../LICENSE)).
- Catalogue and written content (catalogue/, locales/, docs/, this README): **CC BY 4.0**
  ([catalogue/LICENSE](../catalogue/LICENSE)). See [NOTICE](../NOTICE) for third-party sources.
- Fixtures are synthetic (see [fixtures/README.md](../fixtures/README.md)).

## Current limits and what doesn't work yet

- **No live data.** No sign-in, no Graph calls, no snapshot capture. Only the saved fixtures work. The
  fixture JSON follows Microsoft's documented v1.0 shapes but was written by hand, not recorded, so real
  responses may differ in details.
- **Never run against a real tenant.** Whether an admin can consent to an unverified multi-tenant app is
  unconfirmed (needs a test tenant).
- The three consent-settings checks are evaluated when the snapshot includes the two policy files
  (`authorizationPolicy.json`, `adminConsentRequestPolicy.json`). If a file is missing, that check
  shows "Not checked" rather than guessing. Live reading of those policies needs the third agreed
  scope, `Policy.Read.All` (see the sign-in note). This has not been tested against a real tenant.
- **No scheduler or alert delivery.** "Daily" is a design: the compare step exists (`--fail-on-risky`
  gives an exit code a scheduled task could use), but nothing schedules runs or sends notifications.
- **Microsoft Graph only.** Permissions on other resources (Exchange Online or SharePoint APIs directly)
  are not read. Only application permissions on Microsoft Graph are read (`appRoleAssignedTo` of the
  Graph service principal). Google Workspace is not started.
- **Users shown as counts.** "People who approved it: 1" — names aren't resolved.
- **"Last used" is not shown** (needs sign-in logs, which need Entra ID P1 via Graph).
- **Risk levels and the priority score are a first draft** by the builder, not validated with any
  organisation.
- **Lithuanian texts need native review.** All `lt` strings in `locales/lt.json` and `catalogue/*.json`
  were written by the builder and have **not** been checked by a native speaker.
- **Revoke steps** follow Microsoft Learn as of 6 Dec 2026; the portal changes often, and the steps have
  not been clicked through on a live tenant. Official docs say that removing the enterprise app
  (the service principal) is how you take away an app's access after consent; they do not use the
  exact sentence "this deletes all of its grants". Token lifetime after deletion has not been verified
  here. Microsoft first-party apps cannot be deleted from the admin centre (documented). This kit
  therefore does not offer disable or delete steps for Microsoft-owned apps. The warning that
  switching one off can break email, Teams or sign-in is based on the official statement that tokens
  are not issued when sign-in is disabled; there is no formal Microsoft Learn article titled as a
  blanket “do not disable first-party apps” rule, and Outlook/Teams breakage has not been reproduced
  here.
- **Microsoft first-party tenant IDs.** The two IDs above are documented on Microsoft Learn, but the
  list may not be complete (Microsoft's own table is "some, but not all"). We have not read
  `appOwnerOrganizationId` from a live tenant, so the fixture values follow the documentation rather
  than a captured response. An app from another Microsoft-owned tenant would be labelled unverified.
- **Microsoft admin-tools allowlist.** Graph Command Line Tools and Graph Explorer application IDs
  are documented on Microsoft Learn (checked 6 Dec 2026). The list is short and not claimed to be
  complete. Treating Microsoft Graph PowerShell as the same application ID as Graph Command Line
  Tools follows common documentation and an Agent 365 CLI Learn page; the official Graph PowerShell
  authentication commands page does not state that ID, so that alias is unverified there. Assignment
  required / grant-revocation steps have not been clicked through on a live tenant. Official docs
  say user consent cannot be revoked from the User consent tab in the portal.
- The HTML report was checked by automated tests (structure, escaping, content), not yet by a person in
  a browser or with a screen reader.
