#!/usr/bin/env python3
"""fix12 helper agent-46 round-3 integration audit (static, deterministic).

Audits a fix12 integration tree against the committed decoded EventScript
command spec (agent-49) and the helper findings reported in
reports/helpers/fix12-agent-46.md (round 3). No build is required: every gate
reads source files / the committed r15 trace / the committed decoded spec.

Gates
  G1 spec_hidecoin_ui_count          decoded CS_EVENT_010_00 HideCoinUI count == 2
                                     at exec 20 (export 35) + exec 41 (export 36)
  G2 scoring_hidecoin_ui_count       scoring.cpp plans hide_coin_ui_count = 2
                                     inside the CS_EVENT_010_00 branch
  G3 trace_hidecoin_ui_rows          committed r15 trace has 2 BustBartender
                                     script_command HideCoinUI rows
  G4 trace_script_effect_ordering    no result-script effect row recorded after
                                     script_completed (BustBartender/BustBoth)
  G5 trace_hash_self_consistent      footer hash == FNV-1a 64 over entry lines,
                                     ticks == max tick, sequence contiguous
  G6 ending_effects_suppressed_f7    CS_Battle_GameOver decoded effects are
                                     suppressed for Ending_02 (a11 F7 slice)
  G7 distinct_abort_routing_a28      BustBartender + BustBoth pass a distinct
                                     abort callback (a28 slice)
  G8 script_body_before_completed_a34 on_executed body hook present in
                                     SessionContext::run_script (a34 slice)
  G9 saved_progress_writeback_a9_a17 saved-progress writeback bridge present in
                                     search_runtime (a9/a17 slice)

Exit codes: 0 all gates PASS, 1 at least one gate FAIL, 2 input/usage error.

Run from the repo root:
  python -X utf8 tools/parity/fix12_agent46_integration_audit.py \
      --repo-root . --json-out reports/evidence/fix12/agent-46/integration_audit.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Sequence

SCHEMA = "dgps4.fix12.agent46.integration_audit/1"
DEFAULT_SPEC = Path("reports/evidence/fix12/agent-49/fix12_script_command_spec.json")
DEFAULT_TRACE = Path("analysis/gameplay/r15_full_round_trace.txt")
EFFECT_ACTIONS = {
    "script_command",
    "victory_coin",
    "add_coin",
    "search_mode_start",
    "restart_main_game",
    "start_game_phase",
}
RESULT_STATES = {"BustBartender", "BustBoth"}
KEY_COMMAND_NAMES = (
    "HideCoinUI",
    "TiltBoard",
    "RemoveAllGlasses",
    "Wait",
    "SetBGMVolume",
    "ShowOverkillBonus",
    "AddCoinBattleWin",
    "HideOverkillBonus",
    "ShowLevelUp",
    "StartSearchMode",
    "RestartMainGame",
    "AchieveEnding",
    "ShowEnding",
    "HideEnding",
    "FadeIn",
    "FadeOut",
    "Dialogue",
    "PlayFamAnim",
    "StopEffectImmediate",
    "If",
)
ENTRY_RE = re.compile(r"^(\d+)\|(\d+)\|([^|]*)\|([^|]*)(?:\|(.*))?$")


def fnv1a64(text: str) -> str:
    """FNV-1a 64-bit hex digest, identical to MainGameSession::hash_trace."""
    value = 14695981039346656037
    for byte in text.encode("utf-8"):
        value ^= byte
        value = (value * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{value:016x}"


def short_class(name: str) -> str:
    for prefix in ("BP_ChobiCommand_", "BCS_ChobiCommand_", "CBS_Command_", "BCS_ChobiCondition_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    if name.endswith("_C"):
        name = name[:-2]
    return name


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_trace(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    entries: list[dict[str, Any]] = []
    raw_entries: list[str] = []
    metadata: dict[str, str] = {}
    for lineno, line in enumerate(lines, 1):
        match = ENTRY_RE.match(line)
        if match:
            entries.append(
                {
                    "line": lineno,
                    "seq": int(match.group(1)),
                    "tick": int(match.group(2)),
                    "action": match.group(3),
                    "state": match.group(4),
                    "detail": match.group(5) or "",
                    "raw": line,
                }
            )
            raw_entries.append(line)
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            metadata[key.strip()] = value.strip()
    computed_hash = fnv1a64("\n".join(raw_entries)) if raw_entries else ""
    declared_hash = metadata.get("hash", "")
    declared_ticks = metadata.get("ticks", "")
    seqs = [entry["seq"] for entry in entries]
    expected_seq = list(range(1, len(entries) + 1))
    max_tick = max((entry["tick"] for entry in entries), default=0)
    return {
        "entries": entries,
        "metadata": metadata,
        "entry_count": len(entries),
        "declared_hash": declared_hash,
        "computed_hash": computed_hash,
        "hash_ok": bool(declared_hash) and declared_hash == computed_hash,
        "declared_ticks": declared_ticks,
        "max_tick": max_tick,
        "ticks_ok": declared_ticks == str(max_tick),
        "sequence_ok": seqs == expected_seq,
    }


def parse_spec(text: str) -> dict[str, Any]:
    data = json.loads(text)
    summary: dict[str, Any] = {}
    for script_id, script in data.get("scripts", {}).items():
        exec_order = script.get("exec_order", [])
        counts: dict[str, int] = {}
        non_comment = 0
        hidecoin_ui: list[dict[str, int]] = []
        for entry in exec_order:
            cls = entry.get("class", "")
            if "Comment" in cls:
                continue
            non_comment += 1
            name = short_class(cls)
            counts[name] = counts.get(name, 0) + 1
            if cls.endswith("BP_ChobiCommand_HideCoinUI_C"):
                hidecoin_ui.append(
                    {
                        "exec_index": int(entry.get("exec_index", -1)),
                        "export_index": int(entry.get("export_index", -1)),
                    }
                )
        summary[script_id] = {
            "exec_total": len(exec_order),
            "non_comment": non_comment,
            "key_counts": {k: counts[k] for k in KEY_COMMAND_NAMES if k in counts},
            "hide_coin_ui": hidecoin_ui,
        }
    return {"summary": summary, "canonical_sha256": data.get("spec_canonical_sha256", "")}


def check_spec(spec: dict[str, Any]) -> tuple[bool, str, str]:
    event = spec["summary"].get("CS_EVENT_010_00")
    if not event:
        return False, "CS_EVENT_010_00 present with 2 HideCoinUI", "script missing"
    hide = event["hide_coin_ui"]
    actual = ", ".join(
        f"exec{e['exec_index']}/export{e['export_index']}" for e in hide
    ) or "none"
    ok = [(e["exec_index"], e["export_index"]) for e in hide] == [(20, 35), (41, 36)]
    return ok, "2 HideCoinUI at exec20/export35 + exec41/export36", actual


def check_scoring(repo_root: Path, expected_count: int) -> tuple[bool, str, str]:
    path = repo_root / "src" / "gameplay" / "scoring.cpp"
    if not path.is_file():
        return False, str(expected_count), f"missing {path}"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for idx, line in enumerate(lines):
        if 'script_name == "CS_EVENT_010_00"' not in line:
            continue
        for follow in lines[idx:idx + 30]:
            match = re.search(r"out\.hide_coin_ui_count\s*=\s*(\d+)", follow)
            if match:
                actual = int(match.group(1))
                return actual == expected_count, str(expected_count), str(actual)
        return False, str(expected_count), "hide_coin_ui_count not assigned in branch"
    return False, str(expected_count), "CS_EVENT_010_00 branch not found"


def check_trace_hidecoin_ui(trace: dict[str, Any], expected_count: int) -> tuple[bool, str, str]:
    rows = [
        e for e in trace["entries"]
        if e["action"] == "script_command"
        and e["state"] == "BustBartender"
        and e["detail"] == "HideCoinUI"
    ]
    detail = ", ".join(f"line{e['line']}(seq{e['seq']})" for e in rows) or "none"
    return len(rows) == expected_count, str(expected_count), f"{len(rows)} [{detail}]"


def check_trace_ordering(trace: dict[str, Any]) -> tuple[bool, str, str]:
    entries = trace["entries"]
    violations: list[str] = []
    for idx, entry in enumerate(entries):
        if entry["action"] != "script_completed" or entry["state"] not in RESULT_STATES:
            continue
        cursor = idx + 1
        while cursor < len(entries):
            nxt = entries[cursor]
            if nxt["state"] != entry["state"] or nxt["action"] not in EFFECT_ACTIONS:
                break
            violations.append(
                f"seq{entry['seq']} script_completed before seq{nxt['seq']} "
                f"{nxt['action']} ({nxt['detail']})"
            )
            cursor += 1
    if not violations:
        return True, "0 effect rows after script_completed", "0"
    preview = "; ".join(violations[:4])
    if len(violations) > 4:
        preview += f"; ... (+{len(violations) - 4} more)"
    return False, "0 effect rows after script_completed", f"{len(violations)}: {preview}"


def check_trace_integrity(trace: dict[str, Any]) -> tuple[bool, str, str]:
    expected = "hash/ticks/sequence consistent"
    problems = []
    if not trace["hash_ok"]:
        problems.append(
            f"hash declared={trace['declared_hash']} computed={trace['computed_hash']}"
        )
    if not trace["ticks_ok"]:
        problems.append(f"ticks declared={trace['declared_ticks']} max={trace['max_tick']}")
    if not trace["sequence_ok"]:
        problems.append("sequence not contiguous 1..N")
    actual = "; ".join(problems) if problems else expected
    return not problems, expected, actual


def marker_gates(repo_root: Path) -> list[tuple[str, bool, str, str]]:
    session_cpp_path = repo_root / "src" / "gameplay" / "main_game_session.cpp"
    session_h_path = repo_root / "src" / "gameplay" / "main_game_session.h"
    search_h_path = repo_root / "src" / "gameplay" / "search_runtime.h"
    session_cpp = (
        session_cpp_path.read_text(encoding="utf-8", errors="replace")
        if session_cpp_path.is_file() else ""
    )
    session_h = (
        session_h_path.read_text(encoding="utf-8", errors="replace")
        if session_h_path.is_file() else ""
    )
    search_h = (
        search_h_path.read_text(encoding="utf-8", errors="replace")
        if search_h_path.is_file() else ""
    )

    gates: list[tuple[str, bool, str, str]] = []

    f7 = re.search(
        r"suppress_decoded_ending_script_effects\s*=\s*ending_id\s*!=\s*1",
        session_cpp,
    )
    gates.append(
        (
            "ending_effects_suppressed_f7",
            bool(f7),
            "suppress_decoded_ending_script_effects = ending_id != 1",
            "present" if f7 else "absent",
        )
    )

    abort_defs = len(re.findall(r"auto\s+on_script_aborted\s*=", session_cpp))
    abort_calls = len(re.findall(r"on_script_aborted\s*\)", session_cpp))
    gates.append(
        (
            "distinct_abort_routing_a28",
            abort_defs >= 2 and abort_calls >= 2,
            ">=2 on_script_aborted lambdas and >=2 run_script abort call sites",
            f"lambdas={abort_defs} calls={abort_calls}",
        )
    )

    header_hook = "on_executed" in session_h
    cpp_hook = bool(re.search(r"body\s*=\s*std::move\(on_executed\)", session_cpp))
    gates.append(
        (
            "script_body_before_completed_a34",
            header_hook and cpp_hook,
            "on_executed body hook in SessionContext (header+cpp)",
            f"header={'yes' if header_hook else 'no'} cpp={'yes' if cpp_hook else 'no'}",
        )
    )

    writeback = re.search(
        r"apply_round_progress_to_saved_profile|restore_saved_progress",
        search_h + "\n" + (
            (repo_root / "src" / "gameplay" / "search_runtime.cpp").read_text(
                encoding="utf-8", errors="replace"
            )
            if (repo_root / "src" / "gameplay" / "search_runtime.cpp").is_file()
            else ""
        ),
    )
    gates.append(
        (
            "saved_progress_writeback_a9_a17",
            bool(writeback),
            "apply_round_progress_to_saved_profile/restore_saved_progress in search_runtime",
            "present" if writeback else "absent",
        )
    )
    return gates


def run_audit(repo_root: Path, trace_path: Path, spec_path: Path) -> dict[str, Any]:
    spec_bytes = spec_path.read_bytes()
    trace_bytes = trace_path.read_bytes()
    spec = parse_spec(spec_bytes.decode("utf-8"))
    trace = parse_trace(trace_bytes.decode("utf-8", errors="replace"))

    checks: list[dict[str, Any]] = []

    def add(check_id: str, result: tuple[bool, str, str], detail: str = "") -> None:
        ok, expected, actual = result
        checks.append(
            {
                "id": check_id,
                "ok": bool(ok),
                "expected": expected,
                "actual": actual,
                "detail": detail,
            }
        )

    add("spec_hidecoin_ui_count", check_spec(spec), "agent-49 decoded command spec")
    expected_hide = len(spec["summary"].get("CS_EVENT_010_00", {}).get("hide_coin_ui", []))
    add("scoring_hidecoin_ui_count", check_scoring(repo_root, expected_hide),
        "scoring.cpp plan_battle_coin_flow")
    add("trace_hidecoin_ui_rows", check_trace_hidecoin_ui(trace, expected_hide),
        "committed r15 trace BustBartender HideCoinUI rows")
    add("trace_script_effect_ordering", check_trace_ordering(trace),
        "result-script effects must precede script_completed")
    add("trace_hash_self_consistent", check_trace_integrity(trace),
        "FNV-1a 64 over entry lines")
    for gate_id, ok, expected, actual in marker_gates(repo_root):
        add(gate_id, (ok, expected, actual))

    passed = sum(1 for c in checks if c["ok"])
    return {
        "schema": SCHEMA,
        "repo_root": str(repo_root),
        "r15_trace": {
            "path": str(trace_path),
            "bytes": len(trace_bytes),
            "sha256": sha256_bytes(trace_bytes),
            "entries": trace["entry_count"],
            "ticks": trace["metadata"].get("ticks", ""),
            "states": trace["metadata"].get("states", ""),
            "declared_hash": trace["declared_hash"],
            "computed_hash": trace["computed_hash"],
            "hash_ok": trace["hash_ok"],
            "ticks_ok": trace["ticks_ok"],
            "sequence_ok": trace["sequence_ok"],
        },
        "decoded_spec": {
            "path": str(spec_path),
            "bytes": len(spec_bytes),
            "sha256": sha256_bytes(spec_bytes),
            "canonical_sha256": spec["canonical_sha256"],
            "scripts": spec["summary"],
        },
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "verdict": "PASS" if passed == len(checks) else "FAIL",
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="fix12 agent-46 static integration audit (decoded spec + r15 trace + helper slice markers)"
    )
    parser.add_argument("--repo-root", default=".", help="tree to audit (default .)")
    parser.add_argument("--r15-trace", default="", help="override r15 trace path")
    parser.add_argument("--decoded-spec", default="", help="override decoded script spec path")
    parser.add_argument("--json-out", default="", help="write full JSON result")
    parser.add_argument("--quiet", action="store_true", help="only print verdict line")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    trace_path = Path(args.r15_trace) if args.r15_trace else repo_root / DEFAULT_TRACE
    spec_path = Path(args.decoded_spec) if args.decoded_spec else repo_root / DEFAULT_SPEC
    for label, path in (("r15 trace", trace_path), ("decoded spec", spec_path)):
        if not path.is_file():
            print(f"ERROR: {label} not found: {path}", file=sys.stderr)
            return 2

    result = run_audit(repo_root, trace_path, spec_path)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if not args.quiet:
        trace = result["r15_trace"]
        print(
            f"fix12-agent46-integration-audit-v1: verdict={result['verdict']} "
            f"repo={result['repo_root']}"
        )
        print(
            f"r15 trace: entries={trace['entries']} ticks={trace['ticks']} "
            f"declared_hash={trace['declared_hash']} computed_hash={trace['computed_hash']} "
            f"sha256={trace['sha256']}"
        )
        print(f"gates: {result['passed']}/{result['total']} passed")
        for check in result["checks"]:
            status = "PASS" if check["ok"] else "FAIL"
            print(
                f"  {status} {check['id']} expected={check['expected']} "
                f"actual={check['actual']}"
            )
    else:
        print(f"verdict={result['verdict']} gates={result['passed']}/{result['total']}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
