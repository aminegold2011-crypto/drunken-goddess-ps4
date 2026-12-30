"""pytest checks for p06 agent-29 raw-PE facts and Unicorn vectors.

These tests require the original shipping exe at the fleet default path
(C:\\dgps4-cache\\original\\...); they skip if it is not present on the host.
The committed JSON artifacts are verified for schema, exact contents, and
reproducibility from tools/rev/p06_agent29_{probe,emu}.py.
"""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools" / "rev" / "p06_agent29_probe.py"
EMU = ROOT / "tools" / "rev" / "p06_agent29_emu.py"
VECTORS = ROOT / "analysis" / "rev" / "p06_agent29_vectors.json"
BYTEFACTS = ROOT / "analysis" / "rev" / "p06_agent29_bytefacts.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

EXPECTED_IDS = [
    "MIPD_1_src_null_initializes_out_only",
    "MIPD_2_select_true_copies_src50_to_slot6",
    "MIPD_3_select_false_uses_src70_for_slot6",
    "MIPD_4_same_src_ptrs_skip_refcount",
    "MIPD_5_gc_off_reward_append",
    "MIPD_6_gc_on_reward_append",
    "MIPD_7_factory_struct_release_and_gc",
    "HIPR_0_obj_null_returns_early",
    "HIPR_0b_rejected_not_found_returns_early",
    "HIPR_1_gc_off_append_no_delegate",
    "HIPR_2_gc_on_append_no_delegate",
    "HIPR_3_gc_on_duplicate_skip_append",
    "HIPR_3b_nonduplicate_existing_array_appends",
    "HIPR_4_gc_on_full_delegate_binding",
    "HIPR_5_gc_on_existing_delegate_skips_binding",
    "HIPR_6_gc_on_delegate_temp_cleanup",
    "HIPR_7_delegate_alloc_null_skips_block_init",
    "HIPR_8_delegate_temp_zero_count_frees_ptr_only",
    "RKID_1_soul_null_returns_early",
    "RKID_2_demo_off_empty_items_empty_displays",
    "RKID_3_demo_on_class_present_not_owned_gate_true",
    "RKID_4_demo_on_class_absent_gate_false",
    "RKID_4b_demo_on_class_present_owned_gate_false",
    "RKID_5_dedupe_owned_lookup_and_callbacks",
    "RKID_6_force_show_via_interact_object",
    "RKID_7_flag_15a_shortcircuits_force_check",
    "RKID_8_rejected_weak_entry_sets_final_dl",
    "RKID_9_gc_global_on_per_entry_display_addref",
    "RKID_10_preseeded_keys_10_11_take_part",
]

needs_exe = pytest.mark.skipif(
    not DEFAULT_EXE.exists(), reason="original shipping exe not present on host"
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_tool(args, timeout=300):
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def test_bytefacts_baseline_structure():
    facts = load_json(BYTEFACTS)
    assert facts["schema"] == "p06_agent29_bytefacts_v1"
    assert facts["exe"]["size"] == EXE_SIZE
    assert facts["exe"]["sha256"] == EXE_SHA256
    assert facts["exe"]["section_count"] == 8
    assert facts["exe"]["image_base"] == 0x140000000
    assert facts["exe"]["pdata_entry_count"] == 458625

    expected = {
        "MakeInteractPointData": (0x144E2EE00, 0x144E2F189, 247, 18, 17, 4, 1),
        "RefreshKeyItemDisplays": (0x144E1B940, 0x144E1C1AF, 570, 27, 2, 3, 3),
        "HandleInteractPointRewardRejected": (
            0x144E1A480, 0x144E1A692, 135, 16, 1, 7, 3),
    }
    for short, (va, end, insns, dcalls, icalls, rips, frags) in expected.items():
        f = facts["functions"][short]
        assert f["va"] == va
        assert f["extent_end"] == end
        assert f["insn_count"] == insns
        assert len(f["direct_calls"]) == dcalls
        assert len(f["indirect_calls"]) == icalls
        assert len(f["rip_refs"]) == rips
        assert len(f["pdata_fragments"]) == frags
        assert f["first_insn_text"]
        assert f["last_insn_text"] == "ret"

    gc = facts["gc_global"]
    assert gc["va"] == 0x1489189C0
    assert gc["zero_fill_in_image"] is True
    assert gc["image_initial_value"] == 0
    assert gc["writer"]["function_begin"] == 0x14141C990
    assert gc["writer"]["site"] == 0x14141CE66
    assert gc["writer"]["target"] == 0x1489189C0
    assert gc["writer"]["source_read"]["site"] == 0x14141CE5B
    assert gc["writer"]["source_read"]["target"] == 0x1489188CD

    ng = facts["notable_globals"]
    assert ng["mipd_literal_rdx"]["va"] == 0x14697BA80
    assert ng["mipd_literal_rdx"]["utf16_string"].startswith(
        "NewObject with empty name")
    assert ng["hipr_vtable_1"]["va"] == 0x146922B70
    assert ng["hipr_vtable_2"]["va"] == 0x14756C100
    assert ng["soul_subsystem_class_global"]["va"] == 0x148B00EF8
    assert ng["soul_subsystem_class_global"]["in_raw"] is False
    assert ng["soul_subsystem_class_global"]["section"] == ".data"


@needs_exe
def test_bytefacts_probe_check_cli():
    r = run_tool([str(PROBE), "--check"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "checks=30 passed=30 failed=0" in r.stdout
    assert EXE_SHA256 in r.stdout


@needs_exe
def test_bytefacts_probe_rebuild_is_identical(tmp_path):
    out = tmp_path / "bytefacts.json"
    r = run_tool([str(PROBE), "--out", str(out)])
    assert r.returncode == 0, r.stdout + r.stderr
    assert out.read_bytes() == BYTEFACTS.read_bytes()
    r2 = run_tool([str(PROBE), "--check", "--out", str(out)])
    assert r2.returncode == 0, r2.stdout + r2.stderr


def test_vectors_baseline_structure_and_coverage():
    payload = load_json(VECTORS)
    assert payload["schema"] == "p06_agent29_vectors_v1"
    assert payload["exe"]["size"] == EXE_SIZE
    assert payload["exe"]["sha256"] == EXE_SHA256
    assert payload["vector_count"] == 29
    assert payload["passed"] == 29
    assert payload["failed"] == 0
    vectors = payload["vectors"]
    assert [v["id"] for v in vectors] == EXPECTED_IDS
    groups = Counter(v["group"] for v in vectors)
    assert groups == {
        "soul_MakeInteractPointData": 7,
        "searchmode_HandleInteractPointRewardRejected": 11,
        "searchmode_RefreshKeyItemDisplays": 11,
    }
    total_checks = 0
    total_insns = 0
    for v in vectors:
        assert v["passed"] is True, v["id"]
        assert v["description"], v["id"]
        assert v["intercepted_calls"], v["id"]
        assert isinstance(v["checks"], list) and len(v["checks"]) >= 4, v["id"]
        for c in v["checks"]:
            assert c["ok"] is True, (v["id"], c)
        total_checks += len(v["checks"])
        total_insns += v["insns_executed"]
        assert v["final_rax"] is not None
    assert total_checks == 613
    assert total_insns == 15640

    by_id = {v["id"]: v for v in vectors}

    def check_names(vid):
        return {c["name"] for c in by_id[vid]["checks"]}

    assert {
        "init_call_count", "out_word_80", "out_82_87_untouched",
        "out_b4_end_untouched", "factory_call_count", "grow_args",
        "newobj_soulid_field", "gc_addref_count",
    } <= check_names("MIPD_2_select_true_copies_src50_to_slot6")
    assert "factory_struct_release_count" in check_names(
        "MIPD_7_factory_struct_release_and_gc")
    assert "no_vtable_addref" in check_names(
        "MIPD_4_same_src_ptrs_skip_refcount")

    assert {
        "weak_get_scan_sequence", "grow_args", "array_elem0",
        "cmp_calls", "outer_skips_delegate", "gc_addref_sequence",
    } <= check_names("HIPR_1_gc_off_append_no_delegate")
    assert {
        "bind_args", "delegate_block_vtable2", "delegate_block_callback",
        "delegate_handle_stored", "gc_addref_sequence",
    } <= check_names("HIPR_4_gc_on_full_delegate_binding")
    assert {
        "delegate_temp_vt0", "delegate_temp_release_args",
        "delegate_temp_free",
    } <= check_names("HIPR_6_gc_on_delegate_temp_cleanup")
    assert "no_hook_calls" in check_names("HIPR_0_obj_null_returns_early")
    assert "only_weak_get_called" in check_names(
        "HIPR_0b_rejected_not_found_returns_early")
    assert "alloc_null_skips_getid" in check_names(
        "HIPR_7_delegate_alloc_null_skips_block_init")
    assert {
        "delegate_temp_zero_count_no_vt0",
        "delegate_temp_zero_count_no_release_temp",
        "delegate_temp_zero_count_free_only",
    } <= check_names("HIPR_8_delegate_temp_zero_count_frees_ptr_only")

    assert {
        "toggle348_events", "state_changed_callbacks",
        "tset_destructor_realloc_to_zero", "tset_hash_buckets_freed",
        "has_key_lookup_sequence",
    } <= check_names("RKID_5_dedupe_owned_lookup_and_callbacks")
    assert "gc_addref_display_loop" in check_names(
        "RKID_9_gc_global_on_per_entry_display_addref")
    assert "has_key_lookup_sequence" in check_names(
        "RKID_10_preseeded_keys_10_11_take_part")


@needs_exe
def test_vectors_emulator_rebuild_matches_baseline(tmp_path):
    out = tmp_path / "vectors.json"
    r = run_tool([str(EMU), "--check", "--out", str(out)])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "vectors=29 passed=29 failed=0" in r.stdout
    regenerated = load_json(out)
    baseline = load_json(VECTORS)
    for key in ("schema", "exe", "vector_count", "passed", "failed", "vectors"):
        assert regenerated[key] == baseline[key], key


def test_cross_artifact_consistency():
    facts = load_json(BYTEFACTS)
    payload = load_json(VECTORS)
    assert facts["exe"]["sha256"] == payload["exe"]["sha256"]
    assert facts["exe"]["size"] == payload["exe"]["size"]
    gc_sites = []
    for f in facts["functions"].values():
        for ref in f["rip_refs"]:
            if ref["target"] == 0x1489189C0:
                gc_sites.append(ref["site"])
    assert sorted(gc_sites) == sorted([
        0x144E2F10E, 0x144E2F14A,
        0x144E1C050,
        0x144E1A4A3, 0x144E1A4D1, 0x144E1A5D3, 0x144E1A5EF,
    ])
    mipd_riprefs = {
        r["site"]: r["target"]
        for r in facts["functions"]["MakeInteractPointData"]["rip_refs"]
    }
    assert mipd_riprefs[0x144E2F0A1] == 0x14697BA80
    hipr_riprefs = {
        r["site"]: r["target"]
        for r in facts["functions"]["HandleInteractPointRewardRejected"]["rip_refs"]
    }
    assert hipr_riprefs[0x144E1A5B6] == 0x146922B70
    assert hipr_riprefs[0x144E1A5C9] == 0x14756C100
    assert hipr_riprefs[0x144E1A613] == 0x144E1CC10
