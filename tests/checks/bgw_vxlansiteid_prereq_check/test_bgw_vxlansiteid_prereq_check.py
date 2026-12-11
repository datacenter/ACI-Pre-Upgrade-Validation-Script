import importlib

import pytest


script = importlib.import_module("aci-preupgrade-validation-script")

test_function = "bgw_vxlansiteid_prereq_check"

bgw_set_query = "vxlanBgwSet.json"
vxlan_site_query = "vxlanSite.json"


def bgw_set(name="default"):
    return [{"vxlanBgwSet": {"attributes": {"name": str(name), "dn": "uni/tn-infra/vxlan-bgw-set-{}".format(name)}}}]


def vxlan_site(site_id):
    return [{"vxlanSite": {"attributes": {"id": str(site_id), "dn": "uni/tn-infra/vxlan-site-{}".format(site_id)}}}]


@pytest.mark.parametrize(
    "cversion, tversion, icurl_outputs, expected_result, expected_data",
    [
        (None, "6.3(1a)", {}, script.MANUAL, None),
        ("6.1(1a)", None, {}, script.MANUAL, None),
        ("6.1(2a)", "6.2(3a)", {}, script.NA, None),
        ("6.0(7a)", "6.3(1a)", {}, script.NA, None),
        ("6.3(1a)", "6.3(2a)", {bgw_set_query: []}, script.PASS, None),
        ("6.1(2a)", "6.3(1a)", {bgw_set_query: []}, script.PASS, None),
        (
            "6.1(1a)",
            "6.3(1a)",
            {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("101")},
            script.FAIL_O,
            [["6.1(1a)", "6.3(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]],
        ),
        (
            "6.1(2a)",
            "6.3(1a)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.1(2a)", "6.3(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]],
        ),
        (
            "6.2(3a)",
            "6.3(1a)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.2(3a)", "6.3(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]],
        ),
        (
            "6.3(2a)",
            "6.4(1a)",
            {bgw_set_query: bgw_set(), vxlan_site_query: []},
            script.FAIL_O,
            [["6.3(2a)", "6.4(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]],
        ),
        ("6.1(2a)", "6.3(1a)", {bgw_set_query: bgw_set(), vxlan_site_query: vxlan_site("101")}, script.PASS, None),
        (
            "6.1(2a)",
            "6.3(1a)",
            {
                bgw_set_query: bgw_set(),
                vxlan_site_query: [{"error": {"attributes": {"code": "103", "text": "Unknown class vxlanSite"}}}],
            },
            script.FAIL_O,
            [["6.1(2a)", "6.3(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]],
        ),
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


def test_missing_vxlan_site_returns_fail_o(run_check, mock_icurl, icurl_outputs):
    icurl_outputs.clear()
    icurl_outputs[bgw_set_query] = bgw_set()
    icurl_outputs[vxlan_site_query] = []

    result = run_check(
        cversion=script.AciVersion("6.1(2a)"),
        tversion=script.AciVersion("6.3(1a)"),
    )

    assert result.result == script.FAIL_O
    assert result.data == [["6.1(2a)", "6.3(1a)", "Configured", "Not Configured", "<missing vxlanSite>"]]
