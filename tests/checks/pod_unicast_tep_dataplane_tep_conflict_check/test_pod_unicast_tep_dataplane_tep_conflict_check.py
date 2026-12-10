import importlib

import pytest


script = importlib.import_module('aci-preupgrade-validation-script')
test_function = 'pod_unicast_tep_dataplane_tep_conflict_check'

POD_PROFILES = 'fvPodConnP.json?rsp-subtree=children&rsp-subtree-class=fvIp,fvExtRoutableUcastConnP'
DATA_PLANE_TEP = '192.0.2.1/24'
UNICAST_TEP = '192.0.2.1/32'
TARGET_VERSION = script.AciVersion('6.1(4h)')


def pod_profile(pod, dataplane_teps, unicast_teps):
    dn = 'uni/tn-infra/fabricExtConnP-1/podConnP-{}'.format(pod)
    children = [{'fvIp': {'attributes': {'addr': addr}}} for addr in dataplane_teps]
    children += [{'fvExtRoutableUcastConnP': {'attributes': {'addr': addr}}} for addr in unicast_teps]
    return {'fvPodConnP': {'attributes': {'dn': dn, 'id': str(pod)}, 'children': children}}


def spine(pod, node, state='active', role='spine'):
    return {'fabricNode': {'attributes': {
        'dn': 'topology/pod-{}/node-{}'.format(pod, node),
        'role': role,
        'fabricSt': state,
    }}}


@pytest.fixture
def fabric_nodes():
    return [spine(1, 201), spine(2, 202)]


@pytest.mark.parametrize('icurl_outputs, expected', [
    ({POD_PROFILES: []}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], ['192.0.2.2/24'])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], []), pod_profile(2, [], [UNICAST_TEP])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], ['192.0.2.2/32']),
                     pod_profile(2, ['192.0.2.2/32'], [UNICAST_TEP])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [UNICAST_TEP])]}, script.FAIL_O),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], ['192.0.2.1'])]}, script.FAIL_O),
    ({POD_PROFILES: [pod_profile(1, ['2001:db8::1/128'], ['2001:db8::2/128'])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, ['2001:db8::1/128'], ['2001:db8::1/128'])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, ['2001:db8::1/128'], [UNICAST_TEP])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], ['2001:db8::1/128'])]}, script.PASS),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [UNICAST_TEP, '192.0.2.2/32'])]}, script.MANUAL),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP, '192.0.2.2/32'], [UNICAST_TEP])]}, script.MANUAL),
    ({POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [''])]}, script.MANUAL),
])
def test_pod_tep_conflict(run_check, mock_icurl, fabric_nodes, expected):
    result = run_check(tversion=TARGET_VERSION, fabric_nodes=fabric_nodes)

    assert result.result == expected
    assert len(result.data) == (0 if expected == script.PASS else 1)


@pytest.mark.parametrize('fabric_nodes', [
    [],
    [spine(1, 201), spine(1, 202)],
    [spine(1, 201), spine(2, 202, state='inactive')],
    [spine(1, 201), spine(2, 202, role='leaf')],
    [spine(2, 202), spine(3, 203)],
])
@pytest.mark.parametrize('icurl_outputs', [
    {POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [UNICAST_TEP])]},
])
def test_match_without_inter_pod_exposure(run_check, mock_icurl, fabric_nodes):
    result = run_check(tversion=TARGET_VERSION, fabric_nodes=fabric_nodes)

    assert result.result == script.MANUAL
    assert result.data[0][:4] == ['uni/tn-infra/fabricExtConnP-1/podConnP-1', '1', DATA_PLANE_TEP, UNICAST_TEP]


@pytest.mark.parametrize('icurl_outputs', [
    {POD_PROFILES: [
        pod_profile(1, [DATA_PLANE_TEP], [UNICAST_TEP]),
        pod_profile(2, ['192.0.2.2/32'], ['']),
    ]},
])
def test_outage_warning_takes_precedence(run_check, mock_icurl, fabric_nodes):
    result = run_check(tversion=TARGET_VERSION, fabric_nodes=fabric_nodes)

    assert result.result == script.FAIL_O
    assert [row[1] for row in result.data] == ['1', '2']
    assert result.data[0][:4] == ['uni/tn-infra/fabricExtConnP-1/podConnP-1', '1', DATA_PLANE_TEP, UNICAST_TEP]


@pytest.mark.parametrize('icurl_outputs', [{POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [])]}])
def test_unrelated_child_is_ignored(run_check, mock_icurl, icurl_outputs, fabric_nodes):
    children = icurl_outputs[POD_PROFILES][0]['fvPodConnP']['children']
    children.append({'fvIntersiteConnP': {'attributes': {'addr': UNICAST_TEP}}})

    result = run_check(tversion=TARGET_VERSION, fabric_nodes=fabric_nodes)

    assert result.result == script.PASS
    assert result.data == []


@pytest.mark.parametrize('tversion, expected', [
    (None, script.MANUAL),
    (script.AciVersion('6.1(3g)'), script.NA),
    (script.AciVersion('6.1(4h)'), script.FAIL_O),
    (script.AciVersion('16.1(4h)'), script.FAIL_O),
    (script.AciVersion('6.2(1g)'), script.FAIL_O),
])
@pytest.mark.parametrize('icurl_outputs', [
    {POD_PROFILES: [pod_profile(1, [DATA_PLANE_TEP], [UNICAST_TEP])]},
])
def test_target_version_gate(run_check, mock_icurl, fabric_nodes, tversion, expected):
    result = run_check(cversion=script.AciVersion('6.1(6g)'), tversion=tversion, fabric_nodes=fabric_nodes)

    assert result.result == expected


@pytest.mark.parametrize('icurl_outputs', [
    {POD_PROFILES: [{'error': {'attributes': {'code': '500', 'text': 'API error'}}}]},
])
def test_profile_query_error(run_check, mock_icurl, fabric_nodes):
    result = run_check(tversion=TARGET_VERSION, fabric_nodes=fabric_nodes)

    assert result.result == script.ERROR
