import os
import pytest
import logging
import importlib
from helpers.utils import read_data

script = importlib.import_module("aci-preupgrade-validation-script")

log = logging.getLogger(__name__)
dir = os.path.dirname(os.path.abspath(__file__))

test_function = "esg_lifctx_selector_consistency_check"

# icurl queries
fvLIfCtxSelector = "fvLIfCtxSelector.json"
vnsRsLIfCtxToBD = "vnsRsLIfCtxToBD.json"
vnsRsLIfCtxToLIf = "vnsRsLIfCtxToLIf.json"
vnsRsLIfCtxToInstP = "vnsRsLIfCtxToInstP.json"
vnsLDevCtx = "vnsLDevCtx.json"

# Test data
#
# Terms: a Service EPG is a vnsLIfCtx (connector) of a device selection policy (vnsLDevCtx).
# Each fixture holds only the relations the check reads: Service EPG -> BD (vnsRsLIfCtxToBD) and
# Service EPG -> device interface (vnsRsLIfCtxToLIf), and ESG -> Service EPG (fvLIfCtxSelector).
#
# Base topology (vnsRsLIfCtxToBD.json, vnsRsLIfCtxToLIf.json), tenant coke:
#   Device selection policy                 Service EPG  BD        Device interface
#   ldevCtx-c-webCtrct-g-WebGraph-n-FW      consumer     FWExtBD   lDevVip-FW/lIf-external
#                                           provider     FWIntBD   lDevVip-FW/lIf-internal
#   ldevCtx-c-webCtrct_e2-g-WebGraph-n-FW   same as webCtrct
#   ldevCtx-c-webCtrct_e3-g-WebGraph-n-FW   same as webCtrct
#   ldevCtx-c-lbCtrct-g-LBGraph-n-LB        consumer     FWExtBD   lDevVip-LB/lIf-external
#                                           provider     LBIntBD   lDevVip-LB/lIf-internal
#   Service EPGs sharing a device and BD (they must have the same ESG):
#     FW + FWExtBD: the three webCtrct* consumers
#     FW + FWIntBD: the three webCtrct* providers
#     LB + FWExtBD: lbCtrct consumer (same BD as the FW consumers, but a different device)
#     LB + LBIntBD: lbCtrct provider
#
# Topology variants (used instead of the base files where a test case says so):
#   vnsRsLIfCtxToLIf_ldevif.json       base, but every device interface is on an imported device
#                                      (uni/tn-coke/lDevIf-[uni/tn-prov/lDevVip-FW]/lDevIfLIf-*)
#   vnsRsLIfCtxToBD_mixed.json,        base + ldevCtx-c-l3Ctrct-g-L3Graph-n-FW with
#   vnsRsLIfCtxToLIf_mixed.json          consumer: no BD (like an L3Out connector), lDevVip-FW/lIf-external
#                                        provider: BD FWExtBD, lDevVip-FW/lIf-external
#                                      so the l3Ctrct provider joins the FW + FWExtBD group of the webCtrct* consumers
#   vnsRsLIfCtxToBD_shared.json,       tenant tnA only: ldevCtx-c-sharedCtrct1-g-WebGraph-n-FW and
#   vnsRsLIfCtxToLIf_shared.json       ldevCtx-c-sharedCtrct2-g-WebGraph-n-FW, both using the tn-common device
#                                      lDevVip-SharedFW with tn-common BDs SharedExtBD (consumer) and
#                                      SharedIntBD (provider)
#   vnsRsLIfCtxToBD_hints.json         base + BD relations of graph hints on FWExtBD, which have no device relation:
#                                      AbsFConn-consumer/lIfHint, FConnInst-consumer/lIfHint and
#                                      FConnInst-consumer/lIfHintInst
#   vnsRsLIfCtxToBD_unexpected.json,   base + uni/tn-coke/ldevCtx-unexpected, a DN that is not in the
#   vnsRsLIfCtxToLIf_unexpected.json   ldevCtx-c-<contract>-g-<graph>-n-<node> format, with a consumer on
#                                      FW + FWExtBD and a provider on FW + FWIntBD
#
# ESG Service EPG selectors (fvLIfCtxSelector_*.json), which ESG selects which Service EPG.
# APIC rejects a second ESG selecting the same Service EPG, and an ESG selecting a Service EPG
# without a BD, so the test data has neither.
#   _one             svc  selects webCtrct consumer
#   _all_same        svc  selects webCtrct, webCtrct_e2 and webCtrct_e3 consumers
#   _different       svc  selects webCtrct and webCtrct_e2 consumers; svc2 selects webCtrct_e3 consumer
#   _lb_only         svc  selects lbCtrct consumer
#   _provider_only   svc  selects webCtrct provider
#   _mixed           svc  selects l3Ctrct provider (on FW + FWExtBD; l3Ctrct's consumer has no BD,
#                         from the _mixed variant)
#   _shared          svcA (tenant tnA) selects sharedCtrct1 consumer
#   _dummy           dummy selects ldevCtx-c-dummyCtrct-g-DummyGraph-n-N1 consumer, which has no BD or device
#   _mixed_all_same  svc  selects the three webCtrct* consumers and the l3Ctrct provider (all of FW + FWExtBD)

#
# vnsLDevCtx.json holds the authoritative contract/graph/node names of every device selection policy in
# all topologies above (except ldevCtx-unexpected), including names that contain -g- or -n-.
# vnsRsLIfCtxToInstP.json marks the l3Ctrct consumer as an L3Out connector.

def outputs(selectors, to_bd="vnsRsLIfCtxToBD.json", to_lif="vnsRsLIfCtxToLIf.json",
            to_instp="vnsRsLIfCtxToInstP.json", ldevctx="vnsLDevCtx.json"):
    """Mocked responses for the five class queries; selectors=None means no ESG selector."""
    return {
        fvLIfCtxSelector: read_data(dir, selectors) if selectors else [],
        vnsRsLIfCtxToBD: read_data(dir, to_bd),
        vnsRsLIfCtxToLIf: read_data(dir, to_lif),
        vnsRsLIfCtxToInstP: read_data(dir, to_instp),
        vnsLDevCtx: read_data(dir, ldevctx),
    }


def lifctx(contract, conn, graph="WebGraph", node="FW"):
    return "uni/tn-coke/ldevCtx-c-{}-g-{}-n-{}/lIfCtx-c-{}".format(contract, graph, node, conn)


def rows(esgs):
    """Expected rows for the webCtrct, webCtrct_e2 and webCtrct_e3 consumers, in that order.

    Each item in esgs is (ESG of that consumer, other ESGs on FW + FWExtBD); "-" means no ESG.
    """
    return [
        ["coke", contract, "WebGraph", "FW", "consumer", "FW", "coke:FWExtBD", esg, others]
        for contract, (esg, others) in zip(["webCtrct", "webCtrct_e2", "webCtrct_e3"], esgs)
    ]


@pytest.mark.parametrize(
    "icurl_outputs, cversion, tversion, expected_result, expected_data, expected_unformatted_data",
    [
        # No target version given -> MANUAL
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_one.json"),
            "6.1(2f)",
            None,
            script.MANUAL,
            [],
            [],
        ),
        # Current version 5.2(3g): the ESG Service EPG selector does not exist before 5.2(4) -> N/A
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_one.json"),
            "5.2(3g)",
            "6.3(1a)",
            script.NA,
            [],
            [],
        ),
        # Target version 6.2(3g): both LIfCtx legs are validated only from 6.3(1) (CSCwv51642),
        # so the target raises no new fault -> N/A
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_one.json"),
            "6.1(2f)",
            "6.2(3g)",
            script.NA,
            [],
            [],
        ),
        # Current version already 6.3(1), selectors as in _one: an affected graph stays applied until it is
        # re-rendered, and the upgrade can trigger the re-render -> still checked, FAIL_O
        (
            outputs("fvLIfCtxSelector_one.json"),
            "6.3(1a)",
            "6.3(2a)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # No ESG selects any Service EPG -> PASS
        # Expected rows: none
        (
            outputs(None),
            "5.2(8h)",
            "6.3(1a)",
            script.PASS,
            [],
            [],
        ),
        # svc selects all three webCtrct* consumers on FW + FWExtBD: same ESG everywhere -> PASS
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_all_same.json"),
            "6.0(5h)",
            "6.3(1a)",
            script.PASS,
            [],
            [],
        ),
        # svc selects only the webCtrct consumer -> FAIL_O, one row per graph
        (
            outputs("fvLIfCtxSelector_one.json"),
            "6.0(5h)",
            "6.3(1a)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # The webCtrct* consumers on FW + FWExtBD have ESGs svc, svc and svc2 -> FAIL_O
        (
            outputs("fvLIfCtxSelector_different.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "coke:sap:svc2"), ("coke:sap:svc", "coke:sap:svc2"), ("coke:sap:svc2", "coke:sap:svc")]),
            [],
        ),
        # svc selects the lbCtrct consumer, which is on FWExtBD like the webCtrct* consumers but uses device LB.
        # Service EPGs are compared only on the same device and BD, and lbCtrct's consumer is alone on
        # LB + FWExtBD -> PASS
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_lb_only.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # Same selector as _one, but every Service EPG uses an imported device (vnsLDevIf). APIC compares only
        # Service EPGs on a vnsLDevVip, so nothing is validated -> PASS
        # Expected rows: none
        (
            outputs("fvLIfCtxSelector_one.json", to_lif="vnsRsLIfCtxToLIf_ldevif.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # Two graphs in tenant tnA use the tn-common device SharedFW and BD SharedExtBD -> FAIL_O
        (
            outputs("fvLIfCtxSelector_shared.json", "vnsRsLIfCtxToBD_shared.json", "vnsRsLIfCtxToLIf_shared.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["tnA", "sharedCtrct1", "WebGraph", "FW", "consumer", "SharedFW", "common:SharedExtBD", "tnA:sap:svcA", "-"],
                ["tnA", "sharedCtrct2", "WebGraph", "FW", "consumer", "SharedFW", "common:SharedExtBD", "-", "tnA:sap:svcA"],
            ],
            [],
        ),
        # svc selects only the webCtrct provider (FW + FWIntBD) -> FAIL_O
        (
            outputs("fvLIfCtxSelector_provider_only.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["coke", "webCtrct", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "coke:sap:svc", "-"],
                ["coke", "webCtrct_e2", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "-", "coke:sap:svc"],
                ["coke", "webCtrct_e3", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "-", "coke:sap:svc"],
            ],
            [],
        ),
        # svc selects the l3Ctrct provider on FW + FWExtBD -> FAIL_O for the three webCtrct* graphs
        (
            outputs("fvLIfCtxSelector_mixed.json", "vnsRsLIfCtxToBD_mixed.json", "vnsRsLIfCtxToLIf_mixed.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("-", "coke:sap:svc"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # Same selector as _one, plus ldevCtx-unexpected on FW + FWExtBD -> FAIL_O; unexpected DN in
        # unformatted_data
        (
            outputs("fvLIfCtxSelector_one.json", "vnsRsLIfCtxToBD_unexpected.json", "vnsRsLIfCtxToLIf_unexpected.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [["uni/tn-coke/ldevCtx-unexpected/lIfCtx-c-consumer", "FW", "coke:FWExtBD", "-", "coke:sap:svc"]],
        ),
        # Fix 1: Selector with missing matchLIfCtxDn - recovered from selector DN -> same FAIL_O as _one
        (
            outputs("fvLIfCtxSelector_one_no_matchdn.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # Fix 1: One valid selector + one with missing matchLIfCtxDn -> both recovered, FAIL_O
        (
            outputs("fvLIfCtxSelector_one_mixed_matchdn.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-; coke:sap:svc2"), ("-", "coke:sap:svc; coke:sap:svc2"), ("coke:sap:svc2", "-; coke:sap:svc")]),
            [],
        ),
        # Fix 1: Selector whose target cannot be recovered from matchLIfCtxDn or its DN -> MANUAL, not PASS
        (
            outputs("fvLIfCtxSelector_unrecoverable.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            [["uni/tn-coke/ap-sap/esg-svc/lifctxselector-unknown", "Selector target"]],
            [],
        ),
        # Fix 1: Unrecoverable selector alongside a valid one -> confirmed mismatches preserved, FAIL_O
        (
            outputs("fvLIfCtxSelector_one_plus_unrecoverable.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # Fix 2: Unselected peer (webCtrct_e3 consumer) has empty BD tDn; the remaining selected peers agree,
        # but the peer could be hiding a mismatch -> MANUAL, not PASS
        (
            outputs("fvLIfCtxSelector_two_same.json", to_bd="vnsRsLIfCtxToBD_peer_missing_target.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            [[lifctx("webCtrct_e3", "consumer"), "BD"]],
            [],
        ),
        # Fix 2: Selected LIfCtx has empty BD tDn - cannot evaluate, MANUAL instead of PASS
        (
            outputs("fvLIfCtxSelector_one.json", to_bd="vnsRsLIfCtxToBD_missing_target.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            [[lifctx("webCtrct", "consumer"), "BD"]],
            [],
        ),
        # Fix 2: Selected LIfCtx has empty LIf tDn - cannot evaluate, MANUAL instead of PASS
        (
            outputs("fvLIfCtxSelector_one.json", to_lif="vnsRsLIfCtxToLIf_missing_target.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            [[lifctx("webCtrct", "consumer"), "Device"]],
            [],
        ),
        # Fix 2: Empty vnsRsLIfCtxToBD response - the selected Service EPG and every Service EPG on its device FW
        # have no BD -> MANUAL; the LB Service EPGs do not share the device and are not listed
        (
            outputs("fvLIfCtxSelector_one.json", to_bd="empty.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            sorted([lifctx(c, conn), "BD"] for c in ("webCtrct", "webCtrct_e2", "webCtrct_e3")
                   for conn in ("consumer", "provider")),
            [],
        ),
        # Fix 2: Empty vnsRsLIfCtxToLIf response - the selected Service EPG and every Service EPG on its BD FWExtBD
        # have no device -> MANUAL; Service EPGs on other BDs are not listed
        (
            outputs("fvLIfCtxSelector_one.json", to_lif="empty.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            sorted([[lifctx(c, "consumer"), "Device"] for c in ("webCtrct", "webCtrct_e2", "webCtrct_e3")]
                   + [[lifctx("lbCtrct", "consumer", "LBGraph", "LB"), "Device"]]),
            [],
        ),
        # Dummy Service EPG with no BD and no device relation, selected by a dummy ESG. APIC cannot render a graph
        # for it, so it cannot raise F1690 -> ignored, PASS
        (
            outputs("fvLIfCtxSelector_dummy.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # svc selects only the lbCtrct consumer (device LB). The webCtrct consumer has an empty BD tDn, but it is
        # unselected and uses device FW and no selected BD, so it cannot hide a mismatch -> ignored, PASS
        (
            outputs("fvLIfCtxSelector_lb_only.json", to_bd="vnsRsLIfCtxToBD_missing_target.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # Fix 3: Duplicate consumer rows in vnsRsLIfCtxToLIf - deduplicated, provider still found -> FAIL_O
        (
            outputs("fvLIfCtxSelector_provider_only.json", to_lif="vnsRsLIfCtxToLIf_dup_consumer.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["coke", "webCtrct", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "coke:sap:svc", "-"],
                ["coke", "webCtrct_e2", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "-", "coke:sap:svc"],
                ["coke", "webCtrct_e3", "WebGraph", "FW", "provider", "FW", "coke:FWIntBD", "-", "coke:sap:svc"],
            ],
            [],
        ),
        # Fix 4: Same ESG name in different app profiles - qualified names distinguish them -> FAIL_O
        (
            outputs("fvLIfCtxSelector_same_esg_name.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-; coke:other:svc"), ("-", "coke:other:svc; coke:sap:svc"), ("coke:other:svc", "-; coke:sap:svc")]),
            [],
        ),
        # Fix 5: Contract webCtrct-g-red contains the -g- delimiter; names come from vnsLDevCtx -> correct
        # contract webCtrct-g-red and graph WebGraph in data
        (
            outputs("fvLIfCtxSelector_ambiguous_dn.json", "vnsRsLIfCtxToBD_ambiguous.json", "vnsRsLIfCtxToLIf_ambiguous.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["coke", c, "WebGraph", "FW", "consumer", "FW", "coke:FWExtBD", esg, others]
                for c, esg, others in [("webCtrct", "-", "coke:sap:svc"), ("webCtrct-g-red", "coke:sap:svc", "-"),
                                       ("webCtrct_e2", "-", "coke:sap:svc"), ("webCtrct_e3", "-", "coke:sap:svc")]
            ],
            [],
        ),
        # Fix 5: Same as _one, but vnsLDevCtx is missing -> names cannot be confirmed, raw DNs in unformatted_data
        (
            outputs("fvLIfCtxSelector_one.json", ldevctx="empty.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [],
            [
                ["uni/tn-coke/ldevCtx-c-{}-g-WebGraph-n-FW/lIfCtx-c-consumer".format(c), "FW", "coke:FWExtBD", esg, others]
                for c, esg, others in [("webCtrct", "coke:sap:svc", "-"), ("webCtrct_e2", "-", "coke:sap:svc"),
                                       ("webCtrct_e3", "-", "coke:sap:svc")]
            ],
        ),
        # Fix 2: Mixed topology, svc selects every Service EPG on FW + FWExtBD (consistent). The l3Ctrct consumer
        # uses device FW without a BD and is confirmed as an L3Out connector by vnsRsLIfCtxToInstP -> excluded, PASS
        (
            outputs("fvLIfCtxSelector_mixed_all_same.json", "vnsRsLIfCtxToBD_mixed.json", "vnsRsLIfCtxToLIf_mixed.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # Fix 2: Same, but without vnsRsLIfCtxToInstP the l3Ctrct consumer is not a confirmed L3Out connector and
        # shares the selected device FW without a BD -> MANUAL
        (
            outputs("fvLIfCtxSelector_mixed_all_same.json", "vnsRsLIfCtxToBD_mixed.json", "vnsRsLIfCtxToLIf_mixed.json",
                    to_instp="empty.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            [[lifctx("l3Ctrct", "consumer", "L3Graph"), "BD"]],
            [],
        ),
        # Graph hints (lIfHint, lIfHintInst) on the selected BD FWExtBD are not Service EPGs -> ignored, PASS
        (
            outputs("fvLIfCtxSelector_all_same.json", to_bd="vnsRsLIfCtxToBD_hints.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.PASS,
            [],
            [],
        ),
        # Same hints with a real mismatch (_one) -> the three FAIL_O rows only, no missing-device rows
        (
            outputs("fvLIfCtxSelector_one.json", to_bd="vnsRsLIfCtxToBD_hints.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            rows([("coke:sap:svc", "-"), ("-", "coke:sap:svc"), ("-", "coke:sap:svc")]),
            [],
        ),
        # Same hints with an empty device response: real connectors on FWExtBD are listed, hints are not -> MANUAL
        (
            outputs("fvLIfCtxSelector_one.json", to_bd="vnsRsLIfCtxToBD_hints.json", to_lif="empty.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.MANUAL,
            sorted([[lifctx(c, "consumer"), "Device"] for c in ("webCtrct", "webCtrct_e2", "webCtrct_e3")]
                   + [[lifctx("lbCtrct", "consumer", "LBGraph", "LB"), "Device"]]),
            [],
        ),
        # Fix 5: Node name FW-1 contains a hyphen -> parsed into data
        (
            outputs("fvLIfCtxSelector_hyphen_node.json", "vnsRsLIfCtxToBD_hyphen_node.json", "vnsRsLIfCtxToLIf_hyphen_node.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["coke", c, "WebGraph", "FW-1", "consumer", "FW", "coke:FWExtBD", esg, others]
                for c, esg, others in [("webCtrct", "coke:sap:svc", "-"), ("webCtrct_e2", "-", "coke:sap:svc"),
                                       ("webCtrct_e3", "-", "coke:sap:svc")]
            ],
            [],
        ),
        # Fix 5: Node FW-n-2 contains the -n- delimiter; names come from vnsLDevCtx -> correct node FW-n-2 in data
        (
            outputs("fvLIfCtxSelector_ambiguous_n.json", "vnsRsLIfCtxToBD_ambiguous_n.json", "vnsRsLIfCtxToLIf_ambiguous_n.json"),
            "6.1(2f)",
            "6.3(1b)",
            script.FAIL_O,
            [
                ["coke", "webCtrct", "WebGraph", "FW", "consumer", "FW", "coke:FWExtBD", "-", "coke:sap:svc"],
                ["coke", "webCtrct", "WebGraph", "FW-n-2", "consumer", "FW", "coke:FWExtBD", "coke:sap:svc", "-"],
                ["coke", "webCtrct_e2", "WebGraph", "FW", "consumer", "FW", "coke:FWExtBD", "-", "coke:sap:svc"],
                ["coke", "webCtrct_e3", "WebGraph", "FW", "consumer", "FW", "coke:FWExtBD", "-", "coke:sap:svc"],
            ],
            [],
        ),
    ],
)
def test_logic(run_check, mock_icurl, cversion, tversion, expected_result, expected_data, expected_unformatted_data):
    result = run_check(
        cversion=script.AciVersion(cversion),
        tversion=script.AciVersion(tversion) if tversion else None,
    )
    assert result.result == expected_result
    assert result.data == expected_data
    assert result.unformatted_data == expected_unformatted_data
