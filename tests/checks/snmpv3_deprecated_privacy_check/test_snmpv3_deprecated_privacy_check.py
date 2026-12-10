import importlib

import pytest


script = importlib.import_module("aci-preupgrade-validation-script")
test_function = "snmpv3_deprecated_privacy_check"

DES_QUERY = 'snmpUserP.json?query-target-filter=eq(snmpUserP.privType,"des")&rsp-prop-include=naming-only'
NONE_QUERY = 'snmpUserP.json?query-target-filter=eq(snmpUserP.privType,"none")&rsp-prop-include=naming-only'
DES_USER = 'uni/fabric/snmppol-Policy1/user-Test1'
NONE_USER = 'uni/fabric/snmppol-Policy2/user-Test2'
DES_RESPONSE = [{'snmpUserP': {'attributes': {'dn': DES_USER}}}]
NONE_RESPONSE = [{'snmpUserP': {'attributes': {'dn': NONE_USER}}}]


@pytest.mark.parametrize("tversion, expected_result", [
    (None, script.MANUAL),
    ("6.2(3g)", script.NA),
])
def test_skipped_target(run_check, mock_icurl, tversion, expected_result):
    result = run_check(tversion=script.AciVersion(tversion) if tversion else None)

    assert result.result == expected_result
    assert result.data == []


@pytest.mark.parametrize("tversion, icurl_outputs, expected_result, expected_data", [
    ("6.3(1a)", {DES_QUERY: [], NONE_QUERY: []}, script.PASS, []),
    ("6.3(1a)", {DES_QUERY: DES_RESPONSE, NONE_QUERY: []}, script.MANUAL, [[DES_USER, 'des']]),
    ("6.3(1a)", {DES_QUERY: [], NONE_QUERY: NONE_RESPONSE}, script.MANUAL, [[NONE_USER, 'none']]),
    ("6.3(1b)", {DES_QUERY: DES_RESPONSE, NONE_QUERY: NONE_RESPONSE}, script.MANUAL,
     [[DES_USER, 'des'], [NONE_USER, 'none']]),
])
def test_logic(run_check, mock_icurl, tversion, icurl_outputs, expected_result, expected_data):
    result = run_check(tversion=script.AciVersion(tversion))

    assert result.result == expected_result
    assert result.data == expected_data


@pytest.mark.parametrize("query", [DES_QUERY, NONE_QUERY])
def test_api_error(run_check, mock_icurl, icurl_outputs, query):
    icurl_outputs.update({DES_QUERY: [], NONE_QUERY: []})
    icurl_outputs[query] = [{'error': {'attributes': {'code': '500', 'text': 'API call failed'}}}]

    result = run_check(tversion=script.AciVersion("6.3(1a)"))

    assert result.result == script.ERROR
