import copy
import json
from pathlib import Path

import pytest

from appwatch.catalogue import CatalogueError, load_catalogue, validate
from appwatch.paths import CATALOGUE_DIR

REQUIRED = ["Mail.Read", "Mail.ReadWrite", "Mail.Send", "Files.Read.All", "Files.ReadWrite.All",
            "Sites.Read.All", "offline_access", "User.Read", "Contacts.Read", "Calendars.ReadWrite"]


def raw():
    return {k: json.loads((CATALOGUE_DIR / f).read_text(encoding="utf-8")) for k, f in (
        ("permissions", "permissions.json"), ("apps", "apps.json"),
        ("consent", "consent-settings.json"), ("revoke", "revoke-steps.json"),
        ("microsoft_tenants", "microsoft-tenants.json"),
        ("microsoft_admin_tools", "microsoft-admin-tools.json"))}


def test_catalogue_is_valid(catalogue):
    assert validate(catalogue.raw) == []


def test_required_permissions_present(catalogue):
    for name in REQUIRED:
        assert name in catalogue.permissions, name
    assert "Policy.Read.All" in catalogue.permissions


def test_well_known_apps_present(catalogue):
    assert catalogue.apps["14d82eec-204b-4c2f-b7e8-296a70dab67e"]["name"] == "Microsoft Graph Command Line Tools"
    assert catalogue.apps["de8bc8b5-d9f9-48b1-a8ad-b748da725064"]["name"] == "Graph Explorer"


def test_catalogue_has_its_own_cc_by_licence():
    text = (CATALOGUE_DIR / "LICENSE").read_text(encoding="utf-8")
    assert "Attribution 4.0 International" in text


def test_consent_checks_credit_scubagear(catalogue):
    assert "ScubaGear" in catalogue.consent_source["name"]
    assert "CC0" in catalogue.consent_source["licence"]
    assert {c["scubaPolicy"] for c in catalogue.consent_checks} == {"MS.AAD.5.1v1", "MS.AAD.5.2v1", "MS.AAD.5.3v1"}


def test_permission_entries_link_reference_not_copy(catalogue):
    # Guard against pasting Microsoft's description text: their descriptions start "Allows the app".
    for p in catalogue.permissions.values():
        assert p["reference"].startswith("https://learn.microsoft.com/en-us/graph/permissions-reference#")
        for kind_text in p["explain"]["en"].values():
            assert not kind_text.lower().startswith("allows the app")


def test_every_entry_has_en_and_lt(catalogue):
    for p in catalogue.permissions.values():
        for kind in p["risk"]:
            assert p["explain"]["en"][kind] and p["explain"]["lt"][kind]
            assert p["explain"]["en"][kind] != p["explain"]["lt"][kind]


@pytest.mark.parametrize("mutate,needle", [
    (lambda r: r["permissions"]["permissions"][0]["risk"].update(delegated="scary"), "risk.delegated"),
    (lambda r: r["permissions"]["permissions"][0]["explain"].pop("lt"), "explain.lt"),
    (lambda r: r["permissions"]["permissions"][0]["ids"].update(delegated="not-a-guid"), "ids.delegated"),
    (lambda r: r["permissions"]["permissions"].append(copy.deepcopy(r["permissions"]["permissions"][0])), "duplicate"),
    (lambda r: r["permissions"]["permissions"][0].update(reference="https://example.com"), "reference"),
    (lambda r: r["permissions"]["permissions"][0]["adminConsentRequired"].update(application=False), "admin consent"),
    (lambda r: r["permissions"].update(licence="MIT"), "licence"),
    (lambda r: r["apps"]["apps"][0].update(appId="Zoom"), "appId"),
    (lambda r: r["consent"]["checks"][0].update(rule="something"), "unknown rule"),
    (lambda r: r["consent"]["derivedFrom"].update(name="Someone"), "ScubaGear"),
    (lambda r: r["revoke"]["steps"]["open"].update(lt=[]), "revoke.steps.open.lt"),
    (lambda r: r["microsoft_tenants"]["tenants"].pop(0), "missing documented tenant"),
    (lambda r: r["microsoft_admin_tools"]["apps"].pop(0), "missing documented appId"),
    (lambda r: r["microsoft_admin_tools"]["apps"][0].update(sources=[]), "at least one source"),
])
def test_schema_validation_catches_problems(mutate, needle):
    r = raw()
    mutate(r)
    errors = validate(r)
    assert any(needle in e for e in errors), errors


def test_strict_load_raises(tmp_path):
    for f in CATALOGUE_DIR.glob("*.json"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    p = tmp_path / "permissions.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["permissions"][0]["risk"]["delegated"] = "nope"
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(CatalogueError):
        load_catalogue(tmp_path)
    assert load_catalogue(tmp_path, strict=False).permissions


def test_microsoft_tenant_list(catalogue):
    ids = catalogue.microsoft_tenant_ids
    assert "f8cdef31-a31e-4b4a-93e4-5f571e91255a" in ids
    assert "72f988bf-86f1-41af-91ab-2d7cd011db47" in ids
    for ten in catalogue.microsoft_tenants:
        assert ten["sources"]
        assert all(src["url"].startswith("https://learn.microsoft.com/") for src in ten["sources"])


def _app(app_id, name, owner):
    from appwatch.snapshot import AppInfo
    return AppInfo(app_id=app_id, sp_id="sp", name=name, publisher="x",
                   verified_publisher=None, account_enabled=True,
                   app_owner_organization_id=owner)


def test_microsoft_admin_tool_allowlist(catalogue):
    cli = _app("14d82eec-204b-4c2f-b7e8-296a70dab67e",
               "Microsoft Graph Command Line Tools",
               "72f988bf-86f1-41af-91ab-2d7cd011db47")
    graph = _app("00000003-0000-0000-c000-000000000000", "Microsoft Graph",
                 "f8cdef31-a31e-4b4a-93e4-5f571e91255a")
    explorer = _app("de8bc8b5-d9f9-48b1-a8ad-b748da725064", "Graph Explorer",
                    "72f988bf-86f1-41af-91ab-2d7cd011db47")
    # Same appId as the CLI, but not Microsoft-owned: must not match the allowlist.
    spoof = _app("14d82eec-204b-4c2f-b7e8-296a70dab67e",
                 "Microsoft Graph Command Line Tools",
                 "09a1ddd7-3533-40fd-9dc4-031efa15e100")
    assert catalogue.is_microsoft_admin_tool(cli)
    assert catalogue.is_microsoft_admin_tool(explorer)
    assert catalogue.is_microsoft_owned(graph) and not catalogue.is_microsoft_admin_tool(graph)
    assert not catalogue.is_microsoft_admin_tool(spoof)
    ids = catalogue.microsoft_admin_tool_ids
    assert "14d82eec-204b-4c2f-b7e8-296a70dab67e" in ids
    assert "de8bc8b5-d9f9-48b1-a8ad-b748da725064" in ids
    for tool in catalogue.microsoft_admin_tools:
        assert tool["sources"]
        assert all(src["url"].startswith("https://learn.microsoft.com/") for src in tool["sources"])
