# Setting up appwatch for your organisation

**Status: planned setup, not built yet.** This prototype only runs on made-up data. It cannot sign in to Microsoft or Google yet, and nobody has followed these steps on a real account with appwatch. The steps come from Microsoft's and Google's own documentation (checked 7 December 2026). Screens and button names may differ slightly.

**This step is the hardest part of appwatch.** appwatch runs on your own computer and only for your own organisation, so there is no company in the middle holding your data or keys. The price is that you have to tell Microsoft or Google that this tool is allowed to look at your settings. For a treasurer or volunteer coordinator, that is the biggest barrier. Making this step easy is a main goal of the first year of work.

## Before you start

- About 20–30 minutes.
- A computer your organisation uses regularly (the check runs once a day while it is on).
- An admin account: for Microsoft 365 a **Global Administrator**; for Google Workspace a **super admin**.
- If you have an IT helper, ask them to sit with you. You do not need to know any code.

## What appwatch keeps on your computer

- **Reading:** to check once a day without asking you to sign in each time, appwatch keeps a sign-in token that can only **read** settings. It is stored on this computer only, never on a server we run. Anyone who can use this computer's account could use it to read the same settings, so use a computer with its own password, and remove appwatch's access (last section) when you stop using it.
- **Changing:** appwatch never keeps permission to change anything. When you click a fix, Microsoft or Google asks you to sign in and agree to that one kind of change, at that moment. (The demo shows this as a screen marked SIMULATED; it does not sign in.)
- **The change log** (what was changed, with the setting before and after) is kept on this computer too.

## Microsoft 365 (Business Basic or Standard)

1. Open the Microsoft Entra admin centre at https://entra.microsoft.com and sign in with your admin account.
2. In the menu, go to **App registrations** (under Entra ID / Applications) and click **New registration**.
3. Name: `appwatch (your organisation's name)`.
4. "Supported account types": choose **Accounts in this organizational directory only** (single tenant). This keeps the tool limited to your organisation.
5. "Redirect URI": choose **Public client/native (mobile & desktop)** and type `http://localhost`. Click **Register**.
6. On the page that opens, copy two values into appwatch's setup screen: **Application (client) ID** and **Directory (tenant) ID**. These are not passwords.
7. Go to **API permissions** > **Add a permission** > **Microsoft Graph** > **Delegated permissions** and tick the read permissions appwatch lists (see "Which permissions" below). Click **Add permissions**.
8. Click **Grant admin consent for (your organisation)** and confirm. The status column should show green ticks.
9. Do **not** create a client secret. appwatch signs in through your browser, like any desktop app.
10. Go back to appwatch and click **Sign in**. A Microsoft sign-in page opens in your browser. After you sign in, appwatch runs its first check and saves today's settings as the starting point.

## Google Workspace (Business Starter)

1. Open https://console.cloud.google.com with your super admin account and create a project called `appwatch`.
2. Under **APIs & Services** > **Library**, turn on the **Admin SDK API** (and, if appwatch asks, the Gmail and Drive APIs).
3. Under **OAuth consent screen**, choose **Internal**. Internal apps can only be used by people in your own organisation and do not need Google's app review.
4. Under **Credentials** > **Create credentials** > **OAuth client ID**, choose **Desktop app**. Copy the **Client ID** into appwatch's setup screen.
5. Go back to appwatch and click **Sign in with Google**, then agree to the read permissions shown.

## Which permissions (for IT helpers)

Read, kept on this computer for the daily check (Microsoft Graph, delegated): `Directory.Read.All`, `Application.Read.All`, `Policy.Read.All`, `ServiceMessage.Read.All`, and, for forwarding rules and file sharing, `MailboxSettings.Read` and `Files.Read.All`.

Asked for only when you click a fix: `Application.ReadWrite.All` (switch off or delete an app), `MailboxSettings.ReadWrite` (switch off an inbox rule), `Files.ReadWrite.All` (remove a public link), `Policy.ReadWrite.ConditionalAccess` (security defaults), `Policy.ReadWrite.Authorization` (stop staff connecting apps), `RoleManagement.ReadWrite.Directory` (remove an admin role).

**Open problems, not solved yet:**

- With delegated permissions, an admin can normally only read inbox rules and files that their own account can open. Reading every staff member's rules and shared files may need application permissions or extra mailbox access. This has to be tested on a real test tenant.
- Mailbox-level forwarding is only visible through Exchange Online PowerShell, not Microsoft Graph.
- On Google, reading another person's Gmail forwarding or Drive files normally needs a service account with domain-wide delegation, which is harder to set up than the steps above.

## Admin roles each fix needs (for IT helpers)

The person who signs in to approve a fix needs an admin role that is allowed to make that change. These are the roles Microsoft's own API pages name (checked 7 December 2026). **Nobody has tried them on a real account with appwatch.** They matter when someone other than a Global Administrator does the clicking (for example an IT helper working for several organisations).

| Fix | Microsoft 365 role named on Microsoft's page |
|---|---|
| Stop staff connecting apps on their own (authorization policy) | **Privileged Role Administrator**, the least privileged role listed |
| Remove an admin role from someone | **Privileged Role Administrator**, the least privileged role listed |
| Pause or delete an app (service principal) | **Cloud Application Administrator** or **Application Administrator** (for delete, also Security Administrator). The role needed to restore a deleted app was not checked |
| Turn on security defaults | At least **Conditional Access Administrator** |
| Switch off an inbox rule; remove a public link | Microsoft's pages name no Entra role. Changing another person's rules or files needs access to their mailbox or file; not tested with one admin sign-in |
| Google fixes | Not researched yet. Changing another person's Gmail settings or Drive files normally needs a service account with domain-wide delegation |

The same text appears under "For IT helpers" on each confirm screen of the demo.

## Removing appwatch's access

- Microsoft: Entra admin centre > **App registrations** > appwatch > **Delete**. This removes its access for everyone.
- Google: delete the OAuth client (or the whole `appwatch` project) in the Cloud console.
- Then delete appwatch's folder on your computer, which also deletes the stored read token and the change log.
