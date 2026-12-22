# Fixtures: SYNTHETIC data only

Everything in this folder describes a **made-up organisation**, "Example Community Clinic (synthetic)",
with `example.org` domains, invented users, invented apps (all marked "fictional") and invented object
IDs. Nothing was captured from a real Microsoft 365 tenant, and nothing here was obtained by signing in
anywhere.

The only real identifiers are public, well-known Microsoft values copied from Microsoft Learn on
6 Dec 2026: the Microsoft Graph appId, the Microsoft Graph Command Line Tools appId, the Graph
permission IDs from the [permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference),
and two Microsoft first-party tenant IDs used as `appOwnerOrganizationId` (Microsoft Graph is given
the Microsoft Services tenant `f8cdef31-a31e-4b4a-93e4-5f571e91255a`; Graph Command Line Tools is given
the Microsoft tenant `72f988bf-86f1-41af-91ab-2d7cd011db47`, which is the tenant Microsoft lists for
that app). These IDs were not captured from a live tenant.

Each snapshot folder holds what the tool would save after one run:

| File | Graph v1.0 request it imitates |
|---|---|
| `servicePrincipals.json` | `GET /servicePrincipals` |
| `oauth2PermissionGrants.json` | `GET /oauth2PermissionGrants` (delegated permissions) |
| `appRoleAssignedTo.json` | `GET /servicePrincipals/{graph-sp-id}/appRoleAssignedTo` (application permissions) |
| `authorizationPolicy.json` | `GET /policies/authorizationPolicy` |
| `adminConsentRequestPolicy.json` | `GET /policies/adminConsentRequestPolicy` |
| `meta.json` | our own metadata: capture time (with UTC offset), tenant name, `synthetic: true` |

The JSON shapes follow Microsoft's documented v1.0 resources, but they were written by hand (via
`make_fixtures.py`), not recorded from the live API, so small differences from real responses are
possible.

The authorization-policy fixtures follow the v1.0 resource: user-consent policy IDs are in
`defaultUserRolePermissions.permissionGrantPoliciesAssigned`. The beta API uses a sibling name,
`permissionGrantPolicyIdsAssignedToDefaultUserRole`, on the policy object itself. The loader accepts
both; these fixtures stay on the v1.0 name.


## Scenarios

- `clinic-week/`: baseline on 2026-11-28 09:00, next snapshot on 2026-12-03 09:05 (the "daily" job did
  not run for 5 days). Changes: a new app with an unverified publisher ("InboxPilot AI Assistant") that
  one user approved for `Mail.ReadWrite`, `Mail.Send` and `Files.ReadWrite.All`; an existing app
  ("NewsletterSync") that gained `Mail.Send`; one app removed. Tenant consent settings are loose.
- `clinic-quiet/`: two snapshots one day apart with no changes; tenant consent settings tightened.

Regenerate with `python3 fixtures/make_fixtures.py`.

## Watchdog timelines (`watchdog/`)

Made-up organisations for the watchdog demo. Every file is synthetic and marked `"synthetic": true`; the code refuses timelines without that marker. Domains use `example.org`, `example.net` and `example.com`.

| Scenario | Plan | What happens |
|---|---|---|
| `ms-clinic` | Microsoft 365 Business Basic, EEA | 30 Nov first check. Then: an inbox rule redirecting mail outside (2 Dec), an unverified AI mail app (3 Dec, computer off), a volunteer made Global Administrator (4 Dec, off), security defaults switched off, mailbox forwarding to a personal address, two "anyone" links and Copilot app announcement MC1152323 (6 Dec), a verified meeting-notes app (7 Dec), then the computer is off until 17 Dec (10-day gap). Demo opens on 6 Dec. |
| `ms-calm` | Microsoft 365 Business Basic | A tidy tenant (staff cannot connect apps, audit logging on); one public link appears on 7 Dec. |
| `google-choir` | Google Workspace Business Starter | An AI note app gets Gmail and Drive access (2 Dec); the treasurer auto-forwards mail outside and a member becomes super admin (3 Dec); 2-Step Verification no longer enforced for one person, a members list shared with anyone with the link, and the Gemini in Chrome announcement (4 Dec). Demo opens on 4 Dec. |

`ms-clinic` also has audit logging off (`auditConfig.json`, a fixture standing in for Exchange Online PowerShell's `UnifiedAuditLogIngestionEnabled`). Google scenarios have no such file; the check reports "not checked" there.

Each scenario has `start/` (the tenant on its first day, shaped like Microsoft Graph v1.0 or Google Admin SDK / Gmail / Drive responses, written by hand) and `days.json` (which days the computer is on, the changes made each day, and a "demo only" note of what happened). Regenerate with:

```bash
python3 fixtures/make_watchdog_fixtures.py
python3 fixtures/make_google_fixtures.py
```
