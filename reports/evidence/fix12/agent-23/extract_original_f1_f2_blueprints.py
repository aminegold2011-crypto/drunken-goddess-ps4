#!/usr/bin/env python3
"""fix12 helper agent-23: derive original F1/F2 command semantics from Kismet.

Reads a raw tools/gameplay/state_probe JSON (CUE4Parse Kismet listing) that
contains the original shipping packages:
  * Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset
  * Bacchus/EventScript/Command/BP_ChobiCommand_HideCoinUI.uasset
  * Bacchus/Art/UI/MainGame/WB_MainGame.uasset
  * Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset

and emits a small deterministic JSON file pinning exact Kismet offsets,
statement tokens, function entry points and static CFG reachability between
them.  No raw Kismet dump or original game bytes are written to the output:
each pinned statement is a single selected line, truncated, and the raw
state_probe JSON is referenced only by its sha256 (not committed).

Every pinned offset/token combination is verified; the script exits non-zero
if any pin, entry point or expected reachability fact no longer holds.

Usage:
  python reports/evidence/fix12/agent-23/extract_original_f1_f2_blueprints.py \
      --probe-json C:\\Users\\RDP\\AppData\\Local\\Temp\\opencode\\a23_fix12_cmd_probe.json \
      --out reports/evidence/fix12/agent-23/original_f1_f2_command_blueprints.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_OUT = Path(__file__).resolve().parent / "original_f1_f2_command_blueprints.json"
DEFAULT_PROBE = Path(r"C:\Users\RDP\AppData\Local\Temp\opencode\a23_fix12_cmd_probe.json")
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)

ASSET_KEYS = {
    "AddCoinBattleWin": "Bacchus/EventScript/Command/BP_ChobiCommand_AddCoinBattleWin.uasset",
    "HideCoinUI": "Bacchus/EventScript/Command/BP_ChobiCommand_HideCoinUI.uasset",
    "WB_MainGame": "Bacchus/Art/UI/MainGame/WB_MainGame.uasset",
    "BustBartender": "Bacchus/Gameplay/MainGame/State/GA_MainGameState_BustBartender.uasset",
}

MAX_STMT_CHARS = 520


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compact(s: str) -> str:
    s = re.sub(r"ResolvedOwner:[^}]*", "", s)
    s = re.sub(r"ObjectPath=\S+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def stmt_offset(s: str) -> int:
    m = re.match(r"^[^@]*@(\d+)", s)
    if not m:
        raise ValueError(f"statement without @offset: {s[:80]!r}")
    return int(m.group(1))


def stmt_opcode(s: str) -> str:
    m = re.match(r"^(EX_\w+)", s)
    return m.group(1) if m else "?"


def export_function_entries(asset: dict) -> dict:
    """Map non-ubergraph Function exports (name) -> ExecuteUbergraph entry."""
    entries = {}
    for e in asset.get("exports", []):
        if e.get("export_type") != "Function":
            continue
        name = e.get("name") or ""
        if name.startswith("ExecuteUbergraph"):
            continue
        ks = e.get("kismet") or []
        entry = None
        joined = " ".join(ks)
        if "ExecuteUbergraph" in joined and "EX_LocalFinalFunction" in joined:
            m = re.search(r"EX_IntConst\(Value=(\d+)\)", joined)
            if m:
                entry = int(m.group(1))
        entries[name] = entry
    return entries


def ubergraph_statements(asset: dict) -> list:
    for e in asset.get("exports", []):
        if e.get("export_type") == "Function" and (
            e.get("name") or ""
        ).startswith("ExecuteUbergraph"):
            out = []
            for i, s in enumerate(e.get("kismet") or []):
                out.append((i, stmt_offset(s), s))
            return out
    raise KeyError("ExecuteUbergraph function not found")


def function_statements(asset: dict, name: str) -> list:
    for e in asset.get("exports", []):
        if e.get("export_type") == "Function" and e.get("name") == name:
            return [(i, stmt_offset(s), s) for i, s in enumerate(e.get("kismet") or [])]
    raise KeyError(f"function {name} not found")


def pin_statements(asset: dict, rules: dict, function_name: str | None = None) -> dict:
    if function_name is None:
        stmts = ubergraph_statements(asset)
    else:
        stmts = function_statements(asset, function_name)
    by_off = {}
    for _i, off, raw in stmts:
        if off in by_off:
            raise ValueError(f"duplicate offset @{off} in {asset.get('file')}")
        by_off[off] = raw
    pinned = {}
    for key, rule in rules.items():
        off = rule["offset"]
        if off not in by_off:
            raise AssertionError(
                f"missing pinned statement {key} @{off} in {asset.get('file')}"
            )
        raw = by_off[off]
        for token in rule["requires"]:
            if token not in raw:
                raise AssertionError(
                    f"pin {key} @{off} missing token {token!r}; got {raw[:200]!r}"
                )
        pinned[key] = {
            "offset": off,
            "opcode": stmt_opcode(raw),
            "requires": rule["requires"],
            "meaning": rule["meaning"],
            "statement_excerpt": compact(raw)[:MAX_STMT_CHARS],
        }
    return pinned


def build_cfg(stmts: list) -> dict:
    """Static CFG over ExecuteUbergraph statements.

    Models jumps, JumpIfNot fallthrough, Push/PopExecutionFlow stacks and
    latent Delay SkipOffset resume edges (EX_SkipOffsetConst).  It is an
    over-approximation: both the Delay resume edge and the normal
    fall-through edge are kept.  Local virtual function calls are NOT
    followed here; they are recorded separately as function-entry edges.
    """
    by_off = {off: (idx, raw) for idx, off, raw in stmts}
    offsets = [off for _i, off, _s in stmts]
    next_off = {}
    for j, off in enumerate(offsets):
        next_off[off] = offsets[j + 1] if j + 1 < len(offsets) else None

    def transitions(off: int, raw: str, stack: tuple):
        t = stmt_opcode(raw)
        out = []
        if t == "EX_Jump":
            m = re.search(r"CodeOffset=(\d+)", raw)
            if m:
                out.append((int(m.group(1)), stack))
        elif t == "EX_JumpIfNot":
            m = re.search(r"CodeOffset=(\d+)", raw)
            if m:
                out.append((int(m.group(1)), stack))
            if next_off[off] is not None:
                out.append((next_off[off], stack))
        elif t == "EX_PopExecutionFlowIfNot":
            if next_off[off] is not None:
                out.append((next_off[off], stack))
            if stack:
                out.append((stack[-1], stack[:-1]))
        elif t == "EX_PushExecutionFlow":
            m = re.search(r"PushingAddress=(\d+)", raw)
            nxt = next_off[off]
            if m and nxt is not None:
                out.append((nxt, stack + (int(m.group(1)),)))
        elif t == "EX_PopExecutionFlow":
            if stack:
                out.append((stack[-1], stack[:-1]))
            # empty-stack PopExecutionFlow terminates the ubergraph execution
            # (e.g. K2_ActivateAbility @6167; On* callbacks @4234..@4318)
        elif t in ("EX_Return", "EX_EndOfScript", "EX_ComputedJump"):
            pass
        else:
            if next_off[off] is not None:
                out.append((next_off[off], stack))
            if (
                t in ("EX_CallMath", "EX_FinalFunction")
                and "KismetSystemLibrary:Delay" in raw
            ):
                m = re.search(r"EX_SkipOffsetConst\(Value=(\d+)\)", raw)
                if m:
                    out.append((int(m.group(1)), stack))
        return out

    # cache transitions per (off, stack) not needed; fine small graph
    def walk(start: int, limit: int = 40000):
        seen = set()
        q = deque([(start, ())])
        while q and len(seen) < limit:
            off, stack = q.popleft()
            if (off, stack) in seen:
                continue
            seen.add((off, stack))
            if off not in by_off:
                continue
            _idx, raw = by_off[off]
            for nxt in transitions(off, raw, stack):
                if nxt not in seen:
                    q.append(nxt)
        reached = {off for off, _st in seen}
        return reached, len(seen)

    return {"by_off": by_off, "next_off": next_off, "walk": walk}


def local_virtual_edges(stmts: list, function_names: set) -> dict:
    edges = {}
    for _i, off, raw in stmts:
        m = re.search(r"EX_LocalVirtualFunction<[^>]*>.*?VirtualFunctionName=([A-Za-z0-9_ ]+)", raw)
        if m:
            name = m.group(1).strip()
            if name in function_names:
                edges[f"@{off}"] = name
    return edges


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe-json", default=str(DEFAULT_PROBE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    args = ap.parse_args()

    probe_path = Path(args.probe_json)
    if not probe_path.is_file():
        print(f"raw probe JSON missing: {probe_path}", file=sys.stderr)
        return 2
    raw_sha = sha256_file(probe_path)
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    if probe.get("schema") != "dgps4.state_probe/1":
        print(f"unexpected probe schema: {probe.get('schema')}", file=sys.stderr)
        return 2

    assets = {}
    for a in probe.get("assets", []):
        f = a.get("file") or ""
        if "error" in a:
            continue
        assets[f] = a

    loaded = {}
    for key, rel in ASSET_KEYS.items():
        if rel not in assets:
            print(f"required loaded asset missing from raw probe: {rel}", file=sys.stderr)
            return 2
        loaded[key] = assets[rel]

    exe_path = Path(args.exe)
    exe_info = {"path": str(exe_path), "present": exe_path.is_file()}
    if exe_path.is_file():
        exe_info["size"] = exe_path.stat().st_size
        exe_info["sha256"] = sha256_file(exe_path)
        if exe_info["sha256"] != EXPECTED_EXE_SHA256:
            print(
                f"unexpected shipping exe sha256 {exe_info['sha256']}", file=sys.stderr
            )
            return 2

    result = {
        "schema": "fix12.agent23.original_f1_f2_command_blueprints.v1",
        "generated_by": "reports/evidence/fix12/agent-23/extract_original_f1_f2_blueprints.py",
        "provenance": {
            "source": "original shipping packages read by tools/gameplay/state_probe",
            "raw_probe_json_sha256": raw_sha,
            "raw_probe_committed": False,
            "state_probe_schema": probe.get("schema"),
            "state_probe_tool": probe.get("tool"),
            "cue4parse_version": probe.get("cue4parse_version"),
            "engine": probe.get("engine"),
            "mappings": probe.get("mappings"),
            "requested_count": probe.get("requested_count"),
            "loaded_count": probe.get("loaded_count"),
            "failed_count": probe.get("failed_count"),
            "loaded_assets": sorted(assets.keys()),
            "failed_asset_requests": sorted(
                a.get("file", "") for a in probe.get("assets", []) if "error" in a
            ),
            "original_exe": exe_info,
        },
        "assets": {},
        "derived_semantics": {},
        "self_check": {"pinned_statement_count": 0, "passed": True},
    }

    pinned_total = 0

    # ------------------------------------------------------------------
    # BP_ChobiCommand_AddCoinBattleWin
    # ------------------------------------------------------------------
    add = loaded["AddCoinBattleWin"]
    add_entries = export_function_entries(add)
    add_pins = pin_statements(
        add,
        {
            "execute_entry": {"offset": 182, "requires": ["CBS_Command:Execute"],
                             "meaning": "Execute export enters ExecuteUbergraph at 182 -> CBS_Command::Execute"},
            "get_all_widgets": {"offset": 192, "requires": ["GetAllWidgetsOfClass"],
                                "meaning": "GetAllWidgetsOfClass call starts"},
            "wb_maingame_class": {"offset": 203, "requires": ["GetAllWidgetsOfClass", "WB_MainGame_C"],
                                  "meaning": "GetAllWidgetsOfClass(WB_MainGame_C, true)"},
            "array_get_zero": {"offset": 255, "requires": ["Array_Get", "EX_IntConst(Value=0)"],
                               "meaning": "Array_Get(0) takes first WB_MainGame widget"},
            "pop_coin_ui_virtual": {"offset": 310, "requires": ["VirtualFunctionName=Pop Coin UI"],
                                    "meaning": "calls WB_MainGame.Pop Coin UI"},
            "delay_half": {"offset": 346, "requires": ["KismetSystemLibrary:Delay", "EX_FloatConst(Value=0.5)",
                                                       "EX_SkipOffsetConst(Value=26)"],
                           "meaning": "Delay(0.5s), SkipOffset=26"},
            "resume_get_main_subsystem": {"offset": 26, "requires": ["GetWorldSubsystem", "BCS_MainGameSubsystem"],
                                          "meaning": "resume @26: GetWorldSubsystem(BCS_MainGameSubsystem)"},
            "calc_victory_coin_reward": {"offset": 56, "requires": ["BCS_MainGameSubsystem:CalcVictoryCoinReward"],
                                         "meaning": "CalcVictoryCoinReward()"},
            "get_player_progress": {"offset": 106, "requires": ["GetGameInstanceSubsystem", "BCS_PlayerProgressSubsystem"],
                                    "meaning": "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem)"},
            "add_coin": {"offset": 136, "requires": ["BCS_PlayerProgressSubsystem:AddCoin"],
                         "meaning": "AddCoin(reward)"},
            "jump_finish": {"offset": 177, "requires": ["CodeOffset=15"],
                            "meaning": "jump to FinishExecute @15"},
            "finish_execute": {"offset": 15, "requires": ["CBS_Command:FinishExecute"],
                               "meaning": "CBS_Command::FinishExecute()"},
        },
    )
    pinned_total += len(add_pins)
    add_ub = ubergraph_statements(add)
    timeline_refs = []
    for _e in add.get("exports", []):
        for s in _e.get("kismet") or []:
            if re.search(r"Timeline|CurveFloat", s):
                timeline_refs.append(compact(s)[:160])
    result["assets"]["AddCoinBattleWin"] = {
        "file": add["file"],
        "package": add.get("package"),
        "export_count": add.get("export_count"),
        "function_entries": add_entries,
        "pinned_statements": add_pins,
        "facts": {
            "entry_offset": 182,
            "ubergraph_statement_count": len(add_ub),
            "calls_cbs_command_execute_at_entry": True,
            "enumerates_wb_maingame_widgets": True,
            "calls_wb_maingame_pop_coin_ui": True,
            "latent_delay": {"seconds": 0.5, "skip_offset": 26},
            "resume_calls_calc_victory_coin_reward": True,
            "adds_reward_via_player_progress_add_coin": True,
            "finish_execute_on_resume": True,
            "timeline_or_curve_references": timeline_refs,
            "has_timeline_or_curve": bool(timeline_refs),
        },
    }

    # ------------------------------------------------------------------
    # BP_ChobiCommand_HideCoinUI
    # ------------------------------------------------------------------
    hide = loaded["HideCoinUI"]
    hide_entries = export_function_entries(hide)
    hide_pins = pin_statements(
        hide,
        {
            "execute_entry": {"offset": 279, "requires": ["CodeOffset=264"],
                              "meaning": "Execute export entry 279 jumps to 264"},
            "cbs_execute": {"offset": 264, "requires": ["CBS_Command:Execute"],
                            "meaning": "CBS_Command::Execute()"},
            "get_all_widgets": {"offset": 25, "requires": ["GetAllWidgetsOfClass"],
                                "meaning": "GetAllWidgetsOfClass call starts"},
            "wb_maingame_class": {"offset": 36, "requires": ["GetAllWidgetsOfClass", "WB_MainGame_C"],
                                  "meaning": "GetAllWidgetsOfClass(WB_MainGame_C, true)"},
            "array_not_empty": {"offset": 88, "requires": ["Array_IsNotEmpty"],
                                "meaning": "Array_IsNotEmpty(found widgets)"},
            "jump_if_empty": {"offset": 139, "requires": ["JumpIfNot", "CodeOffset=249"],
                              "meaning": "if empty jump to FinishExecute @249"},
            "array_get_zero": {"offset": 153, "requires": ["Array_Get", "EX_IntConst(Value=0)"],
                               "meaning": "Array_Get(0)"},
            "out_coin_ui_virtual": {"offset": 208, "requires": ["VirtualFunctionName=Out Coin UI"],
                                    "meaning": "calls WB_MainGame.Out Coin UI"},
            "jump_finish_nonempty": {"offset": 244, "requires": ["CodeOffset=10"],
                                     "meaning": "non-empty branch jumps to FinishExecute @10"},
            "finish_execute_nonempty": {"offset": 10, "requires": ["CBS_Command:FinishExecute"],
                                        "meaning": "FinishExecute()"},
            "finish_execute_empty": {"offset": 249, "requires": ["CBS_Command:FinishExecute"],
                                     "meaning": "FinishExecute() when no WB_MainGame widget"},
            "return": {"offset": 284, "requires": ["EX_Return"],
                       "meaning": "ubergraph return"},
        },
    )
    pinned_total += len(hide_pins)
    hide_ub = ubergraph_statements(hide)
    hide_virtuals = sorted(
        {
            m.group(1).strip()
            for _i, _o, s in hide_ub
            for m in [re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", s)]
            if m
        }
    )
    hide_forbidden = []
    for _i, off, s in hide_ub:
        if re.search(r"RemoveFromParent|SetVisibility|Collapsed|Hidden\b", s):
            hide_forbidden.append({"offset": off, "opcode": stmt_opcode(s)})
    result["assets"]["HideCoinUI"] = {
        "file": hide["file"],
        "package": hide.get("package"),
        "export_count": hide.get("export_count"),
        "function_entries": hide_entries,
        "pinned_statements": hide_pins,
        "facts": {
            "entry_offset": 279,
            "ubergraph_statement_count": len(hide_ub),
            "enumerates_wb_maingame_widgets": True,
            "guards_on_array_is_not_empty": True,
            "virtual_calls_in_ubergraph": hide_virtuals,
            "calls_wb_maingame_out_coin_ui": True,
            "remove_from_parent_or_visibility_refs": hide_forbidden,
            "hides_wb_maingame_widget_directly": False,
        },
    }

    # ------------------------------------------------------------------
    # WB_MainGame (Pop Coin UI / Out Coin UI target)
    # ------------------------------------------------------------------
    wb = loaded["WB_MainGame"]
    wb_entries = export_function_entries(wb)
    wb_pins = pin_statements(
        wb,
        {
            "pop_coin_ui_entry": {"offset": 60, "requires": ["VirtualFunctionName=Start", "WB_Coin"],
                                  "meaning": "Pop Coin UI entry 60 calls WB_Coin.Start"},
            "out_coin_ui_entry": {"offset": 15, "requires": ["VirtualFunctionName=End", "WB_Coin"],
                                  "meaning": "Out Coin UI entry 15 calls WB_Coin.End"},
            "return": {"offset": 97, "requires": ["EX_Return"],
                       "meaning": "ubergraph return"},
        },
    )
    pinned_total += len(wb_pins)
    wb_ub = ubergraph_statements(wb)
    wb_virtuals = [
        {"offset": off, "virtual": m.group(1).strip()}
        for _i, off, s in wb_ub
        for m in [re.search(r"VirtualFunctionName=([A-Za-z0-9_ ]+)", s)]
        if m
    ]
    result["assets"]["WB_MainGame"] = {
        "file": wb["file"],
        "package": wb.get("package"),
        "export_count": wb.get("export_count"),
        "function_entries": wb_entries,
        "pinned_statements": wb_pins,
        "facts": {
            "pop_coin_ui_entry": wb_entries.get("Pop Coin UI"),
            "out_coin_ui_entry": wb_entries.get("Out Coin UI"),
            "pop_coin_ui_calls_wb_coin_start": True,
            "out_coin_ui_calls_wb_coin_end": True,
            "ubergraph_virtual_calls": wb_virtuals,
            "ubergraph_statement_count": len(wb_ub),
        },
    }

    # ------------------------------------------------------------------
    # GA_MainGameState_BustBartender
    # ------------------------------------------------------------------
    bb = loaded["BustBartender"]
    bb_entries = export_function_entries(bb)
    bb_ub = ubergraph_statements(bb)
    cfg = build_cfg(bb_ub)
    function_names = set(bb_entries)
    lv_edges = local_virtual_edges(bb_ub, function_names)

    bb_pins = pin_statements(
        bb,
        {
            "k2_get_main_subsystem": {"offset": 6087, "requires": ["GetWorldSubsystem", "BCS_MainGameSubsystem"],
                                      "meaning": "K2_ActivateAbility gets BCS_MainGameSubsystem"},
            "k2_gate_jump": {"offset": 6117, "requires": ["JumpIfNot", "bIsRecoverCoinFlip", "CodeOffset=6168"],
                             "meaning": "if !bIsRecoverCoinFlip -> @6168; else fall through to @6153"},
            "k2_start_coinflip": {"offset": 6153, "requires": ["VirtualFunctionName=Start CoinFlip"],
                                  "meaning": "bIsRecoverCoinFlip true -> local Start CoinFlip"},
            "k2_bust": {"offset": 6168, "requires": ["VirtualFunctionName=Bust"],
                        "meaning": "bIsRecoverCoinFlip false -> local Bust"},
            "bust_entry": {"offset": 6909, "requires": ["CodeOffset=6183"],
                           "meaning": "Bust export entry 6909 jumps to 6183"},
            "mark_fam_won": {"offset": 4349, "requires": ["BCS_PlayerProgressSubsystem:MarkFamWon"],
                             "meaning": "PlayerProgress.MarkFamWon() returns bool into CallFunc_MarkFamWon_ReturnValue"},
            "mark_fam_won_to_bool": {"offset": 4391, "requires": ["CallFunc_MarkFamWon_ReturnValue", "Temp_bool_Variable"],
                                     "meaning": "Temp_bool_Variable = MarkFamWon return value"},
            "script_cs_event_010_00": {"offset": 4410, "requires": ["CS_EVENT_010_00"],
                                       "meaning": "Temp_object_Variable_1 = CS_EVENT_010_00"},
            "script_cs_battle_win": {"offset": 4429, "requires": ["CS_Battle_Win"],
                                     "meaning": "Temp_object_Variable_2 = CS_Battle_Win"},
            "run_script_async_select": {"offset": 4546, "requires": ["CBS_AsyncAction_RunScript:RunScriptAsync",
                                                                     "EX_SwitchValue", "EX_True()", "EX_False()",
                                                                     "Temp_bool_Variable", "Temp_object_Variable_1",
                                                                     "Temp_object_Variable_2"],
                                        "meaning": "RunScriptAsync(SwitchValue(Index=MarkFamWon return; false->CS_Battle_Win, true->CS_EVENT_010_00))"},
            "run_script_activate": {"offset": 4926, "requires": ["VirtualFunctionName=Activate", "CallFunc_RunScriptAsync_ReturnValue"],
                                    "meaning": "Activate the async script action"},
            "pop_after_run_script": {"offset": 4962, "requires": ["EX_PopExecutionFlow"],
                                     "meaning": "return; WB_CoinFlip @4963 is NOT reached"},
            "coinflip_create": {"offset": 4963, "requires": ["WB_CoinFlip_C", "Create"],
                                "meaning": "Create WB_CoinFlip_C"},
            "coinflip_add_viewport": {"offset": 5035, "requires": ["AddToViewport", "EX_IntConst(Value=0)"],
                                      "meaning": "WB_CoinFlip.AddToViewport(0)"},
            "coinflip_bind_onpressed": {"offset": 7170, "requires": ["BindDelegate", "OnPressed_Event"],
                                        "meaning": "bind WB_CoinFlip.OnPressed -> OnPressed_Event"},
            "start_coinflip_entry": {"offset": 7297, "requires": ["CodeOffset=7160"],
                                     "meaning": "Start CoinFlip export entry 7297 -> 7160"},
            "coinflip_onpressed_remove": {"offset": 7235, "requires": ["VirtualFunctionName=RemoveFromParent"],
                                          "meaning": "OnPressed_Event removes WB_CoinFlip"},
            "coinflip_onpressed_result": {"offset": 7282, "requires": ["VirtualFunctionName=Result"],
                                          "meaning": "OnPressed_Event calls Result"},
            "start_select_reward_entry": {"offset": 7302, "requires": ["PushingAddress=5574"],
                                          "meaning": "Start Select Reward Item export entry 7302"},
            "spawn_bp_skillitem": {"offset": 3328, "requires": ["BP_SkillItem_C", "BeginDeferredActorSpawnFromClass"],
                                   "meaning": "spawns BP_SkillItem_C (Start Select Reward Item body)"},
            "winitemdrop_timeline": {"offset": 3758, "requires": ["CurveFloat_WinItemDrop", "TimelineFloat"],
                                     "meaning": "TimelineFloat(CurveFloat_WinItemDrop) inside Start Select Reward Item body"},
            "event_selected_cast": {"offset": 5736, "requires": ["K2Node_DynamicCast_AsBP_Skill_Item_1", "Selected SkillItem"],
                                    "meaning": "EventReceived_344...: Selected SkillItem cast to BP_SkillItem"},
            "event_bisspecial_branch": {"offset": 5755, "requires": ["JumpIfNot", "bIsSpecial", "CodeOffset=5828"],
                                         "meaning": "if !bIsSpecial -> @5828 PopCoin; else @5813 Choise Get Special Item"},
            "event_special_call": {"offset": 5813, "requires": ["VirtualFunctionName=Choise Get Special Item"],
                                   "meaning": "bIsSpecial true -> Choise Get Special Item"},
            "event_popcoin_call": {"offset": 5828, "requires": ["VirtualFunctionName=PopCoin"],
                                   "meaning": "bIsSpecial false -> local PopCoin"},
            "event_camera_fade_out": {"offset": 5895, "requires": ["StartCameraFade", "EX_FloatConst(Value=2)"],
                                      "meaning": "StartCameraFade(0,1,2,black,false,true)"},
            "event_delay_two": {"offset": 5982, "requires": ["KismetSystemLibrary:Delay", "EX_FloatConst(Value=2)",
                                                             "EX_SkipOffsetConst(Value=1742)"],
                                "meaning": "Delay(2.0), SkipOffset=1742"},
            "event_after_delay_push": {"offset": 1742, "requires": ["PushingAddress=2246"],
                                       "meaning": "post-fade loop block entry"},
            "event_camera_fade_in": {"offset": 2246, "requires": ["GetPlayerCameraManager"],
                                     "meaning": "camera fade-in setup"},
            "event_get_search_mode": {"offset": 2359, "requires": ["BCS_SearchModeSubsystem"],
                                      "meaning": "GetWorldSubsystem(BCS_SearchModeSubsystem)"},
            "event_search_mode_start": {"offset": 2389, "requires": ["BCS_SearchModeSubsystem:Start", "EX_True()", "EX_False()"],
                                        "meaning": "SearchMode Start(true,false)"},
            "popcoin_body_entry": {"offset": 8364, "requires": ["GetAllWidgetsOfClass"],
                                   "meaning": "PopCoin function body starts GetAllWidgetsOfClass"},
            "popcoin_wb_maingame": {"offset": 8375, "requires": ["WB_MainGame_C"],
                                    "meaning": "PopCoin enumerates WB_MainGame_C"},
            "popcoin_pop_coin_ui": {"offset": 8482, "requires": ["VirtualFunctionName=Pop Coin UI"],
                                    "meaning": "PopCoin calls Pop Coin UI"},
            "popcoin_delay_half": {"offset": 8518, "requires": ["KismetSystemLibrary:Delay", "EX_FloatConst(Value=0.5)",
                                                                "EX_SkipOffsetConst(Value=1536)"],
                                   "meaning": "PopCoin Delay(0.5), SkipOffset=1536"},
            "popcoin_resume_progress": {"offset": 1536, "requires": ["BCS_PlayerProgressSubsystem"],
                                        "meaning": "PopCoin resume gets PlayerProgress subsystem"},
            "popcoin_calc_reward": {"offset": 1596, "requires": ["BCS_MainGameSubsystem:CalcVictoryCoinReward"],
                                    "meaning": "PopCoin calls CalcVictoryCoinReward"},
            "popcoin_add_coin": {"offset": 1646, "requires": ["BCS_PlayerProgressSubsystem:AddCoin"],
                                 "meaning": "PopCoin calls AddCoin"},
            "popcoin_delay_three": {"offset": 1687, "requires": ["KismetSystemLibrary:Delay", "EX_FloatConst(Value=3)",
                                                                 "EX_SkipOffsetConst(Value=1367)"],
                                    "meaning": "PopCoin Delay(3.0), SkipOffset=1367"},
            "popcoin_resume_widgets": {"offset": 1367, "requires": ["GetAllWidgetsOfClass"],
                                       "meaning": "PopCoin resume enumerates widgets"},
            "popcoin_out_coin_ui": {"offset": 1485, "requires": ["VirtualFunctionName=Out Coin UI"],
                                    "meaning": "PopCoin calls Out Coin UI"},
            "popcoin_on_pressed_accept": {"offset": 1521, "requires": ["VirtualFunctionName=OnPressedAccept"],
                                          "meaning": "PopCoin calls OnPressedAccept"},
        },
    )
    pinned_total += len(bb_pins)

    anchors = {
        "mark_fam_won@4349": 4349,
        "mark_fam_won_to_bool@4391": 4391,
        "script_cs_event_010_00@4410": 4410,
        "script_cs_battle_win@4429": 4429,
        "run_script_async_select@4546": 4546,
        "run_script_activate@4926": 4926,
        "coinflip_create@4963": 4963,
        "coinflip_add_viewport@5035": 5035,
        "coinflip_bind_onpressed@7170": 7170,
        "coinflip_onpressed_remove@7235": 7235,
        "coinflip_result@7282": 7282,
        "popcoin_call@5828": 5828,
        "special_call@5813": 5813,
        "spawn_bp_skillitem@3328": 3328,
        "winitemdrop_timeline@3758": 3758,
        "popcoin_body_entry@8364": 8364,
        "popcoin_pop_coin_ui@8482": 8482,
        "popcoin_calc_reward@1596": 1596,
        "popcoin_add_coin@1646": 1646,
        "popcoin_out_coin_ui@1485": 1485,
        "popcoin_on_pressed_accept@1521": 1521,
        "event_camera_fade_out@5895": 5895,
        "event_search_mode_start@2389": 2389,
        "k2_activate_fallback_bust@6168": 6168,
        "k2_activate_start_coinflip@6153": 6153,
        "bust_entry_jump@6909": 6909,
        "start_coinflip_jump@7297": 7297,
        "start_select_reward_entry@7302": 7302,
        "popcoin_body_start@8364": 8364,
    }
    # verify each anchor offset exists in ubergraph
    for label, off in anchors.items():
        if off not in cfg["by_off"]:
            raise AssertionError(f"anchor {label} @{off} not found in ubergraph")

    reach = {}
    reached_any = {}
    for fname, ent in sorted(bb_entries.items(), key=lambda kv: (kv[1] is None, kv[1] or 0, kv[0])):
        if ent is None:
            reach[fname] = {"entry": None, "reachable": None, "states": 0}
            continue
        reached_offsets, states = cfg["walk"](ent)
        reach[fname] = {
            "entry": ent,
            "state_count": states,
            "reaches": {label: (off in reached_offsets) for label, off in anchors.items()},
        }
        for off in reached_offsets:
            reached_any.setdefault(off, []).append(fname)

    target_callers = {}
    for label, off in anchors.items():
        target_callers[label] = sorted(reached_any.get(off, []))

    # Expected provenance of key behaviours (proved by CFG attribute, not by
    # hand): verify them here so the script fails if the model/raw data drifts.
    def callers_of(label):
        return target_callers[label]

    assert callers_of("mark_fam_won@4349") == ["Bust"], callers_of("mark_fam_won@4349")
    assert callers_of("run_script_async_select@4546") == ["Bust"], callers_of("run_script_async_select@4546")
    assert callers_of("coinflip_create@4963") == ["Start CoinFlip"], callers_of("coinflip_create@4963")
    assert callers_of("coinflip_add_viewport@5035") == ["Start CoinFlip"], callers_of("coinflip_add_viewport@5035")
    assert callers_of("winitemdrop_timeline@3758") == ["Start Select Reward Item"], callers_of("winitemdrop_timeline@3758")
    assert callers_of("spawn_bp_skillitem@3328") == ["Start Select Reward Item"], callers_of("spawn_bp_skillitem@3328")
    assert callers_of("popcoin_call@5828") == ["EventReceived_344672E54150CD98197E418DAF8970EC"], callers_of("popcoin_call@5828")
    assert callers_of("popcoin_calc_reward@1596") == ["PopCoin"], callers_of("popcoin_calc_reward@1596")
    assert callers_of("popcoin_add_coin@1646") == ["PopCoin"], callers_of("popcoin_add_coin@1646")
    assert callers_of("popcoin_out_coin_ui@1485") == ["PopCoin"], callers_of("popcoin_out_coin_ui@1485")

    # Body-internal reachability from each function entry that is supposed
    # to reach it: sanity that PopCoin reaches all its pinned offsets.
    popcoin_reaches = reach["PopCoin"]["reaches"]
    for label in (
        "popcoin_pop_coin_ui@8482",
        "popcoin_calc_reward@1596",
        "popcoin_add_coin@1646",
        "popcoin_out_coin_ui@1485",
        "popcoin_on_pressed_accept@1521",
        "popcoin_body_entry@8364",
    ):
        assert popcoin_reaches[label], f"PopCoin CFG does not reach {label}"

    result["assets"]["BustBartender"] = {
        "file": bb["file"],
        "package": bb.get("package"),
        "export_count": bb.get("export_count"),
        "function_entries": bb_entries,
        "key_statements": bb_pins,
        "reachability": {
            "model": (
                "static CFG over ExecuteUbergraph_GA_MainGameState_BustBartender statements; "
                "EX_Jump/JumpIfNot CodeOffset edges; Push/PopExecutionFlow stack; latent "
                "KismetSystemLibrary:Delay EX_SkipOffsetConst resume edges (over-approximation: "
                "resume and fall-through both kept); local virtual function calls are NOT followed "
                "through their bodies except via their own function entry row."
            ),
            "anchors": anchors,
            "by_entry": reach,
            "target_callers": target_callers,
            "local_virtual_edges": lv_edges,
        },
        "facts": {
            "recover_gate": {
                "condition_property": "BCS_MainGameSubsystem.bIsRecoverCoinFlip",
                "check_offset": 6117,
                "false_branch": {"offset": 6168, "local_call": "Bust"},
                "true_branch": {"offset": 6153, "local_call": "Start CoinFlip"},
                "default_path_shows_coinflip": False,
                "coinflip_created_only_in_start_coinflip": True,
                "live_snapshot_reference": "analysis/rev/snapshots/bar_round.jsonl (bIsRecoverCoinFlip=false)",
            },
            "script_selection_polarity": {
                "mark_fam_won_call_offset": 4349,
                "mark_fam_won_result_to_bool_offset": 4391,
                "switch_offset": 4546,
                "switch_index": "Temp_bool_Variable = MarkFamWon() return value",
                "true_case": {"case": "EX_True()", "script": "CS_EVENT_010_00", "object_offset": 4410},
                "false_case": {"case": "EX_False()", "script": "CS_Battle_Win", "object_offset": 4429},
                "semantics": "MarkFamWon returns true when this call newly set the fam-won flag; true -> CS_EVENT_010_00, false -> CS_Battle_Win",
                "exe_mark_fam_won_va": "0x144e0d530",
                "exe_mark_fam_won_helper_va": "0x144e106f0",
                "exe_mark_fam_won_semantics": (
                    "returns al=0 when save+0x1b8 already 1 (already won); "
                    "otherwise sets save+0x1b8 and returns al=1 (first win)"
                ),
            },
            "win_item_drop": {
                "timeline_offset": 3758,
                "curve": "CurveFloat_WinItemDrop",
                "reached_only_from": callers_of("winitemdrop_timeline@3758"),
                "present_in_add_coin_battle_win": False,
                "present_in_hide_coin_ui": False,
                "present_in_cs_battle_win_or_event_010_00_path": False,
                "semantics": "CurveFloat_WinItemDrop TimelineFloat belongs only to Start Select Reward Item reward spawn (@3328 BP_SkillItem_C spawn -> @3758 TimelineFloat)",
            },
            "hide_coin_ui": {
                "script_command_asset": "BP_ChobiCommand_HideCoinUI",
                "calls_wb_maingame_virtual": "Out Coin UI",
                "wb_maingame_out_coin_ui_entry": wb_entries.get("Out Coin UI"),
                "wb_maingame_out_coin_ui_calls": "WB_Coin.End",
                "hides_wb_maingame_widget_directly": False,
                "semantics": "HideCoinUI calls WB_MainGame.Out Coin UI (which calls WB_Coin.End); it never hides/removes WB_MainGame",
            },
            "add_coin_battle_win": {
                "sequence": [
                    "CBS_Command::Execute @182",
                    "GetAllWidgetsOfClass(WB_MainGame_C, true) @192/@203",
                    "Array_Get(0) @255",
                    "WB_MainGame.Pop Coin UI @310",
                    "Delay(0.5) SkipOffset=26 @346",
                    "resume @26 GetWorldSubsystem(BCS_MainGameSubsystem)",
                    "CalcVictoryCoinReward @56",
                    "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem) @106",
                    "AddCoin(reward) @136",
                    "jump 15 @177 FinishExecute @15",
                ],
                "timeline_or_curve": [],
                "semantics": "AddCoinBattleWin pops coin UI, waits 0.5s, then awards CalcVictoryCoinReward via PlayerProgress.AddCoin; no timeline/sequence is played and WB_MainGame is not hidden",
            },
            "popcoin_continuation": {
                "call_site": "EventReceived_344672E54150CD98197E418DAF8970EC @5828 (bIsSpecial=false)",
                "call_test": "@5755 JumpIfNot bIsSpecial -> @5828 PopCoin; true -> @5813 Choise Get Special Item",
                "body_sequence": [
                    "GetAllWidgetsOfClass(WB_MainGame_C) @8364/@8375",
                    "WB_MainGame.Pop Coin UI @8482",
                    "Delay(0.5) SkipOffset=1536 @8518",
                    "resume @1536 CalcVictoryCoinReward @1596 AddCoin @1646",
                    "Delay(3.0) SkipOffset=1367 @1687",
                    "resume @1367 Out Coin UI @1485 OnPressedAccept @1521",
                ],
                "post_event_sequence": [
                    "camera fade out @5895",
                    "Delay(2.0) SkipOffset=1742 @5982",
                    "loop Reward Skill Item Actors @1742/@1747..@2246 camera fade in",
                    "BCS_SearchModeSubsystem.Start(true,false) @2359/@2389",
                ],
                "double_award_note": (
                    "Both BP_ChobiCommand_AddCoinBattleWin (@136) and GA PopCoin (@1646) call "
                    "CalcVictoryCoinReward+AddCoin in the original blueprints; static CFG cannot "
                    "prove whether both execute in one battle. Live-original runtime capture "
                    "remains required (BLOCKED)."
                ),
            },
            "on_completed_callbacks": (
                "RunScriptAsync OnCompleted/OnAborted/OnFailed function entries 4279/4259/4239 "
                "each just pop/return in this asset (pinned offsets in function_entries)."
            ),
        },
    }

    # ------------------------------------------------------------------
    # Derived semantics summary used by probe/tests/docs
    # ------------------------------------------------------------------
    result["derived_semantics"] = {
        "f2_bust_bartender_first_win_script": "CS_EVENT_010_00",
        "f2_bust_bartender_already_won_script": "CS_Battle_Win",
        "f2_mark_fam_won_true_means": "newly won (first win)",
        "f2_default_bust_path_shows_wb_coinflip": False,
        "f2_wb_coinflip_shown_only_when": "bIsRecoverCoinFlip == true (Start CoinFlip path)",
        "f1_f2_winitemdrop_sequence_allowed_on_coin_award_path": False,
        "f1_f2_winitemdrop_belongs_to": "Start Select Reward Item @7302 -> @3328 -> @3758",
        "hide_coin_ui_effect": "WB_MainGame.Out Coin UI -> WB_Coin.End (not hide/remove WB_MainGame)",
        "add_coin_battle_win_effect": "WB_MainGame.Pop Coin UI -> Delay 0.5 -> CalcVictoryCoinReward -> AddCoin; no timeline",
        "popcoin_effect": "Pop Coin UI -> Delay 0.5 -> CalcVictoryCoinReward -> AddCoin -> Delay 3.0 -> Out Coin UI -> OnPressedAccept",
        "double_award_between_script_and_popcoin": "BLOCKED_ON_LIVE_ORIGINAL_RUNTIME_CAPTURE",
        "evidence_anchors": {
            "mark_fam_won_switch": "BustBartender @4349/@4391/@4410/@4429/@4546",
            "recover_coinflip_gate": "BustBartender @6117/@6153/@6168",
            "coinflip_creation": "BustBartender @4963/@5035 (Start CoinFlip @7297 only)",
            "winitemdrop": "BustBartender @3758 (Start Select Reward Item @7302 only)",
            "hide_coin_ui": "HideCoinUI @208 Out Coin UI; WB_MainGame @15 End",
            "add_coin_battle_win": "AddCoinBattleWin @310/@346/@56/@136",
            "popcoin": "BustBartender @5755/@5828/@8364/@8482/@8518/@1596/@1646/@1687/@1485/@1521",
        },
    }

    result["self_check"] = {
        "pinned_statement_count": pinned_total,
        "pinned_offsets_verified": True,
        "reachability_invariants_verified": True,
        "passed": True,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, indent=1, ensure_ascii=True) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out_path} ({len(text)} bytes)")
    print(f"pinned_statements={pinned_total}")
    print(f"by_entry_callers_winitemdrop={callers_of('winitemdrop_timeline@3758')}")
    print(f"by_entry_callers_coinflip={callers_of('coinflip_create@4963')}")
    print(f"by_entry_callers_markfamwon={callers_of('mark_fam_won@4349')}")
    print(f"by_entry_callers_popcoin={callers_of('popcoin_call@5828')}")
    print(f"by_entry_callers_popcoin_addcoin={callers_of('popcoin_add_coin@1646')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
