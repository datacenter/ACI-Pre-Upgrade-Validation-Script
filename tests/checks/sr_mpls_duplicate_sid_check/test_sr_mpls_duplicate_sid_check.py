import importlib

import pytest


script = importlib.import_module("aci-preupgrade-validation-script")
test_function = "sr_mpls_duplicate_sid_check"

l3outs_api = (
    'uni/tn-infra.json?query-target=children&target-subtree-class=l3extOut&rsp-subtree=full'
    '&rsp-subtree-class=l3extRsEctx,mplsExtP,l3extRsNodeL3OutAtt,l3extLoopBackIfP,mplsNodeSidP,l3extRsPathL3OutAtt,bgpPeerP'
)
overlay_vrf = 'uni/tn-infra/ctx-overlay-1'
mpls_only = 'send-com,segment-routing-disable,send-ext-com'


def mo(classname, children=(), **attributes):
    obj = {'attributes': attributes}
    if children:
        obj['children'] = list(children)
    return {classname: obj}


def sid(offset):
    return [] if offset is None else [mo('mplsNodeSidP', sidoffset=str(offset))]


def node(node_id, offset, explicit=True, router_loopback=False, router_sid=None):
    children = [mo('l3extLoopBackIfP', sid(offset), addr='192.0.2.{}/32'.format(node_id))] if explicit else []
    children += sid(router_sid)
    return mo('l3extRsNodeL3OutAtt', children, tDn='topology/pod-1/node-{}'.format(node_id),
              rtrIdLoopBack='yes' if router_loopback else 'no')


def peer(ctrl='send-com', classname='bgpPeerP'):
    return mo(classname, ctrl=ctrl, addr='198.51.100.1')


def interface(path, *peers):
    return mo('l3extLIfP', [mo('l3extRsPathL3OutAtt', peers, tDn='topology/pod-1/' + path)])


def l3out(name, children, mpls=True, vrf=overlay_vrf):
    out_children = [mo('l3extRsEctx', tDn=vrf), mo('l3extLNodeP', children)]
    if mpls:
        out_children.append(mo('mplsExtP', rn='mplsExtP'))
    return mo('l3extOut', out_children, name=name, dn='uni/tn-infra/out-' + name)


@pytest.mark.parametrize(
    'current,target,expected_result',
    [
        ('4.2(7u)', '6.0(9c)', script.NA),
        ('5.0(1k)', '6.0(9c)', script.PASS),
        ('5.2(3g)', '6.0(8h)', script.NA),
        ('5.2(3g)', '6.0(9c)', script.PASS),
        ('6.0(8h)', '6.0(9c)', script.PASS),
        ('6.0(9c)', '6.1(2f)', script.NA),
        ('6.0(9d)', '6.1(2f)', script.NA),
        ('6.0(8h)', '6.1(1f)', script.NA),
        ('6.0(8h)', '6.1(2f)', script.PASS),
        ('6.1(1f)', '6.1(2f)', script.PASS),
        ('6.1(2f)', '6.2(1g)', script.NA),
        ('6.1(1f)', '6.2(1g)', script.PASS),
        ('6.2(1g)', '6.2(3g)', script.NA),
        ('6.0(8h)', None, script.MANUAL),
        (None, '6.1(2f)', script.MANUAL),
    ],
)
def test_version_gate(run_check, mock_icurl, icurl_outputs, current, target, expected_result):
    if expected_result == script.PASS:
        icurl_outputs[l3outs_api] = []
    result = run_check(cversion=script.AciVersion(current) if current else None,
                       tversion=script.AciVersion(target) if target else None)
    assert result.result == expected_result
    assert result.data == []


@pytest.mark.parametrize(
    'icurl_outputs,expected_rows',
    [
        ({l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer()),
                                      node(102, 0), interface('paths-102/pathep-[eth1/1]', peer(mpls_only))])]},
         [[overlay_vrf, '0', '101', 'OutA', 'yes'], [overlay_vrf, '0', '102', 'OutA', 'no']]),
        ({l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0),
                                      interface('protpaths-101-102/pathep-[PortGroup1]', peer())])]},
         [[overlay_vrf, '0', '101', 'OutA', 'yes'], [overlay_vrf, '0', '102', 'OutA', 'yes']]),
        ({l3outs_api: [l3out('OutA', [node(101, 100), interface('paths-101/pathep-[eth1/1]', peer())]),
                       l3out('OutB', [node(102, 100)]), l3out('OutC', [node(101, 100)])]},
         [[overlay_vrf, '100', '101', 'OutA, OutC', 'yes'], [overlay_vrf, '100', '102', 'OutB', 'no']]),
        ({l3outs_api: [l3out('OutA', [node(101, None), interface('paths-101/pathep-[eth1/1]', peer())]),
                       l3out('OutB', [node(102, None, explicit=False, router_loopback=True)], mpls=False)]},
         [[overlay_vrf, '0', '101', 'OutA', 'yes'], [overlay_vrf, '0', '102', 'OutB', 'no']]),
        ({l3outs_api: [l3out('OutA', [node(101, None, router_loopback=True),
                                      interface('paths-101/pathep-[eth1/1]', peer())]),
                       l3out('OutB', [node(102, None, explicit=False, router_loopback=True, router_sid=0)])]},
         [[overlay_vrf, '0', '101', 'OutA', 'yes'], [overlay_vrf, '0', '102', 'OutB', 'no']]),
        ({l3outs_api: [l3out('OutA', [node(101, 0),
                                      interface('paths-101/pathep-[eth1/1]', peer(mpls_only), peer(''))]),
                       l3out('OutB', [node(102, 0)])]},
         [[overlay_vrf, '0', '101', 'OutA', 'yes'], [overlay_vrf, '0', '102', 'OutB', 'no']]),
    ],
)
def test_duplicate_offsets(run_check, mock_icurl, expected_rows):
    result = run_check(cversion=script.AciVersion('5.2(3g)'), tversion=script.AciVersion('6.0(9c)'))
    assert result.result == script.MANUAL
    assert result.data == expected_rows


@pytest.mark.parametrize(
    'icurl_outputs',
    [
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0),
                                     interface('paths-101/pathep-[eth1/1]', peer(mpls_only))])]},
        {l3outs_api: [l3out('OutA', [node(101, 100), node(102, 100),
                                     interface('paths-101/pathep-[eth1/1]', peer(mpls_only))])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 100),
                                     interface('protpaths-101-102/pathep-[PortGroup1]', peer())])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(101, 0)])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(102, None, explicit=False, router_loopback=True)])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(102, None, explicit=False, router_sid=0)])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0), peer()])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0),
                                     interface('paths-101/pathep-[eth1/1]', peer(classname='bgpInfraPeerP'))])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0),
                                     interface('paths-101/extpaths-120/pathep-[eth1/1]', peer())])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())], mpls=False),
                      l3out('OutB', [node(102, 0)])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(102, 0)], vrf='uni/tn-infra/ctx-VRF1')]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(102, 0)], vrf='')]},
        {l3outs_api: [l3out('OutA', [node(101, 0), interface('paths-101/pathep-[eth1/1]', peer())]),
                      l3out('OutB', [node(101, 100)], mpls=False), l3out('OutC', [node(102, 100)])]},
    ],
)
def test_exclusions(run_check, mock_icurl):
    result = run_check(cversion=script.AciVersion('5.2(3g)'), tversion=script.AciVersion('6.1(2f)'))
    assert result.result == script.PASS
    assert result.data == []


@pytest.mark.parametrize(
    'icurl_outputs',
    [
        {l3outs_api: {'totalCount': '1', 'imdata': []}},
        {l3outs_api: [mo('error', code='1', text='API request failed')]},
        {l3outs_api: [l3out('OutA', [mo('l3extRsNodeL3OutAtt', rtrIdLoopBack='no')])]},
        {l3outs_api: [l3out('OutA', [node(101, 0), node(102, 0),
                                     interface('paths-101/pathep-[eth1/1]', mo('bgpPeerP'))])]},
        {l3outs_api: [l3out('OutA', [node(101, 'invalid'), node(102, 0),
                                     interface('paths-101/pathep-[eth1/1]', peer())])]},
    ],
)
def test_incomplete_response(run_check, mock_icurl):
    result = run_check(cversion=script.AciVersion('5.2(3g)'), tversion=script.AciVersion('6.1(2f)'))
    assert result.result == script.ERROR


@pytest.mark.parametrize('icurl_outputs', [{l3outs_api: [mo('error', code='12', text='Unknown class mplsExtP')]}])
def test_unsupported_mpls_class(run_check, mock_icurl):
    result = run_check(cversion=script.AciVersion('5.2(3g)'), tversion=script.AciVersion('6.1(2f)'))
    assert result.result == script.NA
    assert result.data == []
