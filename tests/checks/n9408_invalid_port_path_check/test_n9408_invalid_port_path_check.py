import importlib

import pytest

script = importlib.import_module("aci-preupgrade-validation-script")
test_function = "n9408_invalid_port_path_check"

target_version = "6.3(1a)"
epg_api = 'fvRsPathAtt.json?query-target-filter=wcard(fvRsPathAtt.tDn,"^topology/pod-1/paths-101/pathep-")'
l3out_api = ('l3extRsPathL3OutAtt.json?query-target-filter='
             'wcard(l3extRsPathL3OutAtt.tDn,"^topology/pod-1/paths-101/pathep-")')
epg_pod2_api = epg_api.replace('pod-1', 'pod-2')
l3out_pod2_api = l3out_api.replace('pod-1', 'pod-2')

epg_class = 'fvRsPathAtt'
l3out_class = 'l3extRsPathL3OutAtt'
epg_dn = 'uni/tn-Tenant1/ap-App1/epg-EPG1/rspathAtt-'
l3out_dn = 'uni/tn-infra/out-L3Out1/lnodep-Profile1/lifp-Profile2/rspathL3OutAtt-'

path = 'topology/pod-1/paths-101/pathep-[eth1/23]'
boundary_path = 'topology/pod-1/paths-101/pathep-[eth1/22]'
breakout_path = 'topology/pod-2/paths-101/pathep-[eth2/23/1]'


def fabric_node(pod, model, role, state):
    return {
        'fabricNode': {
            'attributes': {
                'dn': 'topology/pod-{}/node-101'.format(pod),
                'id': '101',
                'model': model,
                'role': role,
                'fabricSt': state,
            }
        }
    }


def attachment(path_class, dn, target):
    return {
        path_class: {
            'attributes': {
                'dn': dn + '[' + target + ']',
                'tDn': target,
                'state': 'unformed',
            }
        }
    }


active_leaf = fabric_node(1, 'N9K-C9408', 'leaf', 'active')
inactive_spine = fabric_node(2, 'N9K-C9400-SW-GX2A', 'spine', 'disabled')
fixed_switch = fabric_node(2, 'N9K-C9336C-FX2', 'leaf', 'active')
epg_finding = ['1', '101', 'N9K-C9408', 'active', epg_dn + '[' + path + ']', path]
l3out_finding = ['2', '101', 'N9K-C9400-SW-GX2A', 'disabled', l3out_dn + '[' + breakout_path + ']', breakout_path]


@pytest.mark.parametrize(
    "tversion, icurl_outputs, expected_result, expected_data",
    [
        (None, {}, script.MANUAL, []),
        ("6.1(6i)", {}, script.NA, []),
        ("6.2(3g)", {}, script.NA, []),
        (target_version, {epg_api: [attachment(epg_class, epg_dn, path)], l3out_api: []},
         script.FAIL_O, [epg_finding]),
        ("aci-n9000-dk9.16.3.1a.bin", {epg_api: [], l3out_api: []}, script.PASS, []),
        ("aci-apic-dk9.6.3.2a.iso", {epg_api: [], l3out_api: []}, script.PASS, []),
    ],
)
def test_target_version(run_check, mock_icurl, icurl_outputs, tversion, expected_result, expected_data):
    result = run_check(tversion=script.AciVersion(tversion) if tversion else None, fabric_nodes=[active_leaf])
    assert result.result == expected_result
    assert result.data == expected_data


@pytest.mark.parametrize(
    "fabric_nodes, icurl_outputs, expected_result, expected_data",
    [
        ([], {}, script.PASS, []),
        ([fixed_switch], {}, script.PASS, []),
        ([inactive_spine], {epg_pod2_api: [], l3out_pod2_api: [attachment(l3out_class, l3out_dn, breakout_path)]},
         script.MANUAL, [l3out_finding]),
        (
            [active_leaf, inactive_spine],
            {
                epg_api: [
                    {'totalCount': '2', 'imdata': [attachment(epg_class, epg_dn, boundary_path)]},
                    {'totalCount': '2', 'imdata': [attachment(epg_class, epg_dn, path)]},
                ],
                l3out_api: [],
                epg_pod2_api: [],
                l3out_pod2_api: [attachment(l3out_class, l3out_dn, breakout_path)],
            },
            script.FAIL_O,
            [epg_finding, l3out_finding],
        ),
        (
            [inactive_spine, active_leaf],
            {
                epg_pod2_api: [],
                l3out_pod2_api: [attachment(l3out_class, l3out_dn, breakout_path)],
                epg_api: [attachment(epg_class, epg_dn, path)],
                l3out_api: [],
            },
            script.FAIL_O,
            [l3out_finding, epg_finding],
        ),
    ],
)
def test_path_attachments(run_check, mock_icurl, icurl_outputs, fabric_nodes, expected_result, expected_data):
    result = run_check(tversion=script.AciVersion(target_version), fabric_nodes=fabric_nodes)
    assert result.result == expected_result
    assert result.data == expected_data


@pytest.mark.parametrize(
    "icurl_outputs",
    [
        {epg_api: [attachment(epg_class, epg_dn, target)], l3out_api: []}
        for target in (
            boundary_path,
            'topology/pod-1/paths-101/pathep-[eth1/22/23]',
            'topology/pod-1/paths-101/pathep-[PC1]',
            'topology/pod-1/protpaths-101-102/pathep-[VPC1]',
            'topology/pod-1/paths-101/extpaths-110/pathep-[eth1/23]',
            'topology/pod-1/paths-101/pathep-[vfc23]',
            'topology/pod-1/paths-101/pathep-[eth1//23]',
            'topology/pod-1/paths-101/pathep-[eth1/23/1/1]',
            path + '/extra',
            'topology/pod-2/paths-101/pathep-[eth1/23]',
            'topology/pod-1/paths-102/pathep-[eth1/23]',
        )
    ],
)
def test_excluded_paths(run_check, mock_icurl, icurl_outputs):
    result = run_check(tversion=script.AciVersion(target_version), fabric_nodes=[active_leaf, fixed_switch])
    assert result.result == script.PASS
    assert result.data == []


@pytest.mark.parametrize(
    "icurl_outputs",
    [
        {epg_api: [], l3out_api: [{'error': {'attributes': {'code': '500', 'text': 'Query failed'}}}]},
        {epg_api: [{'totalCount': '2', 'imdata': [attachment(epg_class, epg_dn, boundary_path)]}], l3out_api: []},
        {
            epg_api: [attachment(epg_class, epg_dn, path)],
            l3out_api: [
                {'totalCount': '2', 'imdata': [attachment(l3out_class, l3out_dn, boundary_path)]},
                {'totalCount': '2', 'imdata': [{'error': {'attributes': {'code': '500', 'text': 'Query failed'}}}]},
            ],
        },
    ],
)
def test_api_failure(run_check, mock_icurl, icurl_outputs):
    result = run_check(tversion=script.AciVersion(target_version), fabric_nodes=[active_leaf])
    assert result.result == script.ERROR
    assert result.data == []
