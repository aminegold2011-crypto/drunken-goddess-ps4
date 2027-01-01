#!/usr/bin/env python3
"""fix12 result-script command-order audit (decoded original scripts vs port trace).

Compares the order (and occurrence counts) of result-flow commands emitted in a
port trace against the canonical decoded order from the original cooked event
scripts (``analysis/gameplay/event_scripts_decoded.json`` via
``tools/parity/fix12_script_command_spec.py``).

Original evidence (fix12_script_command_spec result_flow):
  * CS_EVENT_010_00: ShowOverkillBonus [exec 7 conditional FamOverkill],
    AddCoinBattleWin@8, HideCoinUI@20, HideOverkillBonus@21, HideCoinUI@41,
    ShowLevelUp@44, StartSearchMode@46.
  * CS_Battle_Win: ShowOverkillBonus [exec 25 conditional], AddCoinBattleWin@26,
    HideCoinUI@53, HideOverkillBonus@54, ShowLevelUp@60, StartSearchMode
    @66/@79/@92.
  * CS_Battle_Draw: AddCoinBattleWin@26, HideCoinUI@30, RestartMainGame@45.
  * CS_Battle_Lose: StartSearchMode@18.
  * CS_Battle_GameOver: AchieveEnding@5, ShowEnding@7, HideEnding@18.

Only result-flow command effects surfaced as ``script_command`` trace rows are
compared (AddCoinBattleWin, HideCoinUI, HideOverkillBonus, ShowOverkillBonus,
ShowLevelUp, StartSearchMode, RestartMainGame, AchieveEnding, ShowEnding,
HideEnding).  Wait/WaitNext barriers are not emitted as trace rows and are out
of scope.

Trace formats supported:
  * r15 ``dg_gameplay_session_trace`` text rows ``seq|tick|kind|state|detail``
  * p20 ``dg_playthrough`` JSONL event rows with ``name == "script_command"``

Rows interleaved inside a command block (e.g. ``victory_coin`` / ``add_coin``
recorded while applying AddCoinBattleWin) do not split the block; script
lifecycle, state transition, wait and search-mode rows do.

Target scripts whose decoded result_flow has commands but that emit zero
``script_command`` rows in a trace are reported under ``uncovered_targets``
(informational coverage gap, not counted as an order mismatch).

Usage:
  python tools/parity/fix12_result_command_order_audit.py --repo-root . \\
      --trace work/trace_full_round.txt [--trace work/p20_trace.jsonl] \\
      [--json-out work/fix12_result_command_order.json]

Exit codes: 0 all observed blocks match decoded order/counts; 1 mismatch;
2 usage/harness error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DECODED_REL = "analysis/gameplay/event_scripts_decoded.json"

# Result-flow command effects tracked by this audit.  Wait/WaitNext are
# barriers and are deliberately excluded.
AUDITED_EFFECTS = (
    "AddCoinBattleWin",
    "HideCoinUI",
    "HideOverkillBonus",
    "ShowOverkillBonus",
    "ShowLevelUp",
    "StartSearchMode",
    "RestartMainGame",
    "AchieveEnding",
    "ShowEnding",
    "HideEnding",
)
AUDITED_EFFECT_SET = set(AUDITED_EFFECTS)

# Effect emitted by each port script_command detail prefix.  Longest prefixes
# first so HideCoinUI does not shadow a longer name.
EMITTED_PREFIXES = tuple(
    sorted(((e, e) for e in AUDITED_EFFECTS), key=lambda p: -len(p[0]))
)

# Rows that end a script_command block even if more script_command rows follow
# in the same state.
BARRIER_KINDS = frozenset({
    "script", "script_select", "script_completed", "script_aborted",
    "script_failed", "transition", "enter", "exit", "wait", "action",
    "wait_delay", "send_event", "end_ability", "search_mode_start",
})

SCRIPT_ROW_KINDS = ("script", "script_completed", "script_aborted", "script_failed")
SCRIPT_NAME_RE = re.compile(r"^(CS_[A-Za-z0-9_]+)")


def _is_conditional_path(path: str) -> bool:
    """True when a spec result_flow path is inside a conditional branch."""
    return "." in path


def expected_orders(spec: dict) -> Dict[str, Any]:
    """Build expected audited command order per target script from the spec."""
    result: Dict[str, Any] = {}
    for name, script in spec.get("scripts", {}).items():
        effects = []
        for e in script.get("result_flow") or []:
            if e.get("effect") not in AUDITED_EFFECT_SET:
                continue
            path = e.get("path", "")
            effects.append({
                "effect": e["effect"],
                "export_index": e.get("export_index"),
                "exec_index": e.get("exec_index"),
                "path": path,
                "conditional": _is_conditional_path(path),
            })
        result[name] = {
            "short_name": name,
            "root_export_index": script.get("root_export_index"),
            "exec_count": script.get("exec_count"),
            "effects": effects,
        }
    return result


def normalize_detail(detail: str) -> Optional[str]:
    d = detail.strip()
    for prefix, effect in EMITTED_PREFIXES:
        if d == prefix or d.startswith(prefix + " ") or d.startswith(prefix + "("):
            return effect
    return None


def parse_plain_trace(text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in text.splitlines():
        parts = line.split("|", 4)
        if len(parts) < 4 or not parts[0].isdigit():
            continue
        rows.append({
            "seq": int(parts[0]), "tick": int(parts[1]), "kind": parts[2],
            "state": parts[3], "detail": parts[4] if len(parts) > 4 else "",
        })
    return rows


def parse_jsonl_trace(text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if obj.get("type") != "event":
            continue
        data = obj.get("data") or {}
        rows.append({
            "seq": data.get("seq"), "tick": obj.get("tick"),
            "kind": obj.get("name"), "state": data.get("state"),
            "detail": obj.get("detail") or "",
        })
    return rows


def find_script_context(rows: List[Dict[str, Any]], start: int,
                        end: int) -> Tuple[Optional[str], Optional[int], str]:
    """Return (script_short_name, completion_index, ordering_label)."""
    state = rows[start]["state"]

    def match(idx: int) -> Optional[Tuple[str, str]]:
        r = rows[idx]
        if r.get("state") != state or r.get("kind") not in SCRIPT_ROW_KINDS:
            return None
        m = SCRIPT_NAME_RE.match(str(r.get("detail") or "").strip())
        if not m:
            return None
        return m.group(1), r["kind"]

    before: Optional[Tuple[int, str, str]] = None
    for idx in range(start - 1, max(-1, start - 16), -1):
        hit = match(idx)
        if hit is not None:
            before = (idx, hit[0], hit[1])
            break
    after: Optional[Tuple[int, str, str]] = None
    for idx in range(end + 1, min(len(rows), end + 13)):
        hit = match(idx)
        if hit is not None:
            after = (idx, hit[0], hit[1])
            break
    if before is not None and before[2] in ("script_completed", "script_aborted", "script_failed"):
        return before[1], before[0], "completion_before_commands"
    if after is not None and after[2] in ("script_completed", "script_aborted", "script_failed"):
        return after[1], after[0], "commands_before_completion"
    if before is not None:
        return before[1], None, "script_row_before_commands"
    if after is not None:
        return after[1], None, "script_row_after_commands"
    return None, None, "no_script_context"


def trace_blocks(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    i = 0
    while i < len(rows):
        r = rows[i]
        if r.get("kind") != "script_command":
            i += 1
            continue
        state = r.get("state")
        emitted: List[Dict[str, Any]] = []
        j = i
        last_cmd = i
        while j < len(rows):
            row = rows[j]
            if row.get("kind") == "script_command":
                if row.get("state") != state:
                    break
                detail = str(row.get("detail") or "")
                emitted.append({
                    "seq": row.get("seq"),
                    "tick": row.get("tick"),
                    "detail": detail,
                    "effect": normalize_detail(detail),
                })
                last_cmd = j
                j += 1
                continue
            if row.get("state") != state or row.get("kind") in BARRIER_KINDS:
                break
            # Non-barrier effect row (victory_coin/add_coin/...): keep scanning
            # for more script_command rows of the same block.
            j += 1
        script, completion_idx, ordering = find_script_context(rows, i, last_cmd)
        blocks.append({
            "state": state,
            "start_index": i,
            "end_index": last_cmd,
            "first_seq": rows[i].get("seq"),
            "last_seq": rows[last_cmd].get("seq"),
            "script": script,
            "completion_seq": rows[completion_idx].get("seq") if completion_idx is not None else None,
            "completion_ordering": ordering,
            "emitted": emitted,
        })
        i = last_cmd + 1
    return blocks


def compare_block(block: Dict[str, Any], expected: Dict[str, Any]) -> Dict[str, Any]:
    script = block.get("script")
    findings: List[Dict[str, Any]] = []
    exp_info = expected.get(script) if script else None
    if exp_info is None:
        return {
            "script": script,
            "state": block["state"],
            "seq_range": [block["first_seq"], block["last_seq"]],
            "completion_seq": block["completion_seq"],
            "completion_ordering": block["completion_ordering"],
            "status": "UNKNOWN_SCRIPT",
            "expected_order": [],
            "observed_order": [e["effect"] for e in block["emitted"]],
            "unmapped_details": [e["detail"] for e in block["emitted"] if e["effect"] is None],
            "mismatches": [{
                "kind": "no_decoded_entry",
                "detail": f"script {script!r} not in decoded target inventory",
            }],
        }
    full_expected = exp_info["effects"]
    observed = [e["effect"] for e in block["emitted"]]
    observed_known = [e for e in observed if e is not None]
    observed_set = set(observed_known)

    # Drop absent conditional decoded effects (e.g. ShowOverkillBonus when the
    # FamOverkill If evaluates false) so they remain optional.  Non-conditional
    # effects are always required with their exact decoded count.
    expected_seq = [
        e for e in full_expected
        if e["conditional"] is False or e["effect"] in observed_set
    ]
    exp_names = [e["effect"] for e in expected_seq]

    unmatched = [e["detail"] for e in block["emitted"] if e["effect"] is None]
    if unmatched:
        findings.append({"kind": "unmapped_command", "details": unmatched})

    if exp_names != observed_known:
        max_len = max(len(exp_names), len(observed_known))
        for idx in range(max_len):
            e_name = exp_names[idx] if idx < len(exp_names) else None
            a_name = observed_known[idx] if idx < len(observed_known) else None
            if e_name != a_name:
                findings.append({
                    "kind": "order_mismatch",
                    "position": idx,
                    "expected": e_name,
                    "actual": a_name,
                })
    for effect in sorted(set(exp_names) | observed_set):
        ecount = exp_names.count(effect)
        acount = observed_known.count(effect)
        if ecount != acount:
            findings.append({
                "kind": "count_mismatch",
                "effect": effect,
                "expected_count": ecount,
                "actual_count": acount,
            })
    return {
        "script": script,
        "state": block["state"],
        "seq_range": [block["first_seq"], block["last_seq"]],
        "completion_seq": block["completion_seq"],
        "completion_ordering": block["completion_ordering"],
        "expected_order": [
            {
                "effect": e["effect"], "export_index": e["export_index"],
                "exec_index": e["exec_index"], "path": e["path"],
                "conditional": e["conditional"],
            }
            for e in expected_seq
        ],
        "observed_order": observed_known,
        "mismatches": findings,
        "status": "MATCH" if not findings else "MISMATCH",
    }


def audit_trace(path: Path, expected: Dict[str, Any]) -> Dict[str, Any]:
    raw = path.read_bytes()
    text = raw.decode("utf-8", "replace")
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    if first.startswith("{"):
        rows = parse_jsonl_trace(text)
        fmt = "p20_jsonl"
    else:
        rows = parse_plain_trace(text)
        fmt = "r15_plain"
    blocks = trace_blocks(rows)
    compared = [compare_block(b, expected) for b in blocks]
    seen = {c["script"] for c in compared if c.get("script")}
    uncovered = sorted(
        name for name, info in expected.items()
        if info["effects"] and name not in seen
    )
    return {
        "trace": str(path),
        "format": fmt,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "rows": len(rows),
        "blocks": compared,
        "mismatched_blocks": sum(1 for c in compared if c["status"] != "MATCH"),
        "scripts_seen": sorted(seen),
        "uncovered_targets": uncovered,
    }


def _load_spec(repo: Path, spec_json: Optional[Path]) -> dict:
    if spec_json is not None:
        return json.loads(spec_json.read_text(encoding="utf-8"))
    tool_dir = Path(__file__).resolve().parent
    if str(tool_dir) not in sys.path:
        sys.path.insert(0, str(tool_dir))
    import fix12_script_command_spec as specmod  # type: ignore
    return specmod.build_spec(repo, repo / DECODED_REL, None, True)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--trace", action="append", required=True,
                        help="trace file (r15 plain text or p20 JSONL); repeatable")
    parser.add_argument("--spec-json", default="",
                        help="prebuilt fix12_script_command_spec JSON (optional; built in-process otherwise)")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    decoded_path = repo / DECODED_REL
    if not decoded_path.is_file():
        print(f"ERROR: missing {decoded_path}", file=sys.stderr)
        return 2
    spec_json = Path(args.spec_json).resolve() if args.spec_json else None
    if spec_json is not None and not spec_json.is_file():
        print(f"ERROR: missing {spec_json}", file=sys.stderr)
        return 2
    try:
        spec = _load_spec(repo, spec_json)
    except Exception as exc:  # noqa: BLE001 - report harness failure clearly
        print(f"ERROR: could not build script spec: {exc}", file=sys.stderr)
        return 2
    expected = expected_orders(spec)
    if not expected:
        print("ERROR: empty expected command inventory", file=sys.stderr)
        return 2
    traces = [audit_trace(Path(t).resolve(), expected) for t in args.trace]

    mismatches: List[Dict[str, Any]] = []
    seen_scripts: Dict[str, int] = {}
    uncovered: Dict[str, List[str]] = {}
    for tr in traces:
        for b in tr["blocks"]:
            key = b["script"] or "<unknown>"
            seen_scripts[key] = seen_scripts.get(key, 0) + 1
            for m in b["mismatches"]:
                mismatches.append({
                    "trace": tr["trace"], "script": b["script"],
                    "seq_range": b["seq_range"], **m,
                })
        for name in tr["uncovered_targets"]:
            uncovered.setdefault(name, []).append(tr["trace"])

    result = {
        "schema": "fix12-result-command-order-audit/1",
        "decoded_source": {
            "path": DECODED_REL,
            "sha256": hashlib.sha256(decoded_path.read_bytes()).hexdigest(),
            "size": decoded_path.stat().st_size,
        },
        "spec_canonical_sha256": spec.get("spec_canonical_sha256"),
        "expected": expected,
        "traces": traces,
        "scripts_seen": seen_scripts,
        "uncovered_targets": uncovered,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "verdict": "PASS" if not mismatches and seen_scripts else "FAIL",
    }
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n",
                       encoding="utf-8")

    for name, info in expected.items():
        if info["effects"]:
            seq = " -> ".join(
                f"{e['effect']}@exec{e['exec_index']}"
                + (f"[{e['path']}]?" if e["conditional"] else "")
                for e in info["effects"])
            print(f"decoded {name}: {seq}")
    for tr in traces:
        print(f"trace {tr['trace']}: format={tr['format']} rows={tr['rows']} "
              f"blocks={len(tr['blocks'])} sha256={tr['sha256']}")
        for b in tr["blocks"]:
            print(f"  block seq={b['seq_range'][0]}..{b['seq_range'][1]} "
                  f"state={b['state']} script={b['script']} "
                  f"ordering={b['completion_ordering']} status={b['status']}")
            print(f"    expected: {' -> '.join(e['effect'] for e in b.get('expected_order', []))}")
            print(f"    observed: {' -> '.join(b.get('observed_order', []))}")
            for m in b["mismatches"]:
                print(f"    MISMATCH {json.dumps(m, sort_keys=True)}")
        if tr["uncovered_targets"]:
            print(f"  uncovered_targets (no script_command rows): {', '.join(tr['uncovered_targets'])}")
    print(f"verdict={result['verdict']} mismatches={len(mismatches)} "
          f"scripts_seen={seen_scripts}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
