#!/usr/bin/env python3
"""Validate the p17 recovered EventScript vector file against the decoded corpus.

Task p17 helper agent-29.  This tool is the data-side companion to
tests/event_runtime/test_p17_agent29_vectors.cpp:

  * it loads tests/vectors/eventscript_vm_vectors.json together with the
    126-asset decoded corpus and checks the vector manifest, recovered
    BP/Wait/RunScript/Jump/Random expectations and corpus metrics;
  * it does not execute the VM or import any other p09 reference module; the
    C++ test drives the public ScriptVm / run_trace_scripts API and reports
    which recovered checks still fail on base 8018511 before owner integration.

Usage:
  python tools/gameplay/p17_agent29_vectors.py
  python tools/gameplay/p17_agent29_vectors.py --check
  python tools/gameplay/p17_agent29_vectors.py --json analysis/gameplay/p17_agent29_vectors_summary.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_REL = "tests/vectors/eventscript_vm_vectors.json"
DECODED_REL = "analysis/gameplay/event_scripts_decoded.json"
RECOVERED_REL = "analysis/gameplay/eventscript_vm_recovered.json"

EXPECTED_VECTOR_COUNTS = {
    "vm_core_vectors": 39,
    "command_vectors": 173,
    "condition_vectors": 53,
    "opcode_vectors_total": 226,
    "serialization_vectors": 42,
    "behavioral_vectors": 48,
    "script_vectors": 126,
    "total_vectors": 481,
}
EXPECTED_SCRIPT_STATUS_COUNTS = {
    "valid": 115,
    "valid_with_resolved_bp_command": 10,
    "valid_with_dangling_run_script_target": 1,
}
EXPECTED_BP_COUNTS = {
    "BP_ChobiCommand_AddCoinBattleWin_C": 4,
    "BP_ChobiCommand_HideCoinUI_C": 6,
    "BP_ChobiCommand_HideSelectGlassGuide_C": 4,
    "BP_ChobiCommand_ShowSelectGlassGuide_C": 3,
}


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def props_of(export: dict) -> dict:
    return {p["name"]: p["value"] for p in (export.get("properties") or [])}


def find_behavioral(vectors: dict, vector_id: str) -> dict:
    for entry in vectors.get("behavioral_vectors", []):
        if entry.get("id") == vector_id:
            return entry
    raise KeyError(f"missing behavioral vector: {vector_id}")


def find_script(vectors: dict, asset_path: str) -> dict:
    for entry in vectors.get("script_vectors", []):
        if entry.get("asset_path") == asset_path:
            return entry
    raise KeyError(f"missing script vector: {asset_path}")


class Checks:
    def __init__(self) -> None:
        self.failures: list[str] = []

    def check(self, condition: bool, message: str) -> None:
        if not condition:
            self.failures.append(message)

    def eq(self, actual, expected, label: str) -> None:
        if actual != expected:
            self.failures.append(f"{label}: expected {expected!r}, got {actual!r}")


def validate_manifest(vectors: dict, decoded: dict, checks: Checks) -> dict:
    checks.eq(vectors.get("schema"), "dgps4.eventscript_vm_vectors/1", "vectors.schema")
    checks.eq(
        vectors.get("recovered_schema"),
        "dgps4.eventscript_vm_recovered/1",
        "vectors.recovered_schema",
    )
    counts = vectors.get("counts") or {}
    checks.eq(counts, EXPECTED_VECTOR_COUNTS, "vectors.counts")

    cmd_vectors = vectors["opcode_vectors"]["commands"]
    cond_vectors = vectors["opcode_vectors"]["conditions"]
    checks.eq(len(cmd_vectors), 173, "opcode_vectors.commands.length")
    checks.eq(len(cond_vectors), 53, "opcode_vectors.conditions.length")
    cmd_names = {entry["opcode"] for entry in cmd_vectors}
    cond_names = {entry["opcode"] for entry in cond_vectors}
    checks.eq(len(cmd_names), 173, "distinct command vector opcodes")
    checks.eq(len(cond_names), 53, "distinct condition vector opcodes")

    # Behavioral vectors that drive the C++ ScriptVm-facing tests.
    wait_vec = find_behavioral(vectors, "vm.wait_helper_sets_wait_flag")
    checks.eq(wait_vec["input"].get("Seconds"), 0.0, "wait vector input Seconds")
    checks.eq(wait_vec["expected"].get("cmd_wait_flag"), 1, "wait vector wait_flag")
    checks.eq(wait_vec["expected"].get("execute_return"), True, "wait vector return")

    missing_vec = find_behavioral(vectors, "cbs.runscript_missing_target_defect")
    checks.eq(
        missing_vec["expected"].get("diagnostic"),
        "the script asset could not be resolved",
        "missing target diagnostic literal",
    )
    checks.eq(modestring := missing_vec["expected"].get("diagnostic_va"), "0x14756c310", "missing target diag VA")
    checks.eq(missing_vec["expected"].get("aliased_to_060_01"), False, "missing target no alias")
    checks.eq(missing_vec["expected"].get("sibling_060_01_present"), True, "sibling present")
    del modestring

    self_vec = find_behavioral(vectors, "cbs.runscript_self_recursion_guard")
    checks.eq(
        self_vec["expected"].get("diagnostic"),
        "the target script is the one that started this run",
        "self recursion diagnostic literal",
    )
    checks.eq(self_vec["expected"].get("frame_pushed"), False, "self recursion no frame")

    random_vec = find_behavioral(vectors, "cbs.random_weighted_selection")
    checks.eq(random_vec["input"].get("rng_int"), 0, "random vector rng_int")
    checks.eq(random_vec["expected"].get("selected_ordinal"), 0, "random vector selected ordinal")
    checks.eq(random_vec["expected"].get("frame_pushed"), True, "random vector frame pushed")

    no_weight_vec = find_behavioral(vectors, "cbs.random_no_positive_weights")
    checks.eq(no_weight_vec["expected"].get("returns"), 0, "random no-positive returns")
    checks.eq(no_weight_vec["expected"].get("frame_pushed"), False, "random no-positive no frame")

    argtag_vec = find_behavioral(vectors, "cond.cbs_argtag_absent_inverted")
    checks.eq(argtag_vec["expected"].get("result"), True, "ArgTag absent inverted")
    resulttag_vec = find_behavioral(vectors, "cond.cbs_resulttag_equal")
    checks.eq(resulttag_vec["expected"].get("result"), True, "ResultTag equal")
    random_cond_vec = find_behavioral(vectors, "cond.cbs_random_threshold")
    checks.eq(random_cond_vec["expected"].get("all_match"), True, "Random condition cases")

    add_coin = find_behavioral(vectors, "bp.addcoinbattlewin_program")
    checks.eq(add_coin["expected"].get("entry_offset"), 182, "BP AddCoinBattleWin entry")
    checks.eq(add_coin["expected"].get("ubergraph_expr_count"), 18, "BP AddCoinBattleWin steps")
    checks.check(
        "CalcVictoryCoinReward" in (add_coin["expected"].get("call_sequence") or []),
        "BP AddCoinBattleWin call sequence includes CalcVictoryCoinReward",
    )
    hide_coin = find_behavioral(vectors, "bp.hidecoinui_program")
    checks.eq(hide_coin["expected"].get("entry_offset"), 279, "BP HideCoinUI entry")
    checks.eq(hide_coin["expected"].get("ubergraph_expr_count"), 17, "BP HideCoinUI steps")
    guide = find_behavioral(vectors, "bp.selectglassguide_show_hide")
    checks.eq(
        guide["expected"].get("entry_offsets"),
        {
            "BP_ChobiCommand_ShowSelectGlassGuide_C": 301,
            "BP_ChobiCommand_HideSelectGlassGuide_C": 301,
        },
        "BP select glass entry offsets",
    )
    letterbox = find_behavioral(vectors, "bp.unused_letterbox_programs")
    checks.eq(letterbox["expected"].get("observed_export_count"), 0, "letterbox observed exports")
    checks.eq(letterbox["expected"].get("program_recovered"), True, "letterbox program recovered")

    run_counts = find_behavioral(vectors, "scripts.runscript_counts")
    checks.eq(run_counts["expected"].get("export_count"), 153, "RunScript export count")
    checks.eq(run_counts["expected"].get("resolved_count"), 152, "RunScript resolved count")
    checks.eq(run_counts["expected"].get("unresolved_count"), 1, "RunScript unresolved count")
    checks.eq(run_counts["expected"].get("distinct_target_assets"), 49, "RunScript distinct targets")
    checks.eq(run_counts["expected"].get("distinct_resolved_target_assets"), 48, "RunScript resolved targets")

    backward = find_behavioral(vectors, "scripts.backward_jumps")
    checks.eq(backward["expected"].get("explicit_bBackward_true_exports"), 2, "backward jump exports")
    checks.eq(backward["expected"].get("exports"), [126, 127], "backward jump export ids")
    checks.eq(backward["expected"].get("target_index"), 75, "backward jump target")
    checks.eq(
        backward["expected"].get("script"),
        "/Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00",
        "backward jump script",
    )

    # Decoded source manifest.
    decoded_source = vectors.get("decoded_source") or {}
    checks.eq(decoded_source.get("path"), DECODED_REL, "decoded_source.path")
    checks.eq(decoded_source.get("assets"), 126, "decoded_source.assets")
    actual_decoded_sha = sha256_file(REPO_ROOT / DECODED_REL)
    checks.eq(decoded_source.get("sha256"), actual_decoded_sha, "decoded_source.sha256")

    script_vectors = vectors["script_vectors"]
    checks.eq(len(script_vectors), 126, "script_vectors.length")
    status_counts = dict(collections.Counter(s.get("status") for s in script_vectors))
    checks.eq(status_counts, EXPECTED_SCRIPT_STATUS_COUNTS, "script_vectors.status_counts")
    checks.eq(
        sum(s.get("exports", 0) for s in script_vectors),
        sum(len(a.get("exports", [])) for a in decoded["assets"]),
        "script_vectors.exports_sum",
    )
    checks.eq(sum(s.get("unknown_bp_command_exports", 0) for s in script_vectors), 17, "BP export sum")
    checks.eq(
        sum(s.get("unresolved_run_script_exports", 0) for s in script_vectors),
        1,
        "unresolved RunScript export sum",
    )

    # Corpus-side recomputation (independent of script_vectors fields).
    assets = decoded["assets"]
    checks.eq(len(assets), 126, "decoded assets")
    asset_paths = {a["asset_path"] for a in assets}
    command_classes = collections.Counter()
    condition_classes = collections.Counter()
    bp_counts = collections.Counter()
    run_scripts = []
    random_exports = 0
    weight_present = 0
    weight_omitted = 0
    backward_jumps = []
    exports_total = 0

    for asset in assets:
        asset_path = asset["asset_path"]
        by_index = {e["export_index"]: e for e in asset["exports"]}
        exports_total += len(asset["exports"])
        checks.check(asset_path in {s["asset_path"] for s in script_vectors},
                     f"decoded asset missing from script_vectors: {asset_path}")
        for export in asset["exports"]:
            cls = export["class_name"]
            props = props_of(export)
            if "Condition_" in cls:
                condition_classes[cls] += 1
                continue
            if "Command_" not in cls and not cls.startswith("BP_"):
                continue
            command_classes[cls] += 1
            if cls.startswith("BP_"):
                bp_counts[cls] += 1
            elif cls == "CBS_Command_RunScript":
                script_value = props.get("Script")
                path = None
                if isinstance(script_value, dict):
                    instanced = script_value.get("instanced_struct")
                    if isinstance(instanced, dict):
                        path = (instanced.get("properties") or {}).get("Path")
                target = path.split(".", 1)[0] if isinstance(path, str) else None
                run_scripts.append((asset_path, export["export_index"], target))
            elif cls == "CBS_Command_Random":
                random_exports += 1
                for candidate in props.get("Candidates") or []:
                    ref = (candidate.get("package_index") or 0) - 1
                    candidate_export = by_index.get(ref)
                    if candidate_export is None:
                        continue
                    if "Weight" in props_of(candidate_export):
                        weight_present += 1
                    else:
                        weight_omitted += 1
            elif cls == "CBS_Command_Jump":
                target_path = props.get("TargetPath") or []
                if (asset_path.endswith("/CS_EVENT_230_00")
                        and export["export_index"] in (126, 127)):
                    backward_jumps.append(
                        {
                            "export_index": export["export_index"],
                            "bBackward": bool(props.get("bBackward", False)),
                            "target_index": target_path[0].get("Index") if target_path else None,
                        }
                    )

    checks.eq(exports_total, 6547, "decoded exports total")
    checks.eq(sum(command_classes.values()), 6054, "decoded command exports total")
    checks.eq(sum(condition_classes.values()), 367, "decoded condition exports total")
    checks.eq(set(command_classes), cmd_names, "decoded command classes == vector commands")
    checks.check(set(condition_classes) <= cond_names, "decoded condition classes subset of vector conditions")
    checks.eq(len(condition_classes), 41, "decoded used condition classes")
    checks.eq(dict(bp_counts), EXPECTED_BP_COUNTS, "decoded BP export counts")
    checks.eq(len(run_scripts), 153, "decoded RunScript count")
    resolved = [r for r in run_scripts if r[2] in asset_paths]
    unresolved = [r for r in run_scripts if r[2] not in asset_paths]
    checks.eq(len(resolved), 152, "decoded RunScript resolved")
    checks.eq(len(unresolved), 1, "decoded RunScript unresolved")
    checks.eq(
        unresolved,
        [
            (
                "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch",
                44,
                "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00",
            )
        ],
        "decoded RunScript unresolved defect",
    )
    checks.eq(len({r[2] for r in run_scripts if r[2]}), 49, "decoded distinct RunScript targets")
    checks.eq(len({r[2] for r in resolved}), 48, "decoded distinct resolved targets")
    checks.eq(random_exports, 82, "decoded Random exports")
    checks.eq(weight_present, 0, "decoded Weight present")
    checks.eq(weight_omitted, 475, "decoded Weight omitted (ctor default 1.0)")
    checks.eq(
        backward_jumps,
        [
            {"export_index": 126, "bBackward": True, "target_index": 75},
            {"export_index": 127, "bBackward": True, "target_index": 75},
        ],
        "decoded backward jumps",
    )

    # Sibling of the dangling target exists, proving no alias/sibling fallback.
    checks.check(
        "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01" in asset_paths,
        "sibling CS_EVENT_060_01 present",
    )
    checks.check(
        "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00" not in asset_paths,
        "CS_EVENT_060_00 absent",
    )
    missing_script_vec = find_script(
        vectors, "/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"
    )
    checks.eq(missing_script_vec.get("unresolved_run_script_exports"), 1, "missing target script vector")

    recovered_sha = sha256_file(REPO_ROOT / RECOVERED_REL)
    return {
        "schema": "dgps4.p17_agent29_vectors_summary/1",
        "vectors_sha256": sha256_file(REPO_ROOT / VECTORS_REL),
        "decoded_sha256": actual_decoded_sha,
        "recovered_sha256": recovered_sha,
        "assets": len(assets),
        "exports": exports_total,
        "command_vectors": len(cmd_vectors),
        "condition_vectors": len(cond_vectors),
        "command_classes_used": len(command_classes),
        "condition_classes_used": len(condition_classes),
        "bp_exports": dict(sorted(bp_counts.items())),
        "run_scripts": {"total": len(run_scripts), "resolved": len(resolved), "unresolved": len(unresolved)},
        "random_exports": random_exports,
        "weight_omitted": weight_omitted,
        "vector_total": counts["total_vectors"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit non-zero on validation failure (default)")
    parser.add_argument("--json", metavar="PATH", help="write the summary JSON to PATH")
    args = parser.parse_args(argv)

    vectors = load_json(REPO_ROOT / VECTORS_REL)
    decoded = load_json(REPO_ROOT / DECODED_REL)
    checks = Checks()
    summary = validate_manifest(vectors, decoded, checks)
    if checks.failures:
        for failure in checks.failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        print(f"p17_agent29_vectors: {len(checks.failures)} check(s) FAILED", file=sys.stderr)
        return 1
    if args.json:
        out_path = Path(args.json)
        if not out_path.is_absolute():
            out_path = REPO_ROOT / out_path
        out_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "p17_agent29_vectors: OK "
        f"vectors={summary['vector_total']} "
        f"commands={summary['command_vectors']} conditions={summary['condition_vectors']} "
        f"assets={summary['assets']} exports={summary['exports']} "
        f"run_scripts={summary['run_scripts']['total']}/"
        f"{summary['run_scripts']['resolved']}/{summary['run_scripts']['unresolved']} "
        f"bp={sum(summary['bp_exports'].values())} "
        f"decoded_sha256={summary['decoded_sha256']} "
        f"vectors_sha256={summary['vectors_sha256']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
