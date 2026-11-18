import importlib
import os
from helpers.utils import read_data
import pytest

script = importlib.import_module("aci-preupgrade-validation-script")
dir = os.path.dirname(os.path.abspath(__file__))
test_function = "inband_management_custom_qos_check"
inband_epg_api = 'mgmtInB.json'
inband_epg_api += '?rsp-subtree=children&rsp-subtree-class=fvRsCustQosPol'
epg_dn = 'uni/tn-mgmt/mgmtp-default/inb-EPG1'


@pytest.mark.parametrize(
    "icurl_outputs, tversion, expected_result, expected_data",
    [
        (
            {},
            None,
            script.MANUAL,
            [],
        ),
        (
            {},
            "5.2(8i)",
            script.NA,
            [],
        ),
        (
            {},
            "6.0(3g)",
            script.NA,
            [],
        ),
        (
            {},
            "16.0(3g)",
            script.NA,
            [],
        ),
        (
            {inband_epg_api: []},
            "6.0(4a)",
            script.PASS,
            [],
        ),
        (
            {inband_epg_api: []},
            "6.0(4c)",
            script.PASS,
            [],
        ),
        (
            {inband_epg_api: []},
            "6.2(3g)",
            script.PASS,
            [],
        ),
        (
            {inband_epg_api: [{"mgmtInB": {"attributes": {"dn": epg_dn}}}]},
            "6.0(4c)",
            script.PASS,
            [],
        ),
        (
            {inband_epg_api: [{"mgmtInB": {"attributes": {"dn": epg_dn}, "children": []}}]},
            "6.0(4c)",
            script.PASS,
            [],
        ),
        (
            {inband_epg_api: [{"error": {"attributes": {"code": "403", "text": "Forbidden"}}}]},
            "6.0(4c)",
            script.ERROR,
            [],
        ),
    ],
)
def test_version_and_empty_data(run_check, mock_icurl, tversion, expected_result, expected_data):
    result = run_check(tversion=script.AciVersion(tversion) if tversion else None)
    assert result.result == expected_result
    assert result.data == expected_data


@pytest.mark.parametrize(
    "icurl_outputs, tversion, cversion, policy_attributes, expected_data",
    [
        (
            {inband_epg_api: []},
            "6.0(4a)",
            "5.2(8i)",
            {},
            [[epg_dn, ""]],
        ),
        (
            {inband_epg_api: []},
            "6.0(4c)",
            "5.2(8i)",
            {"tnQosCustomPolName": ""},
            [[epg_dn, ""]],
        ),
        (
            {inband_epg_api: []},
            "6.0(4c)",
            "6.0(9d)",
            {"tnQosCustomPolName": "default", "state": "formed"},
            [[epg_dn, "default"]],
        ),
        (
            {inband_epg_api: []},
            "6.0(9d)",
            "6.0(4c)",
            {"tnQosCustomPolName": "Policy1", "state": "unformed"},
            [[epg_dn, "Policy1"]],
        ),
        (
            {inband_epg_api: []},
            "6.1(5e)",
            "6.1(3f)",
            {"tnQosCustomPolName": "Policy1"},
            [[epg_dn, "Policy1"]],
        ),
        (
            {inband_epg_api: []},
            "6.2(3g)",
            "6.2(3g)",
            {"tnQosCustomPolName": ""},
            [[epg_dn, ""]],
        ),
        (
            {inband_epg_api: []},
            "16.0(4c)",
            "5.2(8i)",
            {"tnQosCustomPolName": "default"},
            [[epg_dn, "default"]],
        ),
    ],
)
def test_relationship(run_check, mock_icurl, icurl_outputs, tversion, cversion, policy_attributes, expected_data):
    icurl_outputs[inband_epg_api] = [{"mgmtInB": {
        "attributes": {"dn": epg_dn},
        "children": [{"fvRsCustQosPol": {"attributes": policy_attributes}}]
    }}]
    result = run_check(tversion=script.AciVersion(tversion), cversion=script.AciVersion(cversion))
    assert result.result == script.MANUAL
    assert result.data == expected_data


@pytest.mark.parametrize(
    "icurl_outputs",
    [read_data(dir, "multiple_epgs.json")],
)
def test_multiple_epgs(run_check, mock_icurl):
    result = run_check(tversion=script.AciVersion("6.0(4c)"))
    assert result.result == script.MANUAL
    assert result.data == [[epg_dn, "Policy1"], ["uni/tn-mgmt/mgmtp-default/inb-EPG3", ""]]
