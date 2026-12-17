import os
import logging
import importlib

import pytest
from helpers.utils import read_data

script = importlib.import_module("aci-preupgrade-validation-script")

log = logging.getLogger(__name__)
dir = os.path.dirname(os.path.abspath(__file__))

test_function = "standby_apic_check"

AVREAD_CMD = "acidiag avread"

# Fabric node inventories
fabric_nodes = read_data(dir, "fabricNode.json")
fabric_nodes_no_controllers = read_data(dir, "fabricNode_no_controllers.json")
fabric_nodes_no_apic1 = read_data(dir, "fabricNode_no_apic1.json")
fabric_nodes_apic1_no_address = read_data(dir, "fabricNode_apic1_no_address.json")

# `acidiag avread` transcripts, stored as a JSON array of lines per test scenario.
avread_standby_0 = "\n".join(read_data(dir, "avread_standby_0.json")) + "\n"
avread_standby_3 = "\n".join(read_data(dir, "avread_standby_3.json")) + "\n"
avread_standby_4 = "\n".join(read_data(dir, "avread_standby_4.json")) + "\n"
avread_unparseable = "\n".join(read_data(dir, "avread_unparseable.json")) + "\n"
avread_header_prompt_only = "\n".join(read_data(dir, "avread_header_prompt_only.json")) + "\n"
avread_inline_command_error = "\n".join(read_data(dir, "avread_inline_command_error.json")) + "\n"
avread_truncated_standby_marker = "\n".join(read_data(dir, "avread_truncated_standby_marker.json")) + "\n"
# Real `acidiag avread` transcript (4 standby APICs under "Additional elements outside of cluster")
# captured from a live APIC; used as a regression test since its header/format differ from the
# synthetic fixtures above (e.g. no literal "Cluster of N lm(s)" text, tab-indented records, no
# trailing prompt line captured in the pasted sample).
avread_real_world_sample = "\n".join(read_data(dir, "avread_real_world_sample.json")) + "\n"


def conn_cmds_for(output, address="10.0.0.1"):
    return {address: [{"cmd": AVREAD_CMD, "output": output, "exception": None}]}


def assert_manual_count_guidance(recommended_action):
    """MANUAL guidance must tell the operator to verify the raw output before counting
    (not just trust a `grep | wc -l` pipeline, which can print `0` even when `acidiag avread`
    failed or returned incomplete output) and to contact Cisco TAC if it can't be verified."""
    assert "raw `acidiag avread` output" in recommended_action
    assert "before counting" in recommended_action
    assert "Cisco TAC" in recommended_action
    assert "standby=YES" in recommended_action
    assert "Cisco TAC" in recommended_action
    assert "standby=YES" in recommended_action


@pytest.mark.parametrize(
    "tversion, expected_result, expected_msg",
    [
        (None, script.MANUAL, script.TVER_MISSING),
        ("6.1(5e)", script.NA, script.VER_NOT_AFFECTED),
        ("6.1(9z)", script.NA, script.VER_NOT_AFFECTED),
    ],
)
def test_target_version_gating(run_check, tversion, expected_result, expected_msg):
    tversion_obj = script.AciVersion(tversion) if tversion else None
    result = run_check(
        tversion=tversion_obj,
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == expected_result
    assert result.msg == expected_msg


@pytest.mark.parametrize(
    "tversion, conn_cmds, expected_result, expected_standby_count",
    [
        ("6.2(1a)", conn_cmds_for(avread_standby_0), script.PASS, 0),      # boundary target version, zero standby
        ("6.2(1g)", conn_cmds_for(avread_standby_3), script.PASS, 3),     # exactly at the threshold
        ("6.3(1a)", conn_cmds_for(avread_standby_4), script.FAIL_UF, 4),  # just above the threshold
    ],
)
def test_standby_count_thresholds(run_check, mock_conn, tversion, expected_result, expected_standby_count):
    result = run_check(
        tversion=script.AciVersion(tversion),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == expected_result
    if expected_result == script.FAIL_UF:
        assert result.data == [
            ["1", "apic1", str(expected_standby_count), "More than 3 standby APICs were found in `acidiag avread`"]
        ]
        assert "CSCwx56537" in result.recommended_action
        assert "no workaround" in result.recommended_action
    else:
        assert result.data == []
        assert result.recommended_action == ""


def test_no_apic_controllers(run_check):
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes_no_controllers,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.ERROR
    assert result.msg == "No APIC records found."
    assert result.data == []


def test_apic1_not_found(run_check):
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes_no_apic1,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.ERROR
    assert result.msg == "APIC1 record not found in fabric node inventory."
    assert result.data == []


def test_apic1_no_address(run_check):
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes_apic1_no_address,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.ERROR
    assert result.data == [["1", "apic1", "-", "Unable to determine the APIC1 controller address"]]


@pytest.mark.parametrize("conn_failure", [True])
def test_ssh_connection_failure(run_check, mock_conn):
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.ERROR
    assert result.data == [
        ["1", "apic1", "-", "acidiag avread via ssh failed due to:Simulated exception at connect()"]
    ]


@pytest.mark.parametrize("conn_cmds", [conn_cmds_for(avread_unparseable)])
def test_unparseable_avread_output(run_check, mock_conn):
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.MANUAL
    assert result.msg == ""
    assert result.data == [
        ["1", "apic1", "-", "acidiag avread returned no appliance records; standby count could not be verified"]
    ]
    assert_manual_count_guidance(result.recommended_action)


# --- Regression cases: incomplete/corrupted `acidiag avread` transcripts must never be
# --- silently treated as a confirmed PASS. See PR review on #530.

@pytest.mark.parametrize("conn_cmds", [conn_cmds_for(avread_header_prompt_only)])
def test_header_with_no_appliance_records_is_manual(run_check, mock_conn):
    """A `Cluster of N` header and a prompt alone (no appliance rows) must not satisfy the guard."""
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.MANUAL
    assert result.msg == ""
    assert result.data == [
        ["1", "apic1", "-", "acidiag avread returned no appliance records; standby count could not be verified"]
    ]
    assert_manual_count_guidance(result.recommended_action)


@pytest.mark.parametrize("conn_cmds", [conn_cmds_for(avread_inline_command_error)])
def test_inline_command_error_is_error(run_check, mock_conn):
    """An appliance row followed by an inline command/connection error must not be trusted as a count."""
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.ERROR
    assert result.data == [
        ["1", "apic1", "-", "acidiag avread output indicates a command/connection error"]
    ]


@pytest.mark.parametrize("conn_cmds", [conn_cmds_for(avread_truncated_standby_marker)])
def test_truncated_standby_marker_is_manual_not_pass(run_check, mock_conn):
    """A truncated `standby=YES` marker (e.g. cut mid-token) must not silently undercount to PASS."""
    result = run_check(
        tversion=script.AciVersion("6.3(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.MANUAL
    assert result.msg == ""
    assert result.data == [
        ["1", "apic1", "-",
         "acidiag avread contains a truncated or malformed appliance record; "
         "standby count could not be verified"]
    ]
    assert_manual_count_guidance(result.recommended_action)


@pytest.mark.parametrize("conn_cmds", [conn_cmds_for(avread_real_world_sample)])
def test_real_world_sample_with_four_standby_is_fail_uf(run_check, mock_conn):
    """A real `acidiag avread` transcript (different header/format than the synthetic fixtures)
    with 4 standby APICs must be confirmed as FAIL - UPGRADE FAILURE!!, not misclassified as an
    incomplete collection."""
    result = run_check(
        tversion=script.AciVersion("6.2(1a)"),
        fabric_nodes=fabric_nodes,
        username="fake_username",
        password="fake_password",
    )
    assert result.result == script.FAIL_UF
    assert result.data == [
        ["1", "apic1", "4", "More than 3 standby APICs were found in `acidiag avread`"]
    ]

