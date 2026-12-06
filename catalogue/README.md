# Open App Access Catalogue

Licence: **CC BY 4.0** ([LICENSE](LICENSE)). Reuse, translate and adapt these entries in any tool,
with attribution to "Open App Access Catalogue contributors".

This folder is plain data, kept separate from the code, so other tools can reuse it.

| File | What it holds |
|---|---|
| `permissions.json` | Microsoft Graph permissions: what each one lets an app do, in plain English and Lithuanian, a risk level for delegated and application use, why it matters, and a link to Microsoft's reference. Includes the three read-only scopes this kit itself would request: Directory.Read.All, Application.Read.All and Policy.Read.All. |
| `apps.json` | Well-known apps, matched by **appId only** (display names can be faked). |
| `consent-settings.json` | Tenant "who can let apps in" checks. Policy choices **derived from CISA ScubaGear** (CC0, public domain): MS.AAD.5.1v1, 5.2v1, 5.3v1. Wording is ours. |
| `revoke-steps.json` | Click-by-click steps for the Microsoft Entra admin centre (disable sign-in, then delete; PowerShell only as an advanced note). |
| `microsoft-tenants.json` | Documented Microsoft first-party tenant IDs, used to detect Microsoft-owned apps by `appOwnerOrganizationId`. |

## Sources and copying rules

- Explanations are **written in our own words**. The facts (permission names, IDs, whether admin consent
  is required) come from the
  [Microsoft Graph permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference),
  checked 6 Dec 2026. **Do not paste Microsoft's description text**: its licence for this use has not
  been confirmed. Link to it instead. A test rejects English explanations that start with Microsoft's
  phrasing ("Allows the app ...").
- Revoke steps are our own words based on Microsoft Learn:
  [Review permissions granted to enterprise applications](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/manage-application-permissions)
  [Disable user sign-in for an application](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/disable-user-sign-in-portal),
[Delete an enterprise application](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/delete-application-portal)
and [Remove a registered app](https://learn.microsoft.com/en-us/entra/identity-platform/howto-remove-app).
- ScubaGear rules check tenant settings; they do not explain individual permissions. They seed only
  `consent-settings.json`.

## Risk levels (first draft, to be reviewed with pilot organisations)

- **critical**: organisation-wide access to mail or files with nobody signed in (application permissions).
- **high**: can read, change or send one person's mail or files.
- **medium**: contacts, calendars, directory, or SharePoint read for one person.
- **low**: sign-in and helper permissions such as `User.Read`, `offline_access`.

These levels are our judgement, not Microsoft's classification.

## Lithuanian text

All Lithuanian (`lt`) text is a **draft that has not been reviewed by a native speaker**. Treat it as
needing review before any real use.

## Adding an entry

Copy an existing entry, fill in **both** `en` and `lt` for every kind you list under `risk`, link the
reference anchor, then run `python -m appwatch check-catalogue` and `pytest`.
