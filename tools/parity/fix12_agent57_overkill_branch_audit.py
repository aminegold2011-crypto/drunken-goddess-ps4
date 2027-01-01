#!/usr/bin/env python3
"""fix12 helper (agent-57): decoded-bundle audit of the FamOverkill branches.

Why this exists
---------------
Fix12 helper W1 (agent-51 commit 62699dbe, merged/cross-reviewed by agent-57)
made StoryScriptRunner evaluate BCS_ChobiCondition_* over the live
RuntimeState written by the P03-C on_overkill_evaluated bridge.  This script
pins the *static* decoded-bundle shape that W1 depends on
(analysis/gameplay/event_scripts_decoded.json -> story_bundle.json):

  * CS_Battle_Win CBS_Command_If_0 (export 235) is gated by
    BCS_ChobiCondition_FamOverkill (condition export 96) and its Then branch
    contains CBS_Command_If_0 export 236 (FamTableLevel) plus Dialogue_0 /
    PlaySE_0; its Else branch is the non-overkill Dialogue_1/PreloadFamAnim_0/
    PlayFamAnim_0/Switch_0 chain.
  * CS_Battle_Win CBS_Command_If_9 (export 237, top-level export 324) is gated
    by BCS_ChobiCondition_FamOverkill (condition export 97) and its Then
    executes exactly TiltBoard_0 (export 78) + ShowOverkillBonus_0 (export 66).
  * CS_EVENT_010_00 CBS_Command_If_1 (export 55) is gated by
    BCS_ChobiCondition_FamOverkill (condition export 33) and its Then executes
    exactly TiltBoard_0 (export 32) + ShowOverkillBonus_0 (export 27).
  * CS_Battle_Win Case_1 (export 128) / Case_0 (export 140) and
    CS_EVENT_110_00 If_1 (export 75) are the other FamOverkill predicates in
    the decoded bundle (6 condition instances across 3 scripts).  All of them
    read the same RuntimeState when run through StoryScriptRunner.

The export arrays store 1-based *package_index* handles; the export map is
keyed by 0-based export_index, so package_index - 1 resolves to the target
export.  Output JSON is deterministic (no timestamp) so it can be committed
as evidence and re-checked with --check.

Usage:
  python tools/parity/fix12_agent57_overkill_branch_audit.py \
      --scripts-json analysis/gameplay/event_scripts_decoded.json \
      --json-out reports/evidence/fix12/agent-57/decoded_overkill_branch_audit_a57.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

EXPECTED_DECODED_SHA256 = (
    "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"
)
EXPECTED_DECODED_BYTES = 3447156

EXPECTED_FAMOVERKILL = [
    ("CS_Battle_Win", 95, "BCS_ChobiCondition_FamOverkill_0", 128),
    ("CS_Battle_Win", 96, "BCS_ChobiCondition_FamOverkill_0", 235),
    ("CS_Battle_Win", 97, "BCS_ChobiCondition_FamOverkill_0", 237),
    ("CS_Battle_Win", 98, "BCS_ChobiCondition_FamOverkill_0", 140),
    ("CS_EVENT_010_00", 33, "BCS_ChobiCondition_FamOverkill_0", 55),
    ("CS_EVENT_110_00", 27, "BCS_ChobiCondition_FamOverkill_0", 75),
]
EXPECTED_SHOW_OVERKILL_BONUS = [
    ("CS_Battle_Win", 66, "BCS_ChobiCommand_ShowOverkillBonus_0", 237),
    ("CS_EVENT_010_00", 27, "BCS_ChobiCommand_ShowOverkillBonus_0", 55),
    ("CS_EVENT_110_00", 17, "BCS_ChobiCommand_ShowOverkillBonus_0", 89),
]


def basename(asset_path: str) -> str:
    return asset_path.rstrip("/").split("/")[-1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scripts-json",
        default=os.path.join("analysis", "gameplay", "event_scripts_decoded.json"),
    )
    parser.add_argument("--json-out", default=None)
    parser.add_argument(
        "--check",
        default=None,
        help="compare generated JSON against a reference JSON (byte-exact after canonical dump)",
    )
    args = parser.parse_args(argv)

    raw = open(args.scripts_json, "rb").read()
    sha256 = hashlib.sha256(raw).hexdigest()
    data = json.loads(raw.decode("utf-8"))
    assets = {basename(a["asset_path"]): a for a in data["assets"]}

    checks: list[dict[str, object]] = []

    def check(name: str, ok: bool, detail: object) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    check(
        "decoded_json_pin",
        sha256 == EXPECTED_DECODED_SHA256 and len(raw) == EXPECTED_DECODED_BYTES,
        {"sha256": sha256, "bytes": len(raw)},
    )

    # Global inventory of FamOverkill predicates and the two commands W1 makes
    # reachable.
    fam: list[list[object]] = []
    show: list[list[object]] = []
    tilt: list[list[object]] = []
    for asset_name, asset in sorted(assets.items()):
        for export in asset["exports"]:
            cls = export["class_name"]
            row = [
                asset_name,
                export["export_index"],
                export["name"],
                export["outer_export_index"],
            ]
            if cls == "BCS_ChobiCondition_FamOverkill":
                fam.append(row)
            elif cls == "BCS_ChobiCommand_ShowOverkillBonus":
                show.append(row)
            elif cls == "BCS_ChobiCommand_TiltBoard":
                tilt.append(row)
    fam_sorted = sorted(fam, key=lambda r: (str(r[0]), int(r[1])))
    show_sorted = sorted(show, key=lambda r: (str(r[0]), int(r[1])))
    check(
        "famoverkill_condition_inventory",
        fam_sorted == [list(r) for r in EXPECTED_FAMOVERKILL],
        fam_sorted,
    )
    check(
        "show_overkill_bonus_inventory",
        show_sorted == [list(r) for r in EXPECTED_SHOW_OVERKILL_BONUS],
        show_sorted,
    )
    check(
        "tilt_board_inventory_count",
        len(tilt) == 5,
        sorted(tilt, key=lambda r: (str(r[0]), int(r[1]))),
    )

    def export_map(asset_name: str) -> tuple[dict, dict[int, dict]]:
        asset = assets[asset_name]
        return asset, {e["export_index"]: e for e in asset["exports"]}

    def props_of(export: dict) -> dict[str, object]:
        return {p["name"]: p.get("value") for p in export.get("properties", [])}

    def resolve_refs(exmap: dict[int, dict], refs: list[dict]) -> list[dict]:
        out = []
        for ref in refs:
            pkg = int(ref["package_index"])
            target = exmap.get(pkg - 1)
            out.append(
                {
                    "package_index": pkg,
                    "export_index": pkg - 1,
                    "ref_name": ref.get("name"),
                    "exists": target is not None,
                    "name": target["name"] if target else None,
                    "class_name": target["class_name"] if target else None,
                    "outer_export_index": target["outer_export_index"] if target else None,
                }
            )
        return out

    # --- CS_Battle_Win -----------------------------------------------------
    win, win_ex = export_map("CS_Battle_Win")
    check(
        "battle_win_root",
        win_ex.get(win["root_export_index"], {}).get("name") == "CS_Battle_Win"
        and win_ex.get(win["root_export_index"], {}).get("class_name") == "CBS_ScriptAsset",
        {"root_export_index": win["root_export_index"]},
    )

    if_235 = win_ex.get(235)
    p235 = props_of(if_235) if if_235 else {}
    cond235 = resolve_refs(win_ex, p235.get("Conditions", []))
    then235 = resolve_refs(win_ex, p235.get("ThenCommands", []))
    else235 = resolve_refs(win_ex, p235.get("ElseCommands", []))
    check(
        "battle_win_if0_235_condition_famoverkill",
        bool(if_235)
        and if_235["name"] == "CBS_Command_If_0"
        and if_235["class_name"] == "CBS_Command_If"
        and len(cond235) == 1
        and cond235[0]["export_index"] == 96
        and cond235[0]["class_name"] == "BCS_ChobiCondition_FamOverkill"
        and cond235[0]["outer_export_index"] == 235,
        cond235,
    )
    check(
        "battle_win_if0_235_then_has_236_famtablelevel_and_else_is_non_overkill",
        any(t["export_index"] == 236 and t["class_name"] == "CBS_Command_If" for t in then235)
        and any(t["export_index"] == 13 and t["name"] == "BCS_ChobiCommand_Dialogue_0" for t in then235)
        and any(t["export_index"] == 50 and t["name"] == "BCS_ChobiCommand_PlaySE_0" for t in then235)
        and any(e["export_index"] == 14 and e["name"] == "BCS_ChobiCommand_Dialogue_1" for e in else235)
        and any(e["export_index"] == 55 and e["name"] == "BCS_ChobiCommand_PreloadFamAnim_0" for e in else235)
        and any(e["export_index"] == 276 and e["class_name"] == "CBS_Command_Switch" for e in else235),
        {"then": then235, "else": else235},
    )
    if_236 = win_ex.get(236)
    check(
        "battle_win_if0_236_condition_famtablelevel",
        bool(if_236)
        and if_236["name"] == "CBS_Command_If_0"
        and if_236["class_name"] == "CBS_Command_If"
        and [c["class_name"] for c in resolve_refs(win_ex, props_of(if_236).get("Conditions", []))]
        == ["BCS_ChobiCondition_FamTableLevel"],
        resolve_refs(win_ex, props_of(if_236).get("Conditions", [])) if if_236 else None,
    )

    if_237 = win_ex.get(237)
    p237 = props_of(if_237) if if_237 else {}
    cond237 = resolve_refs(win_ex, p237.get("Conditions", []))
    then237 = resolve_refs(win_ex, p237.get("ThenCommands", []))
    check(
        "battle_win_if9_237_condition_famoverkill",
        bool(if_237)
        and if_237["name"] == "CBS_Command_If_9"
        and if_237["class_name"] == "CBS_Command_If"
        and if_237["outer_export_index"] == 324
        and len(cond237) == 1
        and cond237[0]["export_index"] == 97
        and cond237[0]["class_name"] == "BCS_ChobiCondition_FamOverkill"
        and cond237[0]["outer_export_index"] == 237,
        cond237,
    )
    check(
        "battle_win_if9_237_then_exactly_tiltboard0_showoverkillbonus0",
        [t["export_index"] for t in then237] == [78, 66]
        and [t["name"] for t in then237]
        == ["BCS_ChobiCommand_TiltBoard_0", "BCS_ChobiCommand_ShowOverkillBonus_0"]
        and [t["class_name"] for t in then237]
        == ["BCS_ChobiCommand_TiltBoard", "BCS_ChobiCommand_ShowOverkillBonus"]
        and all(t["outer_export_index"] == 237 for t in then237),
        then237,
    )
    check(
        "battle_win_if9_237_has_no_else_commands",
        p237.get("ElseCommands") in (None, []),
        p237.get("ElseCommands"),
    )

    case_128 = win_ex.get(128)
    cond128 = resolve_refs(win_ex, props_of(case_128).get("Conditions", [])) if case_128 else []
    case_140 = win_ex.get(140)
    cond140 = resolve_refs(win_ex, props_of(case_140).get("Conditions", [])) if case_140 else []
    check(
        "battle_win_case1_128_condition_famoverkill_95",
        bool(case_128)
        and case_128["name"] == "CBS_Command_Case_1"
        and any(
            c["export_index"] == 95
            and c["class_name"] == "BCS_ChobiCondition_FamOverkill"
            and c["outer_export_index"] == 128
            for c in cond128
        ),
        cond128,
    )
    check(
        "battle_win_case0_140_condition_famoverkill_98",
        bool(case_140)
        and case_140["name"] == "CBS_Command_Case_0"
        and any(
            c["export_index"] == 98
            and c["class_name"] == "BCS_ChobiCondition_FamOverkill"
            and c["outer_export_index"] == 140
            for c in cond140
        ),
        cond140,
    )

    # --- CS_EVENT_010_00 ---------------------------------------------------
    _event, event_ex = export_map("CS_EVENT_010_00")
    if_55 = event_ex.get(55)
    p55 = props_of(if_55) if if_55 else {}
    cond55 = resolve_refs(event_ex, p55.get("Conditions", []))
    then55 = resolve_refs(event_ex, p55.get("ThenCommands", []))
    check(
        "event010_if1_55_condition_famoverkill_33",
        bool(if_55)
        and if_55["name"] == "CBS_Command_If_1"
        and if_55["class_name"] == "CBS_Command_If"
        and len(cond55) == 1
        and cond55[0]["export_index"] == 33
        and cond55[0]["class_name"] == "BCS_ChobiCondition_FamOverkill"
        and cond55[0]["outer_export_index"] == 55,
        cond55,
    )
    check(
        "event010_if1_55_then_exactly_tiltboard0_showoverkillbonus0",
        [t["export_index"] for t in then55] == [32, 27]
        and [t["name"] for t in then55]
        == ["BCS_ChobiCommand_TiltBoard_0", "BCS_ChobiCommand_ShowOverkillBonus_0"]
        and [t["class_name"] for t in then55]
        == ["BCS_ChobiCommand_TiltBoard", "BCS_ChobiCommand_ShowOverkillBonus"],
        then55,
    )

    # --- CS_EVENT_110_00 (not dispatched in the deterministic full round) --
    _event110, event110_ex = export_map("CS_EVENT_110_00")
    if_75 = event110_ex.get(75)
    p75 = props_of(if_75) if if_75 else {}
    cond75 = resolve_refs(event110_ex, p75.get("Conditions", []))
    then75 = resolve_refs(event110_ex, p75.get("ThenCommands", []))
    check(
        "event110_if1_75_condition_famoverkill_27_then_jump76",
        bool(if_75)
        and if_75["name"] == "CBS_Command_If_1"
        and len(cond75) == 1
        and cond75[0]["export_index"] == 27
        and cond75[0]["class_name"] == "BCS_ChobiCondition_FamOverkill"
        and cond75[0]["outer_export_index"] == 75
        and [t["export_index"] for t in then75] == [76]
        and then75[0]["class_name"] == "CBS_Command_Jump"
        and then75[0]["outer_export_index"] == 75,
        {"conditions": cond75, "then": then75},
    )

    # Count how many ShowOverkillBonus commands are reachable from a
    # FamOverkill-gated Then branch (the two W1 reaches on turn 4).
    reachable_show: list[int] = []
    for asset_name, then_refs in (
        ("CS_Battle_Win", then237),
        ("CS_EVENT_010_00", then55),
    ):
        for ref in then_refs:
            if ref["class_name"] == "BCS_ChobiCommand_ShowOverkillBonus":
                reachable_show.append(ref["export_index"])
    check(
        "showoverkillbonus_reachable_from_famoverkill_then",
        sorted(reachable_show) == [27, 66],
        {"reachable_from_then": sorted(reachable_show), "total_in_bundle": len(show_sorted)},
    )

    failed = [c["name"] for c in checks if not c["ok"]]
    payload = {
        "tool": "tools/parity/fix12_agent57_overkill_branch_audit.py",
        "helper": "agent-57",
        "task": "fix12",
        "scripts_json": args.scripts_json.replace("\\", "/"),
        "scripts_json_sha256": sha256,
        "scripts_json_bytes": len(raw),
        "assets_with_famoverkill": sorted({str(r[0]) for r in fam_sorted}),
        "famoverkill_instances": len(fam_sorted),
        "showoverkillbonus_instances": len(show_sorted),
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": failed,
        "verdict": "PASS" if not failed else "FAIL",
        "checks": checks,
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print(
            "wrote %s bytes=%d sha256=%s"
            % (
                args.json_out,
                len(text.encode("utf-8")),
                hashlib.sha256(text.encode("utf-8")).hexdigest(),
            )
        )
    if args.check:
        ref = open(args.check, "r", encoding="utf-8").read()
        same = ref == text
        print("CHECK %s: generated audit %s %s" % (
            "PASS" if same else "FAIL",
            "matches" if same else "differs from",
            args.check,
        ))
        if not same:
            return 1
    print(
        "checks=%d passed=%d failed=%d verdict=%s"
        % (len(checks), len(checks) - len(failed), len(failed), payload["verdict"])
    )
    for item in checks:
        print("  [%s] %s" % ("PASS" if item["ok"] else "FAIL", item["name"]))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
