#!/usr/bin/env python3
"""Independent p20 (slice 1/4) evidence / acceptance audit - agent-35 helper.

Audits a candidate tree + built `dg_playthrough` binary against the p20 slice
acceptance conditions:

  * deliverables committed: runner source, CMake wiring, docs/parity_playthrough.md,
    reports/tasks/p20.md;
  * the host full playthrough runs twice with fresh output/save directories and
    produces byte-identical canonical `dg-parity-trace-v1` traces;
  * the trace passes the p14 schema validator (`tools/parity/schema.py`);
  * header + state records cover the canonical p20 screens
    (boot, title, menu, bar_round, search, result, pause, settings, save, load);
  * real cue coverage: input, event, audio, video, ui, save records present;
    audio cues resolve against `data/audio/audio_cue_manifest.json` (and, when
    present, the recovered p20 A/V cue table); video assets exist in the video
    inventory; save/load sha256+size pairs match and the written save files on
    disk match the trace digests;
  * recovered module linkage: the playthrough target links the recovered
    boot/session/search/scoring/ui/persistence/save modules and does not pull
    in the clean-room `runtime_app` / `app_scene` state cards;
  * honest gap classification (reported, not hidden): post-title input records,
    hand-authored stage transitions / fixed tick bases, EventScript VM linkage,
    growth-transition inputs, DGRS save schema, original golden gate status,
    strict placeholder scan baseline, docs honesty keywords.

The tool only reads the candidate tree and runs its binary; it never edits the
candidate. It writes a deterministic JSON report (no timestamps, no temp paths)
and exits 0 for PASS (gaps are listed separately), 2 when a hard acceptance
check fails, and 1 on usage/runtime errors.

Usage:
  python tools/qa/p20_agent35_acceptance_audit.py \
      --repo-root C:\\path\\to\\candidate --binary C:\\path\\to\\dg_playthrough.exe \
      --out analysis/parity/p20_agent35_acceptance_audit.json --json
  python tools/qa/p20_agent35_acceptance_audit.py --self-test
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

TOOL_SCHEMA = "p20-agent35-acceptance-audit/v1"

REQUIRED_STATE_SCREENS = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load",
)
REQUIRED_CUE_TYPES = ("input", "event", "audio", "video", "ui", "save")
REQUIRED_LINK_LIBS = (
    "dg_boot_harness",
    "dg_gameplay_session",
    "dg_search_runtime",
    "dg_scoring_ui",
    "dg_ui",
    "dg_scoring",
    "dg_save",
)
FORBIDDEN_LINK_LIBS = ("dg_runtime_app", "dg_runtime", "app_scene")
REQUIRED_SOURCE_INCLUDES = (
    "boot_harness/boot_harness.h",
    "gameplay/main_game_session.h",
    "gameplay/search_runtime.h",
    "scoring_ui/scoring_ui.h",
    "ui/flow/ui_flow_runtime.h",
    "dg/save/bcs_save.hpp",
)
SUSPICIOUS_CODE_PATTERNS = (
    (r"app_scene\.h", "clean-room app_scene include"),
    (r"runtime_app", "clean-room runtime_app reference"),
    (r"\bTODO\b|\bFIXME\b|\bHACK\b", "TODO/FIXME/HACK marker"),
    (r"bitmap\s+fallback|fallback\s+font|5x7", "fallback font marker"),
    (r"\bplaceholder\b", "placeholder marker"),
)
AUDIO_ACTIONS = ("play", "stop", "pause", "resume", "one_shot")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def run(cmd, cwd: Path, timeout: int = 300):
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def git_info(repo_root: Path):
    info = {"head": None, "branch": None, "status_porcelain": None}
    if not (repo_root / ".git").exists():
        return info
    rc, out, _ = run(["git", "-C", repo_root, "rev-parse", "HEAD"], repo_root, 30)
    if rc == 0:
        info["head"] = out.strip()
    rc, out, _ = run(["git", "-C", repo_root, "rev-parse", "--abbrev-ref", "HEAD"], repo_root, 30)
    if rc == 0:
        info["branch"] = out.strip()
    rc, out, _ = run(["git", "-C", repo_root, "status", "--porcelain"], repo_root, 30)
    if rc == 0:
        info["status_porcelain"] = out.strip().splitlines()
    return info


def canonical_line(record) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def load_jsonl(path: Path):
    raw = path.read_bytes()
    text = raw.decode("ascii")
    records = [json.loads(line) for line in text.splitlines()]
    return raw, text, records


def check_canonical(text: str, records) -> list:
    errors = []
    if "\r" in text:
        errors.append("contains CR characters")
    if not text.endswith("\n"):
        errors.append("does not end with LF")
    if any(ord(ch) > 0x7F for ch in text):
        errors.append("contains non-ASCII characters")
    for i, (line, rec) in enumerate(zip(text.splitlines(), records)):
        if line != canonical_line(rec):
            errors.append(f"line {i + 1}: not canonical sorted-key compact JSON")
            if len(errors) >= 8:
                break
    return errors


def find_optional_files(repo_root: Path):
    return {
        "playthrough_cmake": repo_root / "src" / "playthrough" / "CMakeLists.txt",
        "playthrough_source": repo_root / "src" / "playthrough" / "playthrough.cpp",
        "playthrough_header": repo_root / "src" / "playthrough" / "playthrough.h",
        "playthrough_main": repo_root / "src" / "playthrough" / "playthrough_main.cpp",
        "playthrough_tests": repo_root / "tests" / "playthrough" / "test_playthrough.cpp",
        "docs": repo_root / "docs" / "parity_playthrough.md",
        "task_report": repo_root / "reports" / "tasks" / "p20.md",
        "av_cue_table": repo_root / "analysis" / "parity" / "p20_av_cue_table.json",
        "av_cue_generator": repo_root / "tools" / "parity" / "p20_build_av_cue_table.py",
        "audio_manifest": repo_root / "data" / "audio" / "audio_cue_manifest.json",
        "video_inventory": repo_root / "analysis" / "video" / "video_inventory.json",
        "golden_manifest": repo_root / "tools" / "parity" / "goldens" / "manifest.json",
        "agent7_tool": repo_root / "tools" / "parity" / "p20_trace_tool.py",
        "reference_trace": repo_root / "analysis" / "parity" / "p20_full_playthrough.trace.jsonl",
        "trace_golden": repo_root / "analysis" / "parity" / "p20_trace_golden.json",
    }


def deliverable_checks(repo_root: Path):
    files = find_optional_files(repo_root)
    hashes = {}
    for key, path in files.items():
        if path.exists():
            hashes[key] = {"path": str(path.relative_to(repo_root)).replace("\\", "/"),
                           "bytes": path.stat().st_size, "sha256": sha256_file(path)}
    root_cmake = read_text(repo_root / "CMakeLists.txt")
    tests_cmake = read_text(repo_root / "tests" / "CMakeLists.txt")
    checks = {}

    runner_present = all(
        files[k].exists() and files[k].stat().st_size > 0
        for k in ("playthrough_cmake", "playthrough_source", "playthrough_header",
                  "playthrough_main")
    )
    checks["runner_source"] = {
        "ok": runner_present,
        "detail": "src/playthrough/{CMakeLists.txt,playthrough.cpp,playthrough.h,"
                  "playthrough_main.cpp} all present and non-empty",
    }
    cmake_wired = "add_subdirectory(src/playthrough)" in root_cmake
    tests_wired = "add_subdirectory(tests/playthrough)" in root_cmake or \
        "add_subdirectory(tests/playthrough)" in tests_cmake
    checks["cmake_wired"] = {
        "ok": bool(cmake_wired and tests_wired),
        "detail": f"root add_subdirectory(src/playthrough)={cmake_wired}; "
                  f"tests add_subdirectory(tests/playthrough)={tests_wired}",
    }
    docs_ok = files["docs"].exists() and files["docs"].stat().st_size >= 900
    checks["docs_parity_playthrough"] = {
        "ok": bool(docs_ok),
        "detail": f"docs/parity_playthrough.md bytes="
                  f"{files['docs'].stat().st_size if files['docs'].exists() else 0} (min 900)",
    }
    report_ok = files["task_report"].exists() and files["task_report"].stat().st_size >= 900
    report_text = read_text(files["task_report"])
    report_headings = ("## Summary", "## Findings", "## Changes", "## Verification",
                       "## Handoff")
    missing_headings = [h for h in report_headings if h not in report_text]
    has_next_steps = "Next steps" in report_text
    report_unchecked = "- [ ]" in report_text
    checks["task_report"] = {
        "ok": bool(report_ok and not missing_headings and not report_unchecked
                   and has_next_steps),
        "detail": f"reports/tasks/p20.md bytes="
                  f"{files['task_report'].stat().st_size if files['task_report'].exists() else 0}; "
                  f"missing_headings={missing_headings}; next_steps={has_next_steps}; "
                  f"unchecked_boxes={report_unchecked}",
    }
    return checks, hashes


def static_code_audit(repo_root: Path):
    files = find_optional_files(repo_root)
    cmake_text = read_text(files["playthrough_cmake"])
    src_files = [files["playthrough_source"], files["playthrough_header"],
                 files["playthrough_main"]]
    src_text = "\n".join(read_text(p) for p in src_files)
    includes = sorted(set(re.findall(r'#include\s+"([^"]+)"', src_text)))
    cmake_no_comments = re.sub(r"#[^\n]*", "", cmake_text)
    missing_libs = [lib for lib in REQUIRED_LINK_LIBS
                    if not re.search(rf"\b{re.escape(lib)}\b", cmake_no_comments)]
    forbidden_hits = [lib for lib in FORBIDDEN_LINK_LIBS
                      if re.search(rf"\b{re.escape(lib)}\b", cmake_no_comments)]
    missing_includes = [inc for inc in REQUIRED_SOURCE_INCLUDES
                        if inc not in includes]
    eventscript_direct = bool(
        re.search(r"\bdg_event_runtime\b|\bdg_eventscript\b|\bdg_story\b", cmake_no_comments)
    )
    # fix12 F8/W1: dg_playthrough_core may link the recovered EventScript VM
    # transitively through dg_gameplay_session (whose CMake target links
    # dg_story + dg_event_runtime PUBLIC). Treat that as VM linkage instead of
    # reporting a false "eventscript_vm_not_linked" high gap.
    eventscript_transitive = False
    gameplay_cmake = repo_root / "src" / "gameplay" / "CMakeLists.txt"
    if (not eventscript_direct
            and re.search(r"\bdg_gameplay_session\b", cmake_no_comments)
            and gameplay_cmake.is_file()):
        gameplay_no_comments = re.sub(r"#[^\n]*", "", read_text(gameplay_cmake))
        if "dg_gameplay_session" in gameplay_no_comments and all(
            re.search(rf"\b{lib}\b", gameplay_no_comments)
            for lib in ("dg_story", "dg_event_runtime")
        ):
            eventscript_transitive = True
    eventscript_linked = eventscript_direct or eventscript_transitive
    eventscript_linkage = ("direct" if eventscript_direct else
                           "transitive:dg_gameplay_session" if eventscript_transitive else "none")
    eventscript_includes = [inc for inc in includes if "event" in inc.lower() or "story" in inc.lower()]
    suspicious = []
    for path in src_files:
        text = read_text(path)
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in SUSPICIOUS_CODE_PATTERNS:
                if re.search(pattern, line, re.IGNORECASE):
                    suspicious.append({
                        "file": str(path.relative_to(repo_root)).replace("\\", "/"),
                        "line": lineno,
                        "label": label,
                        "text": line.strip()[:160],
                    })
    return {
        "cmake_links": {
            "required": list(REQUIRED_LINK_LIBS),
            "missing": missing_libs,
            "forbidden_present": forbidden_hits,
            "ok": not missing_libs and not forbidden_hits,
        },
        "includes": {
            "required": list(REQUIRED_SOURCE_INCLUDES),
            "missing": missing_includes,
            "all": includes,
            "ok": not missing_includes,
        },
        "eventscript": {
            "linked": eventscript_linked,
            "linkage": eventscript_linkage,
            "includes": eventscript_includes,
            "note": "EventScript/event_runtime VM linkage is required by the p20 brief "
                    "'using recovered EventScript/gameplay/UI/save/input/AV cue logic'; "
                    "a direct link or a transitive PUBLIC link through "
                    "dg_gameplay_session counts, and absence is reported as a gap "
                    "unless explicitly documented.",
        },
        "suspicious_code_markers": suspicious,
    }


def resolve_audio_cues(repo_root: Path, audio_records):
    files = find_optional_files(repo_root)
    asset_ids = set()
    cue_ids = set()
    if files["audio_manifest"].exists():
        try:
            manifest = json.loads(read_text(files["audio_manifest"]))
            asset_ids = set((manifest.get("assets") or {}).keys())
            cue_ids = set((manifest.get("cues") or {}).keys())
        except (ValueError, OSError):
            pass
    table_text = read_text(files["av_cue_table"]) if files["av_cue_table"].exists() else ""
    table_strings = set()
    if table_text:
        table_strings = set(re.findall(r'"([^"\\]+)"', table_text))
    rows = []
    unresolved_manifest = []
    unresolved_table = []
    for rec in audio_records:
        cue = rec.get("cue", "")
        in_assets = cue in asset_ids
        in_cues = cue in cue_ids
        in_table = cue in table_strings if table_text else None
        rows.append({
            "tick": rec.get("tick"),
            "action": rec.get("action"),
            "cue": cue,
            "channel": rec.get("channel"),
            "loop": rec.get("loop"),
            "in_manifest_assets": in_assets,
            "in_manifest_cues": in_cues,
            "in_av_cue_table": in_table,
        })
        if not (in_assets or in_cues):
            unresolved_manifest.append(cue)
        if table_text and not in_table:
            unresolved_table.append(cue)
    actions_valid = all(r.get("action") in AUDIO_ACTIONS for r in audio_records)
    channels = sorted({r.get("channel") for r in audio_records if r.get("channel")})
    return {
        "count": len(audio_records),
        "records": rows,
        "actions_valid": actions_valid,
        "channels": channels,
        "unresolved_in_manifest": sorted(set(unresolved_manifest)),
        "unresolved_in_av_cue_table": sorted(set(unresolved_table)),
        "av_cue_table_present": files["av_cue_table"].exists(),
        "audio_manifest_present": files["audio_manifest"].exists(),
    }


def _norm_audio_entry(entry):
    out = {
        "action": entry.get("action"),
        "cue": entry.get("cue"),
        "channel": entry.get("channel"),
    }
    if "volume" in entry and entry.get("volume") is not None:
        v = entry["volume"]
        out["volume"] = int(v) if isinstance(v, float) and v.is_integer() else v
    if "loop" in entry and entry.get("loop") is not None:
        out["loop"] = bool(entry["loop"])
    return out


def av_cue_table_audit(repo_root: Path, records):
    """Regenerate the p20 AV cue table from p13 recovery and verify that the
    trace audio records equal the projection for the scripts dispatched in the
    trace (no extra, missing or altered cue records)."""
    files = find_optional_files(repo_root)
    result = {
        "table_present": files["av_cue_table"].exists(),
        "generator_present": files["av_cue_generator"].exists(),
        "regenerates": None,
        "regenerated_sha256": None,
        "table_sha256": sha256_file(files["av_cue_table"]) if files["av_cue_table"].exists() else None,
        "manifest_sha256_matches": None,
        "projection_matches_table": None,
        "expected_audio_records": 0,
        "actual_audio_records": 0,
        "mismatches": [],
        "dispatched_scripts_with_cues": [],
        "counts": None,
    }
    if not files["av_cue_table"].exists():
        return result
    try:
        table = json.loads(read_text(files["av_cue_table"]))
    except ValueError as exc:
        result["parse_error"] = str(exc)
        return result
    result["counts"] = table.get("counts")
    manifest_sha = table.get("source", {}).get("cue_manifest_sha256")
    if files["audio_manifest"].exists():
        result["manifest_sha256_matches"] = (
            manifest_sha == sha256_file(files["audio_manifest"])
        )
    if files["av_cue_generator"].exists():
        rc, out, err = run(
            [sys.executable, files["av_cue_generator"], "--check",
             "--repo", repo_root, "--out", "analysis/parity/p20_av_cue_table.json"],
            repo_root, 120,
        )
        match = re.search(r"sha256=([0-9a-f]{64}) bytes=(\d+)", out)
        result["regenerates"] = rc == 0
        result["regenerated_sha256"] = match.group(1) if match else None
        result["regenerated_bytes"] = int(match.group(2)) if match else None
        if rc != 0:
            result["regenerate_error"] = (out + err).strip()[-300:]
    scripts = table.get("scripts") or {}
    expected = []
    dispatched = []
    for rec in records:
        if rec.get("type") == "event" and rec.get("name") == "script":
            detail = str(rec.get("detail") or "")
            script = detail.split()[0] if detail else ""
            entries = scripts.get(script) or []
            if entries:
                dispatched.append(script)
                for entry in entries:
                    expected.append({"tick": rec.get("tick"), "script": script,
                                     **_norm_audio_entry(entry)})
    actual = []
    for rec in records:
        if rec.get("type") == "audio":
            actual.append({"tick": rec.get("tick"), **_norm_audio_entry(rec)})
    result["expected_audio_records"] = len(expected)
    result["actual_audio_records"] = len(actual)
    result["dispatched_scripts_with_cues"] = sorted(set(dispatched))
    if len(expected) != len(actual):
        result["mismatches"].append(
            f"record count mismatch: expected {len(expected)} actual {len(actual)}")
    for i in range(max(len(expected), len(actual))):
        e = expected[i] if i < len(expected) else None
        a = actual[i] if i < len(actual) else None
        e_cmp = {k: v for k, v in e.items() if k != "script"} if e is not None else None
        if e_cmp != a:
            result["mismatches"].append({"index": i, "expected": e, "actual": a})
            if len(result["mismatches"]) >= 10:
                break
    result["projection_matches_table"] = (
        not result["mismatches"] and len(expected) == len(actual)
    )
    return result


def p86_scoring_audit(repo_root: Path, trace_audit, records):
    """Check whether the candidate's result stage is p86-conformant.

    origin/agent-5/p86 @3249452b removed the synthetic U08 victory coin hook
    (host policy 100 coins) and moved scoring_ui to the recovered p07 U08
    defaults: level-1 status rows = 4. With fix12 P03-C overkill wiring the
    recovered p07 U08 CalcVictoryCoinReward sees the real turn-4 round state
    (Fam 118/6 => excess 112 >= margin 10, alcohol score 120, rule 1 x2) and
    emits victory_coin base=800 coins=1600 resolved=true unresolved='' for the
    r15 scenario (pre-fix zero-context was base=0 coins=0). A candidate based on
    an older gameplay/scoring_ui snapshot still emits base=100/coins=200 with
    unresolved=U08 and status_rows>=6 (pre-p86 synthetic adapters).
    """
    session_path = repo_root / "src" / "gameplay" / "main_game_session.cpp"
    session_text = read_text(session_path)
    synthetic_hook = bool(
        re.search(r"victory_coin_reward\s*=\s*\[[^\]]*\]\s*(?:->\s*std::optional<int>\s*)?\{\s*return\s+100\s*;",
                  session_text, re.DOTALL)
    ) or ("Host policy for U08" in session_text)
    test_ui_text = read_text(repo_root / "tests" / "scoring_ui" / "test_scoring_ui.cpp")
    old_rows_pin = "status_rows >= 6" in test_ui_text
    victory_rows = []
    for rec in records:
        if rec.get("type") == "event" and rec.get("name") == "victory_coin":
            detail = str(rec.get("detail") or "")
            base = re.search(r"base=(-?\d+)", detail)
            coins = re.search(r"coins=(-?\d+)", detail)
            resolved = re.search(r"resolved=(\w+)", detail)
            unresolved = re.search(r"unresolved=(\S*)", detail)
            victory_rows.append({
                "tick": rec.get("tick"),
                "detail": detail,
                "base": int(base.group(1)) if base else None,
                "coins": int(coins.group(1)) if coins else None,
                "resolved": resolved.group(1) if resolved else None,
                "unresolved": unresolved.group(1) if unresolved else None,
            })
    counters = trace_audit["summary"].get("counters") or {}
    status_rows = counters.get("result_status_rows")
    trace_pre_p86 = any(
        (v.get("unresolved") == "U08") or (v.get("base") == 100)
        for v in victory_rows
    )
    ok = (not synthetic_hook) and (not old_rows_pin) and (not trace_pre_p86) \
        and status_rows == 4
    return {
        "ok": ok,
        "synthetic_u08_coin_hook_present": synthetic_hook,
        "old_status_rows_pin_present": old_rows_pin,
        "trace_victory_coin": victory_rows,
        "trace_result_status_rows": status_rows,
        "expected_post_p86": {
            "synthetic_hook": False,
            "status_rows": 4,
            "victory_coin": "base=800 coins=1600 resolved=true unresolved=",
            "reference": "origin/agent-5/p86 @3249452b (p07 U08 recovered default) + fix12 P03-C overkill wiring (Fam excess 112, alcohol score 120, rule 1 x2)",
        },
    }


def audit_trace(repo_root: Path, raw: bytes, text: str, records):
    files = find_optional_files(repo_root)
    errors = check_canonical(text, records)
    by_type = {}
    for rec in records:
        t = rec.get("type", "<none>")
        by_type[t] = by_type.get(t, 0) + 1

    # p14 schema validation via in-tree schema module.
    schema_errors = []
    schema_sha = None
    schema_ok = False
    try:
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from tools.parity import schema as parity_schema  # type: ignore
        schema_errors = parity_schema.validate_trace(records)
        schema_sha = parity_schema.trace_sha256(records)
        schema_ok = not schema_errors
    except Exception as exc:  # pragma: no cover - defensive
        schema_errors = [f"schema import/validate failed: {exc!r}"]

    header = records[0] if records and records[0].get("type") == "header" else {}
    summary = records[-1] if records and records[-1].get("type") == "summary" else {}
    header_screens = list(header.get("screens") or [])
    states = [r for r in records if r.get("type") == "state"]
    state_screens = sorted({r.get("screen") for r in states if r.get("screen")})
    header_screen_set = set(header_screens)
    state_screen_set = set(state_screens)
    screen_coverage = {
        s: {"header": s in header_screen_set, "state": s in state_screen_set}
        for s in REQUIRED_STATE_SCREENS
    }

    ticks = [r.get("tick") for r in records[1:] if isinstance(r.get("tick"), (int, float))]
    monotonic = all(ticks[i] <= ticks[i + 1] for i in range(len(ticks) - 1))

    def screen_at(tick):
        current = None
        for r in states:
            if r.get("tick", 0) <= tick:
                if r.get("phase") == "pop":
                    current = r.get("from", current)
                else:
                    current = r.get("screen", current)
            else:
                break
        return current

    input_records = [r for r in records if r.get("type") == "input"]
    inputs_by_screen = {}
    for r in input_records:
        scr = screen_at(r.get("tick", 0)) or "<none>"
        inputs_by_screen[scr] = inputs_by_screen.get(scr, 0) + 1
    menu_tick = min((r.get("tick", 0) for r in states if r.get("screen") == "menu"),
                    default=None)
    post_menu_inputs = [r for r in input_records
                        if menu_tick is not None and r.get("tick", 0) >= menu_tick]
    prefix_inputs = [r for r in input_records
                     if menu_tick is None or r.get("tick", 0) < menu_tick]

    audio_records = [r for r in records if r.get("type") == "audio"]
    video_records = [r for r in records if r.get("type") == "video"]
    video_inventory_text = read_text(files["video_inventory"]) if files["video_inventory"].exists() else ""
    video_rows = []
    for r in video_records:
        asset = r.get("asset", "")
        video_rows.append({
            "tick": r.get("tick"),
            "action": r.get("action"),
            "asset": asset,
            "in_inventory": bool(asset and asset in video_inventory_text),
        })

    save_records = [r for r in records if r.get("type") == "save"]
    saves_by_slot = {}
    loads_by_slot = {}
    for r in save_records:
        if r.get("result") != "ok":
            continue
        slot = r.get("slot")
        action = r.get("action")
        if action == "save":
            saves_by_slot.setdefault(slot, []).append(r)
        elif action == "load":
            loads_by_slot.setdefault(slot, []).append(r)
    digest_pairs = []
    for slot, saves in sorted(saves_by_slot.items()):
        loads = loads_by_slot.get(slot, [])
        slot_saves = [s for s in saves if s.get("sha256") and isinstance(s.get("size"), int)]
        slot_loads = [l for l in loads if l.get("sha256") and isinstance(l.get("size"), int)]
        if not slot_saves and not slot_loads:
            continue
        matched = False
        for s in slot_saves:
            for l in slot_loads:
                if (l.get("sha256") == s.get("sha256") and l.get("size") == s.get("size")
                        and l.get("tick", 0) >= s.get("tick", 0)):
                    matched = True
        digest_pairs.append({
            "slot": slot,
            "saves": [{"tick": s.get("tick"), "sha256": s.get("sha256"),
                       "size": s.get("size")} for s in slot_saves],
            "loads": [{"tick": l.get("tick"), "sha256": l.get("sha256"),
                       "size": l.get("size")} for l in slot_loads],
            "matched": matched,
        })

    # State transition timeline after the harness prefix.
    replace_states = [r for r in states
                      if r.get("phase") == "replace" and menu_tick is not None
                      and r.get("tick", 0) >= menu_tick]
    stage_replace = [{"tick": r.get("tick"), "screen": r.get("screen"),
                      "raw": r.get("raw"), "from": r.get("from")} for r in replace_states]

    event_names = {}
    for r in records:
        if r.get("type") == "event":
            name = r.get("name", "")
            event_names[name] = event_names.get(name, 0) + 1
    growth_events = [r for r in records
                     if r.get("type") == "event" and r.get("name") == "growth_transition"]
    session_xp_events = [r for r in records
                         if r.get("type") == "event"
                         and re.search(r"xp|level", str(r.get("name", "")), re.IGNORECASE)]
    score_records = [r for r in records if r.get("type") == "score"]
    audio_audit = resolve_audio_cues(repo_root, audio_records)

    # Save file digests produced in the run directory are attached by the caller.
    analysis = {
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "records": len(records),
        "schema_sha256": schema_sha,
        "canonical_errors": errors,
        "p14_schema_ok": schema_ok,
        "p14_schema_errors": schema_errors[:20],
        "header": {
            "schema": header.get("schema"),
            "scenario": header.get("scenario"),
            "source": header.get("source"),
            "tick_rate": header.get("tick_rate"),
            "screens": header_screens,
            "has_provenance": bool(header.get("provenance")),
        },
        "summary": {
            "result": summary.get("result"),
            "final_screen": summary.get("final_screen"),
            "tick": summary.get("tick"),
            "counters": summary.get("counters"),
        },
        "records_by_type": dict(sorted(by_type.items())),
        "monotonic_ticks": monotonic,
        "first_tick": ticks[0] if ticks else None,
        "last_tick": ticks[-1] if ticks else None,
        "state_screens": state_screens,
        "screen_coverage": screen_coverage,
        "cues": {t: by_type.get(t, 0) for t in REQUIRED_CUE_TYPES},
        "inputs": {
            "total": len(input_records),
            "by_screen": dict(sorted(inputs_by_screen.items())),
            "prefix_before_menu": len(prefix_inputs),
            "post_menu": len(post_menu_inputs),
            "menu_first_tick": menu_tick,
        },
        "audio_audit": audio_audit,
        "video": video_rows,
        "save": {
            "records": save_records,
            "digest_pairs": digest_pairs,
        },
        "stage_replace_states": stage_replace,
        "growth_events": growth_events,
        "session_xp_events": len(session_xp_events),
        "score_records": score_records,
        "top_event_names": sorted(event_names.items(), key=lambda kv: (-kv[1], kv[0]))[:12],
    }
    return analysis


def collect_run_files(run_dir: Path):
    files = {}
    for p in sorted(run_dir.rglob("*")):
        if p.is_file():
            rel = str(p.relative_to(run_dir)).replace("\\", "/")
            if rel.startswith("boot_harness/"):
                continue
            files[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return files


def is_gitignored_snapshot(repo_root: Path, rel: str) -> bool:
    return False


def keyword_audit(repo_root: Path):
    files = find_optional_files(repo_root)
    docs_text = re.sub(r"[*`]", "", read_text(files["docs"])).lower()
    expected = {
        "not_original_capture": ["not an original", "not a capture", "reference port trace"],
        "determinism": ["deterministic", "byte-identical", "identical"],
        "audio_cues": ["audio", "cue"],
        "save_schema": ["dgrs", "clean-room", "not byte-compatible", "byte-compatible"],
        "event_script": ["eventscript", "event script", "event_runtime"],
        "screens": ["boot", "title", "menu", "bar_round", "search", "result", "pause",
                    "settings", "save", "load"],
        "tick_bases": ["tick", "2550", "2570", "composition", "compos"],
        "growth_result": ["growth", "result", "xp"],
        "limitations": ["limitation", "gap", "blocker", "not modelled",
                        "not modeled", "not simulated", "pending"],
    }
    hits = {}
    for key, words in expected.items():
        found = [w for w in words if w in docs_text]
        hits[key] = {"found": found, "missing": [w for w in words if w not in found]}
    return {"docs_bytes": files["docs"].stat().st_size if files["docs"].exists() else 0,
            "keywords": hits}


def golden_manifest_audit(repo_root: Path):
    files = find_optional_files(repo_root)
    if not files["golden_manifest"].exists():
        return {"present": False}
    try:
        manifest = json.loads(read_text(files["golden_manifest"]))
    except ValueError:
        return {"present": True, "parse_error": True}
    entries = manifest.get("entries") or manifest.get("goldens") or []
    if isinstance(entries, dict):
        entries = list(entries.values())
    originals = []
    for e in entries:
        if not isinstance(e, dict):
            continue
        if e.get("source") == "original":
            originals.append({
                "id": e.get("id"),
                "gate": e.get("gate"),
                "gate_reason_present": bool(e.get("gate_reason")),
                "records": e.get("records"),
            })
    return {
        "present": True,
        "manifest_sha256": sha256_file(files["golden_manifest"]),
        "entries_total": len(entries),
        "original_entries": originals,
        "original_gated": sum(1 for o in originals if o.get("gate")),
    }


def save_format_audit(run_dir: Path) -> dict:
    save_root = run_dir / "save_state"
    paths = {
        "GameData": save_root / "GameData.sav",
        "SystemData": save_root / "SystemData.sav",
        "settings": save_root / "GameUserSettings.ini",
    }
    info = {}
    for slot, path in paths.items():
        entry = {"path": str(path.relative_to(run_dir)).replace("\\", "/") if path.is_file() else str(path.name),
                 "present": path.is_file()}
        if path.is_file():
            raw = path.read_bytes()
            entry["bytes"] = len(raw)
            entry["magic"] = raw[:4].decode("latin-1")
            entry["magic_hex"] = raw[:4].hex()
            if slot == "settings":
                entry["bcs_game_user_settings_section"] = (
                    b"[/Script/Bacchus.BCS_GameUserSettings]" in raw
                )
            else:
                entry["gvas_magic"] = raw[:4] == b"GVAS"
        info[slot] = entry
    recovered = (
        info["GameData"].get("gvas_magic") is True
        and info["SystemData"].get("gvas_magic") is True
        and info["settings"].get("bcs_game_user_settings_section") is True
    )
    return {
        "recovered_p73_gvas_ini": recovered,
        "files": info,
    }


def build_report(repo_root: Path, binary: Path, run_info, trace_path: Path, tmp_root: Path):
    files = find_optional_files(repo_root)
    deliverables, source_hashes = deliverable_checks(repo_root)
    static_audit = static_code_audit(repo_root)
    raw, text, records = load_jsonl(trace_path)
    trace_audit = audit_trace(repo_root, raw, text, records)
    av_audit = av_cue_table_audit(repo_root, records)
    p86_audit = p86_scoring_audit(repo_root, trace_audit, records)
    run_files = collect_run_files(run_info["run1_dir"])
    save_format = save_format_audit(run_info["run1_dir"])
    # Attach disk digest verification for payload save/load pairs.
    disk_by_sha = {v["sha256"]: (rel, v["bytes"]) for rel, v in run_files.items()
                   if rel not in ("trace.jsonl", "summary.json")}
    for pair in trace_audit["save"]["digest_pairs"]:
        for s in pair["saves"]:
            hit = disk_by_sha.get(s["sha256"])
            s["on_disk"] = bool(hit and hit[1] == s["size"])
            if hit:
                s["disk_rel"] = hit[0]

    docs_audit = keyword_audit(repo_root)
    golden_audit = golden_manifest_audit(repo_root)
    binary_sha = sha256_file(binary) if binary.exists() else None
    binary_bytes = binary.stat().st_size if binary.exists() else None

    coverage_ok = all(v["header"] and v["state"]
                      for v in trace_audit["screen_coverage"].values())
    cues_ok = all(trace_audit["cues"].get(t, 0) > 0 for t in REQUIRED_CUE_TYPES)
    audio_ok = (
        trace_audit["audio_audit"]["count"] > 0
        and trace_audit["audio_audit"]["actions_valid"]
        and not trace_audit["audio_audit"]["unresolved_in_manifest"]
        and (not trace_audit["audio_audit"]["av_cue_table_present"]
             or not trace_audit["audio_audit"]["unresolved_in_av_cue_table"])
    )
    video_ok = all(v["in_inventory"] for v in trace_audit["video"]) and bool(trace_audit["video"])
    payload_pairs = [p for p in trace_audit["save"]["digest_pairs"] if p["saves"] and p["loads"]]
    save_ok = bool(payload_pairs) and all(p["matched"] for p in payload_pairs) and all(
        s.get("on_disk") for p in payload_pairs for s in p["saves"]
    )
    ref_trace_sha = sha256_file(files["reference_trace"]) if files["reference_trace"].exists() else None
    golden_sha = None
    golden_error = None
    if files["trace_golden"].exists():
        try:
            golden_doc = json.loads(read_text(files["trace_golden"]))
            golden_sha = golden_doc.get("sha256") or golden_doc.get("trace_sha256")
        except ValueError as exc:
            golden_error = str(exc)
    reference_ok = bool(ref_trace_sha) and ref_trace_sha == trace_audit["sha256"] \
        and bool(golden_sha) and golden_sha == trace_audit["sha256"]

    hard = {
        "deliverables.runner_source": deliverables["runner_source"],
        "deliverables.cmake_wired": deliverables["cmake_wired"],
        "deliverables.docs_parity_playthrough": deliverables["docs_parity_playthrough"],
        "deliverables.task_report": deliverables["task_report"],
        "deliverables.reference_trace_and_golden": {
            "ok": reference_ok,
            "detail": f"reference_trace_sha={ref_trace_sha} trace_sha={trace_audit['sha256']} "
                      f"golden_sha={golden_sha} golden_error={golden_error}",
        },
        "run.binary_present": {"ok": bool(binary.exists()),
                               "detail": f"{binary.name} exists={binary.exists()}"},
        "run.deterministic": run_info["deterministic_check"],
        "trace.canonical": {"ok": not trace_audit["canonical_errors"],
                            "detail": f"errors={trace_audit['canonical_errors'][:3]}"},
        "trace.p14_schema_valid": {"ok": trace_audit["p14_schema_ok"],
                                   "detail": f"errors={len(trace_audit['p14_schema_errors'])}"},
        "trace.header_and_summary": {
            "ok": (trace_audit["header"]["schema"] == "dg-parity-trace-v1"
                   and trace_audit["header"]["source"] == "port"
                   and trace_audit["summary"]["result"] == "ok"
                   and trace_audit["monotonic_ticks"]),
            "detail": f"source={trace_audit['header']['source']} "
                      f"result={trace_audit['summary']['result']} "
                      f"monotonic={trace_audit['monotonic_ticks']}",
        },
        "trace.screen_coverage": {
            "ok": coverage_ok,
            "detail": f"header={trace_audit['header']['screens']} state={trace_audit['state_screens']}",
        },
        "trace.cue_types": {
            "ok": cues_ok,
            "detail": f"counts={trace_audit['cues']} missing="
                      f"{[t for t in REQUIRED_CUE_TYPES if trace_audit['cues'].get(t, 0) == 0]}",
        },
        "trace.audio_cues_resolve": {
            "ok": audio_ok,
            "detail": f"audio={trace_audit['audio_audit']['count']} "
                      f"unresolved_manifest={trace_audit['audio_audit']['unresolved_in_manifest']} "
                      f"unresolved_table={trace_audit['audio_audit']['unresolved_in_av_cue_table']}",
        },
        "trace.audio_projection_matches_table": {
            "ok": bool(av_audit["projection_matches_table"])
                  and bool(av_audit["manifest_sha256_matches"]),
            "detail": f"expected={av_audit['expected_audio_records']} "
                      f"actual={av_audit['actual_audio_records']} "
                      f"mismatches={av_audit['mismatches'][:3]} "
                      f"manifest_sha256_matches={av_audit['manifest_sha256_matches']}",
        },
        "trace.av_cue_table_regenerates": {
            "ok": bool(av_audit["regenerates"])
                  and av_audit["regenerated_sha256"] == av_audit["table_sha256"],
            "detail": f"regenerates={av_audit['regenerates']} "
                      f"table_sha256={av_audit['table_sha256']} "
                      f"regenerated_sha256={av_audit['regenerated_sha256']}",
        },
        "trace.video_assets_resolve": {
            "ok": video_ok,
            "detail": f"videos={trace_audit['video']}",
        },
        "trace.save_load_digest_pairs": {
            "ok": save_ok,
            "detail": f"pairs={payload_pairs}",
        },
        "recovered.module_linkage": {
            "ok": static_audit["cmake_links"]["ok"] and static_audit["includes"]["ok"],
            "detail": f"missing_libs={static_audit['cmake_links']['missing']} "
                      f"forbidden={static_audit['cmake_links']['forbidden_present']} "
                      f"missing_includes={static_audit['includes']['missing']}",
        },
        "recovered.no_cleanroom_or_placeholder_code": {
            "ok": not static_audit["suspicious_code_markers"],
            "detail": f"markers={static_audit['suspicious_code_markers']}",
        },
        "recovered.p86_scoring_conformance": {
            "ok": p86_audit["ok"],
            "detail": f"synthetic_u08_coin_hook={p86_audit['synthetic_u08_coin_hook_present']} "
                      f"old_status_rows_pin={p86_audit['old_status_rows_pin_present']} "
                      f"status_rows={p86_audit['trace_result_status_rows']} "
                      f"victory_coin={[v['detail'] for v in p86_audit['trace_victory_coin']]} "
                      f"expected_post_p86={p86_audit['expected_post_p86']}",
        },
    }
    if run_info.get("skipped"):
        for key in ("run.binary_present", "run.deterministic"):
            hard.pop(key, None)

    gaps = []
    if not static_audit["eventscript"]["linked"]:
        gaps.append({
            "id": "eventscript_vm_not_linked",
            "severity": "high",
            "detail": "dg_playthrough_core does not link dg_event_runtime/dg_story "
                      "(EventScript VM). The p20 brief requires driving the flow using "
                      "recovered EventScript/gameplay/UI/save/input/AV cue logic; only "
                      "gameplay_session/search_runtime/ui/persistence are linked.",
        })
    if trace_audit["inputs"]["post_menu"] == 0:
        gaps.append({
            "id": "post_title_stages_have_no_input_records",
            "severity": "medium",
            "detail": f"all {trace_audit['inputs']['total']} input records belong to the "
                      f"boot_harness prefix (tick < {trace_audit['inputs']['menu_first_tick']}); "
                      "menu/bar_round/search/result/save/load stages are scripted module "
                      "calls with no input records and no interactive wiring.",
        })
    gaps.append({
        "id": "hand_authored_stage_transitions",
        "severity": "medium",
        "detail": f"{len(trace_audit['stage_replace_states'])} state 'replace' records "
                  f"from tick {trace_audit['inputs']['menu_first_tick']} onward are "
                  "emitted by the playthrough composition at fixed tick bases rather than "
                  "produced by one recovered state machine; stages run as independent "
                  "scenarios (menu=difficulty_select, bar_round=r15 seed scenario, "
                  "search=start_search_from_lose, result=bind_game_over xp0/level1).",
        "stage_replace_states": trace_audit["stage_replace_states"],
    })
    if trace_audit["growth_events"]:
        bind = next((e for e in trace_audit["growth_events"]
                     if isinstance(e.get("data"), dict) and "xp_granted" in e["data"]), {})
        g = bind.get("data", {})
        gaps.append({
            "id": "growth_transition_inputs",
            "severity": "low",
            "detail": f"result growth_transition bind event tick={bind.get('tick')} uses "
                      f"total_xp_before={g.get('total_xp_before')} xp_granted={g.get('xp_granted')} "
                      f"level={g.get('level_before')}->{g.get('level_after')} "
                      f"status_rows={g.get('status_rows')} bound={g.get('bound')} "
                      "(scenario inputs mirroring the r15 GameOver trace, where the loss round "
                      f"granted 0 xp; session xp/level events in trace={trace_audit['session_xp_events']}).",
            "all_growth_events": [
                {"tick": e.get("tick"), "detail": e.get("detail"), "data": e.get("data")}
                for e in trace_audit["growth_events"]
            ],
        })
    if save_format["recovered_p73_gvas_ini"]:
        gaps.append({
            "id": "save_format_p73_host_payload",
            "severity": "low",
            "detail": "save/load stage writes the recovered p73 serializers: "
                      "GVAS BCS_SaveGame (GameData.sav), GVAS BCS_SystemSaveGame "
                      "(SystemData.sav) and BCS_GameUserSettings INI "
                      "(GameUserSettings.ini); files are re-read from disk and parsed by "
                      "the recovered loaders. Payload values come from the host r15/r18 "
                      "scenario (LastSavedTime pinned 0), not a live original-game save capture.",
            "save_format": save_format,
            "run_files": {k: v for k, v in run_files.items()
                          if k not in ("trace.jsonl", "summary.json")},
        })
    else:
        gaps.append({
            "id": "save_format_not_recovered_gvas_ini",
            "severity": "medium",
            "detail": "save/load stage does not write the recovered p73 GVAS/INI "
                      "files (GameData.sav, SystemData.sav, GameUserSettings.ini); "
                      "see save_format evidence.",
            "save_format": save_format,
            "run_files": {k: v for k, v in run_files.items()
                          if k not in ("trace.jsonl", "summary.json")},
        })
    if not p86_audit["ok"]:
        gaps.append({
            "id": "pre_p86_scoring_adapters",
            "severity": "high",
            "detail": "result stage runs pre-p86 gameplay/scoring_ui adapters: "
                      "main_game_session.cpp still installs the synthetic U08 host coin hook "
                      "(return 100) and scoring_ui still expects status_rows>=6. The trace "
                      "records victory_coin base=100 coins=200 unresolved=U08 and "
                      "result_status_rows=6; post-p86 (origin/agent-5/p86 @3249452b, p07 U08 "
                      "recovered default) expects resolved=true unresolved='' and status_rows=4; "
                      "with fix12 P03-C overkill wiring the r15 turn-4 Fam bust yields "
                      "base=800 coins=1600. Merge origin/agent-5/p86 and fix12 P03-C before publishing.",
            "static": {
                "synthetic_u08_coin_hook_present": p86_audit["synthetic_u08_coin_hook_present"],
                "old_status_rows_pin_present": p86_audit["old_status_rows_pin_present"],
            },
            "trace_victory_coin": p86_audit["trace_victory_coin"],
            "trace_result_status_rows": p86_audit["trace_result_status_rows"],
            "expected_post_p86": p86_audit["expected_post_p86"],
        })
    if trace_audit["audio_audit"]["count"] > 0:
        gaps.append({
            "id": "audio_cue_semantics_scope",
            "severity": "medium",
            "detail": f"{trace_audit['audio_audit']['count']} audio records emitted from "
                      "recovered p13 unconditional direct PlaySE/PlayBGM commands of scripts "
                      "executed by the r15 scenario (see analysis/parity/p20_av_cue_table.json); "
                      "emitted at script dispatch tick, intra-script Wait timing not modelled; "
                      "boot/title/menu/search/result/save stages emit no audio records; "
                      f"dispatched scripts with cues={av_audit['dispatched_scripts_with_cues']}.",
            "channels": trace_audit["audio_audit"]["channels"],
            "dispatched_scripts_with_cues": av_audit["dispatched_scripts_with_cues"],
        })
    gaps.append({
        "id": "original_golden_gate_status",
        "severity": "medium",
        "detail": "original p02/p49 goldens in the p14 corpus are reference-only "
                  "(gate=false); no port trace is diff-gated against an original golden.",
        "manifest": golden_audit,
    })
    gaps.append({
        "id": "docs_honesty_keywords",
        "severity": "low",
        "detail": "expected limitation keywords in docs/parity_playthrough.md; "
                  "missing entries must be explicitly documented by the owner.",
        "keywords": {k: v["missing"] for k, v in docs_audit["keywords"].items() if v["missing"]},
    })
    if not trace_audit["audio_audit"]["av_cue_table_present"]:
        gaps.append({
            "id": "av_cue_table_absent",
            "severity": "low",
            "detail": "analysis/parity/p20_av_cue_table.json not present in candidate tree.",
        })

    verdict = "PASS" if all(c["ok"] for c in hard.values()) else "FAIL"
    report = {
        "schema": TOOL_SCHEMA,
        "tool": "tools/qa/p20_agent35_acceptance_audit.py",
        "verdict": verdict,
        "candidate": {
            "git": git_info(repo_root),
            "source_hashes": source_hashes,
            "binary": {"path": binary.name, "bytes": binary_bytes, "sha256": binary_sha},
            "docs_keywords": docs_audit,
            "golden_manifest": golden_audit,
        },
        "hard_checks": hard,
        "gaps": gaps,
        "runs": {
            "trace_paths": ["run1/trace.jsonl", "run2/trace.jsonl"],
            "deterministic": run_info.get("deterministic"),
            "run1_stdout": (run_info.get("run1_stdout") or "").replace(
                str(run_info.get("run1_dir")), "run1"),
            "run2_stdout": (run_info.get("run2_stdout") or "").replace(
                str(run_info.get("run2_dir")), "run2"),
            "run1_trace_sha256": run_info.get("run1_sha"),
            "run2_trace_sha256": run_info.get("run2_sha"),
            "run1_trace_bytes": run_info.get("run1_bytes"),
            "run2_trace_bytes": run_info.get("run2_bytes"),
            "output_files_run1": run_files,
        },
        "trace": trace_audit,
        "av_cue_table": av_audit,
        "save_format": save_format,
        "p86_scoring": p86_audit,
        "static": static_audit,
        "deliverables": deliverables,
    }
    return report


def run_candidate(repo_root: Path, binary: Path, work_dir: Path, seed: int):
    run1 = work_dir / "run1"
    run2 = work_dir / "run2"
    for d in (run1, run2):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    cmd1 = [binary, "--repo-root", repo_root, "--out", run1,
            "--trace", run1 / "trace.jsonl", "--summary", run1 / "summary.json",
            "--seed", str(seed)]
    cmd2 = [binary, "--repo-root", repo_root, "--out", run2,
            "--trace", run2 / "trace.jsonl", "--summary", run2 / "summary.json",
            "--seed", str(seed)]
    rc1, out1, err1 = run(cmd1, repo_root)
    rc2, out2, err2 = run(cmd2, repo_root)
    t1 = run1 / "trace.jsonl"
    t2 = run2 / "trace.jsonl"
    b1 = t1.read_bytes() if t1.exists() else b""
    b2 = t2.read_bytes() if t2.exists() else b""
    same = bool(b1) and b1 == b2 and rc1 == 0 and rc2 == 0
    info = {
        "run1_dir": run1,
        "run2_dir": run2,
        "run1_rc": rc1,
        "run2_rc": rc2,
        "run1_stdout": out1.strip(),
        "run2_stdout": out2.strip(),
        "run1_stderr": err1.strip()[:400],
        "run2_stderr": err2.strip()[:400],
        "run1_sha": sha256_bytes(b1) if b1 else None,
        "run2_sha": sha256_bytes(b2) if b2 else None,
        "run1_bytes": len(b1),
        "run2_bytes": len(b2),
        "deterministic": same,
        "deterministic_check": {
            "ok": same,
            "detail": f"rc1={rc1} rc2={rc2} bytes1={len(b1)} bytes2={len(b2)} "
                      f"sha1={sha256_bytes(b1) if b1 else None} same={b1 == b2}",
        },
    }
    return info, t1


def self_test():
    sample = [
        {"type": "header", "schema": "dg-parity-trace-v1", "source": "port",
         "screens": list(REQUIRED_STATE_SCREENS), "tick_rate": 60},
        {"type": "state", "tick": 0, "screen": "boot", "phase": "enter"},
        {"type": "state", "tick": 1, "screen": "save", "phase": "replace", "from": "result"},
        {"type": "summary", "tick": 1, "result": "ok", "final_screen": "save"},
    ]
    text = "".join(canonical_line(r) + "\n" for r in sample)
    errors = check_canonical(text, sample)
    assert errors == [], errors
    bad = text.replace('"tick":0', '"tick": 0', 1)
    if bad != text:
        assert check_canonical(bad, sample), "non-canonical spacing not detected"
    crlf = text.replace("\n", "\r\n")
    assert any("CR" in e for e in check_canonical(crlf, sample))
    assert canonical_line({"b": 1, "a": 2}) == '{"a":2,"b":1}'
    # Optional-files helper must handle a missing tree without throwing.
    files = find_optional_files(Path(tempfile.gettempdir()) / "__dg_missing_p20_tree__")
    assert not files["docs"].exists()
    print(json.dumps({"self_test": "PASS", "checks": 4}))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--trace", type=Path,
                        help="audit an existing trace instead of running the binary")
    parser.add_argument("--seed", type=int, default=20261229)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.repo_root is None:
        parser.error("--repo-root is required")
    repo_root = args.repo_root.resolve()
    if not repo_root.exists():
        print(f"error: repo root does not exist: {repo_root}", file=sys.stderr)
        return 1
    if args.trace is None and args.binary is None:
        parser.error("--binary is required unless --trace is given")

    tmp_root = None
    if args.work_dir:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        cleanup = False
    else:
        tmp_root = Path(tempfile.mkdtemp(prefix="p20_agent35_audit_"))
        work_dir = tmp_root
        cleanup = True

    try:
        if args.trace is not None:
            trace_path = args.trace.resolve()
            if args.binary is not None and args.binary.exists():
                binary = args.binary.resolve()
            else:
                binary = Path("dg_playthrough")
            run_info = {
                "run1_dir": trace_path.parent,
                "run2_dir": trace_path.parent,
                "deterministic": None,
                "deterministic_check": {"ok": True, "detail": "skipped (existing trace audited)"},
                "skipped": True,
            }
        else:
            binary = args.binary.resolve()
            run_info, trace_path = run_candidate(repo_root, binary, work_dir, args.seed)
        if not trace_path.exists():
            print(f"error: trace not produced: {trace_path}", file=sys.stderr)
            return 1
        report = build_report(repo_root, binary, run_info, trace_path, work_dir)
    finally:
        if cleanup and tmp_root is not None and tmp_root.exists():
            shutil.rmtree(tmp_root, ignore_errors=True)

    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
    if args.as_json:
        sys.stdout.write(text)
    else:
        print(f"verdict={report['verdict']} trace_sha256={report['trace']['sha256']} "
              f"bytes={report['trace']['bytes']} records={report['trace']['records']}")
        for name, c in sorted(report["hard_checks"].items()):
            print(f"  [{'PASS' if c['ok'] else 'FAIL'}] {name}: {c['detail'][:200]}")
        print(f"gaps={len(report['gaps'])}")
        for g in report["gaps"]:
            print(f"  - {g['id']} ({g['severity']}): {g['detail'][:200]}")
        if args.out:
            print(f"wrote {args.out}")
    return 0 if report["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
