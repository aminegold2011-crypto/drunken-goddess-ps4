#!/usr/bin/env python3
"""fix12a helper (agent-19): independent decoded-vs-runtime result-script command audit.

Slice: board fix12a (F1/F2 coin flow & reward wiring). Independent helper
verification of the decoded result-script command ORDER/MULTIPLICITY executed
by the session against the original shipping assets, without importing or
reusing tools/parity/fix12_script_command_spec.py or scoring.cpp plan tables.

Inputs (read directly):
  * analysis/gameplay/event_scripts_decoded.json - decoded original UE exports
    (root Commands array, CBS_Command_If Conditions/ThenCommands/ElseCommands,
    case Commands). The oracle walks the decoded root Commands in order,
    expanding FamOverkill If branches for overkill=true/false, and collapses
    repeated result-command classes reached after a Switch whose cases are
    Jump branches (mutually exclusive labels select exactly one occurrence,
    e.g. CS_Battle_Win StartSearchMode exec 66/79/92).
  * a session trace (default analysis/gameplay/r15_full_round_trace.txt, or a
    freshly emitted `dg_gameplay_session_trace` output file). Rows are
    `seq|tick|action|state|detail` plus scenario=/ticks=/states=/hash= footers.

What it does:
  1. Derives the expected ordered result-command token list for
     CS_EVENT_010_00, CS_Battle_Win and CS_Battle_Draw from the decoded JSON
     (ShowOverkillBonus / AddCoinBattleWin / HideCoinUI / HideOverkillBonus /
     ShowLevelUp / StartSearchMode / RestartMainGame).
  2. Parses every result-script run in the trace (BustBartender CS_EVENT_010_00
     or CS_Battle_Win; BustBoth CS_Battle_Draw), extracts the ordered
     `script_command` rows until the script's transition row, and compares the
     observed token list with the decoded oracle (using the last `overkill`
     row before the script to select the FamOverkill branch when present).
  3. Reports script_completed-vs-command trace order as observational info
     (a34 slice) without gating on it, and checks decoded multiplicity
     (CS_EVENT_010_00 HideCoinUI x2 with HideOverkillBonus BETWEEN them).

Exit code 0 only when at least one result script was observed and every
observed run matches the decoded order. Deterministic JSON output, no
timestamps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

TARGET_SCRIPTS = ("CS_EVENT_010_00", "CS_Battle_Win", "CS_Battle_Draw")

# Decoded command class -> canonical result token.
RESULT_CLASS_TOKENS = {
    "BCS_ChobiCommand_ShowOverkillBonus": "ShowOverkillBonus",
    "BP_ChobiCommand_AddCoinBattleWin_C": "AddCoinBattleWin",
    "BP_ChobiCommand_HideCoinUI_C": "HideCoinUI",
    "BCS_ChobiCommand_HideOverkillBonus": "HideOverkillBonus",
    "BCS_ChobiCommand_ShowLevelUp": "ShowLevelUp",
    "BCS_ChobiCommand_StartSearchMode": "StartSearchMode",
    "BCS_ChobiCommand_RestartMainGame": "RestartMainGame",
}

# Observed session trace `script_command` detail -> canonical result token.
OBSERVED_DETAIL_PREFIX_TOKENS = (
    ("ShowOverkillBonus", "ShowOverkillBonus"),
    ("AddCoinBattleWin", "AddCoinBattleWin"),
    ("HideCoinUI", "HideCoinUI"),
    ("HideOverkillBonus", "HideOverkillBonus"),
    ("ShowLevelUp", "ShowLevelUp"),
    ("StartSearchMode", "StartSearchMode"),
    ("RestartMainGame", "RestartMainGame"),
)

FAM_OVERKILL = "BCS_ChobiCondition_FamOverkill_0"
SCRIPT_STATES = {
    "CS_EVENT_010_00": "BustBartender",
    "CS_Battle_Win": "BustBartender",
    "CS_Battle_Draw": "BustBoth",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def export_props(export: dict) -> dict:
    return {p.get("name"): p.get("value") for p in export.get("properties", []) or []}


def ref_name(ref) -> str:
    if isinstance(ref, dict):
        return str(ref.get("name", ""))
    return str(ref)


def find_asset(doc: dict, script_name: str):
    for asset in doc.get("assets", []):
        asset_path = str(asset.get("asset_path", ""))
        if asset_path.rsplit("/", 1)[-1].split(".", 1)[0] == script_name:
            return asset
    raise KeyError(f"decoded asset not found: {script_name}")


def switch_has_jump_cases(switch_export: dict, by_name: dict) -> bool:
    for ref in export_props(switch_export).get("Cases", []) or []:
        case = by_name.get(ref_name(ref))
        if not case:
            continue
        for cmd_ref in export_props(case).get("Commands", []) or []:
            cmd = by_name.get(ref_name(cmd_ref))
            if cmd and "Jump" in str(cmd.get("class_name", "")):
                return True
    return False


def walk_command_list(refs, by_name, overkill: bool, state: dict) -> None:
    """Walk decoded command refs, appending result tokens to state['tokens']."""
    for ref in refs or []:
        export = by_name.get(ref_name(ref))
        if not export:
            continue
        cls = str(export.get("class_name", ""))
        if cls == "CBS_Command_If":
            p = export_props(export)
            conditions = [ref_name(c) for c in p.get("Conditions", []) or []]
            then_refs = p.get("ThenCommands", []) or []
            else_refs = p.get("ElseCommands", []) or []
            if conditions == [FAM_OVERKILL]:
                walk_command_list(then_refs if overkill else else_refs, by_name,
                                  overkill, state)
            else:
                # Other script conditions are not part of the result-command
                # oracle; fail loudly if they unexpectedly gate result commands
                # so the oracle can never silently drop a command.
                probe_tokens: list = []
                probe_state = {"tokens": probe_tokens, "unmodeled": []}
                walk_command_list(then_refs, by_name, overkill, probe_state)
                walk_command_list(else_refs, by_name, overkill, probe_state)
                for token in probe_tokens:
                    state["unmodeled"].append(
                        {"token": token["token"], "conditions": conditions,
                         "export": token["export"]})
                state["tokens"].extend(probe_tokens)
        elif cls == "CBS_Command_Switch":
            p = export_props(export)
            case_tokens: list = []
            for ref_case in p.get("Cases", []) or []:
                case = by_name.get(ref_name(ref_case))
                if not case:
                    continue
                case_state = {"tokens": [], "unmodeled": []}
                walk_command_list(export_props(case).get("Commands", []) or [],
                                  by_name, overkill, case_state)
                case_tokens.extend(case_state["tokens"])
            if case_tokens:
                # Case commands are mutually exclusive; keep one occurrence per
                # distinct result token class.
                seen = set()
                for token in case_tokens:
                    key = token["token"]
                    if key in seen:
                        continue
                    seen.add(key)
                    token["guard"] = "switch_case"
                    state["tokens"].append(token)
            if switch_has_jump_cases(export, by_name):
                # Subsequent Label targets are alternate branch entry points;
                # repeated classes after this point are mutually exclusive.
                state["collapse_repeats_after_switch"] = True
        else:
            token = RESULT_CLASS_TOKENS.get(cls)
            if token is None:
                continue
            if state.get("collapse_repeats_after_switch") and token in state["seen_after_switch"]:
                continue
            if state.get("collapse_repeats_after_switch"):
                state["seen_after_switch"].add(token)
            state["tokens"].append({
                "token": token,
                "export": str(export.get("name", "")),
                "export_index": export.get("export_index"),
                "class_name": cls,
                "guard": None,
            })


def decode_expected_flow(asset: dict, overkill: bool) -> dict:
    by_name = {str(e.get("name")): e for e in asset.get("exports", [])}
    root = next(e for e in asset.get("exports", [])
                if e.get("export_index") == asset.get("root_export_index"))
    root_props = export_props(root)
    state = {
        "tokens": [],
        "unmodeled": [],
        "collapse_repeats_after_switch": False,
        "seen_after_switch": set(),
    }
    walk_command_list(root_props.get("Commands", []) or [], by_name, overkill, state)
    return {
        "overkill": overkill,
        "tokens": [t["token"] for t in state["tokens"]],
        "details": state["tokens"],
        "unmodeled_conditionals": state["unmodeled"],
    }


def parse_trace(path: Path) -> dict:
    rows = []
    trace_hash = None
    ticks = None
    scenario = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.rstrip("\r\n")
        if not line:
            continue
        if line.startswith("scenario="):
            scenario = line.split("=", 1)[1]
            continue
        if line.startswith("hash="):
            trace_hash = line.split("=", 1)[1].strip()
            continue
        if line.startswith("ticks="):
            try:
                ticks = int(line.split("=", 1)[1].strip())
            except ValueError:
                ticks = None
            continue
        if line.startswith("states="):
            continue
        parts = line.split("|", 4)
        if len(parts) != 5 or not parts[0].isdigit():
            continue
        seq, tick, action, state, detail = parts
        rows.append({
            "seq": int(seq),
            "tick": int(tick) if tick.isdigit() else tick,
            "action": action,
            "state": state,
            "detail": detail,
        })
    return {"rows": rows, "hash": trace_hash, "ticks": ticks, "scenario": scenario}


def observed_token(detail: str):
    text = detail.strip()
    if text.startswith("AddCoinBattleWin"):
        return "AddCoinBattleWin"
    if text.startswith("StartSearchMode"):
        return "StartSearchMode"
    for prefix, token in OBSERVED_DETAIL_PREFIX_TOKENS:
        if text == prefix:
            return token
    return "UNKNOWN:" + text


def extract_script_runs(trace: dict) -> list:
    rows = trace["rows"]
    runs = []
    last_overkill = None
    for row_position, row in enumerate(rows):
        if row["action"] == "overkill":
            if "overkill=true" in row["detail"]:
                last_overkill = True
            elif "overkill=false" in row["detail"]:
                last_overkill = False
            continue
        if row["action"] != "script":
            continue
        detail = row["detail"].strip()
        script_name = detail.split()[0] if detail else ""
        state_name = row["state"]
        if script_name not in TARGET_SCRIPTS:
            continue
        if SCRIPT_STATES.get(script_name) != state_name:
            continue
        script_index = row_position
        command_details = []
        command_indices = []
        completed_indices = []
        aborted = None
        failed = None
        for idx in range(script_index + 1, len(rows)):
            nxt = rows[idx]
            if nxt["state"] != state_name:
                break
            if nxt["action"] in ("script", "transition"):
                break
            if nxt["action"] == "script_command":
                command_details.append(nxt["detail"])
                command_indices.append(idx)
            elif nxt["action"] == "script_completed":
                completed_indices.append(idx)
            elif nxt["action"] == "script_aborted":
                aborted = idx
            elif nxt["action"] == "script_failed":
                failed = idx
        tokens = [observed_token(d) for d in command_details]
        commands_before_completed = None
        if command_indices and completed_indices:
            commands_before_completed = max(command_indices) < min(completed_indices)
        runs.append({
            "script": script_name,
            "state": state_name,
            "script_row_seq": row["seq"],
            "script_row_tick": row["tick"],
            "overkill_before_run": last_overkill,
            "observed_commands": command_details,
            "observed_tokens": tokens,
            "script_completed_row_seqs": [rows[i]["seq"] for i in completed_indices],
            "script_aborted_row_seq": rows[aborted]["seq"] if aborted is not None else None,
            "script_failed_row_seq": rows[failed]["seq"] if failed is not None else None,
            "commands_before_script_completed": commands_before_completed,
        })
    return runs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="fix12a helper agent-19 independent decoded-vs-runtime "
                    "result-script command order audit")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--scripts-json", default=None)
    parser.add_argument("--trace", default=None,
                        help="session trace file (default "
                             "analysis/gameplay/r15_full_round_trace.txt)")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    scripts_path = Path(args.scripts_json) if args.scripts_json else (
        repo / "analysis" / "gameplay" / "event_scripts_decoded.json")
    if not scripts_path.is_absolute():
        scripts_path = (repo / scripts_path).resolve()
    trace_path = Path(args.trace) if args.trace else (
        repo / "analysis" / "gameplay" / "r15_full_round_trace.txt")
    if not trace_path.is_absolute():
        trace_path = (repo / trace_path).resolve()

    if not scripts_path.exists():
        print(f"ERROR: decoded scripts JSON not found: {scripts_path}", file=sys.stderr)
        return 2
    if not trace_path.exists():
        print(f"ERROR: trace not found: {trace_path}", file=sys.stderr)
        return 2

    doc = json.loads(scripts_path.read_text(encoding="utf-8"))
    decoded = {}
    checks = []
    for script_name in TARGET_SCRIPTS:
        try:
            asset = find_asset(doc, script_name)
        except KeyError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        expected = {
            "overkill_true": decode_expected_flow(asset, True),
            "overkill_false": decode_expected_flow(asset, False),
        }
        decoded[script_name] = {
            "asset_path": asset.get("asset_path"),
            "root_export_index": asset.get("root_export_index"),
            "expected_tokens_overkill_true": expected["overkill_true"]["tokens"],
            "expected_tokens_overkill_false": expected["overkill_false"]["tokens"],
            "expected_details_overkill_true": expected["overkill_true"]["details"],
            "unmodeled_conditionals": sorted(
                expected["overkill_true"]["unmodeled_conditionals"] +
                expected["overkill_false"]["unmodeled_conditionals"],
                key=lambda x: (x["token"], x["export"])),
        }
        checks.append({
            "kind": "decoded_oracle",
            "script": script_name,
            "ok": not decoded[script_name]["unmodeled_conditionals"],
            "note": "no unmodeled conditionals gate result commands"
                    if not decoded[script_name]["unmodeled_conditionals"]
                    else "unmodeled conditionals gate result commands",
        })

    trace = parse_trace(trace_path)
    runs = extract_script_runs(trace)

    for run in runs:
        script_name = run["script"]
        oracle = decoded[script_name]
        overkill = run["overkill_before_run"]
        if overkill is True:
            expected = oracle["expected_tokens_overkill_true"]
        elif overkill is False:
            expected = oracle["expected_tokens_overkill_false"]
        else:
            # No overkill row before the script: accept either decoded branch
            # but require the ShowOverkillBonus guard to be internally valid.
            candidates = {
                "overkill_true": oracle["expected_tokens_overkill_true"],
                "overkill_false": oracle["expected_tokens_overkill_false"],
            }
            expected = None
            for branch, tokens in candidates.items():
                if run["observed_tokens"] == tokens:
                    expected = tokens
                    run["matched_guard_branch"] = branch
                    break
            if expected is None:
                expected = candidates["overkill_true"]
        run["expected_tokens"] = expected
        ok = run["observed_tokens"] == expected
        run["ok"] = ok
        checks.append({
            "kind": "observed_script_run",
            "script": script_name,
            "state": run["state"],
            "script_row_seq": run["script_row_seq"],
            "script_row_tick": run["script_row_tick"],
            "overkill_before_run": overkill,
            "ok": ok,
            "expected_tokens": expected,
            "observed_tokens": run["observed_tokens"],
            "observed_commands": run["observed_commands"],
            "commands_before_script_completed":
                run["commands_before_script_completed"],
        })

    observed_scripts = sorted({run["script"] for run in runs})
    for script_name in TARGET_SCRIPTS:
        # Informational only: a trace seed may not reach every branch; the
        # decoded oracle for all three scripts is still emitted and the C++
        # regression test covers Win/Draw. Never counted as a failure.
        checks.append({
            "kind": "script_observed_in_trace",
            "script": script_name,
            "ok": True,
            "observed": script_name in observed_scripts,
            "required": False,
            "note": "observed" if script_name in observed_scripts
                    else "not reached by this trace seed (covered by "
                         "fix12a_result_script_command_order_matches_decoded)",
        })

    observed_ok = all(run["ok"] for run in runs)
    oracle_ok = all(c["ok"] for c in checks if c["kind"] == "decoded_oracle")
    rc = 1 if (not runs or not observed_ok or not oracle_ok) else 0

    evidence = {
        "tool": "fix12a_agent19_result_command_audit.py",
        "schema": "fix12a.agent19.result_command_audit.v1",
        "source": {
            "scripts_json": str(scripts_path),
            "scripts_json_sha256": sha256_file(scripts_path),
            "trace": str(trace_path),
            "trace_sha256": sha256_file(trace_path),
        },
        "trace_summary": {
            "scenario": trace["scenario"],
            "ticks": trace["ticks"],
            "hash": trace["hash"],
            "rows": len(trace["rows"]),
            "observed_scripts": observed_scripts,
        },
        "decoded_oracle": decoded,
        "runs": runs,
        "checks": checks,
        "passed": rc == 0,
        "summary": {
            "checks_total": len(checks),
            "checks_failed": len([c for c in checks if not c["ok"]]),
            "runs_observed": len(runs),
            "runs_failed": len([r for r in runs if not r["ok"]]),
        },
    }

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = (repo / out_path).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n",
                            encoding="utf-8")
        if not args.quiet:
            print(f"wrote {out_path}")

    if not args.quiet:
        for script_name in TARGET_SCRIPTS:
            o = decoded[script_name]
            print(f"decoded {script_name}: overkill=true {o['expected_tokens_overkill_true']} "
                  f"| overkill=false {o['expected_tokens_overkill_false']}")
        for run in runs:
            marker = "PASS" if run["ok"] else "FAIL"
            print(f"{marker} {run['script']}@{run['state']} seq={run['script_row_seq']} "
                  f"overkill={run['overkill_before_run']} "
                  f"commands_before_script_completed="
                  f"{run['commands_before_script_completed']}")
            if not run["ok"]:
                print(f"  expected: {run['expected_tokens']}")
                print(f"  observed: {run['observed_tokens']}")
                print(f"  details : {run['observed_commands']}")

    if rc == 0:
        print(f"PASS: {len(runs)} result-script run(s), "
              f"{len(checks)} checks, 0 mismatches "
              f"(trace hash {trace['hash']})")
    else:
        failed = [c for c in checks if not c["ok"]]
        print(f"FAIL: {len(runs)} run(s), {len(failed)} failed check(s), "
              f"{len([r for r in runs if not r['ok']])} order mismatch(es)")
        if not runs:
            print("  no result-script runs observed in trace")
        for c in failed:
            if c["kind"] == "observed_script_run":
                print(f"  order mismatch {c['script']}"
                      f"@{c['script_row_seq']}: expected {c['expected_tokens']} "
                      f"observed {c['observed_tokens']}")
            elif c["kind"] == "decoded_oracle":
                print(f"  decoded oracle unmodeled conditionals: {c['script']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
