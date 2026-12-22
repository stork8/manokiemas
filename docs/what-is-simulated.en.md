# What is real in this prototype, and what is not

## Simulated (not real)

- **The organisations are made up.** "Example Community Clinic" (Microsoft 365 Business Basic) and "Example Community Choir" (Google Workspace Business Starter) do not exist. Their users, apps, files, links and IDs are invented.
- **No sign-in, no network.** appwatch never contacts Microsoft or Google. The "tenant" is a folder of JSON files on this computer, shaped like the vendors' documented API responses but written by hand.
- **Every fix is simulated.** Clicking a fix changes those JSON files. The change log shows the request a real version would send, so an IT helper can check it, but nothing is sent.
- **The "Microsoft/Google will now ask you to sign in and approve" screen is simulated.** It is a picture of what a real version would do before each change, with the permission in plain words. It is labelled SIMULATED on the page. A real version would open Microsoft's or Google's own sign-in page; nothing in this demo signs in or asks for permission. The command line has no such screen, and the log records that.
- **"Is audit logging on?" is read from a fixture file.** The real setting lives in Exchange Online PowerShell; reading it for real is untested.
- **The daily check is simulated.** "Run the next daily check" plays the next recorded day. Days when "the computer was off" still change the made-up tenant, and the next check catches up.
- **"Demo only: pretend I did these steps"** stands in for a person following a guide in the admin console.
- **The score's point values are example weights**, chosen to show the idea. They are not based on research.

## Real

- The checks, the score (and the rule that a high-risk item stops the band saying "Looking good"), the three fix levels, the confirmation screens, undo, drift protection and the change log are working code with automated tests.
- The requests shown in the log follow Microsoft's and Google's public API documentation (links in the code and the catalogue).
- The plain-language explanations, staff-impact screens and guides are in English and Lithuanian, published as an open catalogue (CC BY 4.0).
- The AI table uses real announcements: Microsoft Message Center items MC980252 and MC1152323, and Google Workspace posts about Gemini (links on each item).

## Not working yet

- Signing in to Microsoft or Google, the stored read token, and asking for write permission at click time.
- A real scheduler (the tool does not yet start itself once a day).
- Reading every staff member's inbox rules and shared files with delegated permissions may not work; this needs a real test tenant.
- Mailbox-level forwarding (Exchange) can only be fixed with guided steps.
- Conditional Access policies are only noticed. The audit log itself ("who made this change") is not read; only whether audit logging is on. If the computer was off for more than 7 days, the comparison with your saved starting point still catches every change; only the detail of who did it can be lost.
- The admin roles listed for each fix come from Microsoft's API pages (7 Dec 2026) and have not been tried on a real account. For Google fixes, and for changing other people's inbox rules or files, they are not researched.
- On Google, other admin roles, Gmail filters and the setting for connecting third-party apps are not checked.
- The Lithuanian text has not been reviewed by a native speaker. The pages have not been tested with a screen reader.
- Nobody outside the project has used it yet.

## How the stored read token would work

The daily check runs without anyone watching, so it needs a sign-in token. appwatch would keep a **delegated** token (a refresh token) that only allows **reading**, on the organisation's own computer, in that computer's protected storage. That read access is standing: it lasts until the token expires or is removed. It never goes to a server we run. Write access is never stored. Each fix asks the admin to sign in and approve that one change at the moment of the click.
