import importlib

import pytest

script = importlib.import_module("aci-preupgrade-validation-script")
test_function = "am_bgp_redistribution_empty_match_check"

LEAF = 'topology/pod-1/node-101'
OTHER_LEAF = 'topology/pod-2/node-101'
MAP = 'imp-ctx-bgp-am-interleak-10001'
OTHER_MAP = 'imp-ctx-bgp-am-interleak-10002'
VRF = 'Tenant1:VRF1'
SYNTHETIC_LATER_RELEASE = '9.9(9z)'
REFERENCE_QUERY = 'bgpInterLeakP.json?query-target-filter=eq(bgpInterLeakP.proto,"am")'

METRIC = {'rtmapMatchRtMetric': {'attributes': {'metric': '0'}}}
PREFIX = {'rtmapMatchRtDst': {'attributes': {'pfxList': 'PrefixList1'}}}
SET = {'rtmapSetRtMetric': {'attributes': {'metric': '1'}}}


def leaf(dn=LEAF, version='n9000-16.0(9d)'):
    return {'fabricNode': {'attributes': {'dn': dn, 'role': 'leaf', 'version': version}}}


def reference(leaf_dn=LEAF, vrf=VRF, family='ipv4-ucast', name=MAP, policy='default'):
    dn = '{}/sys/bgp/inst/dom-{}/af-{}/interleak-am-interleak-{}'.format(leaf_dn, vrf, family, policy)
    return {'bgpInterLeakP': {'attributes': {'dn': dn, 'proto': 'am', 'rtMap': name}}}


def entry(children, order='20', action='permit'):
    obj = {'attributes': {'rn': 'ent-' + order, 'action': action, 'order': order}}
    if children is not None:
        obj['children'] = children
    return {'rtmapEntry': obj}


def map_query(leaf_dn=LEAF, name=MAP):
    return leaf_dn + '/sys/rpm/rtmap-' + name + '.json?rsp-subtree=full'


def route_map(entries, leaf_dn=LEAF, name=MAP):
    return [{'rtmapRule': {
        'attributes': {'dn': leaf_dn + '/sys/rpm/rtmap-' + name, 'name': name},
        'children': entries,
    }}]


@pytest.mark.parametrize('target,source,expected', [
    (None, '16.0(9d)', script.MANUAL),
    ('16.0(9h)', '16.0(9d)', script.NA),
    ('16.1(1f)', '16.0(9d)', script.NA),
    ('16.1(2f)', '15.0(1k)', script.MANUAL),
    ('6.1(2f)', '15.2(3g)', script.MANUAL),
    ('16.1(2f)', '16.0(9e)', script.MANUAL),
    ('16.1(2f)', '16.1(1f)', script.MANUAL),
    ('16.2(1f)', '16.0(9d)', script.MANUAL),
    (SYNTHETIC_LATER_RELEASE, '16.0(9d)', script.MANUAL),
    (SYNTHETIC_LATER_RELEASE, SYNTHETIC_LATER_RELEASE, script.NA),
    ('16.2(3g)', '16.1(2f)', script.NA),
    ('16.2(3g)', '16.2(1g)', script.NA),
    ('16.2(3g)', '14.2(7u)', script.NA),
    ('16.2(3g)', '', script.MANUAL),
])
def test_versions(run_check, mock_icurl, icurl_outputs, target, source, expected):
    icurl_outputs.update({
        REFERENCE_QUERY: [reference()],
    })
    if expected == script.MANUAL and target:
        icurl_outputs[map_query()] = route_map([entry([METRIC])])
    tversion = script.AciVersion(target) if target else None

    result = run_check(tversion=tversion, fabric_nodes=[leaf(version=source)])

    assert result.result == expected
    if expected == script.MANUAL and target:
        assert result.data[0][:6] == [LEAF, source or 'Unknown', VRF, 'ipv4-ucast', MAP, '20']


def test_pre_feature_fabric(run_check, mock_icurl):
    result = run_check(
        tversion=script.AciVersion('6.1(4h)'),
        fabric_nodes=[leaf(version='n9000-14.2(7u)'), leaf(OTHER_LEAF, 'n9000-14.2(4i)')],
    )

    assert result.result == script.NA


@pytest.mark.parametrize('numeric_patch,expected', [('target', script.NA), ('source', script.MANUAL)])
def test_numeric_patch(run_check, mock_icurl, icurl_outputs, monkeypatch, numeric_patch, expected):
    aci_version = script.AciVersion

    class ParsedSourceVersion(aci_version):
        def __init__(self, version):
            aci_version.__init__(self, version)
            if version.startswith('n9000-'):
                self.patch1 = '1'

    tversion = aci_version('16.1(2f)')
    if numeric_patch == 'target':
        tversion.patch1 = '1'
        source = 'n9000-16.0(9d)'
    else:
        monkeypatch.setattr(script, 'AciVersion', ParsedSourceVersion)
        source = 'n9000-16.1(2f)'
    icurl_outputs.update({
        REFERENCE_QUERY: [reference()],
        map_query(): route_map([entry([METRIC])]),
    })

    result = run_check(tversion=tversion, fabric_nodes=[leaf(version=source)])

    assert result.result == expected


@pytest.mark.parametrize('entries,expected,orders', [
    ([entry([METRIC])], script.MANUAL, ['20']),
    ([entry([METRIC, PREFIX], '10'), entry([METRIC], '30')], script.MANUAL, ['30']),
    ([entry([METRIC, PREFIX])], script.PASS, []),
    ([entry([SET, METRIC])], script.PASS, []),
    ([entry([METRIC], action='deny')], script.PASS, []),
    ([entry([{'rtmapMatchRtMetric': {'attributes': {'metric': '7'}}}])], script.PASS, []),
    ([entry([PREFIX])], script.PASS, []),
    ([entry(None)], script.PASS, []),
    ([], script.MANUAL, ['-']),
    (None, script.MANUAL, ['-']),
])
def test_sequences(run_check, mock_icurl, icurl_outputs, entries, expected, orders):
    icurl_outputs.update({
        REFERENCE_QUERY: [reference(family='ipv6-ucast')],
        map_query(): route_map(entries) if entries is not None else [],
    })

    result = run_check(tversion=script.AciVersion('6.2(3g)'), fabric_nodes=[leaf()])

    assert result.result == expected
    assert [row[:6] for row in result.data] == [
        [LEAF, 'n9000-16.0(9d)', VRF, 'ipv6-ucast', MAP, order] for order in orders
    ]


@pytest.mark.parametrize('refs', [[], [reference(name='RouteMap1')]])
def test_unreferenced_route_map(run_check, mock_icurl, icurl_outputs, refs):
    icurl_outputs[REFERENCE_QUERY] = refs

    result = run_check(tversion=script.AciVersion('6.1(2f)'), fabric_nodes=[leaf()])

    assert result.result == script.PASS


def test_mixed_leaves_and_families(run_check, mock_icurl, icurl_outputs):
    fixed_leaf = 'topology/pod-1/node-102'
    other_vrf = 'Tenant1:VRF2'
    icurl_outputs.update({
        REFERENCE_QUERY: [
            reference(), reference(family='ipv6-ucast'), reference(policy='Policy1'),
            reference(leaf_dn=fixed_leaf),
            reference(leaf_dn=OTHER_LEAF, vrf=other_vrf, name=OTHER_MAP),
        ],
        map_query(): route_map([entry([METRIC])]),
        map_query(OTHER_LEAF, OTHER_MAP): route_map([entry([METRIC])], OTHER_LEAF, OTHER_MAP),
    })

    result = run_check(
        tversion=script.AciVersion('6.2(3g)'),
        fabric_nodes=[leaf(), leaf(fixed_leaf, '16.1(2f)'), leaf(OTHER_LEAF, '15.2(3g)')],
    )

    assert result.result == script.MANUAL
    assert [row[:6] for row in result.data] == [
        [LEAF, 'n9000-16.0(9d)', VRF, 'ipv4-ucast, ipv6-ucast', MAP, '20'],
        [OTHER_LEAF, '15.2(3g)', other_vrf, 'ipv4-ucast', OTHER_MAP, '20'],
    ]


@pytest.mark.parametrize('pages,expected', [
    ([{'totalCount': '2', 'imdata': [reference()]},
      {'totalCount': '2', 'imdata': [reference(family='ipv6-ucast')]}], script.PASS),
    ([{'totalCount': '1', 'imdata': []}], script.ERROR),
])
def test_reference_inventory(run_check, mock_icurl, icurl_outputs, pages, expected):
    icurl_outputs.update({
        REFERENCE_QUERY: pages,
        map_query(): route_map([entry([PREFIX, METRIC])]),
    })

    result = run_check(tversion=script.AciVersion('6.1(2f)'), fabric_nodes=[leaf()])

    assert result.result == expected
