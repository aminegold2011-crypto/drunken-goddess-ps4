#!/usr/bin/env python3
"""fix12 pin consistency audit: one deterministic check/refresh for r15 + p20 pins.

The fix12 integration branch (``agent-20/fix12``) repeatedly carried mixed pins
after merges: committed traces, golden summaries, C++ test literals, python
audit constants and docs each came from different trees.  ``ctest`` then failed
on stale literals while the code actually produced a different trace.

This tool derives the authoritative values from freshly built host binaries:

* ``dg_gameplay_session_trace full_round`` (seed 20261229) and ``--seed 12345``
  -> entries / ticks / FNV trace hash / raw trace bytes + sha256;
* ``dg_playthrough`` run twice in fresh directories -> records / body_records /
  bytes / sha256 / summary counters (determinism is asserted: both runs must be
  byte-identical);
* ``analysis/gameplay/r15_full_round_trace.txt`` and
  ``analysis/parity/p20_full_playthrough.trace.jsonl`` must be byte-identical
  to the fresh runs, and ``analysis/parity/p20_trace_golden.json`` must pass
  ``p20_trace_tool.py check-golden``.

It then checks every registered literal pin in tests/tools against the freshly
derived values.  Any mismatch is reported with ``file:line captured != actual``
and exits non-zero.  ``--refresh`` rewrites the committed traces/golden and the
registered literals in place so a final integration tree can regenerate its
pins ONCE; after refreshing, the audit runs again to prove the result.

The p20 agent-21 reference-flow pin literals and
``analysis/parity/p20_agent21_reference_flow_evidence.json`` are refreshed
together with the other pins when the build tree can run the reference-flow
driver (MinGW/Unix trees producing ``libdg_*.a`` + ``dg_boot_harness_cli``):
``--refresh`` rewrites those literals, runs the agent-21 reference flow twice,
verifies its bar_round metrics equal the freshly derived r15 pins and every
oracle assertion passed, then writes the evidence JSON.  On trees that cannot
run it (MSVC trees emit ``dg_*.lib``) those pins stay advisory and are listed
separately.

Out of scope (advisory only, listed by ``legacy_pin_scan``): prose docs.

Usage:
    python tools/parity/fix12_pin_consistency_audit.py \
        --build-dir build [--repo-root .] [--refresh] [--json-out FILE]

Exit status 0 only when every artifact check and pin check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

AUDIT_VERSION = "fix12-pin-consistency-audit-v1"

R15_PATH = "analysis/gameplay/r15_full_round_trace.txt"
P20_PATH = "analysis/parity/p20_full_playthrough.trace.jsonl"
GOLDEN_PATH = "analysis/parity/p20_trace_golden.json"
P20_TOOL = "tools/parity/p20_trace_tool.py"
A21_EVIDENCE = "analysis/parity/p20_agent21_reference_flow_evidence.json"
A21_TOOL = "tools/parity/p20_agent21_reference_flow/run_reference_flow.py"

# (file, regex, [actual keys per capture group], re flags)
PINS: Tuple[Tuple[str, str, Sequence[str], int], ...] = (
    # ---- r15 deterministic full-round session pins --------------------------
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"first\.trace\.size\(\), static_cast<std::size_t>\((\d+)\)",
     ["r15.entries"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"second\.trace\.size\(\), static_cast<std::size_t>\((\d+)\)",
     ["r15.entries"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"first\.ticks, (\d+)ULL", ["r15.ticks"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"second\.ticks, (\d+)ULL", ["r15.ticks"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r'first\.trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r'"(\d+)\|(\d+)\|transition\|GameOver\|to=LV_Sandbox_MainGame',
     ["r15.entries", "r15.ticks"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"first\.trace\.back\(\)\.tick, (\d+)ULL", ["r15.ticks"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"other_seed\.ticks, (\d+)ULL", ["r15.seed_ticks"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r"other_seed\.trace\.size\(\), static_cast<std::size_t>\((\d+)\)",
     ["r15.seed_entries"], 0),
    ("tests/gameplay/test_main_game_session_scenario.cpp",
     r'other_seed\.trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.seed_hash"], 0),
    ("tests/gameplay/test_story_script_runner.cpp",
     r"with_runner\.ticks, (\d+)ULL", ["r15.ticks"], 0),
    ("tests/gameplay/test_story_script_runner.cpp",
     r"with_runner\.trace\.size\(\), static_cast<std::size_t>\((\d+)\)",
     ["r15.entries"], 0),
    ("tests/gameplay/test_story_script_runner.cpp",
     r'with_runner\.trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
     r"round\.ticks, std::uint64_t\((\d+)\)", ["r15.ticks"], 0),
    ("tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
     r"round\.trace\.size\(\), std::size_t\((\d+)\)", ["r15.entries"], 0),
    ("tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
     r'round\.trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
     r'status\.gameplay_trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_runtime_engine.cpp",
     r"status\.gameplay_round_ticks, std::uint64_t\((\d+)\)",
     ["r15.ticks"], 0),
    ("tests/ps4_app/test_runtime_engine.cpp",
     r'status\.gameplay_trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_runtime_real_flow.cpp",
     r"CHECK\(round\.ticks == (\d+)\)", ["r15.ticks"], 0),
    ("tests/ps4_app/test_runtime_real_flow.cpp",
     r"CHECK\(round\.trace\.size\(\) == (\d+)\)", ["r15.entries"], 0),
    # ---- a9/a17 saved-progress bridge test + audit tool pins (a29 r3) -------
    ("tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
     r"fresh\.trace\.size\(\), static_cast<std::size_t>\((\d+)\)",
     ["r15.entries"], 0),
    ("tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
     r'fresh\.trace_hash, std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
     r'status\.gameplay_trace_hash,\s*\n\s*std::string\("([0-9a-f]{16})"\)',
     ["r15.hash"], 0),
    ("tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
     r"CHECK_EQ\(status\.gameplay_script_executions, (\d+)\)",
     ["p20.script_executions"], 0),
    ("tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
     r"CHECK_EQ\(status\.gameplay_script_commands, (\d+)LL\)",
     ["p20.script_commands"], 0),
    ("tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
     r'FRESH_TRACE_HASH = "([0-9a-f]{16})"', ["r15.hash"], 0),
    ("tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
     r'ALT_TRACE_HASH = "([0-9a-f]{16})"', ["r15.seed_hash"], 0),
    ("tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
     r'PLAYTHROUGH_SHA = "([0-9a-f]{64})"', ["p20.sha256"], 0),
    ("tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
     r'and "records=(\d+)" in out_line', ["p20.records"], 0),
    ("tools/parity/fix12_agent9_save_load_f2_f7_audit.py",
     r'and "body_records=(\d+)" in out_line', ["p20.body_records"], 0),
    # ---- p20 host full-playthrough trace pins -------------------------------
    ("tests/playthrough/test_playthrough.cpp",
     r'"audio_cue_records", 0\), (\d+)\.0', ["p20.audio_cue_records"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'"audio_cue_bgm", 0\), (\d+)\.0', ["p20.audio_cue_bgm"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'"audio_cue_one_shot", 0\), (\d+)\.0', ["p20.audio_cue_one_shot"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'"audio_cue_scripts", 0\), (\d+)\.0', ["p20.audio_cue_scripts"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'"script_executions", 0\), (\d+)\.0', ["p20.script_executions"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'"script_commands_executed", 0\),\s*(\d+)\.0',
     ["p20.script_commands"], re.S),
    ("tests/playthrough/test_playthrough.cpp",
     r'"session_entries", 0\), (\d+)\.0', ["p20.session_entries"], 0),
    ("tests/playthrough/test_playthrough.cpp",
     r'get_string\("session_trace_hash", ""\),\s*\n\s*std::string\("([0-9a-f]{16})"\)',
     ["p20.session_hash"], re.S),
    ("tests/playthrough/CMakeLists.txt",
     r'PASS_REGULAR_EXPRESSION "ok=1 records=(\d+) body_records=(\d+) ',
     ["p20.records", "p20.body_records"], 0),
    ("tests/parity/test_p20_agent47_scoring_flow_audit.py",
     r'"session_entries": (\d+), "session_ticks": (\d+),\s*\n\s*'
     r'"session_trace_hash": "([0-9a-f]{16})"',
     ["p20.session_entries", "p20.session_ticks", "p20.session_hash"], 0),
    ("tools/parity/p20_agent47_scoring_flow_audit.py",
     r'P86_SESSION_TRACE_HASH = "([0-9a-f]{16})"',
     ["p20.session_hash"], 0),
    ("tools/parity/p20_agent47_scoring_flow_audit.py",
     r"P86_SESSION_ENTRIES = (\d+)", ["p20.session_entries"], 0),
    ("tools/parity/p20_agent47_scoring_flow_audit.py",
     r"P86_SESSION_TICKS = (\d+)", ["p20.session_ticks"], 0),
    ("tools/parity/p20_agent47_scoring_flow_audit.py",
     r'P86_SEED12345_HASH = "([0-9a-f]{16})"', ["r15.seed_hash"], 0),
    ("tools/parity/p20_agent47_scoring_flow_audit.py",
     r"P86_SEED12345_ENTRIES = (\d+)", ["r15.seed_entries"], 0),
)

# p20 agent-21 reference-flow pins: refreshed together with its evidence on a
# MinGW/Unix build tree by refresh_reference_flow() (see module docstring).
# On MSVC trees they stay advisory and are only reported.
REFERENCE_FLOW_PINS = (
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'"entries": (\d+),', "r15.entries"),
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'"ticks": (\d+),', "r15.ticks"),
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'"trace_hash": "([0-9a-f]{16})",', "r15.hash"),
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'"driver_stage_events"\]\["bar_round_steps"\], (\d+)', "r15.entries"),
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'saves\[0\]\["tick"\], metrics\["tick_offset"\] \+ (\d+)',
     "ref.save_tick_delta"),
    ("tests/parity/test_p20_agent21_reference_flow.py",
     r'loads\[0\]\["tick"\], metrics\["tick_offset"\] \+ (\d+)',
     "ref.load_tick_delta"),
    ("tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
     r'bar_done\[0\]\["data"\]\.get\("entries"\) == (\d+)', "r15.entries"),
    ("tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
     r'bar_done\[0\]\["data"\]\.get\("ticks"\) == (\d+)', "r15.ticks"),
    ("tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
     r'bar_done\[0\]\["data"\]\.get\("trace_hash"\) == "([0-9a-f]{16})"',
     "r15.hash"),
    ("tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
     r"len\(bar_steps\) == (\d+)", "r15.entries"),
)

LEGACY_HASHES = (
    "3a80607ffc002bcb",
    "571eb369dfbe3c52",
    "4e4b5d9d06901372",
    "0d71289b94f44938",
    "b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc",
)

TEXT_SUFFIXES = (".py", ".cpp", ".h", ".hpp", ".md", ".txt", ".json", ".cmake")


class AuditError(RuntimeError):
    pass


def _exe(build_dir: Path, name: str) -> Path:
    candidates = [
        build_dir / "bin" / f"{name}.exe",
        build_dir / "bin" / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise AuditError(f"built binary not found: {candidates[0]}")


def _run(argv: Sequence[str], *, cwd: Path | None = None,
         timeout: int = 600) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        list(argv), cwd=str(cwd) if cwd else None, capture_output=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).decode("utf-8", "replace")[-1500:]
        raise AuditError(
            f"{argv[0]} exited {proc.returncode}: {tail}")
    return proc


def parse_r15_output(raw: bytes) -> Dict[str, Any]:
    """Parse ``dg_gameplay_session_trace full_round`` stdout."""
    text = raw.decode("utf-8")
    entries = 0
    ticks = None
    trace_hash = None
    scenario = None
    for line in text.splitlines():
        if line.startswith("scenario="):
            scenario = line.split("=", 1)[1]
        elif re.match(r"^\d+\|", line):
            entries += 1
        elif line.startswith("ticks="):
            ticks = int(line.split("=", 1)[1])
        elif line.startswith("hash="):
            trace_hash = line.split("=", 1)[1]
    if ticks is None or trace_hash is None or scenario != "full_round":
        raise AuditError("unexpected dg_gameplay_session_trace output header/tail")
    return {
        "scenario": scenario,
        "entries": entries,
        "ticks": ticks,
        "hash": trace_hash,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "has_cr": b"\r" in raw,
    }


def parse_p20_trace(raw: bytes) -> Dict[str, Any]:
    """Derive playthrough trace metrics from the canonical JSONL bytes."""
    lines = [line for line in raw.splitlines() if line.strip()]
    if len(lines) < 2:
        raise AuditError("p20 trace has fewer than two records")
    summary = json.loads(lines[-1].decode("utf-8"))
    if summary.get("type") != "summary":
        raise AuditError("p20 trace does not end with a summary record")
    counters = summary.get("counters", {})
    if not isinstance(counters, dict):
        raise AuditError("p20 trace summary counters missing")
    return {
        "records": len(lines),
        "body_records": len(lines) - 2,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "final_tick": summary.get("tick"),
        "final_screen": summary.get("final_screen"),
        "summary_counters": counters,
    }


def _counter_alias(name: str) -> str:
    aliases = {
        "session_entries": "session_entries",
        "session_ticks": "session_ticks",
        "session_trace_hash": "session_hash",
        "script_commands_executed": "script_commands",
    }
    return aliases.get(name, name)


def collect_actuals(build_dir: Path, repo_root: Path) -> Dict[str, Any]:
    """Run the host binaries and return all authoritative pin values."""
    trace_exe = _exe(build_dir, "dg_gameplay_session_trace")
    play_exe = _exe(build_dir, "dg_playthrough")
    p20_tool = repo_root / P20_TOOL
    if not p20_tool.is_file():
        raise AuditError(f"missing tool: {p20_tool}")

    r15_raw = _run([str(trace_exe), "full_round"]).stdout
    r15 = parse_r15_output(r15_raw)
    seed_raw = _run([str(trace_exe), "full_round", "--seed", "12345"]).stdout
    seed = parse_r15_output(seed_raw)

    runs: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="fix12_pin_audit_") as tmp:
        tmp_path = Path(tmp)
        for idx in (1, 2):
            out_dir = tmp_path / f"p20_{idx}"
            save_dir = out_dir / "save"
            save_dir.mkdir(parents=True, exist_ok=True)
            trace_path = out_dir / "trace.jsonl"
            summary_path = out_dir / "summary.json"
            _run([
                str(play_exe),
                "--repo-root", str(repo_root),
                "--out", str(out_dir),
                "--save-dir", str(save_dir),
                "--trace", str(trace_path),
                "--summary", str(summary_path),
            ])
            if not trace_path.is_file():
                raise AuditError(f"dg_playthrough did not write {trace_path}")
            raw = trace_path.read_bytes()
            parsed = parse_p20_trace(raw)
            parsed["raw"] = raw
            runs.append(parsed)
        golden_tool = [sys.executable, str(p20_tool)]

    deterministic = runs[0]["raw"] == runs[1]["raw"]

    actual: Dict[str, Any] = {
        "r15.entries": r15["entries"],
        "r15.ticks": r15["ticks"],
        "r15.hash": r15["hash"],
        "r15.bytes": r15["bytes"],
        "r15.sha256": r15["sha256"],
        "r15.seed_entries": seed["entries"],
        "r15.seed_ticks": seed["ticks"],
        "r15.seed_hash": seed["hash"],
        "p20.records": runs[0]["records"],
        "p20.body_records": runs[0]["body_records"],
        "p20.bytes": runs[0]["bytes"],
        "p20.sha256": runs[0]["sha256"],
        "p20.final_tick": runs[0]["final_tick"],
        "p20.final_screen": runs[0]["final_screen"],
        "p20.deterministic": deterministic,
    }
    for counter, value in runs[0]["summary_counters"].items():
        actual[f"p20.{_counter_alias(counter)}"] = value
    return {
        "actual": actual,
        "r15_raw": r15_raw,
        "r15": r15,
        "seed_raw": seed_raw,
        "seed": seed,
        "p20_raw": runs[0]["raw"],
        "p20": runs[0],
        "p20_run2": runs[1],
        "deterministic": deterministic,
        "p20_tool": p20_tool,
    }


def check_pins(repo_root: Path, actual: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    mismatches: List[Dict[str, Any]] = []
    total = 0
    cache: Dict[str, str] = {}
    for rel, pattern, keys, flags in PINS:
        path = repo_root / rel
        if rel not in cache:
            if not path.is_file():
                mismatches.append({
                    "file": rel, "line": 0, "pattern": pattern,
                    "captured": "", "expected": "",
                    "mismatch": "missing-file",
                })
                continue
            cache[rel] = path.read_text(encoding="utf-8")
        text = cache[rel]
        regex = re.compile(pattern, flags)
        matches = list(regex.finditer(text))
        if not matches:
            mismatches.append({
                "file": rel, "line": 0, "pattern": pattern,
                "captured": "", "expected": str(actual.get(keys[0], "")),
                "mismatch": "pattern-not-found",
            })
            continue
        if regex.groups != len(keys):
            raise AuditError(
                f"registry groups mismatch for {rel} {pattern}: "
                f"{regex.groups} != {len(keys)}")
        for match in matches:
            line_no = text.count("\n", 0, match.start()) + 1
            for group_idx, key in enumerate(keys, start=1):
                captured = match.group(group_idx)
                expected = str(actual[key])
                total += 1
                if captured != expected:
                    mismatches.append({
                        "file": rel, "line": line_no,
                        "pattern": pattern, "key": key,
                        "captured": captured, "expected": expected,
                        "mismatch": "stale",
                    })
    return mismatches, total


def refresh_pins(repo_root: Path, actual: Dict[str, Any]) -> List[str]:
    """Rewrite mismatching registered literals in place; return changed files."""
    changed: List[str] = []
    for rel, pattern, keys, flags in PINS:
        path = repo_root / rel
        if not path.is_file():
            continue
        regex = re.compile(pattern, flags)
        # Read/write bytes (no universal-newline translation) so LF files stay
        # LF on Windows; Path.write_text would rewrite every newline to CRLF.
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        spans: List[Tuple[int, int, str]] = []
        for match in regex.finditer(text):
            for group_idx, key in enumerate(keys, start=1):
                captured = match.group(group_idx)
                expected = str(actual[key])
                if captured != expected:
                    spans.append((match.start(group_idx), match.end(group_idx),
                                  expected))
        if not spans:
            continue
        # Spans are in file order; apply right-to-left to keep offsets valid.
        for start, end, replacement in sorted(spans, reverse=True):
            text = text[:start] + replacement + text[end:]
        encoded = text.encode("utf-8")
        if encoded != raw:
            path.write_bytes(encoded)
            changed.append(rel)
    return sorted(set(changed))


def check_artifacts(repo_root: Path, runs: Dict[str, Any],
                    *, refresh: bool) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    r15_path = repo_root / R15_PATH
    p20_path = repo_root / P20_PATH
    golden_path = repo_root / GOLDEN_PATH
    p20_tool = runs["p20_tool"]

    # --- r15 committed trace -------------------------------------------------
    r15_fresh = runs["r15_raw"]
    if refresh:
        r15_path.write_bytes(r15_fresh)
    r15_committed = r15_path.read_bytes() if r15_path.is_file() else b""
    r15_meta = parse_r15_output(r15_committed) if r15_committed else {}
    r15_ok = r15_committed == r15_fresh
    results.append({
        "artifact": R15_PATH, "ok": r15_ok,
        "expected": {
            "bytes": len(r15_fresh), "sha256": hashlib.sha256(r15_fresh).hexdigest(),
            "entries": runs["r15"]["entries"], "ticks": runs["r15"]["ticks"],
            "hash": runs["r15"]["hash"],
        },
        "committed": {
            "bytes": len(r15_committed), "sha256": r15_meta.get("sha256", ""),
            "entries": r15_meta.get("entries"), "ticks": r15_meta.get("ticks"),
            "hash": r15_meta.get("hash", ""),
        },
    })

    # --- p20 committed trace -------------------------------------------------
    p20_fresh = runs["p20_raw"]
    if refresh:
        p20_path.write_bytes(p20_fresh)
    p20_committed = p20_path.read_bytes() if p20_path.is_file() else b""
    try:
        p20_meta = parse_p20_trace(p20_committed) if p20_committed else {}
    except AuditError:
        p20_meta = {}
    p20_ok = p20_committed == p20_fresh
    results.append({
        "artifact": P20_PATH, "ok": p20_ok,
        "expected": {
            "bytes": len(p20_fresh),
            "sha256": hashlib.sha256(p20_fresh).hexdigest(),
            "records": runs["p20"]["records"],
            "body_records": runs["p20"]["body_records"],
        },
        "committed": {
            "bytes": len(p20_committed),
            "sha256": p20_meta.get("sha256", ""),
            "records": p20_meta.get("records"),
            "body_records": p20_meta.get("body_records"),
        },
    })

    # --- p20 golden via the official trace tool ------------------------------
    with tempfile.TemporaryDirectory(prefix="fix12_pin_golden_") as tmp:
        fresh_trace = Path(tmp) / "fresh_trace.jsonl"
        fresh_trace.write_bytes(p20_fresh)
        if refresh:
            proc = subprocess.run([
                sys.executable, str(p20_tool), "golden",
                "--trace", str(fresh_trace),
                "--out-golden", str(golden_path),
                "--label", P20_PATH,
            ], capture_output=True, text=True, timeout=300)
            golden_refresh_error = None if proc.returncode == 0 else (
                (proc.stderr or proc.stdout)[-800:])
        else:
            golden_refresh_error = None
        if golden_path.is_file():
            proc = subprocess.run([
                sys.executable, str(p20_tool), "check-golden",
                "--trace", str(fresh_trace),
                "--golden", str(golden_path),
                "--json",
            ], capture_output=True, text=True, timeout=300)
            golden_ok = proc.returncode == 0 and golden_refresh_error is None
            try:
                detail = json.loads(proc.stdout)
            except json.JSONDecodeError:
                detail = {"raw": (proc.stdout or proc.stderr)[-1000:]}
        else:
            golden_ok = False
            detail = {"error": "golden file missing"}
    results.append({
        "artifact": GOLDEN_PATH, "ok": golden_ok,
        "expected": {
            "trace_sha256": hashlib.sha256(p20_fresh).hexdigest(),
            "trace_bytes": len(p20_fresh),
            "records": runs["p20"]["records"],
        },
        "check": detail,
        "refresh_error": golden_refresh_error,
    })
    return results


def legacy_pin_scan(repo_root: Path) -> List[Dict[str, Any]]:
    """Advisory: legacy hash literals left outside the refreshed pin files."""
    registered = {rel for rel, _, _, _ in PINS}
    skip_dirs = {".git", "reports", "build", "__pycache__", "extracted"}
    findings: List[Dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in filenames:
            if not name.endswith(TEXT_SUFFIXES):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(repo_root).as_posix()
            if rel in registered:
                continue
            if rel in (R15_PATH, P20_PATH, GOLDEN_PATH):
                continue
            try:
                if path.stat().st_size > 4_000_000:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for token in LEGACY_HASHES:
                if token in text:
                    for line_no, line in enumerate(text.splitlines(), 1):
                        if token in line:
                            findings.append({
                                "file": rel, "line": line_no, "token": token,
                                "preview": line.strip()[:160],
                            })
    return findings


def reference_flow_pin_check(repo_root: Path,
                             actual: Dict[str, Any]) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for rel, pattern, key in REFERENCE_FLOW_PINS:
        path = repo_root / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(pattern, text):
            captured = match.group(1)
            expected = str(actual[key]) if key in actual else "<missing>"
            results.append({
                "file": rel,
                "line": text.count("\n", 0, match.start()) + 1,
                "key": key, "captured": captured, "expected": expected,
                "ok": key in actual and captured == expected,
            })
    return results


def refresh_reference_flow_pins(repo_root: Path,
                                actual: Dict[str, Any],
                                *, only_file: Optional[str] = None,
                                keys: Optional[Sequence[str]] = None,
                                ) -> List[str]:
    """Rewrite the p20 agent-21 reference-flow pin literals in place.

    ``only_file``/``keys`` restrict the rewrite (used to make the reference-flow
    tool's own oracle pins current *before* invoking it, so a stale checkout can
    refresh in one pass); by default every registered pin is rewritten.
    """
    changed: List[str] = []
    for rel, pattern, key in REFERENCE_FLOW_PINS:
        if only_file is not None and rel != only_file:
            continue
        if keys is not None and key not in keys:
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        regex = re.compile(pattern)
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        spans: List[Tuple[int, int, str]] = []
        for match in regex.finditer(text):
            captured = match.group(1)
            expected = str(actual[key])
            if captured != expected:
                spans.append((match.start(1), match.end(1), expected))
        if not spans:
            continue
        for start, end, replacement in sorted(spans, reverse=True):
            text = text[:start] + replacement + text[end:]
        encoded = text.encode("utf-8")
        if encoded != raw:
            path.write_bytes(encoded)
            changed.append(rel)
    return sorted(set(changed))


def reference_flow_build_ready(repo_root: Path, build_dir: Path) -> bool:
    """True when the build tree can run the p20 agent-21 reference flow.

    The standalone driver links MinGW/Unix-style ``libdg_*.a`` archives plus
    ``dg_boot_harness_cli``; MSVC trees emit ``dg_*.lib`` and cannot link it,
    so the reference-flow pins/evidence remain advisory there.
    """
    tool = repo_root / A21_TOOL
    lib_dir = build_dir / "lib"
    bin_dir = build_dir / "bin"
    if not tool.is_file() or not lib_dir.is_dir() or not bin_dir.is_dir():
        return False
    exe_name = "dg_boot_harness_cli.exe" if os.name == "nt" else "dg_boot_harness_cli"
    return ((bin_dir / exe_name).is_file()
            and (lib_dir / "libdg_gameplay_session.a").is_file())


def verify_reference_flow_evidence(repo_root: Path,
                                   actual: Dict[str, Any]) -> Dict[str, Any]:
    """Check committed p20 agent-21 evidence against freshly derived r15 pins."""
    path = repo_root / A21_EVIDENCE
    expected = {
        "entries": actual["r15.entries"],
        "ticks": actual["r15.ticks"],
        "trace_hash": actual["r15.hash"],
    }
    result: Dict[str, Any] = {
        "path": A21_EVIDENCE, "ok": False, "expected": expected,
        "committed": {}, "problems": [],
    }
    if not path.is_file():
        result["problems"].append("missing")
        return result
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        result["problems"].append(f"unreadable: {exc}")
        return result
    if not isinstance(data, dict):
        result["problems"].append("evidence JSON is not an object")
        return result
    stages = data.get("stages") or {}
    bar = stages.get("bar_round") or {}
    trace = data.get("trace") or {}
    committed = {
        "entries": bar.get("entries"),
        "ticks": bar.get("ticks"),
        "trace_hash": bar.get("trace_hash"),
        "save_tick_delta": stages.get("save_tick_delta"),
        "load_tick_delta": stages.get("load_tick_delta"),
        "oracle_all_passed": data.get("oracle_all_passed"),
        "deterministic": trace.get("deterministic"),
    }
    result["committed"] = committed
    for key, want in expected.items():
        if committed.get(key) != want:
            result["problems"].append(
                f"bar_round.{key}: {committed.get(key)!r} != {want!r}")
    for key in ("save_tick_delta", "load_tick_delta"):
        if not isinstance(stages.get(key), int):
            result["problems"].append(f"stages.{key} missing/not int")
    if committed.get("oracle_all_passed") is not True:
        result["problems"].append("oracle_all_passed is not true")
    if committed.get("deterministic") is not True:
        result["problems"].append("trace.deterministic is not true")
    result["ok"] = not result["problems"]
    return result


def refresh_reference_flow(repo_root: Path, build_dir: Path,
                           actual: Dict[str, Any],
                           *, timeout: int = 1200) -> Dict[str, Any]:
    """Refresh reference-flow pins + regenerate evidence on a MinGW tree.

    Runs the p20 agent-21 reference flow (two fresh runs inside the tool for
    determinism), verifies its bar_round metrics equal the freshly derived r15
    pins and every oracle assertion passed, rewrites the reference-flow pin
    literals (including the save/load tick deltas from the fresh evidence) and
    only then writes the evidence JSON.
    """
    info: Dict[str, Any] = {
        "attempted": True, "ok": False, "updated_pins": [],
        "evidence": None, "error": None,
    }
    tool = repo_root / A21_TOOL
    evidence_path = repo_root / A21_EVIDENCE
    # The tool's own oracle pins (r15 entries/ticks/hash) must match the fresh
    # run or the tool exits 1 before any evidence is written.  Pre-update just
    # those literals, keeping the original bytes so a failed run leaves the
    # tree untouched.
    tool_original = tool.read_bytes() if tool.is_file() else None
    prepatched: List[str] = []
    pre_actual = dict(actual)
    pre_actual["ref.save_tick_delta"] = 0
    pre_actual["ref.load_tick_delta"] = 0
    prepatched = refresh_reference_flow_pins(
        repo_root, pre_actual, only_file=A21_TOOL,
        keys=("r15.entries", "r15.ticks", "r15.hash"))

    def _restore_tool() -> None:
        if tool_original is not None and tool.is_file():
            if tool.read_bytes() != tool_original:
                tool.write_bytes(tool_original)
        elif tool_original is None and tool.is_file():
            tool.unlink()

    try:
        with tempfile.TemporaryDirectory(prefix="fix12_ref_flow_") as tmp:
            fresh = Path(tmp) / "reference_flow_evidence.json"
            proc = subprocess.run([
                sys.executable, "-X", "utf8", str(tool),
                "--repo-root", str(repo_root),
                "--build-dir", str(build_dir),
                "--evidence", str(fresh),
                "--quiet",
            ], capture_output=True, text=True, timeout=timeout)
            if proc.returncode != 0:
                _restore_tool()
                info["error"] = (proc.stderr or proc.stdout or "")[-1200:]
                return info
            if not fresh.is_file():
                _restore_tool()
                info["error"] = "reference-flow tool wrote no evidence JSON"
                return info
            raw = fresh.read_bytes()
            try:
                data = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                _restore_tool()
                info["error"] = f"invalid evidence JSON: {exc}"
                return info
    except (OSError, subprocess.TimeoutExpired) as exc:
        _restore_tool()
        info["error"] = f"reference-flow run failed: {exc}"
        return info
    stages = data.get("stages") or {}
    bar = stages.get("bar_round") or {}
    trace = data.get("trace") or {}
    problems: List[str] = []
    for key, want in (("entries", actual["r15.entries"]),
                      ("ticks", actual["r15.ticks"]),
                      ("trace_hash", actual["r15.hash"])):
        if bar.get(key) != want:
            problems.append(f"bar_round.{key}={bar.get(key)!r} != {want!r}")
    for key in ("save_tick_delta", "load_tick_delta"):
        if not isinstance(stages.get(key), int):
            problems.append(f"stages.{key} missing/not int")
    if data.get("oracle_all_passed") is not True:
        problems.append("oracle_all_passed is not true")
    if trace.get("deterministic") is not True:
        problems.append("trace.deterministic is not true")
    if problems:
        _restore_tool()
        info["error"] = "; ".join(problems)
        return info
    ref_actual = dict(actual)
    ref_actual["ref.save_tick_delta"] = stages["save_tick_delta"]
    ref_actual["ref.load_tick_delta"] = stages["load_tick_delta"]
    post_pins = refresh_reference_flow_pins(repo_root, ref_actual)
    info["updated_pins"] = sorted(set(prepatched) | set(post_pins))
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    old = evidence_path.read_bytes() if evidence_path.is_file() else None
    if old != raw:
        evidence_path.write_bytes(raw)
    info["evidence"] = {
        "updated": old != raw,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bar_round": bar,
        "oracle_check_count": data.get("oracle_check_count"),
    }
    info["ok"] = True
    return info


def run_audit(repo_root: Path, build_dir: Path, *, refresh: bool) -> Dict[str, Any]:
    runs = collect_actuals(build_dir, repo_root)
    actual = runs["actual"]
    ref_ready = reference_flow_build_ready(repo_root, build_dir)
    ref_refresh: Dict[str, Any] = {
        "attempted": False, "ok": None, "updated_pins": [],
        "evidence": None, "error": None,
    }
    updated: List[str] = []
    if refresh:
        updated.extend(refresh_pins(repo_root, actual))
    artifacts = check_artifacts(repo_root, runs, refresh=refresh)
    if refresh:
        if any(not a["ok"] for a in artifacts):
            # Record the artifact paths touched by refresh even when a check failed.
            pass
        updated.extend([R15_PATH, P20_PATH, GOLDEN_PATH])
        if ref_ready:
            ref_refresh = refresh_reference_flow(repo_root, build_dir, actual)
            updated.extend(ref_refresh.get("updated_pins", []))
            if ref_refresh.get("ok") and ref_refresh["evidence"]["updated"]:
                updated.append(A21_EVIDENCE)
    mismatches, pin_total = check_pins(repo_root, actual)
    legacy = legacy_pin_scan(repo_root)
    ref_actual = dict(actual)
    evidence_committed = repo_root / A21_EVIDENCE
    if evidence_committed.is_file():
        try:
            ev_data = json.loads(evidence_committed.read_text(encoding="utf-8"))
            ev_stages = ev_data.get("stages") if isinstance(ev_data, dict) else None
            if isinstance(ev_stages, dict):
                for key in ("save_tick_delta", "load_tick_delta"):
                    if isinstance(ev_stages.get(key), int):
                        ref_actual[f"ref.{key}"] = ev_stages[key]
        except (OSError, json.JSONDecodeError):
            pass
    ref_pins = reference_flow_pin_check(repo_root, ref_actual)
    ref_stale = [p for p in ref_pins if not p["ok"]]
    ref_evidence = verify_reference_flow_evidence(repo_root, actual)
    artifacts_ok = all(a["ok"] for a in artifacts)
    ref_refresh_ok = (not ref_refresh["attempted"]) or bool(ref_refresh["ok"])
    ref_ok = (not ref_stale) and ref_evidence["ok"]
    ref_pass = (not ref_ready) or (ref_ok and ref_refresh_ok)
    verdict = ("PASS" if artifacts_ok and not mismatches and runs["deterministic"]
               and ref_pass else "FAIL")
    return {
        "schema": AUDIT_VERSION,
        "repo_root": str(repo_root),
        "build_dir": str(build_dir),
        "refresh": refresh,
        "verdict": verdict,
        "updated_files": sorted(set(updated)) if refresh else [],
        "actual": actual,
        "r15": {k: v for k, v in runs["r15"].items()},
        "r15_seed12345": {k: v for k, v in runs["seed"].items()},
        "p20": {k: v for k, v in runs["p20"].items() if k != "raw"},
        "p20_deterministic": runs["deterministic"],
        "artifacts": artifacts,
        "pins": {"total": pin_total, "mismatches": mismatches},
        "reference_flow_pins": {
            "verified": ref_pins,
            "stale": ref_stale,
            "required": ref_ready,
            "note": (
                "required: refreshed and checked on this MinGW/Unix build tree"
                if ref_ready else
                "advisory on this build tree (needs MinGW/Unix libdg_*.a + "
                "dg_boot_harness_cli); use --refresh on such a tree"),
        },
        "reference_flow_evidence": ref_evidence,
        "reference_flow_refresh": ref_refresh,
        "legacy_pin_scan": legacy,
    }


def _print_report(result: Dict[str, Any]) -> None:
    print(f"{AUDIT_VERSION}: verdict={result['verdict']} "
          f"repo={result['repo_root']} build={result['build_dir']}")
    print(f"r15 full_round(20261229): entries={result['r15']['entries']} "
          f"ticks={result['r15']['ticks']} hash={result['r15']['hash']} "
          f"bytes={result['r15']['bytes']} sha256={result['r15']['sha256']}")
    print(f"r15 full_round(12345):    entries={result['r15_seed12345']['entries']} "
          f"ticks={result['r15_seed12345']['ticks']} "
          f"hash={result['r15_seed12345']['hash']} "
          f"bytes={result['r15_seed12345']['bytes']} "
          f"sha256={result['r15_seed12345']['sha256']}")
    p20 = result["p20"]
    print(f"p20 playthrough: records={p20['records']} body={p20['body_records']} "
          f"bytes={p20['bytes']} sha256={p20['sha256']} "
          f"final_tick={p20['final_tick']} deterministic="
          f"{result['p20_deterministic']}")
    counters = p20.get("summary_counters", {})
    for key in ("session_entries", "session_ticks", "session_trace_hash",
                "script_executions", "script_commands_executed",
                "audio_cue_records", "audio_cue_bgm", "audio_cue_one_shot",
                "audio_cue_scripts"):
        print(f"  p20 counter {key}={counters.get(key)}")
    for art in result["artifacts"]:
        print(f"artifact {art['artifact']}: "
              f"{'OK' if art['ok'] else 'STALE'}")
        if not art["ok"]:
            print(f"  expected={json.dumps(art.get('expected'), sort_keys=True)}")
            print(f"  committed={json.dumps(art.get('committed', art.get('check')), sort_keys=True)[:600]}")
    for name in result["updated_files"]:
        print(f"updated: {name}")
    mismatches = result["pins"]["mismatches"]
    print(f"pins: {result['pins']['total']} checked, {len(mismatches)} stale/missing")
    for item in mismatches[:40]:
        print(f"  {item['mismatch'].upper()} {item['file']}:{item['line']} "
              f"key={item.get('key', '')} captured={item['captured']!r} "
              f"expected={item['expected']!r}")
    if len(mismatches) > 40:
        print(f"  ... {len(mismatches) - 40} more")
    stale_ref = result["reference_flow_pins"]["stale"]
    ref_label = ("required" if result["reference_flow_pins"].get("required")
                 else "advisory")
    if stale_ref:
        print(f"{ref_label} reference-flow pins stale: {len(stale_ref)} "
              f"(regenerate via agent-21 reference flow)")
        for item in stale_ref[:10]:
            print(f"  {ref_label.upper()} {item['file']}:{item['line']} "
                  f"{item['key']} captured={item['captured']} "
                  f"expected={item['expected']}")
    else:
        print(f"reference-flow pins ({ref_label}): "
              f"{len(result['reference_flow_pins']['verified'])} checked, 0 stale")
    ref_ev = result.get("reference_flow_evidence")
    if ref_ev is not None and not ref_ev["ok"]:
        print(f"reference-flow evidence STALE: "
              f"{'; '.join(ref_ev['problems'])}")
        print(f"  expected={json.dumps(ref_ev['expected'], sort_keys=True)} "
              f"committed={json.dumps(ref_ev['committed'], sort_keys=True)}")
    rr = result.get("reference_flow_refresh") or {}
    if rr.get("attempted"):
        print(f"reference-flow refresh: {'OK' if rr['ok'] else 'FAILED'} "
              f"pins={len(rr.get('updated_pins', []))}")
        if rr.get("error"):
            print(f"  error={rr['error']}")
        if rr.get("evidence"):
            print(f"  evidence updated={rr['evidence']['updated']} "
                  f"sha256={rr['evidence']['sha256']} "
                  f"oracle_checks={rr['evidence']['oracle_check_count']}")
    legacy = result["legacy_pin_scan"]
    if legacy:
        print(f"advisory legacy pin literals outside refreshed files: {len(legacy)}")
        for item in legacy[:15]:
            print(f"  LEGACY {item['file']}:{item['line']} ({item['token']})")
        if len(legacy) > 15:
            print(f"  ... {len(legacy) - 15} more")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="fix12 r15/p20 pin consistency audit (derive pins from "
                    "freshly built host binaries and check/refresh all literals)")
    parser.add_argument("--repo-root", default=".",
                        help="repository root (default: current directory)")
    parser.add_argument("--build-dir", required=True,
                        help="CMake build tree containing bin/dg_playthrough etc.")
    parser.add_argument("--refresh", action="store_true",
                        help="rewrite committed traces/golden and registered "
                             "pin literals to the freshly derived values")
    parser.add_argument("--json-out", default="",
                        help="write the full audit result as JSON")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    build_dir = Path(args.build_dir).resolve()
    try:
        result = run_audit(repo_root, build_dir, refresh=args.refresh)
    except AuditError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    _print_report(result)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
