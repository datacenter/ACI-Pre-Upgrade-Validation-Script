import importlib

import pytest


script = importlib.import_module("aci-preupgrade-validation-script")

test_function = "bgw_vxlan_site_id_crossing_631_check"

bgw_set_query = "vxlanBgwSet.json"
vxlan_site_query = "vxlanSite.json"


def bgw_set(name="default"):
    return [{"vxlanBgwSet": {"attributes": {"name": str(name), "dn": "uni/tn-infra/vxlanbgwset-{}".format(name)}}}]


def vxlan_site(site_id):
    return [{"vxlanSite": {"attributes": {"id": str(site_id), "dn": "uni/tn-infra/vxlansite"}}}]


@pytest.mark.parametrize(
    "cversion, tversion, icurl_outputs, expected_result, expected_data",
    [
        (None, "6.3(1b)", {}, script.MANUAL, None),
        ("6.1(1a)", None, {}, script.MANUAL, None),
        ("6.1(2a)", "6.2(3a)", {}, script.NA, None),
        ("6.0(7a)", "6.3(1b)", {}, script.NA, None),
        ("6.3(1a)", "6.3(2a)", {}, script.NA, None),
        ("6.3(2a)", "6.4(1a)", {}, script.NA, None),
        # BGW Set without VXLAN Site
        ("6.1(2a)", "6.3(1b)", {bgw_set_query: []}, script.PASS, None),
        (
            "6.1(1a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.1(1a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        (
            "6.1(2a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.1(2a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        (
            "6.2(3a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.2(3a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        (
            "6.1(2a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("0")},
            script.FAIL_O,
            [["6.1(2a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        (
            "6.2(3a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("0")},
            script.FAIL_O,
            [["6.2(3a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        (
            "6.2(3a)",
            "6.3(1b)",
            {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("unknown")},
            script.FAIL_O,
            [["6.2(3a)", "6.3(1b)", "Configured", "Not Configured"]],
        ),
        # BGW Set with VXLAN Site
        ("6.1(2a)", "6.3(1b)", {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("101")}, script.PASS, None),
        ("6.2(3a)", "6.3(1b)", {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("101")}, script.PASS, None),
    ],
)
def test_logic(run_check, mock_icurl, icurl_outputs, cversion, tversion, expected_result, expected_data):
    result = run_check(
        cversion=script.AciVersion(cversion) if cversion else None,
        tversion=script.AciVersion(tversion) if tversion else None,
    )

    assert result.result == expected_result
    if expected_data is not None:
        assert result.data == expected_data
