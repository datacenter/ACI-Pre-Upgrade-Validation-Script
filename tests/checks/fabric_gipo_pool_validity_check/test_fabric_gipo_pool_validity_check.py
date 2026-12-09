import importlib

import pytest


script = importlib.import_module('aci-preupgrade-validation-script')
test_function = 'fabric_gipo_pool_validity_check'

GIPO_POOLS = 'fvSystemGIPoDef.json'


def system_gipo(tenant, **attributes):
    attributes['dn'] = 'resPolCont/systemGipo-[uni/tn-{}]'.format(tenant)
    return {'fvSystemGIPoDef': {'attributes': attributes}}


@pytest.mark.parametrize('pool,expected_result', [
    ('225.0.0.0/15', script.PASS),
    ('231.254.0.0/15', script.PASS),
    ('227.2.0.0/15', script.PASS),
    ('', script.PASS),
    ('0.0.0.0', script.PASS),
    ('226.0.0.0/015', script.MANUAL),
    ('228.4.0.0/255.254.0.0', script.MANUAL),
    ('228.4.0.0/0.1.255.255', script.MANUAL),
    ('0.0.0.0/15', script.MANUAL),
    ('::', script.MANUAL),
    ('225.0.0.0', script.MANUAL),
    ('225.0.0.0/', script.MANUAL),
    ('225.0.0.0/17', script.MANUAL),
    ('225.0.0.0/14', script.MANUAL),
    ('225.0.0.0/15/15', script.MANUAL),
    ('225.1.0.0/15', script.MANUAL),
    ('225.0.0.1/15', script.MANUAL),
    ('224.254.0.0/15', script.MANUAL),
    ('232.0.0.0/15', script.MANUAL),
    ('239.254.0.0/15', script.MANUAL),
    ('2001:db8::/15', script.MANUAL),
    ('225.002.0.0/15', script.MANUAL),
    ('225.256.0.0/15', script.MANUAL),
    ('225.0.0/15', script.MANUAL),
    ('invalid/15', script.MANUAL),
])
def test_gipo_pool_validity(run_check, mock_icurl, icurl_outputs, pool, expected_result):
    icurl_outputs[GIPO_POOLS] = [system_gipo('Tenant1', configGipoPool=pool)]

    result = run_check()

    assert result.result == expected_result
    expected_rows = [['resPolCont/systemGipo-[uni/tn-Tenant1]', pool]] if expected_result == script.MANUAL else []
    assert [row[:2] for row in result.data] == expected_rows


@pytest.mark.parametrize('pools', [
    [],
    [system_gipo('Tenant1')],
    [system_gipo('Tenant1', configGipoPool='0.0.0.0', configIPv6GipoPool='2001:db8::/64')],
])
def test_unconfigured_ipv4_pool(run_check, mock_icurl, icurl_outputs, pools):
    icurl_outputs[GIPO_POOLS] = pools

    result = run_check()

    assert result.result == script.PASS
    assert result.data == []


@pytest.mark.parametrize('cversion,tversion', [
    ('5.2(3g)', '6.0(8f)'),
    ('6.0(8f)', '6.0(9d)'),
    ('6.1(6g)', '6.2(3g)'),
    ('6.2(3g)', None),
])
def test_saved_pools_across_versions(run_check, mock_icurl, icurl_outputs, cversion, tversion):
    icurl_outputs[GIPO_POOLS] = [
        system_gipo('Tenant1', configGipoPool='227.2.0.0/15'),
        system_gipo('Tenant2', configGipoPool='225.1.0.0/15'),
        system_gipo('Tenant3'),
        system_gipo('Tenant4', configGipoPool='231.254.0.0/17'),
    ]

    result = run_check(cversion=script.AciVersion(cversion),
                       tversion=script.AciVersion(tversion) if tversion else None)

    assert result.result == script.MANUAL
    assert [row[:2] for row in result.data] == [
        ['resPolCont/systemGipo-[uni/tn-Tenant2]', '225.1.0.0/15'],
        ['resPolCont/systemGipo-[uni/tn-Tenant4]', '231.254.0.0/17'],
    ]


@pytest.mark.parametrize('response', [
    {'totalCount': '1', 'imdata': []},
    {'totalCount': '1', 'imdata': [{'error': {'attributes': {'code': '400', 'text': 'Invalid class'}}}]},
])
def test_gipo_pool_query_error(run_check, mock_icurl, icurl_outputs, response):
    icurl_outputs[GIPO_POOLS] = response

    result = run_check()

    assert result.result == script.ERROR
