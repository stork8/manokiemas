# Sign-in design note (NOT implemented in this prototype)

> **Update 7 Dec 2026 (watchdog):** this note was written for the earlier read-only app-inventory check. The watchdog adds read scopes for mail rules, files and service announcements, and asks for write scopes only at click time. The current plan, the token model and the open problems are in [setup-walkthrough.en.md](setup-walkthrough.en.md) ("Which permissions") and [what-is-simulated.en.md](what-is-simulated.en.md). The sign-in method below (browser sign-in with PKCE, never device code) is unchanged.

The prototype reads saved snapshots only. It has no sign-in code and makes no network calls. This note
records the agreed design for when live reading is built, after Pijus agrees to point it at a real
(test) tenant.

## Flow: MSAL interactive browser sign-in with PKCE, localhost redirect

- Use MSAL Python's interactive token acquisition (`PublicClientApplication.acquire_token_interactive`).
  It opens the system browser, uses the authorisation-code flow with PKCE, and receives the code on a
  `http://localhost` redirect URI.
  Source: [MSAL Python: acquiring tokens](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens).
- **Never use the device-code flow.** Device-code phishing is what Storm-2372 used against NGOs and
  governments ([Microsoft, Feb 2025](https://www.microsoft.com/en-us/security/blog/2025/02/13/storm-2372-conducts-device-code-phishing-campaign/)),
  and Microsoft advises organisations to block it
  ([Block authentication flows](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-block-authentication-flows)).
  A security tool must not teach admins to type device codes.
- Token cache stays on the organisation's machine. No tokens, snapshots or results leave it.

## Scopes: delegated, read-only

Agreed (6 Dec 2026, after Critic's follow-up): three delegated, read-only scopes. All three need admin
consent, and they are still granted with **one admin-consent click**. The kit only reads policy and
settings; it never asks for a write scope.

| Scope | Why | Admin consent required (per Microsoft reference, checked 6 Dec 2026) |
|---|---|---|
| `Directory.Read.All` | `GET /oauth2PermissionGrants` (least-privileged permission per the API page) | Yes |
| `Application.Read.All` | `GET /servicePrincipals`, `GET /servicePrincipals/{id}/appRoleAssignedTo` | Yes |
| `Policy.Read.All` | `GET /policies/authorizationPolicy` and `GET /policies/adminConsentRequestPolicy`, for the three consent-settings checks (MS.AAD.5.1, 5.2 and 5.3) | Yes |

Microsoft's API pages (checked 6 Dec 2026):

- `GET /policies/authorizationPolicy` (checks 5.1 and 5.2): least-privileged `Policy.Read.All`. The only
  higher option listed is `Policy.ReadWrite.Authorization`. `Directory.Read.All` is **not** listed, so
  this third scope is required to evaluate those two checks.
- `GET /policies/adminConsentRequestPolicy` (check 5.3): least-privileged `Policy.Read.All`, with
  `Directory.Read.All` listed as a higher-privileged option.

`Policy.Read.All` IDs, from the [permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference#policyreadall):
delegated `572fea84-0151-49b2-9301-11cb16974376`, application `246dd0d5-5bd0-4def-940b-0421030a5b68`.
None of this has been tested against a real tenant.

## Open questions (unverified)

- Whether an admin can grant admin consent to an **unverified multi-tenant** public-client app in
  another tenant. Unconfirmed; needs a test tenant. Fallback: each organisation registers a
  single-tenant app in its own tenant.
- Publisher verification (Partner Center account, custom domain) is out of scope for the prototype.

## Scheduling

"Daily" means a scheduled task on a machine that may be off. Each run saves a snapshot and compares it
with the **last saved snapshot**, whenever that was, and the report states the gap in days. If the gap
is over 7 days the report warns that Entra ID Free audit logs (kept 7 days) may no longer cover it.
