"""Tests for agent-60 helper slice of p41.

The committed vector JSON is always checked (works on hosts without the game).
When the original shipping exe is present, the probe is re-executed and its
freshly emitted vectors/static facts are compared against the committed JSON.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PROBE = REPO / "tools" / "rev" / "p41_agent60_probe.py"
VECTORS = REPO / "analysis" / "rev" / "p41_agent60_vectors.json"
FINDINGS = REPO / "analysis" / "rev" / "p41_agent60_findings.json"
DOC = REPO / "docs" / "rev" / "p41_agent60_findings.md"
REPORT = REPO / "reports" / "helpers" / "p41-agent-60.md"
EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

SCHEMA = "dgps4.rev.p41_agent60_vectors/1"
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064

KEY_VECTOR_IDS = [
    "u09_onupdate_clamp",
    "u09_reduce_tail_call",
    "u09_clear_positive",
    "u10_skipcost_key5",
    "u10_skipcost_key10",
    "u10_canadvance5_true",
    "u10_canadvance10_true",
    "u10_advance_round5_success",
    "u10_advance_round10_success",
    "u10_advance_command_combined",
    "u10_leveldata_asset_ctor",
    "u15_gate_basic_success",
    "u15_gate_approval_byte_present",
    "u15_approve_level_advance",
    "u15_tryadvance_success_key_removal",
    "u20_return_grant_new_key",
    "u20_gather_group_match_dedup",
    "persist_readfrom_null_save_reset",
    "persist_readfrom_save_merge_and_copies",
    "persist_writeto_map_filter_copies",
]


def load_vectors() -> dict:
    assert VECTORS.is_file(), f"missing {VECTORS}"
    return json.loads(VECTORS.read_text(encoding="utf-8"))


def test_committed_vectors_identity_and_summary():
    d = load_vectors()
    assert d["schema"] == SCHEMA
    assert d["task"] == "p41"
    assert d["agent"].startswith("agent-60")
    exe = d["static_facts"]["exe"]
    assert exe["sha256"] == EXPECTED_SHA256
    assert exe["size"] == EXPECTED_SIZE
    assert exe["image_base"] == "0x140000000"
    assert exe["pdata_entries"] == 458625
    assert d["static_checks_total"] == 18
    assert d["static_checks_pass"] == 18
    assert all(d["static_checks"].values())
    s = d["summary"]
    assert s["total"] == 95
    assert s["pass"] == 95
    assert s["assertions_total"] == 518
    assert s["assertions_pass"] == 518
    assert s["fail"] == []


def test_committed_vectors_cover_all_slice_groups():
    d = load_vectors()
    vecs = {v["id"]: v for v in d["vectors"]}
    assert len(vecs) == len(d["vectors"]) == 95
    for vid in KEY_VECTOR_IDS:
        assert vid in vecs, f"missing vector {vid}"
        assert vecs[vid]["pass"] is True
        assert vecs[vid]["assertions_total"] >= 1
    groups = {"u09": 15, "u10": 28, "u15": 34, "u20": 12, "persist": 6}
    for prefix, count in groups.items():
        assert sum(1 for v in d["vectors"] if v["id"].startswith(prefix)) == count
    funcs = {v["function"] for v in d["vectors"]}
    for fn in [
        "u09_OnUpdateAlcohol", "u09_ReduceSearchCount", "u09_ClearSearchCount",
        "u10_GetSkipCost", "u10_CanAdvanceChallenge", "u10_AdvanceChallengeRounds",
        "u10_ChallengeCanAdvance5", "u10_ChallengeCanAdvance10",
        "u10_ChallengeAdvanceCommand", "u10_ChallengeManagerCtor",
        "u10_GameLevelDataAssetCtor", "u15_LevelAdvanceGate",
        "u15_IsFinalLevelCleared", "u15_ApproveLevelAdvance",
        "u15_TryAdvanceGameLevelOnRoundStart", "u15_ExtractKeyId",
        "u20_ReturnKeyItemOnCurrentWin", "u20_GatherReturnKeys",
        "save_ReadFromSaveData", "save_WriteToSaveData",
    ]:
        assert fn in funcs, f"missing function coverage {fn}"
    # early-out/leaf paths legitimately invoke no stubbed callee
    no_stub_ok = {"u15_gate_null_progress", "u15_get_cleared_round", "persist_writeto_null_save"}
    for v in d["vectors"]:
        assert v["pass"] is True, v["id"]
        assert v.get("error") is None, v["id"]
        assert len(v["entry_sha256_32"]) == 64
        assert len(v["entry_body_sha256"]) == 64
        assert isinstance(v["stub_boundaries"], list), v["id"]
        if v["id"] not in no_stub_ok:
            assert v["stub_boundaries"], v["id"]


def test_committed_facts_pin_recovered_constants():
    d = load_vectors()
    fn = d["static_facts"]["functions"]
    raw = d["static_facts"]["raw_checks"]
    assert fn["demo_DemoBuildPredicate"]["body_size"] == 3
    assert raw["demo_build_stub"]["bytes"][:8] == "32c0c3cc"
    assert raw["demo_build_stub"]["expect_32c0c3cc"] is True
    assert raw["set_approval_byte"]["bytes"][:16] == "c6811a03000001c3"
    assert raw["set_approval_byte"]["expect"] is True
    assert raw["demo_thunk"]["targets_demo_stub"] is True
    assert raw["demo_thunk"]["target"] == "0x144480680"
    # split .pdata merging recovers whole bodies for large functions
    assert fn["save_ReadFromSaveData"]["body_size"] == 1474
    assert fn["save_WriteToSaveData"]["body_size"] == 677
    assert fn["save_WriteToSaveData"]["body_extent"] == "pdata_merged"
    assert fn["u15_ApproveLevelAdvance"]["body_size"] == 171
    assert fn["u09_OnUpdateAlcohol"]["body_size"] == 285
    assert fn["u10_GameLevelDataAssetCtor"]["body_size"] == 576
    assert fn["u15_TryAdvanceGameLevelOnRoundStart"]["body_size"] == 509
    # leaf functions carry no .pdata record
    assert fn["u15_SetApprovalByte"]["body_size"] == 8
    assert fn["u15_SetApprovalByte"]["body_extent"] == "leaf_to_ret"
    assert fn["u15_GetClearedRound"]["body_size"] == 7
    assert fn["u10_GetMaxLevel"]["body_extent"] == "leaf_to_ret"
    strings = d["static_facts"]["strings"]
    assert strings["ChallengeSkipOptions_ascii"]["value"] == "ChallengeSkipOptions"
    assert strings["SYS_DESCRIPTOR_ChallengeSkipOptions"]["offset"] == "0x40"
    assert strings["SYS_DESCRIPTOR_ChallengeSkipOptions"]["meta_qword"] == "0x400001"
    tokens = d["static_facts"]["tokens"]
    assert tokens["CS_EVENT_060_00"]["ascii_count"] == 0
    assert tokens["CS_EVENT_060_00"]["utf16_count"] == 0
    assert tokens["CS_EVENT_060_01"]["ascii_count"] == 0
    assert tokens["DemoBuild"]["utf16_count"] == 4
    assert tokens["ChallengeSkipOptions"]["ascii_count"] == 1


def test_committed_vectors_key_numeric_behaviour():
    d = load_vectors()
    vecs = {v["id"]: v for v in d["vectors"]}

    def assertion(vid: str, name: str):
        a = next(a for a in vecs[vid]["assertions"] if a["name"] == name)
        assert a["pass"] is True, (vid, name, a)
        return a["actual"]

    assert vecs["u10_skipcost_key5"]["rax"] == "0x190"
    assert vecs["u10_skipcost_key10"]["rax"] == "0x320"
    assert assertion("u10_advance_round5_success", "coins_after") == 600
    assert assertion("u10_advance_round5_success", "win_after") == 7
    assert assertion("u10_advance_round10_success", "coins_after") == 200
    assert assertion("u10_advance_round10_success", "win_after") == 10
    assert assertion("u15_tryadvance_success_key_removal", "owned_keys_after") == [5, 9, 11]
    assert assertion("persist_readfrom_save_merge_and_copies", "recent5_118") == [
        403, 404, 405, 406, 407]
    assert assertion("persist_writeto_map_filter_copies", "save_240_filtered") == [10, 30]


def test_committed_asset_crosscheck_gaps():
    d = load_vectors()
    ac = d["static_facts"]["asset_crosscheck"]
    assert ac["event_scripts_decoded_assets"] == 126
    assert ac["event_scripts_decoded_060_00_assets"] == 0
    assert ac["event_scripts_decoded_060_01_assets"] == 1
    assert ac["ref_060_00_present"] is False
    assert ac["ref_060_00_referenced_by"] == ["script:CS_Serach_ConfirmFinishSearch"]
    assert ac["stool_script_has_060_00_ref"] is True
    assert len(ac["stool_switch_cases"]) == 5
    assert ac["stool_switch_cases"][0]["conditions"] == ["DemoBuild", "HasKey"]
    assert ac["stool_switch_cases"][0]["runs"] == [
        "@ref:/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00"]
    assert ac["data_assets_raw_060_00_count"] == 0
    assert ac["game_levels_assets"] == 5
    assert ac["game_levels_raw_ChallengeSkipOptions_count"] == 0
    assert any("CS_EVENT_060_00" in p for p in ac["missing_packages"])


def test_committed_findings_and_docs_present():
    assert DOC.is_file() and DOC.stat().st_size > 2000
    assert REPORT.is_file() and REPORT.stat().st_size >= 400
    assert FINDINGS.is_file()
    f = json.loads(FINDINGS.read_text(encoding="utf-8"))
    d = load_vectors()
    assert f["exe"]["sha256"] == d["static_facts"]["exe"]["sha256"]
    assert f["schema"]
    # every confirmed function listed in findings has a matching probe hash
    probe_fn = d["static_facts"]["functions"]
    for name, rec in f["functions"].items():
        assert name in probe_fn, name
        assert rec["impl_va"] == probe_fn[name]["impl_va"]
        assert rec["body_sha256"] == probe_fn[name]["body_sha256"]
        assert rec["body_size"] == probe_fn[name]["body_size"]
    report = REPORT.read_text(encoding="utf-8")
    for heading in ("## Summary", "## Changes", "## Verification"):
        assert heading in report
    assert "- [ ]" not in report


@pytest.fixture(scope="session")
def emitted(tmp_path_factory):
    if not EXE.is_file():
        pytest.skip("original shipping exe not present on this host")
    out = tmp_path_factory.mktemp("p41_agent60") / "vectors.json"
    proc = subprocess.run(
        [sys.executable, str(PROBE), "--check", "--emit", "--out", str(out)],
        cwd=str(REPO), capture_output=True, text=True, timeout=900,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_probe_reexecution_passes_all_checks_and_vectors(emitted):
    assert all(emitted["static_checks"].values())
    assert emitted["static_checks_pass"] == 18
    s = emitted["summary"]
    assert s["total"] == 95 and s["pass"] == 95
    assert s["assertions_total"] == 518 and s["assertions_pass"] == 518
    assert s["fail"] == []


def test_probe_reexecution_matches_committed_evidence(emitted):
    committed = load_vectors()
    assert emitted["exe"] == committed["exe"]
    assert emitted["static_checks"] == committed["static_checks"]
    assert emitted["static_facts"]["functions"] == committed["static_facts"]["functions"]
    assert emitted["static_facts"]["raw_checks"] == committed["static_facts"]["raw_checks"]
    assert emitted["static_facts"]["strings"] == committed["static_facts"]["strings"]
    assert emitted["static_facts"]["tokens"] == committed["static_facts"]["tokens"]
    assert emitted["static_facts"]["asset_crosscheck"] == committed["static_facts"]["asset_crosscheck"]
    em = {v["id"]: v for v in emitted["vectors"]}
    cm = {v["id"]: v for v in committed["vectors"]}
    assert set(em) == set(cm)
    for vid in cm:
        assert em[vid]["pass"] is True
        assert em[vid]["rax"] == cm[vid]["rax"]
        assert em[vid]["assertions"] == cm[vid]["assertions"]
        assert em[vid]["entry_body_sha256"] == cm[vid]["entry_body_sha256"]
