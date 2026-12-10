import importlib

import pytest

script = importlib.import_module("aci-preupgrade-validation-script")

test_function = "hsrp_dual_stack_vmac_check"

out1 = "uni/tn-Tenant1/out-L3Out1"
out2 = "uni/tn-Tenant1/out-L3Out2"
vrf1 = "uni/tn-Tenant1/ctx-VRF1"
vrf2 = "uni/tn-Tenant1/ctx-VRF2"
lifp1 = out1 + "/lnodep-NodeProfile1/lifp-Profile1"
lifp2 = out1 + "/lnodep-NodeProfile2/lifp-Profile2"
lifp3 = out2 + "/lnodep-NodeProfile3/lifp-Profile3"
path1 = "topology/pod-1/paths-101/pathep-[eth1/10]"
path2 = "topology/pod-1/paths-102/pathep-[eth1/10]"
port_channel = "topology/pod-1/paths-101/pathep-[Port1]"
vpc_path = "topology/pod-1/protpaths-101-102/pathep-[Port1]"
mac1 = "00:00:5E:00:53:01"
mac2 = "00:00:5E:00:53:02"
zero = ":".join(["00"] * 6)


def group(lifp, name, family, mac):
    attrs = {"dn": lifp + "/hsrpIfP/hsrpGroup-" + name, "groupAf": family}
    if mac is not None:
        attrs["mac"] = mac
    return {"hsrpGroupP": {"attributes": attrs}}


def path(lifp, tdn, vlan="vlan-3001", if_type="sub-interface"):
    return {"l3extRsPathL3OutAtt": {"attributes": {
        "dn": lifp + "/rspathL3OutAtt-[" + tdn + "]",
        "tDn": tdn, "encap": vlan, "ifInstT": if_type,
    }}}


def vrf(out, tdn):
    return {"l3extRsEctx": {"attributes": {"dn": out + "/rsectx", "tDn": tdn}}}


@pytest.fixture
def icurl_outputs(request):
    return {
        "hsrpGroupP.json": request.param[0],
        "l3extRsPathL3OutAtt.json": request.param[1],
        "l3extRsEctx.json": request.param[2],
    }


@pytest.mark.parametrize(
    "icurl_outputs, expected_result, expected_data",
    [
        (
            ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", "0000.5e00.5301")],
             [path(lifp1, path1)], [vrf(out1, vrf1)]),
            script.PASS, [],
        ),
        (
            ([group(lifp1, "Group2", "ipv6", mac2), group(lifp1, "Group1", "ipv4", mac1)],
             [path(lifp1, path1)], [vrf(out1, vrf1)]),
            script.MANUAL, [[vrf1, path1, "vlan-3001", lifp1 + "/hsrpIfP/hsrpGroup-Group1", mac1,
                             lifp1 + "/hsrpIfP/hsrpGroup-Group2", mac2]],
        ),
        (
            ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", "")],
             [path(lifp1, path1), path(lifp2, path1)], [vrf(out1, vrf1)]),
            script.MANUAL, [[vrf1, path1, "vlan-3001", lifp1 + "/hsrpIfP/hsrpGroup-Group1", mac1,
                             lifp2 + "/hsrpIfP/hsrpGroup-Group2", "default"]],
        ),
        (
            ([group(lifp1, "Group1", "ipv4", None), group(lifp3, "Group2", "ipv6", mac2)],
             [path(lifp1, port_channel, "unknown", "l3-port"), path(lifp3, port_channel, "", "l3-port")],
             [vrf(out1, vrf1), vrf(out2, vrf1)]),
            script.MANUAL, [[vrf1, port_channel, "-", lifp1 + "/hsrpIfP/hsrpGroup-Group1", "default",
                             lifp3 + "/hsrpIfP/hsrpGroup-Group2", mac2]],
        ),
        (
            ([group(lifp1, "Group1", "ipv4", zero), group(lifp1, "Group2", "ipv6", zero)],
             [path(lifp1, path1)], [vrf(out1, vrf1)]),
            script.MANUAL, [[vrf1, path1, "vlan-3001", lifp1 + "/hsrpIfP/hsrpGroup-Group1", "default",
                             lifp1 + "/hsrpIfP/hsrpGroup-Group2", "default"]],
        ),
        (
            ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", mac2)],
             [path(lifp1, path2), path(lifp1, path1)], [vrf(out1, vrf1)]),
            script.MANUAL, [
                [vrf1, path1, "vlan-3001", lifp1 + "/hsrpIfP/hsrpGroup-Group1", mac1,
                 lifp1 + "/hsrpIfP/hsrpGroup-Group2", mac2],
                [vrf1, path2, "vlan-3001", lifp1 + "/hsrpIfP/hsrpGroup-Group1", mac1,
                 lifp1 + "/hsrpIfP/hsrpGroup-Group2", mac2],
            ],
        ),
    ],
    indirect=["icurl_outputs"],
)
def test_mac_comparison(run_check, mock_icurl, expected_result, expected_data):
    result = run_check(cversion=script.AciVersion("5.2(8i)"), tversion=script.AciVersion("6.0(2h)"))
    assert result.result == expected_result
    assert result.data == expected_data


@pytest.mark.parametrize(
    "icurl_outputs",
    [
        ([], [], []),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv4", mac2)],
         [path(lifp1, path1)], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp3, "Group2", "ipv6", mac2)],
         [path(lifp1, path1), path(lifp3, path1)], [vrf(out1, vrf1), vrf(out2, vrf2)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", mac2)],
         [path(lifp1, path1), path(lifp2, path2)], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", mac2)],
         [path(lifp1, path1), path(lifp2, path1, "vlan-3002")], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", mac2)],
         [path(lifp1, path1, if_type="ext-svi"), path(lifp2, path1, if_type="ext-svi")], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", mac2)],
         [path(lifp1, vpc_path)], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", mac2)],
         [path(lifp1, path1, "unknown")], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", mac2)],
         [path(lifp1, path1), path(lifp2, "")], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp2, "Group2", "ipv6", mac2)],
         [path(lifp1, path1)], [vrf(out1, vrf1)]),
        ([group(lifp1, "Group1", "ipv4", mac1), group(lifp3, "Group2", "ipv6", mac2)],
         [path(lifp1, path1), path(lifp3, path1)], [vrf(out1, vrf1)]),
    ],
    indirect=True,
)
def test_non_matching_groups(run_check, mock_icurl):
    result = run_check(cversion=script.AciVersion("5.2(8i)"), tversion=script.AciVersion("6.0(2h)"))
    assert result.result == script.PASS
    assert not result.data


@pytest.mark.parametrize(
    "icurl_outputs, cversion, tversion, expected_result",
    [
        ((None, None, None), "5.2(8i)", None, script.MANUAL),
        ((None, None, None), None, "6.0(2h)", script.MANUAL),
        ((None, None, None), "5.2(8i)", "6.0(1j)", script.NA),
        ((None, None, None), "6.0(2h)", "6.0(3d)", script.NA),
        (([], [], []), "6.0(1j)", "6.0(2h)", script.PASS),
        (([], [], []), "5.2(8i)", "6.1(6g)", script.PASS),
    ],
    indirect=["icurl_outputs"],
)
def test_version_gate(run_check, mock_icurl, cversion, tversion, expected_result):
    result = run_check(
        cversion=script.AciVersion(cversion) if cversion else None,
        tversion=script.AciVersion(tversion) if tversion else None,
    )
    assert result.result == expected_result
    assert not result.data


@pytest.mark.parametrize(
    "icurl_outputs, expected_result",
    [
        (
            ([{"error": {"attributes": {"text": "API request failed"}}}], [], []),
            script.ERROR,
        ),
        (
            ({"totalCount": "1", "imdata": []}, [], []),
            script.ERROR,
        ),
        (
            ([{"totalCount": "2", "imdata": [group(lifp1, "Group1", "ipv4", mac1)]},
              {"totalCount": "2", "imdata": [{"error": {"attributes": {"text": "API request failed"}}}]}],
             [], []),
            script.ERROR,
        ),
        (
            ([{"totalCount": "2", "imdata": [group(lifp1, "Group1", "ipv4", mac1)]},
              {"totalCount": "2", "imdata": [group(lifp1, "Group2", "ipv6", mac2)]}],
             [path(lifp1, path1)], [vrf(out1, vrf1)]),
            script.MANUAL,
        ),
        (
            ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", mac2)],
             {"totalCount": "1", "imdata": []}, [vrf(out1, vrf1)]),
            script.ERROR,
        ),
        (
            ([group(lifp1, "Group1", "ipv4", mac1), group(lifp1, "Group2", "ipv6", mac2)],
             [path(lifp1, path1)], {"totalCount": "1", "imdata": []}),
            script.ERROR,
        ),
    ],
    indirect=["icurl_outputs"],
)
def test_api_results(run_check, mock_icurl, expected_result):
    result = run_check(cversion=script.AciVersion("5.2(8i)"), tversion=script.AciVersion("6.0(2h)"))
    assert result.result == expected_result
