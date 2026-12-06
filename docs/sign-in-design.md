# Sign-in design note (NOT implemented in this prototype)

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

| Scope | Why | Admin consent required (per Microsoft reference) |
|---|---|---|
| `Directory.Read.All` | `GET /oauth2PermissionGrants` (least-privileged permission per the API page) | Yes |
| `Application.Read.All` | `GET /servicePrincipals`, `GET /servicePrincipals/{id}/appRoleAssignedTo` | Yes |
| `Policy.Read.All` (**gap found while building**) | `GET /policies/authorizationPolicy`, for consent-settings checks MS.AAD.5.1 and 5.2 | Yes |

`decision.md` lists only `Directory.Read.All` and `Application.Read.All`. Microsoft's API pages (checked
6 Dec 2026) say:

- `GET /policies/authorizationPolicy`: least-privileged `Policy.Read.All`; the only higher option listed
  is `Policy.ReadWrite.Authorization`. `Directory.Read.All` is **not** listed, so the two agreed scopes
  are not enough for checks MS.AAD.5.1 and 5.2.
- `GET /policies/adminConsentRequestPolicy`: least-privileged `Policy.Read.All`, with `Directory.Read.All`
  listed as a higher-privileged option, so check MS.AAD.5.3 works with the agreed scopes.

So either the live version asks for a third read-only scope (`Policy.Read.All`, admin consent required),
or checks 5.1 and 5.2 stay out of the live version and show "Not checked". **Decision needed.** None of
this has been tested against a real tenant.

## Open questions (unverified)

- Whether an admin can grant admin consent to an **unverified multi-tenant** public-client app in
  another tenant. Unconfirmed; needs a test tenant. Fallback: each organisation registers a
  single-tenant app in its own tenant.
- Publisher verification (Partner Center account, custom domain) is out of scope for the prototype.

## Scheduling

"Daily" means a scheduled task on a machine that may be off. Each run saves a snapshot and compares it
with the **last saved snapshot**, whenever that was, and the report states the gap in days. If the gap
is over 7 days the report warns that Entra ID Free audit logs (kept 7 days) may no longer cover it.
