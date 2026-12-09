import importlib

import pytest


script = importlib.import_module('aci-preupgrade-validation-script')
test_function = 'pod_ptep_routable_pool_overlap_check'

POD_PROFILES = 'fvPodConnP.json?rsp-subtree=children'
ROUTABLE_POOLS = 'fabricExtRoutablePodSubnet.json'


def pod_profile(pod_id, addresses, other_child_address=None, include_child_dn=False):
    dn = 'uni/tn-infra/fabricExtConnP-1/podConnP-{}'.format(pod_id)
    children = []
    for address in addresses:
        attributes = {'addr': address}
        if include_child_dn:
            attributes['dn'] = '{}/ip-[{}]'.format(dn, address)
        else:
            attributes['rn'] = 'ip-[{}]'.format(address)
        children.append({'fvIp': {'attributes': attributes}})
    if other_child_address:
        children.append({'fvExtRoutableUcastConnP': {'attributes': {'addr': other_child_address}}})
    return {'fvPodConnP': {'attributes': {'dn': dn, 'id': str(pod_id)}, 'children': children}}


def routable_pool(pod_id, subnet, reserved_count):
    return {'fabricExtRoutablePodSubnet': {'attributes': {
        'dn': 'uni/controller/setuppol/setupp-{}/extrtpodsubnet-[{}]'.format(pod_id, subnet),
        'pool': subnet,
        'reserveAddressCount': str(reserved_count),
        'state': 'active',
    }}}


@pytest.mark.parametrize('profiles,pools,expected_result,expected_pteps', [
    (
        [pod_profile(1, ['192.0.2.1/32'], '192.0.2.20/32'),
         pod_profile(2, ['198.51.100.1/32'])],
        [routable_pool(1, '192.0.2.0/24', 6),
         routable_pool(2, '198.51.100.0/24', 7)],
        script.PASS,
        [],
    ),
    (
        [pod_profile(2, ['192.0.2.1/32', '192.0.2.2/32', '192.0.2.3/32', '192.0.2.4/32'])],
        [routable_pool(2, '192.0.2.0/24', 3)],
        script.FAIL_O,
        [(2, '192.0.2.4/32')],
    ),
    (
        [pod_profile(1, ['198.51.100.40/32'])],
        [routable_pool(1, '198.51.100.0/24', 0)],
        script.FAIL_O,
        [(1, '198.51.100.40/32')],
    ),
    (
        [pod_profile(1, ['203.0.113.4/32'])],
        [routable_pool(2, '203.0.113.0/24', 3)],
        script.FAIL_O,
        [(1, '203.0.113.4/32')],
    ),
    (
        [pod_profile(1, ['203.0.113.4/32'], include_child_dn=True)],
        [routable_pool(1, '203.0.113.0/24', 0)],
        script.FAIL_O,
        [(1, '203.0.113.4/32')],
    ),
    (
        [pod_profile(1, ['203.0.113.50/32'])],
        [routable_pool(1, '198.51.100.0/24', 0)],
        script.PASS,
        [],
    ),
    ([pod_profile(1, ['203.0.113.50/32'])], [], script.PASS, []),
    ([], [routable_pool(1, '203.0.113.0/24', 0)], script.PASS, []),
])
def test_pod_ptep_routable_pool_overlap(run_check, mock_icurl, icurl_outputs,
                                        profiles, pools, expected_result, expected_pteps):
    icurl_outputs[POD_PROFILES] = profiles
    icurl_outputs[ROUTABLE_POOLS] = pools

    result = run_check()

    assert result.result == expected_result
    assert [row[:2] for row in result.data] == [
        ['uni/tn-infra/fabricExtConnP-1/podConnP-{}/ip-[{}]'.format(pod_id, address), address]
        for pod_id, address in expected_pteps
    ]
