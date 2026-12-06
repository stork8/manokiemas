"""Generate the SYNTHETIC recorded fixtures for the fictional tenant
"Example Community Clinic".

Everything here is made up: tenant, users, apps, object IDs and grant IDs.
The only real identifiers are public, well-known Microsoft values copied from
Microsoft Learn (checked 6 Dec 2026):
  * Microsoft Graph appId 00000003-0000-0000-c000-000000000000
  * Microsoft Graph Command Line Tools appId 14d82eec-204b-4c2f-b7e8-296a70dab67e
  * Microsoft first-party tenant IDs (see catalogue/microsoft-tenants.json):
      f8cdef31-a31e-4b4a-93e4-5f571e91255a (Microsoft Services)
      72f988bf-86f1-41af-91ab-2d7cd011db47 (Microsoft)
  * permission IDs (app role / scope IDs) from
    https://learn.microsoft.com/en-us/graph/permissions-reference
The JSON is shaped like Microsoft Graph v1.0 list responses. Nothing here was
captured from a real tenant and no network call is made.

Run:  python3 fixtures/make_fixtures.py
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
MS_SERVICES_TENANT = "f8cdef31-a31e-4b4a-93e4-5f571e91255a"  # Microsoft Services (Learn)
MS_CORP_TENANT = "72f988bf-86f1-41af-91ab-2d7cd011db47"      # Microsoft (Learn; Graph CLI / Graph Explorer)
TENANT_ID = "2caedae7-ae0d-488f-9e25-fe859c340bf4"  # made up
TENANT_NAME = "Example Community Clinic (synthetic)"
DOMAIN = "clinic.example.org"

# Fictional users (object IDs made up)
U_ADMIN = "8aad162f-bf6a-44e8-bbc6-b80d23dfdb06"      # it-helper@clinic.example.org
U_COORD = "07bb92e6-9915-4bbc-84ee-b522a485dfb1"      # coordinator@
U_RECEPTION = "06b16cc8-2d07-4445-b74a-e493cbe78603"  # reception@

# Service principal object IDs in this tenant (made up)
SP_GRAPH = "82ca708c-5f27-4273-b438-37fe5d30cebd"
SP_GRAPH_CLI = "1ad60f98-cdf3-4025-9886-1ed995dc60fc"
SP_ROTA = "a1eed619-2498-496d-b1f2-7031a5c5e7b8"
SP_NEWS = "0617863a-f1aa-4989-8ad3-f6c96d4861f0"
SP_DONOR = "f8f79a87-f775-44b4-a397-58c98f51b0f8"
SP_SURVEY = "523afe66-dc24-454f-8597-038a2a2293eb"
SP_INBOX = "3d823e8d-7926-4ada-ba96-adaf477b1888"

# Real Graph permission IDs (public, from the permissions reference)
APP_ROLES = {
    "Mail.Read": "810c84a8-4a9e-49e6-bf7d-12d183f40d01",
    "Mail.ReadWrite": "e2a3a72e-5f79-4c64-b1b1-878b674786c9",
    "Mail.Send": "b633e1c5-b582-4048-a93e-9f11b44c7e96",
    "Files.Read.All": "01d4889c-1287-42c6-ac1f-5d1e02578ef6",
    "Files.ReadWrite.All": "75359482-378d-4052-8f01-80520e7db3cd",
    "Sites.Read.All": "332a536c-c7ef-4017-ab91-336970924f0d",
    "Contacts.Read": "089fe4d0-434a-44c5-8827-41ba8a0b17f5",
    "Calendars.ReadWrite": "ef54d2bf-783f-4e0f-bca1-3210c0444d99",
    "Directory.Read.All": "7ab1d382-f21e-4acd-a863-ba3e13f7da61",
    "Application.Read.All": "9a5d68dd-52b0-4cc2-bd40-abcf44ac3a30",
    "Policy.Read.All": "246dd0d5-5bd0-4def-940b-0421030a5b68",
}
SCOPES = {
    "Mail.Read": "570282fd-fa5c-430d-a7fd-fc8dc98a9dca",
    "Mail.ReadWrite": "024d486e-b451-40bb-833d-3e66d98c5c73",
    "Mail.Send": "e383f46e-2787-4529-855e-0e479a3ffac0",
    "Files.Read.All": "df85f4d6-205c-4ac5-a5ea-6bf408dba283",
    "Files.ReadWrite.All": "863451e7-0667-486c-a5d6-d135439485f0",
    "Sites.Read.All": "205e70e5-aba6-4c52-a976-6d2d46c48043",
    "offline_access": "7427e0e9-2fba-42fe-b0c0-848c9e6a8182",
    "User.Read": "e1fe6dd8-ba31-4d61-89e7-88639da4683d",
    "Contacts.Read": "ff74d97f-43af-4b68-9f2a-b77ee6968c5d",
    "Calendars.ReadWrite": "1ec239c2-d7c9-4623-a91a-a9775856bb36",
    "Directory.Read.All": "06da0dbc-49e2-44d2-8312-53f166ab848a",
    "Application.Read.All": "c79f8feb-a9db-4090-85f9-90d820caa0eb",
    "Policy.Read.All": "572fea84-0151-49b2-9301-11cb16974376",
}


def sp(obj_id, app_id, name, owner_tenant, publisher, verified=None, **extra):
    d = {
        "id": obj_id,
        "accountEnabled": True,
        "appDisplayName": name,
        "appId": app_id,
        "appOwnerOrganizationId": owner_tenant,
        "displayName": name,
        "publisherName": publisher,
        "servicePrincipalType": "Application",
        "signInAudience": "AzureADMultipleOrgs",
        "tags": ["WindowsAzureActiveDirectoryIntegratedApp"],
        "verifiedPublisher": verified or {
            "displayName": None, "verifiedPublisherId": None, "addedDateTime": None},
        "appRoles": [],
        "oauth2PermissionScopes": [],
    }
    d.update(extra)
    return d


def graph_sp():
    roles = [{"allowedMemberTypes": ["Application"], "displayName": n, "id": i,
              "isEnabled": True, "origin": "Application", "value": n,
              "description": "(text omitted in fixture)"}
             for n, i in APP_ROLES.items()]
    scopes = [{"adminConsentDisplayName": n, "id": i, "isEnabled": True,
               "type": "User", "value": n,
               "adminConsentDescription": "(text omitted in fixture)"}
              for n, i in SCOPES.items()]
    return sp(SP_GRAPH, GRAPH_APP_ID, "Microsoft Graph", MS_SERVICES_TENANT,
              "Microsoft Services", appRoles=roles, oauth2PermissionScopes=scopes,
              signInAudience="AzureADMultipleOrgs")


def grant(gid, client, scope, consent="Principal", principal=None):
    return {"clientId": client, "consentType": consent, "id": gid,
            "principalId": principal if consent == "Principal" else None,
            "resourceId": SP_GRAPH, "scope": scope}


def assignment(aid, principal_sp, principal_name, role, created):
    return {"id": aid, "deletedDateTime": None, "appRoleId": APP_ROLES[role],
            "createdDateTime": created, "principalDisplayName": principal_name,
            "principalId": principal_sp, "principalType": "ServicePrincipal",
            "resourceDisplayName": "Microsoft Graph", "resourceId": SP_GRAPH}


def collection(kind, items):
    return {"@odata.context": f"https://graph.microsoft.com/v1.0/$metadata#{kind}",
            "value": items}


def authorization_policy(legacy_user_consent=True, users_can_register=True):
    # Shaped like a real GET /v1.0/policies/authorizationPolicy response
    # (Microsoft Learn example, checked 6 Dec 2026). User-consent policy IDs live
    # on defaultUserRolePermissions.permissionGrantPoliciesAssigned in v1.0.
    # The beta API uses the sibling name permissionGrantPolicyIdsAssignedToDefaultUserRole;
    # the loader accepts both, but these fixtures stay on the v1.0 name.
    perms = (["ManagePermissionGrantsForSelf.microsoft-user-default-legacy"]
             if legacy_user_consent else [])
    return {
        "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#policies/authorizationPolicy/$entity",
        "id": "authorizationPolicy",
        "allowInvitesFrom": "everyone",
        "allowedToSignUpEmailBasedSubscriptions": True,
        "allowedToUseSSPR": True,
        "allowEmailVerifiedUsersToJoinOrganization": False,
        "allowUserConsentForRiskyApps": False,
        "blockMsolPowerShell": False,
        "displayName": "Authorization Policy",
        "description": "Used to manage authorization related settings across the company.",
        "guestUserRoleId": "10dae51f-b6af-4016-8d66-8c2a99b929b3",
        "defaultUserRolePermissions": {
            "allowedToCreateApps": users_can_register,
            "allowedToCreateSecurityGroups": True,
            "allowedToCreateTenants": True,
            "allowedToReadBitlockerKeysForOwnedDevice": True,
            "allowedToReadOtherUsers": True,
            "permissionGrantPoliciesAssigned": perms,
        },
    }


def admin_consent_policy(enabled=False):
    # Shaped like a real GET /v1.0/policies/adminConsentRequestPolicy response
    # (Microsoft Learn example, checked 6 Dec 2026). The quiet-scenario reviewers
    # are fictional users of the same made-up tenant.
    reviewers = ([
        {"query": f"/users/{U_ADMIN}", "queryType": "MicrosoftGraph", "queryRoot": None},
    ] if enabled else [])
    return {
        "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#policies/adminConsentRequestPolicy/$entity",
        "isEnabled": enabled, "notifyReviewers": enabled, "remindersEnabled": False,
        "requestDurationInDays": 30 if enabled else 0, "version": 0, "reviewers": reviewers,
    }


def baseline():
    sps = [
        graph_sp(),
        sp(SP_GRAPH_CLI, "14d82eec-204b-4c2f-b7e8-296a70dab67e",
           "Microsoft Graph Command Line Tools", MS_CORP_TENANT, "Microsoft Corporation",
           signInAudience="AzureADandPersonalMicrosoftAccount"),
        sp(SP_ROTA, "c75c9288-a5fa-4445-8083-4ff2bc88e136", "RotaPlanner (fictional)",
           "713270b9-a442-4e09-87cf-887f6f30adac", "RotaPlanner Ltd (fictional)",
           verified={"displayName": "RotaPlanner Ltd (fictional)",
                     "verifiedPublisherId": "9100001", "addedDateTime": "2024-03-11T10:00:00Z"}),
        sp(SP_NEWS, "32d960b9-56da-4660-82db-9b0b4b16f87f", "NewsletterSync (fictional)",
           "74588812-2cec-4774-9d47-12d0c30656b0", "NewsletterSync (fictional)"),
        sp(SP_DONOR, "b5c93eac-565b-4ebc-ac86-8652ea2e5bee", "Donor CRM Connector (fictional)",
           "f14b4b2c-4991-46ac-bcd6-4fca89c11b5e", "Donor CRM Co (fictional)",
           verified={"displayName": "Donor CRM Co (fictional)",
                     "verifiedPublisherId": "9100002", "addedDateTime": "2023-09-01T08:00:00Z"}),
        sp(SP_SURVEY, "29eeecd8-1e40-439a-a15b-1952e7171b32", "Old Survey Tool (fictional)",
           "b3700d4d-042b-4e8c-8897-1779051fe23b", "Old Survey Tool (fictional)"),
    ]
    grants = [
        grant("fXcG1aKv0kSyS3m7_SYNTHETIC_cli_admin", SP_GRAPH_CLI,
              "User.Read Directory.Read.All", "Principal", U_ADMIN),
        grant("Hq9Lw2ZrBUmc0t4p_SYNTHETIC_rota_all", SP_ROTA,
              "User.Read offline_access Calendars.ReadWrite", "AllPrincipals"),
        grant("pN3sYb7uQkKe5d1R_SYNTHETIC_news_coord", SP_NEWS,
              "User.Read Contacts.Read offline_access", "Principal", U_COORD),
        grant("Zt8uVc4mE0a2Lx9k_SYNTHETIC_survey_rec", SP_SURVEY,
              "User.Read offline_access", "Principal", U_RECEPTION),
    ]
    assigns = [
        assignment("Ao5xJ3mR1kWnV7qs_SYNTHETIC_donor_sites", SP_DONOR,
                   "Donor CRM Connector (fictional)", "Sites.Read.All", "2025-02-14T09:30:00Z"),
    ]
    return sps, grants, assigns


def later():
    sps, grants, assigns = baseline()
    # Old Survey Tool removed (someone deleted it)
    sps = [s for s in sps if s["id"] != SP_SURVEY]
    grants = [g for g in grants if g["clientId"] != SP_SURVEY]
    # NEW risky app, unverified publisher, consented by one user (legacy user consent is on)
    sps.append(sp(SP_INBOX, "ea73a628-4a88-4290-9bb0-e09e1f31dd9f",
                  "InboxPilot AI Assistant (fictional)",
                  "09a1ddd7-3533-40fd-9dc4-031efa15e100", "InboxPilot (fictional)"))
    grants.append(grant("Wm2cQ8rT6yHa4Jb0_SYNTHETIC_inbox_recep", SP_INBOX,
                        "User.Read offline_access Mail.ReadWrite Mail.Send Files.ReadWrite.All",
                        "Principal", U_RECEPTION))
    # WIDENED scope on an existing app: NewsletterSync now also has Mail.Send
    for g in grants:
        if g["clientId"] == SP_NEWS:
            g["scope"] = "User.Read Contacts.Read offline_access Mail.Send"
    return sps, grants, assigns


def write_snapshot(store, folder, captured_at, data, note, policies):
    sps, grants, assigns = data
    d = HERE / store / "snapshots" / folder
    d.mkdir(parents=True, exist_ok=True)
    meta = {
        "synthetic": True,
        "note": "SYNTHETIC test data for a fictional organisation. Not from a real tenant.",
        "scenario": note,
        "tenantId": TENANT_ID,
        "tenantDisplayName": TENANT_NAME,
        "primaryDomain": DOMAIN,
        "capturedAt": captured_at,
        "source": "recorded-fixture",
        "toolVersion": "0.1.0",
    }
    files = {
        "meta.json": meta,
        "servicePrincipals.json": collection("servicePrincipals", sps),
        "oauth2PermissionGrants.json": collection("oauth2PermissionGrants", grants),
        "appRoleAssignedTo.json": collection(
            f"servicePrincipals('{SP_GRAPH}')/appRoleAssignedTo", assigns),
        "authorizationPolicy.json": policies[0],
        "adminConsentRequestPolicy.json": policies[1],
    }
    for name, obj in files.items():
        (d / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")


def main():
    pol = (authorization_policy(legacy_user_consent=True, users_can_register=True),
           admin_consent_policy(enabled=False))
    # Scenario 1: baseline, then a later snapshot 5 days afterwards (machine was off in between)
    write_snapshot("clinic-week", "2026-11-28T09-00", "2026-11-28T09:00:00+02:00",
                   baseline(), "Baseline snapshot.", pol)
    write_snapshot("clinic-week", "2026-12-03T09-05", "2026-12-03T09:05:00+02:00",
                   later(), "5 days later: one new risky app, one widened scope, one app removed.", pol)
    # Scenario 2: no change between two consecutive days; tenant consent settings tightened
    pol2 = (authorization_policy(legacy_user_consent=False, users_can_register=False),
            admin_consent_policy(enabled=True))
    write_snapshot("clinic-quiet", "2026-12-04T09-00", "2026-12-04T09:00:00+02:00",
                   later(), "Quiet day: same grants as the day before.", pol2)
    write_snapshot("clinic-quiet", "2026-12-05T09-00", "2026-12-05T09:00:00+02:00",
                   copy.deepcopy(later()), "Quiet day: no change.", pol2)
    print("Fixtures written under", HERE)


if __name__ == "__main__":
    main()
