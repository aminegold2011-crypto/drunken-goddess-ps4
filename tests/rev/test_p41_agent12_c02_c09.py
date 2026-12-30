"""Tests for agent-12 helper slice of p41 (C09 FixedSeed + C02 obj+0x124).

Committed JSON evidence and docs are always checked (no game binary needed).
When the original shipping exe is present, both tools are re-executed and
their freshly emitted JSON must match the committed evidence.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
C02_TOOL = REPO / "tools" / "rev" / "p41_agent12_c02_emu.py"
C09_TOOL = REPO / "tools" / "rev" / "p41_agent12_fixedseed_probe.py"
C02_JSON = REPO / "analysis" / "rev" / "p41_agent12_c02_vectors.json"
C09_JSON = REPO / "analysis" / "rev" / "p41_agent12_c09_fixedseed.json"
DOC = REPO / "docs" / "rev" / "p41_agent12_c02_c09.md"
REPORT = REPO / "reports" / "helpers" / "p41-agent-12.md"
EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
CONFIG_DIR = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Config"
)

C02_SCHEMA = "dgps4.rev.p41_agent12_c02_vectors/1"
C09_SCHEMA = "dgps4.rev.p41_agent12_c09_fixedseed/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
C02_JSON_SHA256 = "934d2478d8107aa9354982e23b4f492f9d94ecdc73aadc67dc81e9b1153e9a8c"
C09_JSON_SHA256 = "e9b5420ffccaf794b658a24f182ef423a661427e42bea574fede8dedbd2d3cca"
C02_VECTORS_SHA256 = "84fcedba24592a49318df15bd9f50a39caa9a13dda41fe26ca13f32666053339"


def load_c02() -> dict:
    assert C02_JSON.is_file(), f"missing {C02_JSON}"
    return json.loads(C02_JSON.read_text(encoding="utf-8"))


def load_c09() -> dict:
    assert C09_JSON.is_file(), f"missing {C09_JSON}"
    return json.loads(C09_JSON.read_text(encoding="utf-8"))


def file_sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Committed C02 evidence (always runs)
# ---------------------------------------------------------------------------


def test_c02_committed_identity_and_summary():
    assert file_sha256(C02_JSON) == C02_JSON_SHA256
    d = load_c02()
    assert d["schema"] == C02_SCHEMA
    assert d["tool"] == "tools/rev/p41_agent12_c02_emu.py"
    assert d["exe"] == {
        "exe_size": EXE_SIZE,
        "exe_sha256": EXE_SHA256,
        "image_base": "0x140000000",
    }
    assert d["anchors_checked"] == 96
    s = d["summary"]
    assert s["vectors_total"] == 44
    assert s["vectors_passed"] == 44
    assert s["expected_true"] == 20
    assert s["expected_false"] == 24
    assert s["anchors_ok"] == 96 and s["anchors_total"] == 96
    assert s["real_bodies"] == 2
    assert d["vectors_sha256"] == C02_VECTORS_SHA256
    fn = d["functions"]
    assert fn["eligibility_gate"] == {
        "va": "0x144e2f600",
        "end": "0x144e2f81f",
        "size": 543,
        "pdata_bounds": ["0x144e2f600", "0x144e2f81f"],
        "sha256": "337cc7d3cc3662afe8a30d5c1dd44245152e08bbc02c2ee096937b80341b2bf0",
    }
    assert fn["unique_valid_counter"] == {
        "va": "0x144dcdac0",
        "end": "0x144dcdc29",
        "size": 361,
        "pdata_bounds": ["0x144dcdac0", "0x144dcdc29"],
        "sha256": "1667399b3a1557563f06c8e455f21f5823f4dbc2ed8bdd27bc91e48720e5f12d",
    }
    assert fn["callers_of_eligibility_gate"] == ["0x144e2c35c", "0x144e2c8c2"]
    assert {s["va"]: s["name"] for s in d["stubs"]} == {
        "0x1411400d0": "tset_cleanup_a",
        "0x141151160": "tset_cleanup_b",
        "0x14115d520": "array_reserve",
        "0x1411c4430": "free",
        "0x141265780": "tset_insert",
        "0x1418274d0": "count_map_lookup",
        "0x144e0bdb0": "flag_predicate",
        "0x144e0c540": "challenge_mode_predicate",
        "0x144e2dc40": "progress_getter",
        "0x1467ca450": "security_check_cookie",
        "0x1467d6535": "memcpy",
    }
    assert d["real_bodies_executed"][0]["va"] == "0x144e2f600"
    assert d["real_bodies_executed"][1]["va"] == "0x144dcdac0"
    assert len(d["limits"]) == 3


def test_c02_committed_all_vectors_pass_and_traces_are_consistent():
    d = load_c02()
    ids = [v["id"] for v in d["vectors"]]
    assert len(ids) == len(set(ids)) == 44
    for v in d["vectors"]:
        assert v["pass"] is True, v["id"]
        assert v["observed_al"] == int(v["expected"]), v["id"]
        assert v["trace_ok"] is True and v["extra_counts_ok"] is True, v["id"]
        assert v["free_nonnull_ok"] is True, v["id"]
        assert v["freed_nonnull"] == v["counts"]["free"], v["id"]
        assert "free:null" not in v["trace"], v["id"]
        for k, expected in v["checks"].items():
            assert v["counts"][k] == expected, (v["id"], k)


def test_c02_committed_key_vector_behaviours():
    d = load_c02()
    m = {v["id"]: v for v in d["vectors"]}

    def v(vid):
        assert vid in m, vid
        return m[vid]

    assert v("c02_null_obj")["trace"] == []
    assert v("c02_disabled")["trace"] == []
    assert v("c02_owned_positive_reject")["expected"] is False
    assert v("c02_owned_positive_reject")["trace"] == ["count_map_lookup"]
    assert v("c02_unique_flag1_bypass_owned")["expected"] is True
    assert v("c02_unique_flag1_bypass_owned")["counts"]["count_map_lookup"] == 0
    assert v("c02_unique_flag1_bypass_owned")["trace"] == ["progress_getter"]
    assert v("c02_unique_flag2_does_not_bypass")["expected"] is False
    assert v("c02_unique_flag2_does_not_bypass")["counts"]["count_map_lookup"] == 1
    assert v("c02_owned_negative_clamped_pass")["expected"] is True
    assert v("c02_min_level_reject")["expected"] is False
    assert v("c02_allowed_stages_reject")["expected"] is False
    assert v("c02_allowed_stages_empty_skip")["expected"] is True
    assert v("c02_min_phase_reject")["expected"] is False
    assert v("c02_challenge_need_negative_skip")["expected"] is True
    assert v("c02_challenge_need_positive_null_progress_reject")["expected"] is False

    zero = v("c02_challenge_need_positive_zero_elems_reject")
    assert zero["expected"] is False
    assert zero["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "challenge_mode_predicate",
        "progress_getter",
        "security_check_cookie",
    ]
    assert zero["counts"]["security_check_cookie"] == 1
    assert zero["counts"]["array_reserve"] == 0
    assert zero["counts"]["memcpy"] == 0
    assert zero["counts"]["free"] == 0

    one = v("c02_challenge_need1_one_valid_pass")
    assert one["expected"] is True
    assert one["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "challenge_mode_predicate",
        "progress_getter",
        "array_reserve:1",
        "memcpy:8",
        "tset:new",
        "security_check_cookie",
        "free",
    ]
    assert one["freed_nonnull"] == 1

    dup = v("c02_challenge_duplicate_keys_need2_reject")
    assert dup["expected"] is False
    assert dup["counts"]["tset_insert"] == 2
    assert dup["counts"]["tset_unique"] == 1
    assert dup["counts"]["tset_duplicate"] == 1
    assert dup["trace"][-4:] == [
        "tset:new",
        "tset:dup",
        "security_check_cookie",
        "free",
    ]

    hi = v("c02_challenge_key_is_low32_dword_highbits_collide_reject")
    assert hi["expected"] is False
    assert hi["counts"]["tset_unique"] == 1 and hi["counts"]["tset_duplicate"] == 1
    lo = v("c02_challenge_key_is_low32_dword_distinct_low_pass")
    assert lo["expected"] is True
    assert lo["counts"]["tset_unique"] == 2 and lo["counts"]["tset_duplicate"] == 0

    c198_bad = v("c02_challenge_mode_field198_nonzero_reject")
    assert c198_bad["expected"] is False
    assert c198_bad["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "challenge_mode_predicate",
    ]
    c198_ok = v("c02_challenge_mode_field198_zero_skips_gates_pass")
    assert c198_ok["expected"] is True
    assert c198_ok["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "challenge_mode_predicate",
    ]
    assert v("c02_challenge_mode_still_checks_required_souls")["expected"] is False

    req_missing = v("c02_required_souls_missing_reject")
    assert req_missing["expected"] is False
    assert req_missing["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "count_map_lookup",
        "count_map_lookup",
    ]
    flag_false = v("c02_flag_check_false_reject")
    assert flag_false["expected"] is False
    assert flag_false["trace"] == [
        "count_map_lookup",
        "progress_getter",
        "challenge_mode_predicate",
        "progress_getter",
        "flag_predicate",
    ]

    complex_v = v("c02_complex_all_gates_pass")
    assert complex_v["expected"] is True
    assert complex_v["counts"]["array_reserve"] == 1
    assert complex_v["counts"]["memcpy"] == 1
    assert complex_v["counts"]["free"] == 1
    assert complex_v["counts"]["tset_insert"] == 2
    assert complex_v["counts"]["tset_unique"] == 2
    assert complex_v["counts"]["flag_predicate"] == 1
    assert complex_v["freed_nonnull"] == 1
    assert "array_reserve:3" in complex_v["trace"]
    assert "memcpy:24" in complex_v["trace"]


# ---------------------------------------------------------------------------
# Committed C09 evidence (always runs)
# ---------------------------------------------------------------------------


def test_c09_committed_identity_and_summary():
    assert file_sha256(C09_JSON) == C09_JSON_SHA256
    d = load_c09()
    assert d["schema"] == C09_SCHEMA
    assert d["tool"] == "tools/rev/p41_agent12_fixedseed_probe.py"
    assert d["exe"] == {
        "size": EXE_SIZE,
        "sha256": EXE_SHA256,
        "image_base": "0x140000000",
    }
    s = d["summary"]
    assert s["checks_passed"] == 104 and s["checks_total"] == 104
    assert s["anchors_total"] == 70
    assert len(d["checks"]) == 104
    assert all(c["ok"] is True for c in d["checks"])
    assert "Deterministic" in s["conclusion"]
    assert "FixedSeed" in s["conclusion"]
    assert "UseFixedTimeStep" in s["conclusion"]


def test_c09_committed_seed_init_identity_and_strings():
    d = load_c09()
    si = d["seed_init"]
    assert si["root_entry"] == "0x1444679b0"
    assert si["end"] == "0x1444692fa"
    assert si["instructions_decoded"] == 1476
    assert si["pdata_records"] == [
        {"start": "0x1444679b0", "end": "0x144467abc"},
        {"start": "0x144467abc", "end": "0x144467d87"},
        {"start": "0x144467d87", "end": "0x1444692fa"},
    ]
    assert si["direct_e8_callers_in_text"] == ["0x1444637e2"]
    assert si["option_strings"] == {
        "Deterministic": {
            "va": "0x147553c50",
            "utf16le_hex": "440065007400650072006d0069006e00690073007400690063000000",
        },
        "UseFixedTimeStep": {
            "va": "0x147553c70",
            "utf16le_hex": "55007300650046006900780065006400540069006d00650053007400650070000000",
        },
        "FixedSeed": {
            "va": "0x147553c98",
            "utf16le_hex": "4600690078006500640053006500650064000000",
        },
    }
    anchors = {a["va"]: a for a in si["key_instructions"]}
    assert len(anchors) == 70
    assert anchors["0x14446874a"]["text"] == "mov byte ptr [rip + 0x43ab968], 0"
    assert anchors["0x14446874a"]["rip_mem_target"] == "0x1488140b9"
    assert anchors["0x14446884b"]["rip_mem_target"] == "0x1488140b8"
    assert anchors["0x144468869"]["text"] == "mov byte ptr [rip + 0x43ab848], 1"
    assert anchors["0x144468869"]["rip_mem_target"] == "0x1488140b8"
    assert anchors["0x144468878"]["rip_mem_target"] == "0x1468f2e40"
    assert anchors["0x144468878"]["branch_target"] is None
    assert anchors["0x144468880"]["branch_target"] == "0x1411a40c0"


def test_c09_committed_switch_semantics():
    d = load_c09()
    sw = d["seed_init"]["switch_semantics"]
    assert sw["deterministic_sets_fixed_seed"] is True
    assert sw["fixedseed_sets_fixed_seed"] is True
    assert sw["use_fixed_time_step_alone_sets_fixed_seed"] is False
    b9 = sw["b9_condition"]
    assert b9["store_zero_at"] == "0x14446874a"
    assert b9["test_at"] == "0x144468826"
    assert "never" in b9["effective"]
    rows = sw["truth_table"]
    assert len(rows) == 8
    for r in rows:
        fixed = bool(r["deterministic"] or r["fixed_seed"])
        assert r["fixed_branch"] is fixed
        if fixed:
            assert r["crt_srand_seed"] == 0 and r["float_stream_seed"] == 0
        else:
            assert r["crt_srand_seed"] == "low32(QPC1)"
            assert r["float_stream_seed"] == "low32(QPC2)"
    # -UseFixedTimeStep alone must remain on the QPC default path.
    uts_only = [r for r in rows if r["use_fixed_time_step"] and not r["deterministic"] and not r["fixed_seed"]]
    assert len(uts_only) == 1 and uts_only[0]["fixed_branch"] is False
    assert d["seed_init"]["default_branch"]["qpc_calls"] == ["0x144468851", "0x14446885e"]
    assert d["seed_init"]["default_branch"]["flag_store_zero"]["va"] == "0x14446884b"
    assert d["seed_init"]["fixed_branch"]["flag_store_one"]["va"] == "0x144468869"

    stores = d["seed_init"]["byte_store_scan"]
    assert stores["global_b8"]["stores"] == [
        {"va": "0x14446884b", "bytes": "880567b83a04"},
        {"va": "0x144468869", "bytes": "c60548b83a0401"},
    ]
    assert stores["global_b9"]["stores"] == [
        {"va": "0x14446874a", "bytes": "c60568b93a0400"}
    ]


def test_c09_committed_r15_zero_proof():
    d = load_c09()
    proof = d["seed_init"]["r15d_zero_proof"]
    assert proof["region"] == ["0x14446813f", "0x144468876"]
    assert proof["instructions_decoded"] == 441
    assert proof["must_zero_at_0x144468869"] is True
    assert proof["reachable_instructions"] == 441
    assert proof["external_direct_branch_targets_into_region"] == []
    assert proof["branches_from_region_to_before_region"] == []
    assert [(w["va"], w["text"]) for w in proof["r15_writes_in_region"]] == [
        ("0x14446813f", "xor r15d, r15d"),
        ("0x144468642", "mov r15d, ebx"),
        ("0x144468645", "sub r15d, r12d"),
        ("0x14446869a", "xor r15d, r15d"),
    ]
    assert proof["out_of_region_exits"] == [
        {"va": "0x144468867", "kind": "jmp", "target": "0x144468876"},
        {"va": "0x144468873", "kind": "fallthrough", "target": "0x144468876"},
    ]
    assert len(proof["assumptions"]) == 3


def test_c09_committed_imports_refs_and_guarded_run():
    d = load_c09()
    imports = {i["name"]: i for i in d["imports"]}
    assert imports["QueryPerformanceCounter"] == {
        "iat": "0x1468f1b40",
        "dll": "KERNEL32.dll",
        "name": "QueryPerformanceCounter",
        "bound": True,
    }
    assert imports["srand"]["iat"] == "0x1468f2e40"
    assert imports["srand"]["dll"] == "api-ms-win-crt-utility-l1-1-0.dll"
    assert imports["rand"]["iat"] == "0x1468f2e28"
    assert imports["truncf"]["iat"] == "0x1468f28d0"
    assert imports["QueryPerformanceFrequency"]["iat"] == "0x1468f1408"
    assert imports["GetCurrentThreadId"]["iat"] == "0x1468f1b38"
    refs = d["iat_refs"]
    assert refs["srand_ff15_sites"] == ["0x14132d52e", "0x144468878"]
    assert refs["rand_ff15_ref_count"] == 251
    assert refs["rand_first_ff15_site"] == "0x14125be30"
    assert refs["rand_sites_in_build_search_range"] == ["0x144e2a418"]
    assert refs["build_search_range"] == ["0x144e20000", "0x144e40000"]

    gr = d["guarded_run"]
    assert gr["entry"] == "0x14132d4e0" and gr["end"] == "0x14132d60c"
    assert "0x14132d516" in gr["flag_read_at"]
    assert "0x1488140b8" in gr["flag_read_at"]
    assert gr["qpc_call_at"] == "0x14132d524"
    assert gr["srand_call_at"] == "0x14132d52e"
    assert "0x1488140b8 == 1" in gr["conclusion"]

    bsa = d["build_search_assignments"]
    assert bsa["root_start"] == "0x144e2a3f0"
    assert bsa["continuation_start"] == "0x144e2a3fa"
    assert bsa["end"] == "0x144e2a5a3"
    assert bsa["pdata_records"] == [
        {"start": "0x144e2a3f0", "end": "0x144e2a3fa"},
        {"start": "0x144e2a3fa", "end": "0x144e2a5a3"},
    ]
    assert bsa["rand_call"] == {
        "va": "0x144e2a418",
        "bytes": "ff150a8aac01",
        "iat": "0x1468f2e28",
    }
    assert bsa["single_rand_ref_in_range"] is True


def test_c09_committed_lcg_crt_and_config():
    d = load_c09()
    lcg = d["lcg_stream"]
    assert lcg["seed_register"] == "0x14880857c"
    assert lcg["multiplier"] == "0xbb38435"
    assert lcg["increment"] == "0x3619636b"
    assert lcg["first5_states_for_seed_0"] == [
        "0x3619636b",
        "0x9d6f2492",
        "0xf50d3da5",
        "0xf6ff3a94",
        "0x44a0d40f",
    ]
    crt = d["crt_srand_rand_vectors"]
    assert crt["library"].startswith("ucrtbase.dll")
    by_seed = {v["seed"]: v for v in crt["vectors"]}
    assert by_seed["0x0"]["first5"] == [38, 7719, 21238, 2437, 8855]
    assert by_seed["0x1"]["first5"] == [41, 18467, 6334, 26500, 19169]
    assert by_seed["0x3039"]["first5"] == [7584, 19164, 25795, 22125, 5828]
    assert by_seed["0xdeadbeef"]["first5"] == [18337, 16920, 18732, 19770, 16163]
    assert all(v["matches_expected"] is True for v in crt["vectors"])

    cfg = d["shipped_config"]
    assert cfg["dir_relative"] == "Config"
    assert cfg["exists"] is True
    assert cfg["file_count"] == 10
    assert cfg["total_bytes"] == 76084
    assert cfg["terms_found"] == []
    assert all(f["path"].startswith("SteamInput/") and f["path"].endswith(".vdf") for f in cfg["files"])
    assert sum(f["size"] for f in cfg["files"]) == 76084


# ---------------------------------------------------------------------------
# Docs, report, CLI list (always runs)
# ---------------------------------------------------------------------------


def test_docs_and_report_present_and_final():
    assert DOC.is_file() and DOC.stat().st_size > 15000
    doc = DOC.read_text(encoding="utf-8")
    for needle in (
        "C09",
        "C02",
        "0x144e2f600",
        "0x144dcdac0",
        "0x144468869",
        "0x144468878",
        "0x144e2a418",
        "srand(0)",
        "0x1488140b8",
        "obj+0x124",
    ):
        assert needle in doc, needle
    assert "- [ ]" not in doc

    assert REPORT.is_file() and REPORT.stat().st_size >= 400
    report = REPORT.read_text(encoding="utf-8")
    for heading in ("## Summary", "## Findings", "## Changes", "## Verification", "## Handoff / Next steps"):
        assert heading in report, heading
    assert "- [ ]" not in report


def test_c02_tool_list_matches_committed_vectors():
    if importlib.util.find_spec("unicorn") is None:
        pytest.skip("unicorn not installed on this host")
    proc = subprocess.run(
        [sys.executable, str(C02_TOOL), "--list"],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    listed = proc.stdout.split()
    committed = [v["id"] for v in load_c02()["vectors"]]
    assert listed == committed


# ---------------------------------------------------------------------------
# Re-execution against the original exe (skipped when the exe is absent)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def c02_emitted(tmp_path_factory):
    if not EXE.is_file():
        pytest.skip("original shipping exe not present on this host")
    out = tmp_path_factory.mktemp("p41_agent12_c02") / "vectors.json"
    proc = subprocess.run(
        [sys.executable, str(C02_TOOL), "--check", "--emit", "--out", str(out)],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def c09_emitted(tmp_path_factory):
    if not EXE.is_file():
        pytest.skip("original shipping exe not present on this host")
    out = tmp_path_factory.mktemp("p41_agent12_c09") / "fixedseed.json"
    proc = subprocess.run(
        [sys.executable, str(C09_TOOL), "--check", "--emit", "--out", str(out)],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_c02_reexecution_passes_and_matches_committed(c02_emitted):
    s = c02_emitted["summary"]
    assert s["vectors_passed"] == 44 and s["vectors_total"] == 44
    assert s["anchors_ok"] == 96 and s["anchors_total"] == 96
    assert all(v["pass"] is True for v in c02_emitted["vectors"])
    assert c02_emitted == load_c02()


def test_c09_reexecution_passes_and_matches_committed(c09_emitted):
    assert all(c["ok"] is True for c in c09_emitted["checks"])
    assert c09_emitted["summary"]["checks_passed"] == c09_emitted["summary"]["checks_total"]
    if CONFIG_DIR.is_dir():
        assert c09_emitted["summary"]["checks_passed"] == 104
        assert c09_emitted == load_c09()
    else:
        # Without the shipped Config directory the probe omits the three
        # config checks; the rest of the evidence must still match.
        committed = load_c09()
        for key in ("exe", "seed_init", "imports", "iat_refs", "guarded_run",
                    "build_search_assignments", "lcg_stream"):
            assert c09_emitted[key] == committed[key], key
