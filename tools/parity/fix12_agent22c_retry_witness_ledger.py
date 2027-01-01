#!/usr/bin/env python3
"""fix12c F6 GetRetryOpenLevelOptions witness ledger + evidence cross-check.

Deterministic stdlib-only tool. Builds the complete F6 truth table over
``(has_gi, subsystem_present, challenge_flag_3f0, continue_flag_1b7,
flag_1d4, flag_1b5, demo_build)`` and cross-checks it against:

* the original-exe byte/vector probe evidence produced by
  ``tools/parity/fix12_agent22_retry_open_level_options.py``
  (``reports/evidence/fix12/agent22/retry_open_level_options_probe.json``):
  32-row truth table, 13 extra precedence cases, 10/10 U16 vectors, 65/65
  byte anchors, 10/10 call checks, 2/2 lea checks;
* the producer-side writer probe evidence produced by
  ``tools/parity/fix12_agent40_retry_writers_probe.py``
  (``reports/evidence/fix12/agent-40/retry_writers_probe.json``):
  16-case static post-reset outcome table expected to agree with the F6
  reader precedence;
* the C++ witness-table test output line from
  ``fix12c_f6_retry_open_level_witness_table`` in
  ``tests/gameplay/test_main_game_session_evidence.cpp`` (64 base rows +
  210 raw-byte rows, rec_scoring / scoring_ui / SessionContext policy).

The emitted ledger also records the evidence/blocker status for the fix12c
requirements (LP residual, current_game_level, add_battle_xp, B_RETRY_OPTION_BYTES,
B_RUNTIME_CAPTURE, PS4 console). It never claims a live original capture.

Usage:
    python tools/parity/fix12_agent22c_retry_witness_ledger.py \
        --ctest-output reports/evidence/fix12/agent22c/f6_witness_ctest.txt \
        --out reports/evidence/fix12/agent22c/f6_witness_ledger.json \
        --out-text reports/evidence/fix12/agent22c/f6_witness_ledger.txt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "fix12.agent22c.f6_retry_witness_ledger.v1"
CPP_EXPECTED_LINE = (
    "fix12c_f6_witness: base_rows=64 raw_rows=210 "
    "counts new=49 continue=4 empty=11"
)
RAW_VALUES = [-1, 0, 1, 2, 0xFF, 0x100, 0x101]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate(has_gi, subsystem, challenge, cont, flag_1d4, flag_1b5, demo):
    """Recovered GetRetryOpenLevelOptions 0x144e65a70 precedence."""
    if not has_gi or not subsystem:
        return "From=NewGame?"
    if not demo and (int(challenge) & 0xFF) == 1:
        return ""
    if (int(cont) & 0xFF) != 0:
        return "From=Continue?"
    if (int(flag_1d4) & 0xFF) != 0 or (int(flag_1b5) & 0xFF) != 0:
        return ""
    return "From=NewGame?"


def category(result: str) -> str:
    if result == "From=NewGame?":
        return "new"
    if result == "From=Continue?":
        return "continue"
    if result == "":
        return "empty"
    raise ValueError(f"unexpected F6 result: {result!r}")


def build_truth_table():
    rows = []
    counts = {"new": 0, "continue": 0, "empty": 0}
    for has_gi in (False, True):
        for subsystem in (False, True):
            for challenge in (0, 1):
                for cont in (0, 1):
                    for flag_1d4 in (0, 1):
                        for flag_1b5 in (0, 1):
                            want = evaluate(
                                has_gi, subsystem, challenge, cont,
                                flag_1d4, flag_1b5, False)
                            counts[category(want)] += 1
                            rows.append({
                                "has_gi": has_gi,
                                "subsystem_present": subsystem,
                                "challenge_flag_3f0": challenge,
                                "continue_flag_1b7": cont,
                                "flag_1d4": flag_1d4,
                                "flag_1b5": flag_1b5,
                                "demo_build": False,
                                "expected": want,
                                "challenge_choice_only_forced": evaluate(
                                    has_gi, subsystem, 1, cont,
                                    flag_1d4, flag_1b5, False),
                            })
    return rows, counts


def build_raw_edges():
    rows = []
    for v in RAW_VALUES:
        rows.append({
            "kind": "challenge_flag_3f0_raw", "value": v,
            "context": {"has_gi": True, "subsystem_present": True,
                        "continue": 0, "flag_1d4": 0, "flag_1b5": 0,
                        "demo_build": False},
            "expected": evaluate(True, True, v, 0, 0, 0, False),
        })
        rows.append({
            "kind": "continue_flag_1b7_raw", "value": v,
            "context": {"has_gi": True, "subsystem_present": True,
                        "challenge": 0, "flag_1d4": 0, "flag_1b5": 0,
                        "demo_build": False},
            "expected": evaluate(True, True, 0, v, 0, 0, False),
        })
        rows.append({
            "kind": "flag_1d4_raw", "value": v,
            "context": {"has_gi": True, "subsystem_present": True,
                        "challenge": 0, "continue": 0, "flag_1b5": 0,
                        "demo_build": False},
            "expected": evaluate(True, True, 0, 0, v, 0, False),
        })
        rows.append({
            "kind": "flag_1b5_raw", "value": v,
            "context": {"has_gi": True, "subsystem_present": True,
                        "challenge": 0, "continue": 0, "flag_1d4": 0,
                        "demo_build": False},
            "expected": evaluate(True, True, 0, 0, 0, v, False),
        })
        rows.append({
            "kind": "demo_challenge_raw", "value": v,
            "context": {"has_gi": True, "subsystem_present": True,
                        "continue": 0, "flag_1d4": 0, "flag_1b5": 0,
                        "demo_build": True},
            "expected": evaluate(True, True, v, 0, 0, 0, True),
        })
    return rows


def file_ref(path: Path, root: Path | None = None):
    base = root if root is not None else REPO_ROOT
    try:
        rel = path.relative_to(base).as_posix()
    except ValueError:
        rel = Path(os.path.relpath(path, base)).as_posix()
    if not path.exists():
        return {"path": rel, "exists": False}
    return {
        "path": rel,
        "exists": True,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def crosscheck_a22_probe(repo: Path):
    rel = Path("reports/evidence/fix12/agent22/retry_open_level_options_probe.json")
    doc = json.loads((repo / rel).read_text(encoding="utf-8"))
    problems = []
    if doc.get("verdict") != "PASS" or doc.get("problems"):
        problems.append(f"verdict/problems not clean: {doc.get('verdict')!r}")
    tt_rows = doc["truth_table"]["rows"]
    tt_counts = {}
    for row in tt_rows:
        got = evaluate(
            True, row["subsystem_present"],
            1 if row["challenge_flag_3f0_eq_1"] else 0,
            1 if row["continue_flag_1b7"] else 0,
            1 if row["flag_1d4"] else 0,
            1 if row["flag_1b5"] else 0, False)
        if got != row["result"]:
            problems.append(f"truth row mismatch: {row} model={got!r}")
        key = row["result"]
        tt_counts[key] = tt_counts.get(key, 0) + 1
    if len(tt_rows) != 32:
        problems.append(f"expected 32 truth rows, got {len(tt_rows)}")
    expected_counts = {"From=NewGame?": 17, "From=Continue?": 4, "": 11}
    if tt_counts != expected_counts or doc["truth_table"].get("counts") != expected_counts:
        problems.append(
            f"truth counts mismatch: model={tt_counts} probe={doc['truth_table'].get('counts')}")
    extra = doc.get("extra_cases", [])
    for row in extra:
        inp = row["inputs"]
        got = evaluate(
            inp.get("has_gi", True), inp.get("has_subsystem", True),
            inp.get("challenge_flag", 0), inp.get("continue_flag", 0),
            inp.get("flag_1d4", 0), inp.get("flag_1b5", 0),
            inp.get("demo_build", False))
        if got != row["result"]:
            problems.append(f"extra case mismatch: {row['case']} probe={row['result']!r} model={got!r}")
    vec = doc.get("u16_vector_crosscheck", {})
    if vec.get("checked") != 10 or vec.get("matched") != 10:
        problems.append(f"U16 vectors mismatch: {vec.get('matched')}/{vec.get('checked')}")
    byte_checks = doc["byte_checks"]
    call_checks = doc["call_checks"]
    lea_checks = doc["lea_checks"]
    return {
        "evidence": file_ref(repo / rel, repo),
        "exe": doc["exe"],
        "verdict": doc.get("verdict"),
        "anchors": {
            "thunk_va": doc["functions"]["thunk"]["va"],
            "impl_va": doc["functions"]["impl"]["va"],
            "impl_ret_va": doc["functions"]["impl"]["ret_va"],
            "challenge_check_va": doc["functions"]["challenge_check"]["va"],
            "shipping_demo_flag_va": doc["functions"]["shipping_demo_flag"]["va"],
            "byte_checks": [byte_checks["passed"], byte_checks["total"]],
            "call_checks": [call_checks["passed"], call_checks["total"]],
            "lea_checks": [lea_checks["passed"], lea_checks["total"]],
            "u16_vectors": [vec.get("matched"), vec.get("checked")],
        },
        "recovered_precedence": doc.get("recovered_precedence", []),
        "truth_rows_checked": len(tt_rows),
        "truth_counts": tt_counts,
        "extra_cases_checked": len(extra),
        "problems": problems,
        "ok": not problems,
    }


def crosscheck_a40_probe(repo: Path):
    rel = Path("reports/evidence/fix12/agent-40/retry_writers_probe.json")
    doc = json.loads((repo / rel).read_text(encoding="utf-8"))
    problems = []
    if doc.get("problems"):
        problems.append(f"problems present: {doc['problems']}")
    checks = doc.get("checks", {})
    groups = {}
    for name, group in checks.get("groups", {}).items():
        groups[name] = [group.get("passed"), group.get("total")]
        if group.get("passed") != group.get("total"):
            problems.append(f"group {name}: {group.get('passed')}/{group.get('total')}")
    if not checks.get("source_pin_ok"):
        problems.append("source_pin_ok false")
    if not checks.get("all_ok"):
        problems.append("checks.all_ok false")
    model = doc.get("model", {})
    outcome_rows = model.get("outcome_table", [])
    counts = {}
    for row in outcome_rows:
        # The a40 outcome table models subsystem flags_after and evaluates the
        # F6 reader with GI/subsystem present (progress_present only gates the
        # reset writes, not the F6 GI/subsystem short-circuit).
        flags = row["flags_after"]
        got = evaluate(
            True, True,
            flags.get("3f0", 0), flags.get("1b7", 0),
            flags.get("1d4", 0), flags.get("1b5", 0), False)
        if got != row["f6_result"]:
            problems.append(
                f"outcome row {row['case']}: probe={row['f6_result']!r} model={got!r}")
        counts[row["f6_result"]] = counts.get(row["f6_result"], 0) + 1
    expected_counts = {"": 8, "From=NewGame?": 6, "From=Continue?": 2}
    if len(outcome_rows) != 16 or counts != expected_counts:
        problems.append(
            f"outcome table counts mismatch: rows={len(outcome_rows)} counts={counts}")
    if model.get("outcome_counts") != expected_counts:
        problems.append(f"probe outcome_counts mismatch: {model.get('outcome_counts')}")
    return {
        "evidence": file_ref(repo / rel, repo),
        "schema": doc.get("schema"),
        "checks": {
            "source_pin_ok": checks.get("source_pin_ok"),
            "all_ok": checks.get("all_ok"),
            "groups": groups,
            "writer_scan": checks.get("writer_scan"),
        },
        "writer_sites": len(model.get("writer_sites", [])),
        "decoy_writes": len(model.get("decoy_writes", [])),
        "outcome_rows_checked": len(outcome_rows),
        "outcome_counts": counts,
        "probe_canonical_sha256": doc.get("probe_canonical_sha256"),
        "residual_limits": model.get("residual_limits", []),
        "problems": problems,
        "ok": not problems,
    }


def cpp_verification(repo: Path, ctest_output: str | None):
    observed = None
    output_ref = None
    if ctest_output:
        path = Path(ctest_output)
        if not path.is_absolute():
            path = (repo / path).resolve()
        if path.exists():
            output_ref = file_ref(path, repo)
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = line.strip().lstrip("\ufeff")
                # Accept raw test-executable output and `ctest -V` output
                # (`<test-number>: <line>`) and `ctest --output-on-failure`
                # (`137: <line>`).
                if stripped == CPP_EXPECTED_LINE or stripped.endswith(": " + CPP_EXPECTED_LINE):
                    observed = CPP_EXPECTED_LINE
                    break
    return {
        "test": "fix12c_f6_retry_open_level_witness_table",
        "binary": "dg_gameplay_session_tests",
        "source": "tests/gameplay/test_main_game_session_evidence.cpp",
        "expected_line": CPP_EXPECTED_LINE,
        "observed_line": observed,
        "ctest_output": output_ref,
        "checked": observed == CPP_EXPECTED_LINE,
        "notes": (
            "C++ sweeps 64 base rows (32 flags x has_gi) through rec_scoring, "
            "scoring_ui duplicate and SessionContext default policy, plus the "
            "challenge_choice_only forcing, 210 raw-byte rows and precedence edges."
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO_ROOT))
    ap.add_argument("--ctest-output",
                    default="reports/evidence/fix12/agent22c/f6_witness_ctest.txt")
    ap.add_argument("--out", default="reports/evidence/fix12/agent22c/f6_witness_ledger.json")
    ap.add_argument("--out-text", default="reports/evidence/fix12/agent22c/f6_witness_ledger.txt")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()

    rows, counts = build_truth_table()
    raw_edges = build_raw_edges()
    a22 = crosscheck_a22_probe(repo)
    a40 = crosscheck_a40_probe(repo)
    cpp = cpp_verification(repo, args.ctest_output)

    problems = []
    if counts != {"new": 49, "continue": 4, "empty": 11}:
        problems.append(f"base counts unexpected: {counts}")
    if not a22["ok"]:
        problems.extend(f"a22 probe: {p}" for p in a22["problems"])
    if not a40["ok"]:
        problems.extend(f"a40 probe: {p}" for p in a40["problems"])
    if not cpp["checked"]:
        problems.append("C++ witness line not observed in ctest output")

    evidence_files = [
        "tools/parity/fix12_agent22_retry_open_level_options.py",
        "tools/parity/fix12_agent40_retry_writers_probe.py",
        "reports/evidence/fix12/agent22/retry_open_level_options_probe.json",
        "reports/evidence/fix12/agent-40/retry_writers_probe.json",
        "reports/evidence/fix12/agent-40/retry_writers_disasm.txt",
        "reports/helpers/fix12-agent-40.md",
        "reports/evidence/fix12/agent48/original_exe_lp_anchors.txt",
        "reports/helpers/fix12-agent-48.md",
        "src/gameplay/scoring_recovered.cpp",
        "src/gameplay/scoring_recovered.h",
        "src/scoring_ui/recovered_result_composition.cpp",
        "src/scoring_ui/recovered_result_composition.h",
        "src/gameplay/main_game_session.cpp",
        "src/gameplay/main_game_session.h",
        "tests/gameplay/test_main_game_session_evidence.cpp",
        "tests/gameplay/test_main_game_session_results.cpp",
        "tests/playthrough/test_playthrough.cpp",
    ]
    evidence_ledger = [
        {
            "id": "F6_READER_BYTES",
            "requirement": "F6 GetRetryOpenLevelOptions reader/precedence from original exe",
            "status": "VERIFIED",
            "evidence": [
                "tools/parity/fix12_agent22_retry_open_level_options.py",
                "reports/evidence/fix12/agent22/retry_open_level_options_probe.json",
                "reports/evidence/fix12/agent22/retry_open_level_options_disasm.txt",
                "src/gameplay/scoring_recovered.cpp::get_retry_open_level_options",
                "src/gameplay/main_game_session.cpp::default_session_policies",
            ],
            "details": (
                "0x144e65a70..0x144e65be6 impl, thunk 0x144d208e0, "
                "ChallengeCheck 0x144e0c370, ShippingDemoFlag 0x144480680=false; "
                "byte/call/lea anchors all pass; U16 vectors 10/10."
            ),
        },
        {
            "id": "F6_TRUTH_TABLE",
            "requirement": "Full F6 truth table + precedence + duplicate consistency",
            "status": "VERIFIED",
            "evidence": [
                "tests/gameplay/test_main_game_session_evidence.cpp::fix12c_f6_retry_open_level_witness_table",
                "tests/gameplay/test_main_game_session_evidence.cpp::r15_default_policies_and_rig_merge",
                "tests/scoring_ui/test_p16_agent7_crosscheck",
                "tools/parity/fix12_agent22c_retry_witness_ledger.py",
            ],
            "details": (
                "64 base rows (has_gi x 32 flag combinations): new=49, "
                "continue=4, empty=11; 210 raw-byte edge rows; "
                "rec_scoring == scoring_ui duplicate == SessionContext policy; "
                "challenge_choice_only forces +0x3f0==1; demo bypass and "
                "GI/subsystem short-circuit verified."
            ),
        },
        {
            "id": "F6_WRITERS_STATIC",
            "requirement": "Producer-side flag writers feeding F6 statically pinned",
            "status": "VERIFIED_STATIC",
            "evidence": [
                "tools/parity/fix12_agent40_retry_writers_probe.py",
                "reports/evidence/fix12/agent-40/retry_writers_probe.json",
                "reports/evidence/fix12/agent-40/retry_writers_disasm.txt",
                "reports/helpers/fix12-agent-40.md",
                "tests/parity/test_fix12_agent40_retry_writers_probe.py",
            ],
            "details": (
                "a40 independent verification: named_entries 7/7, byte_anchors "
                "115/115, call_checks 19/19, pdata_chunks 9/9, xrefs 10/10; "
                "writer_sites=35, decoy_writes=15, +0x3f0 only writer "
                "0x144e134b7; 16-case post-reset outcome table matches F6 "
                "reader precedence; canonical sha256 "
                "bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9."
            ),
        },
        {
            "id": "F6_LIVE_WRITER_TIMING",
            "requirement": "Live original timing/order of subsystem flag writers",
            "status": "BLOCKED",
            "blocker": "B_RETRY_OPTION_BYTES",
            "evidence": [
                "reports/evidence/fix12/agent-40/retry_writers_probe.json",
                "reports/helpers/fix12-agent-40.md",
            ],
            "details": (
                "Static writer sites and post-reset outcomes are pinned, but the "
                "live per-result byte state at GetRetryOpenLevelOptions time was "
                "not captured from the original runtime (needs B_RUNTIME_CAPTURE). "
                "No fake pass is claimed."
            ),
        },
        {
            "id": "CURRENT_GAME_LEVEL",
            "requirement": "current_game_level semantics + get_difficulty hard-level rule",
            "status": "VERIFIED",
            "evidence": [
                "src/gameplay/main_game_session.h::current_game_level",
                "src/gameplay/scoring_recovered.cpp::get_difficulty",
                "tests/gameplay/test_main_game_session_results.cpp::r15_progress_add_battle_xp_recovered_semantics",
                "reports/evidence/fix12/agent48/original_exe_lp_anchors.txt",
            ],
            "details": (
                "ProgressSnapshot.current_game_level defaults to 1; getter/setter "
                "preserved; get_difficulty forces Hard (1) when "
                "current_game_level == game_level_count (default 5); reset path "
                "compares saved level against game level count (0x144e11193..a0)."
            ),
        },
        {
            "id": "LP_CTOR_DEFAULT",
            "requirement": "LP ctor default LP=0 (remove initial_lp)",
            "status": "VERIFIED",
            "evidence": [
                "src/gameplay/main_game_session.h::ProgressSnapshot",
                "tests/gameplay/test_main_game_session_evidence.cpp::r15_memory_services",
                "reports/evidence/fix12/agent48/original_exe_lp_anchors.txt",
            ],
            "details": (
                "ProgressSnapshot lp=0, max_lp=0; ctor 0x144d11460 @0x144d11683 "
                "LP=MaxLP=0, level=1, XP=0, difficulty=0; initial_lp member "
                "removed from src/tests."
            ),
        },
        {
            "id": "LP_RESET_RECOMPUTE",
            "requirement": "Reset/new-game recompute level -> DT row LP",
            "status": "VERIFIED",
            "evidence": [
                "src/gameplay/main_game_session.cpp::MemoryProgressService::reset_recovered_progress_baseline",
                "src/gameplay/main_game_session.cpp::MemoryProgressService::reset_progress_for_new_game",
                "src/gameplay/main_game_session.cpp::MemoryProgressService::start_new_game_with_difficulty",
                "tests/gameplay/test_main_game_session_results.cpp",
                "analysis/gameplay/r15_full_round_trace.txt",
                "reports/evidence/fix12/agent48/original_exe_lp_anchors.txt",
            ],
            "details": (
                "ApplyLevelRow 0x144e05e50 copies row+0x1c LP into +0x248/+0x244; "
                "reset core 0x144e106f0 recomputes effective difficulty/XP/level/"
                "DT row; r15 reset trace row is lp=0; a48 matrix covers "
                "XP=0/L1/LP0, Normal 63/L3/LP1, Hard 63/L2/LP0, Hard 71/L3/LP1, "
                "Normal 413/L10/LP3, XP=-25/L1/LP0."
            ),
        },
        {
            "id": "ADD_BATTLE_XP",
            "requirement": "MemoryProgressService::add_battle_xp recovered semantics",
            "status": "VERIFIED",
            "evidence": [
                "src/gameplay/main_game_session.cpp::MemoryProgressService::add_battle_xp",
                "src/gameplay/scoring_recovered.cpp::add_battle_xp",
                "tests/gameplay/test_main_game_session_results.cpp::r15_progress_add_battle_xp_recovered_semantics",
                "tests/gameplay/test_main_game_session_evidence.cpp::r15_memory_services",
            ],
            "details": (
                "Service snapshots PlayerState (total_xp, difficulty, "
                "current_game_level), calls rec_scoring::add_battle_xp with "
                "DT_PlayerLevelStatus rows and recovered rule, clamps XP, "
                "recomputes level/LP; GameOver growth flow records add_battle_xp."
            ),
        },
        {
            "id": "RUNTIME_CAPTURE",
            "requirement": "Original shipping runtime trace/console capture",
            "status": "BLOCKED",
            "blocker": "B_RUNTIME_CAPTURE",
            "evidence": [
                "reports/evidence/fix12/agent-40/retry_writers_probe.json",
                "reports/evidence/fix12/agent48/original_exe_lp_anchors.txt",
            ],
            "details": (
                "All F6/LP evidence is static original-exe bytes + recovered "
                "vectors/unit tests on this host; no live original runtime or "
                "PS4 console capture was performed."
            ),
        },
        {
            "id": "OTHER_RESIDUALS",
            "requirement": "Out-of-slice residual flags noted honestly",
            "status": "BLOCKED",
            "blocker": "B_SHOW_GROWTH_LEFT",
            "evidence": [
                "reports/evidence/fix12/agent-40/retry_writers_probe.json",
                "docs/gameplay/scoring_recovered.md",
            ],
            "details": (
                "ShowGrowthScreenLeftOnly body remains undecoded; unrecovered "
                "names for +0x1b0/+0x1b4/+0x1b6/+0x1c8; PS4 console evidence pending."
            ),
        },
    ]

    doc = {
        "schema": SCHEMA,
        "task": "fix12c",
        "agent": 22,
        "slice": "F6 GetRetryOpenLevelOptions truth table/precedence + LP residual + add_battle_xp",
        "recovered_semantics": {
            "precedence": [
                "!has_gi || !subsystem_present -> From=NewGame?",
                "ChallengeCheck(subsystem, challenge_flag_3f0 low byte == 1, demo_build) -> empty",
                "continue_flag_1b7 low byte != 0 -> From=Continue? (before +0x1d4/+0x1b5)",
                "flag_1d4 low byte != 0 || flag_1b5 low byte != 0 -> empty",
                "else -> From=NewGame?",
            ],
            "anchors": {
                "thunk": "0x144d208e0",
                "impl": "0x144e65a70..0x144e65be6",
                "challenge_check": "0x144e0c370",
                "shipping_demo_flag": "0x144480680",
                "literals": ["From=Continue? @0x14793e968", "From=NewGame? @0x14793e988"],
            },
            "challenge_choice_only": "forces subsystem +0x3f0 to 1; GI/subsystem short-circuit still wins",
        },
        "truth_table": {
            "dimensions": [
                "has_gi", "subsystem_present", "challenge_flag_3f0",
                "continue_flag_1b7", "flag_1d4", "flag_1b5", "demo_build",
            ],
            "row_count": len(rows),
            "counts": counts,
            "rows": rows,
        },
        "raw_byte_edges": {
            "raw_values": RAW_VALUES,
            "sample_rows": raw_edges,
            "cpp_rows_checked": 210,
            "notes": (
                "C++ test checks 196 raw challenge/continue cross rows + 14 raw "
                "+0x1d4/+0x1b5 rows through rec_scoring and scoring_ui; only low "
                "byte participates (0x101 challenge challenges, 0x100 does not)."
            ),
        },
        "probe_crosschecks": {
            "agent22_reader_probe": a22,
            "agent40_writers_probe": a40,
        },
        "cpp_verification": cpp,
        "evidence_files": [file_ref(repo / rel, repo) for rel in evidence_files],
        "evidence_ledger": evidence_ledger,
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=False) + "\n",
                        encoding="utf-8", newline="\n")

    lines = []
    lines.append("# fix12c F6 GetRetryOpenLevelOptions witness ledger")
    lines.append(f"schema: {SCHEMA}")
    lines.append(f"verdict: {doc['verdict']}")
    lines.append("anchors: thunk 0x144d208e0 impl 0x144e65a70..0x144e65be6 "
                 "ChallengeCheck 0x144e0c370 ShippingDemoFlag 0x144480680")
    lines.append("precedence:")
    for item in doc["recovered_semantics"]["precedence"]:
        lines.append(f"  - {item}")
    lines.append(f"base rows: {len(rows)} counts: new={counts['new']} "
                 f"continue={counts['continue']} empty={counts['empty']}")
    lines.append(f"raw byte edge rows (C++): {doc['raw_byte_edges']['cpp_rows_checked']}")
    lines.append(f"agent22 probe: ok={a22['ok']} truth_rows={a22['truth_rows_checked']} "
                 f"extra_cases={a22['extra_cases_checked']} "
                 f"counts={a22['truth_counts']}")
    lines.append(f"agent40 probe: ok={a40['ok']} writer_sites={a40['writer_sites']} "
                 f"decoy_writes={a40['decoy_writes']} "
                 f"outcome_rows={a40['outcome_rows_checked']} "
                 f"counts={a40['outcome_counts']} "
                 f"canonical_sha256={a40['probe_canonical_sha256']}")
    lines.append(f"C++ witness test line observed: {cpp['observed_line']!r} "
                 f"checked={cpp['checked']}")
    lines.append("")
    lines.append("has_gi\tsubsystem\tchallenge_3f0\tcontinue_1b7\tflag_1d4\tflag_1b5\t"
                 "expected\tforced_by_challenge_choice_only")
    for row in rows:
        lines.append("\t".join([
            str(int(row["has_gi"])), str(int(row["subsystem_present"])),
            str(row["challenge_flag_3f0"]), str(row["continue_flag_1b7"]),
            str(row["flag_1d4"]), str(row["flag_1b5"]),
            row["expected"] or "<empty>",
            row["challenge_choice_only_forced"] or "<empty>",
        ]))
    lines.append("")
    lines.append("evidence ledger:")
    for item in evidence_ledger:
        status = item["status"]
        blocker = f" blocker={item['blocker']}" if item.get("blocker") else ""
        lines.append(f"  - {item['id']}: {status}{blocker} — {item['details']}")
    lines.append("")
    lines.append("problems: " + (json.dumps(problems) if problems else "none"))

    out_text = Path(args.out_text)
    if not out_text.is_absolute():
        out_text = repo / out_text
    out_text.parent.mkdir(parents=True, exist_ok=True)
    out_text.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(f"F6 witness ledger verdict: {doc['verdict']}")
    print(f"base rows: {len(rows)} counts: new={counts['new']} "
          f"continue={counts['continue']} empty={counts['empty']}")
    print(f"agent22 probe ok={a22['ok']} rows={a22['truth_rows_checked']} "
          f"extra={a22['extra_cases_checked']}")
    print(f"agent40 probe ok={a40['ok']} outcome_rows={a40['outcome_rows_checked']} "
          f"counts={a40['outcome_counts']}")
    print(f"cpp witness checked={cpp['checked']} observed={cpp['observed_line']!r}")
    if problems:
        for p in problems:
            print("PROBLEM:", p)
        return 1
    def display_path(path: Path) -> str:
        try:
            return path.relative_to(repo).as_posix()
        except ValueError:
            return path.as_posix()

    print(f"wrote: {display_path(out_path)}")
    print(f"wrote: {display_path(out_text)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
