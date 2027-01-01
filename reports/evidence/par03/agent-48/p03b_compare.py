#!/usr/bin/env python3
"""par03 P03-B evidence comparison (agent-48 helper, row P03-B).

Compares the candidate main-game result/session controller (pinned
origin/agent-2/p95 @ 2c594d42) against the recovered original-game evidence:

  * analysis/gameplay/bar_state_machine_recovered.json  (22 states / 42 transitions)
  * analysis/gameplay/event_scripts_decoded.json        (UE event-script exports/exec order)
  * analysis/gameplay/scoring.json                      (legacy p07 blueprint logic)
  * analysis/gameplay/scoring_recovered.json            (p07 recovered dossier items)
  * src/gameplay/scoring_recovered_data.inc             (kResultFlowJson native/bytecode evidence)
  * p03b_session_probe_output.txt                       (raw host probe output, produced by
                                                         p03b_session_probe.cpp built against
                                                         the candidate pin)

Outputs a deterministic JSON summary (no timestamps) and exits non-zero if any
core evidence assertion fails. Pure standard library.

Usage:
  python p03b_compare.py --candidate-tree <wt_par03_a48> \
      --probe-output p03b_session_probe_output.txt \
      --json-out p03b_evidence_summary.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FOCUS_SCRIPTS = [
    "CS_Battle_Draw",
    "CS_Battle_Lose",
    "CS_Battle_Win",
    "CS_Battle_GameOver",
    "CS_EVENT_010_00",
    "CS_EVENT_020_00",
]

# Command classes that touch result/coin/ending/session progression.
RESULT_CLASS_PREFIXES = (
    "BP_ChobiCommand_AddCoinBattleWin",
    "BP_ChobiCommand_HideCoinUI",
    "BCS_ChobiCommand_HideOverkillBonus",
    "BCS_ChobiCommand_ShowOverkillBonus",
    "BCS_ChobiCommand_ShowLevelUp",
    "BCS_ChobiCommand_StartSearchMode",
    "BCS_ChobiCommand_RestartMainGame",
    "BCS_ChobiCommand_ShowGrowthScreen",
    "BCS_ChobiCommand_AchieveEnding",
    "BCS_ChobiCommand_ShowEnding",
    "BCS_ChobiCommand_HideEnding",
)

SCRIPT_EXPECTED_UNCONDITIONAL = {
    "CS_Battle_Draw": [
        ("BP_ChobiCommand_AddCoinBattleWin", 26),
        ("BP_ChobiCommand_HideCoinUI", 30),
        ("BCS_ChobiCommand_RestartMainGame", 45),
    ],
    "CS_Battle_Win": [
        ("BP_ChobiCommand_AddCoinBattleWin", 26),
        ("BP_ChobiCommand_HideCoinUI", 53),
        ("BCS_ChobiCommand_HideOverkillBonus", 54),
        ("BCS_ChobiCommand_ShowLevelUp", 60),
    ],
    "CS_EVENT_010_00": [
        ("BP_ChobiCommand_AddCoinBattleWin", 8),
        ("BP_ChobiCommand_HideCoinUI", 20),
        ("BCS_ChobiCommand_HideOverkillBonus", 21),
        ("BP_ChobiCommand_HideCoinUI", 41),
        ("BCS_ChobiCommand_ShowLevelUp", 44),
    ],
    "CS_Battle_GameOver": [
        ("BCS_ChobiCommand_AchieveEnding", 5),
        ("BCS_ChobiCommand_ShowEnding", 7),
        ("BCS_ChobiCommand_HideEnding", 18),
    ],
    "CS_Battle_Lose": [
        ("BCS_ChobiCommand_StartSearchMode", 18),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_inc_json(path: Path, var_name: str):
    text = path.read_text(encoding="utf-8")
    pattern = (
        r"const\s+char\*\s+" + re.escape(var_name) + r"\s*=\s*R\"DGJSON\((.*?)\)DGJSON\""
    )
    m = re.search(pattern, text, re.S)
    if not m:
        raise AssertionError(f"{var_name} not found in {path}")
    return json.loads(m.group(1))


def resolve_ref(package_index: int, name: str, by_index: dict) -> dict | None:
    e = by_index.get(package_index - 1)
    if e is None:
        return None
    if e.get("name") != name:
        # Fall back to a unique name match.
        matches = [x for x in by_index.values() if x.get("name") == name]
        if len(matches) == 1:
            return matches[0]
        return None
    return e


def ref_class(entry: dict, by_index: dict) -> str:
    target = resolve_ref(entry.get("package_index", -1), entry.get("name", ""), by_index)
    return target.get("class_name", "") if target else ""


def prop_value(export: dict, name: str):
    for p in export.get("properties") or []:
        if p.get("name") == name:
            return p.get("value")
    return None


def audit_event_scripts(decoded: dict) -> dict:
    assets = {}
    for a in decoded.get("assets", []):
        name = a.get("asset_path", "").rsplit("/", 1)[-1]
        if name in FOCUS_SCRIPTS:
            assets[name] = a

    out = {"focus_scripts": FOCUS_SCRIPTS, "scripts": {}}
    for name in FOCUS_SCRIPTS:
        if name not in assets:
            raise AssertionError(f"decoded event script missing: {name}")
        a = assets[name]
        exports = a["exports"]
        by_index = {e["export_index"]: e for e in exports}
        root_idx = a["root_export_index"]
        root = by_index[root_idx]
        root_cmds = prop_value(root, "Commands") or []
        exec_order = a.get("execution_order_export_indices") or []
        exec_pos = {idx: pos for pos, idx in enumerate(exec_order)}

        top = []
        for entry in root_cmds:
            target = resolve_ref(entry.get("package_index", -1), entry.get("name", ""), by_index)
            if target is None:
                raise AssertionError(f"{name}: cannot resolve root command {entry}")
            eidx = target["export_index"]
            top.append(
                {
                    "exec_index": exec_pos.get(eidx),
                    "export_index": eidx,
                    "name": target.get("name"),
                    "class_name": target.get("class_name"),
                    "outer_export_index": target.get("outer_export_index"),
                }
            )

        result_cmds = []
        for entry in top:
            cls = entry.get("class_name") or ""
            if any(cls.startswith(p) for p in RESULT_CLASS_PREFIXES):
                target = by_index[entry["export_index"]]
                referrers = []
                for other in exports:
                    if other["export_index"] in (root_idx, target["export_index"]):
                        continue
                    blob = json.dumps(other, ensure_ascii=False)
                    if target["name"] in blob:
                        referrers.append(
                            {
                                "export_index": other["export_index"],
                                "name": other.get("name"),
                                "class_name": other.get("class_name"),
                            }
                        )
                props = {}
                for p in target.get("properties") or []:
                    if p.get("name") in ("Auto",):
                        continue
                    props[p.get("name")] = p.get("value")
                result_cmds.append(
                    {
                        **entry,
                        "properties": props,
                        "referrers_outside_root": referrers,
                        "unconditional_top_level": len(referrers) == 0,
                    }
                )

        # Condition wrappers (Switch / If) and what they gate.
        wrappers = []
        for e in exports:
            cls = e.get("class_name") or ""
            if cls in ("CBS_Command_Switch", "CBS_Command_If"):
                info = {"export_index": e["export_index"], "name": e.get("name"), "class_name": cls}
                if cls == "CBS_Command_Switch":
                    cases = []
                    for c in prop_value(e, "Cases") or []:
                        ce = resolve_ref(c.get("package_index", -1), c.get("name", ""), by_index)
                        if ce is None:
                            cases.append({"ref": c, "resolved": False})
                            continue
                        conds = []
                        for cond in prop_value(ce, "Conditions") or []:
                            cond_exp = resolve_ref(
                                cond.get("package_index", -1), cond.get("name", ""), by_index
                            )
                            conds.append(
                                {
                                    "name": cond.get("name"),
                                    "class_name": cond_exp.get("class_name") if cond_exp else None,
                                    "properties": {
                                        p.get("name"): p.get("value")
                                        for p in (cond_exp.get("properties") or [])
                                    }
                                    if cond_exp
                                    else {},
                                }
                            )
                        case_cmds = []
                        for cc in prop_value(ce, "Commands") or []:
                            tgt = resolve_ref(cc.get("package_index", -1), cc.get("name", ""), by_index)
                            case_cmds.append(
                                {
                                    "name": cc.get("name"),
                                    "class_name": tgt.get("class_name") if tgt else None,
                                }
                            )
                        cases.append(
                            {
                                "export_index": ce["export_index"],
                                "name": ce.get("name"),
                                "conditions": conds,
                                "commands": case_cmds,
                            }
                        )
                    info["cases"] = cases
                else:
                    info["conditions"] = [
                        {
                            "name": c.get("name"),
                            "class_name": ref_class(c, by_index),
                        }
                        for c in prop_value(e, "Conditions") or []
                    ]
                    for key in ("ThenCommands", "ElseCommands"):
                        info[key] = [
                            {
                                "name": c.get("name"),
                                "class_name": ref_class(c, by_index),
                            }
                            for c in prop_value(e, key) or []
                        ]
                wrappers.append(info)

        out["scripts"][name] = {
            "root_export_index": root_idx,
            "top_level_command_count": len(top),
            "execution_order_count": len(exec_order),
            "result_commands": result_cmds,
            "wrappers": wrappers,
        }
    return out


def check_script_baselines(script_audit: dict) -> None:
    for script, expected in SCRIPT_EXPECTED_UNCONDITIONAL.items():
        got = script_audit["scripts"][script]["result_commands"]
        for cls_prefix, exec_index in expected:
            matches = [
                c
                for c in got
                if (c.get("class_name") or "").startswith(cls_prefix)
                and c.get("exec_index") == exec_index
            ]
            if not matches:
                raise AssertionError(
                    f"{script}: expected {cls_prefix} at exec {exec_index}; "
                    f"got {[(c['class_name'], c['exec_index']) for c in got]}"
                )
            if not matches[0]["unconditional_top_level"]:
                raise AssertionError(
                    f"{script}: {matches[0]['name']} unexpectedly referenced by wrapper "
                    f"{matches[0]['referrers_outside_root']}"
                )
    # Lose must not have coin/UI commands.
    lose_cls = [c["class_name"] for c in script_audit["scripts"]["CS_Battle_Lose"]["result_commands"]]
    if any("AddCoinBattleWin" in c or "HideCoinUI" in c for c in lose_cls):
        raise AssertionError(f"CS_Battle_Lose unexpectedly contains coin commands: {lose_cls}")


def audit_blueprint(scoring_json: dict, recovered: dict, result_flow: dict) -> dict:
    bl = scoring_json["blueprint_logic"]

    def join_value(value) -> str:
        if isinstance(value, str):
            return value
        return "\n".join(json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v for v in value)

    sources = {
        "GA_MainGameState_BustBartender": join_value(bl["GA_MainGameState_BustBartender"]["logic"]),
        "GA_MainGameState_BustBoth": join_value(bl["GA_MainGameState_BustBoth"]["logic"]),
        "GA_MainGameState_BustPlayer": join_value(bl["GA_MainGameState_BustPlayer"]["logic"]),
        "GA_MainGameState_GameOver": join_value(bl["GA_MainGameState_GameOver"]["logic"]),
        "WB_GameOver.lifecycle": join_value(bl["WB_GameOver"]["lifecycle"]),
        "WB_Ending_Kari.pseudocode": join_value(bl["WB_Ending_Kari"]["pseudocode"]),
    }
    required = {
        "GA_MainGameState_BustBartender": [
            "@1596",
            "@1646",
            "@1687",
            "CurveFloat_WinItemDrop",
            "MarkFamWon (@4349)",
            "RunScript(CS_Battle_Win) (@4429)",
            "ChoiseSkillItem activation @1088",
        ],
        "GA_MainGameState_BustBoth": [
            "RunScriptAsync(CS_Battle_Draw)",
            "no direct score/coin calls in graph",
        ],
        "GA_MainGameState_BustPlayer": [
            "Runs CS_EVENT_020_00 and CS_Battle_Lose",
            "RemainLife=GetLP()",
            "WB_CoinFlip_C",
            "RandomBool()",
            "SetBoolPropertyByName('IsFront', CoinFlipResult)",
            "WaitDelay(2.0)",
            "ChoiseSkillItem_C",
        ],
        "GA_MainGameState_GameOver": [
            "RunScriptAsync(CS_Battle_GameOver) (@108)",
            "on OnFailed handler (@489)",
            "create WB_GameOver_C (@508)",
            "SetupChallengeGameOver (@561)",
            "bPlayFadeIn=true (@603)",
            "AddToPlayerScreen(0) (@636)",
        ],
        "WB_GameOver.lifecycle": [
            "AddBattleXP(GetRunAlcoholConsumed()) (@710/@760/@819)",
            "Start Update (@846)",
            "AsyncSaveData (@1040)",
            "Show Choise UI (@2771)",
            "UseMoney=true",
            "On Retry (@1222-@1593)",
            "ResetProgressForNewGame (@1252)",
            "GetRetryOpenLevelOptions (@1466)",
        ],
        "WB_Ending_Kari.pseudocode": [
            "create WB_GameOver_C",
            "RunScript(CS_Battle_GameOver) (@244)",
            "AchieveEnding(EndingID) (@829)",
            "To GameOver",
        ],
    }
    missing = []
    for src, needles in required.items():
        for needle in needles:
            if needle not in sources[src]:
                missing.append({"source": src, "needle": needle})
    if missing:
        raise AssertionError(f"scoring.json blueprint evidence missing: {missing}")

    dossier = {}
    for item_id in ("H7", "U08", "U14", "U16", "U12", "U13"):
        item = recovered["items"].get(item_id)
        if item is None:
            raise AssertionError(f"scoring_recovered.json missing {item_id}")
        dossier[item_id] = {
            "status": item.get("status"),
            "confidence": item.get("confidence"),
            "blockers": item.get("blockers", []),
            "title": item.get("title"),
            "recovered": item.get("recovered"),
            "vector_count": len(item.get("vectors", [])),
        }
    for needle in (
        "CS_Battle_Draw [AddCoinBattleWin, HideCoinUI] then restart",
        "AddCoinBattleWin_C bytecode: PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin(reward)",
    ):
        if needle not in dossier["U14"]["recovered"]:
            raise AssertionError(f"U14 recovered text missing {needle!r}")
    for needle in (
        "GetRetryOpenLevelOptions 0x144e65a70",
        "+0x1b7 -> 'From=Continue?'",
        "+0x1d4 or +0x1b5 -> ''",
        "else 'From=NewGame?'",
    ):
        if needle not in dossier["U16"]["recovered"]:
            raise AssertionError(f"U16 recovered text missing {needle!r}")

    # kResultFlowJson assertions.
    ev_scripts = result_flow["event_scripts"]
    if ev_scripts["CS_Battle_Draw"] != {
        "commands": ["AddCoinBattleWin", "HideCoinUI"],
        "exec_order": [26, 30],
        "note": "Shares AddCoinBattleWin_C with Win; battle restarts after coin grant.",
    }:
        raise AssertionError(f"kResultFlowJson CS_Battle_Draw changed: {ev_scripts['CS_Battle_Draw']}")
    if ev_scripts["CS_Battle_Lose"].get("commands") != []:
        raise AssertionError("kResultFlowJson CS_Battle_Lose commands not empty")
    add_coin_bc = result_flow["add_coin_battle_win_bytecode"]
    if add_coin_bc != [
        "CBS_Command::Execute",
        "GetAllWidgetsOfClass(WB_MainGame_C)[0].PopCoinUI()",
        "Delay(0.5)",
        "GetWorldSubsystem(BCS_MainGameSubsystem).CalcVictoryCoinReward()",
        "GetGameInstanceSubsystem(BCS_PlayerProgressSubsystem).AddCoin(reward)",
        "FinishExecute",
    ]:
        raise AssertionError(f"kResultFlowJson add_coin_battle_win_bytecode changed: {add_coin_bc}")
    if result_flow["game_over_choice"]["widget"] != "WB_Choise created by WB_GameOver with UseMoney=false":
        raise AssertionError("kResultFlowJson game_over_choice.widget changed")
    if result_flow["game_over_choice"]["callbacks"] != {
        "OnPressedLeftFast": "Title",
        "OnPressedRightFast": "Retry",
    }:
        raise AssertionError("kResultFlowJson game_over_choice.callbacks changed")

    return {
        "blueprint_logic_excerpts": sources,
        "required_needles_all_present": True,
        "dossier_items": dossier,
        "kresult_flow": result_flow,
        "doc_conflict_use_money": {
            "legacy_scoring_json_WB_GameOver": "UseMoney=true",
            "p07_U16_and_kResultFlowJson": "UseMoney=false",
            "port_implementation": "use_money=false",
        },
    }


def parse_probe(text: str) -> dict:
    sections: dict[str, list[str]] = {}
    current = None
    for raw in text.splitlines():
        m = re.match(r"^=== (.+) ===$", raw)
        if m:
            current = m.group(1)
            sections[current] = []
        elif current is not None:
            sections[current].append(raw)
    return sections


def parse_trace_rows(lines: list[str]) -> list[dict]:
    rows = []
    for line in lines:
        if not line.startswith("TRACE "):
            continue
        parts = line[len("TRACE ") :].split("|")
        if len(parts) < 4:
            continue
        row = {
            "sequence": int(parts[0]),
            "tick": int(parts[1]),
            "action": parts[2],
            "state": parts[3],
            "detail": "|".join(parts[4:]),
        }
        rows.append(row)
    return rows


def kv(line: str) -> dict:
    out = {}
    for token in line.split():
        if "=" in token:
            k, v = token.split("=", 1)
            out[k] = v
    return out


def audit_probe(sections: dict) -> dict:
    def require_section(name: str) -> list[str]:
        if name not in sections:
            raise AssertionError(f"probe output missing section {name}")
        return sections[name]

    # --- transition table from probe (printed by transition_specs()) ---
    specs = []
    for line in require_section("transition_specs"):
        if line.startswith("SPEC "):
            parts = line[len("SPEC ") :].split("|")
            specs.append(
                {
                    "id": parts[0],
                    "from": parts[1],
                    "to": parts[2],
                    "confidence": parts[3],
                    "states": parts[4] if len(parts) > 4 else "",
                }
            )

    # --- bust_bartender ---
    bb = require_section("bust_bartender")
    bb_header = kv(next(l for l in bb if l.startswith("top=")))
    bb_scripts = []
    for l in bb:
        if l.startswith("SCRIPT["):
            m = re.match(r"SCRIPT\[(\d+)\] id=(\S+) async=(true|false)", l)
            if m:
                bb_scripts.append(
                    {"index": int(m.group(1)), "id": m.group(2), "async": m.group(3) == "true"}
                )
    bb_index = {}
    for l in bb:
        if l.startswith("ORDER_INDEX CS_EVENT_010_00_script="):
            bb_index["CS_EVENT_010_00"] = int(l.split("=")[1])
        elif l.startswith("ORDER_INDEX "):
            parts = dict(tok.split("=", 1) for tok in l[len("ORDER_INDEX ") :].split())
            bb_index.update({k: int(v) for k, v in parts.items()})
    bb_present = [l[len("PRESENT[") :].split("] ", 1)[0] for l in bb if l.startswith("PRESENT[")]

    # --- bust_both ---
    bboth = require_section("bust_both")
    bboth_header = kv(next(l for l in bboth if l.startswith("top=")))
    bboth_counts = kv(next(l for l in bboth if l.startswith("BUST_BOTH_COUNTS")))
    bboth_scripts = [
        re.match(r"SCRIPT\[(\d+)\] id=(\S+) async=(true|false)", l).groups()
        for l in bboth
        if l.startswith("SCRIPT[")
    ]

    # --- bust_player variants ---
    def header_of(section: str) -> dict:
        lines = require_section(section)
        for l in lines:
            if l.startswith("top=") or l.startswith("after_enter "):
                return kv(l)
        return {}

    lp0 = require_section("bust_player_lp0")
    lp2 = require_section("bust_player_lp2_flip_true")
    lp1 = require_section("bust_player_lp1_flip_false")
    lp1_over = require_section("bust_player_lp1_flip_false_over_caller")
    lp0_def = require_section("bust_player_lp0_deferred_scripts")

    # --- game over ---
    go_retry = require_section("game_over_enter_retry")
    go_title = require_section("game_over_enter_title")
    go_ch = require_section("game_over_challenge_retry")
    ending = require_section("ending_enter_hook_1")

    def rows(section: str, state: str | None = None) -> list[dict]:
        out = parse_trace_rows(section)
        if state is not None:
            out = [r for r in out if r["state"] == state]
        return out

    retry_rows = rows(go_retry, "GameOver")
    choice_seq = next(
        (r["sequence"] for r in retry_rows if r["action"] == "choice_dialog" and r["sequence"] <= 8),
        None,
    )
    save_seq = next(
        (r["sequence"] for r in retry_rows if r["action"] == "async_save_data" and r["sequence"] <= 8),
        None,
    )
    retry_action_seq = {
        r["action"]: r["sequence"]
        for r in retry_rows
        if r["action"]
        in (
            "gameover_retry",
            "reset_progress_for_new_game",
            "async_save_data",
            "set_b_start_new_game",
            "transition",
            "gameover_title",
        )
    }
    # dict keeps the last occurrence; use ordered list for the retry sequence.
    retry_sequence = [
        (r["action"], r["detail"])
        for r in retry_rows
        if r["action"]
        in (
            "gameover_retry",
            "reset_progress_for_new_game",
            "async_save_data",
            "set_b_start_new_game",
            "transition",
            "gameover_title",
        )
    ]

    ending_scripts = [
        {"id": m.group(2), "async": m.group(3) == "true"}
        for l in ending
        if (m := re.match(r"SCRIPT\[(\d+)\] id=(\S+) async=(true|false)", l))
    ]
    ending_present = [l[len("PRESENT[") :].split("] ", 1)[0] for l in ending if l.startswith("PRESENT[")]

    ending_nav = []
    for l in go_title:
        if l.startswith("NAV "):
            m = re.match(r"NAV map=(\S+) absolute=(true|false) options=(.*)$", l)
            if m:
                ending_nav.append({"map": m.group(1), "absolute": m.group(2) == "true", "options": m.group(3)})
    retry_nav = []
    for l in go_retry:
        if l.startswith("NAV "):
            m = re.match(r"NAV map=(\S+) absolute=(true|false) options=(.*)$", l)
            if m:
                retry_nav.append({"map": m.group(1), "absolute": m.group(2) == "true", "options": m.group(3)})
    challenge_nav = []
    for l in go_ch:
        if l.startswith("NAV "):
            m = re.match(r"NAV map=(\S+) absolute=(true|false) options=(.*)$", l)
            if m:
                challenge_nav.append({"map": m.group(1), "absolute": m.group(2) == "true", "options": m.group(3)})

    # --- Assertions on key port observations ---
    if bb_header.get("coin") != "405" or bb_header.get("last_coin_delta") != "400":
        raise AssertionError(f"unexpected BustBartender header: {bb_header}")
    if not (
        bb_index["CS_EVENT_010_00"]
        < bb_index["script_CS_Battle_Win"]
        < bb_index["victory_coin"]
        < bb_index["add_coin"]
        < bb_index["mark_fam_won"]
        < bb_index["turn_end"]
        < bb_index["transition_out"]
    ):
        raise AssertionError(f"unexpected BustBartender order indices: {bb_index}")
    if bboth_header.get("coin") != "5" or bboth_header.get("last_coin_delta") != "0":
        raise AssertionError(f"unexpected BustBoth header: {bboth_header}")
    if bboth_counts.get("victory_coin") != "0" or bboth_counts.get("add_coin") != "0":
        raise AssertionError(f"unexpected BustBoth counts: {bboth_counts}")
    if choice_seq is None or save_seq is None or not (choice_seq < save_seq):
        raise AssertionError(f"unexpected GameOver enter order: choice={choice_seq} save={save_seq}")
    if len(ending_scripts) != 2 or [s["async"] for s in ending_scripts] != [False, True]:
        raise AssertionError(f"unexpected ending hook scripts: {ending_scripts}")
    if ending_present.count("show_widget") < 2:
        raise AssertionError(f"unexpected ending hook presentation: {ending_present}")

    return {
        "transition_specs": specs,
        "bust_bartender": {
            "header": bb_header,
            "scripts": bb_scripts,
            "order_index": bb_index,
            "presentation_kinds": bb_present,
        },
        "bust_both": {
            "header": bboth_header,
            "counts": bboth_counts,
            "scripts": [{"id": s[1], "async": s[2] == "true"} for s in bboth_scripts],
        },
        "bust_player": {
            "lp0_header": header_of("bust_player_lp0"),
            "lp2_flip_true_header": header_of("bust_player_lp2_flip_true"),
            "lp1_flip_false_header": header_of("bust_player_lp1_flip_false"),
            "lp1_flip_false_over_caller_header": header_of(
                "bust_player_lp1_flip_false_over_caller"
            ),
            "lp0_deferred_after_enter": kv(
                next(l for l in lp0_def if l.startswith("after_enter "))
            ),
            "lp0_deferred_after_pump": kv(
                next(l for l in lp0_def if l.startswith("after_pump "))
            ),
            "lp2_flip_true_presentation": [
                l for l in lp2 if l.startswith("PRESENT[")
            ],
            "lp1_flip_false_search_mode": [
                l for l in lp1 if l.startswith("SEARCH_MODE")
            ],
            "lp2_has_coinflip_presentation": any(
                ("WB_CoinFlip" in l) for l in lp2 if l.startswith("PRESENT[")
            ),
            "lp2_has_waitdelay_or_random": any(
                ("WaitDelay" in l or "RandomBool" in l) for l in lp2
            ),
            "lp0_scripts": [
                {"id": m.group(2), "async": m.group(3) == "true"}
                for l in lp0
                if (m := re.match(r"SCRIPT\[(\d+)\] id=(\S+) async=(true|false)", l))
            ],
        },
        "game_over": {
            "choice_dialog_seq": choice_seq,
            "async_save_data_seq": save_seq,
            "presentation": [l for l in go_retry if l.startswith("PRESENT[")],
            "retry_sequence": retry_sequence,
            "retry_navigation": retry_nav,
            "title_navigation": ending_nav,
            "title_header": header_of("game_over_enter_title"),
            "retry_header": header_of("game_over_enter_retry"),
            "challenge_header": header_of("game_over_challenge_retry"),
            "challenge_navigation": challenge_nav,
        },
        "ending_hook": {
            "scripts": ending_scripts,
            "presentation": [l for l in ending if l.startswith("PRESENT[")],
            "games_achieved": next(
                (l for l in ending if l.startswith("top=")), ""
            ),
        },
    }


def compare_transitions(specs: list[dict], recovered_sm: dict) -> dict:
    json_transitions = recovered_sm["transitions"]
    by_id = {t["id"]: t for t in json_transitions}
    spec_ids = [s["id"] for s in specs]
    json_ids = [t["id"] for t in json_transitions]
    missing = sorted(set(json_ids) - set(spec_ids))
    extra = sorted(set(spec_ids) - set(json_ids))
    endpoint_mismatches = []
    confidence_mismatches = []
    rows = []
    for s in specs:
        t = by_id.get(s["id"])
        if t is None:
            continue
        status = t.get("status")
        match_from = s["from"] == t.get("from")
        match_to = s["to"] == t.get("to")
        if not (match_from and match_to):
            endpoint_mismatches.append(
                {
                    "id": s["id"],
                    "port_from": s["from"],
                    "json_from": t.get("from"),
                    "port_to": s["to"],
                    "json_to": t.get("to"),
                }
            )
        if s["confidence"] != status:
            confidence_mismatches.append(
                {"id": s["id"], "port_confidence": s["confidence"], "json_status": status}
            )
        rows.append(
            {
                "id": s["id"],
                "from": t.get("from"),
                "to": t.get("to"),
                "status": status,
                "port_confidence": s["confidence"],
                "endpoint_match": match_from and match_to,
                "confidence_match": s["confidence"] == status,
            }
        )
    if not (len(specs) == len(json_transitions) == 42):
        raise AssertionError(
            f"transition count mismatch: port={len(specs)} json={len(json_transitions)}"
        )
    if missing or extra or endpoint_mismatches or confidence_mismatches:
        raise AssertionError(
            "transition table mismatch: "
            + json.dumps(
                {
                    "missing": missing,
                    "extra": extra,
                    "endpoint_mismatches": endpoint_mismatches,
                    "confidence_mismatches": confidence_mismatches,
                },
                ensure_ascii=False,
            )
        )
    status_counts: dict[str, int] = {}
    for r in rows:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
    return {
        "port_spec_count": len(specs),
        "json_transition_count": len(json_transitions),
        "ids_match": True,
        "endpoints_match": True,
        "confidence_match": True,
        "status_counts": status_counts,
        "missing_in_port": missing,
        "extra_in_port": extra,
        "rows": rows,
    }


def build_findings(probe_audit: dict, script_audit: dict, blueprint_audit: dict) -> list[dict]:
    bb = probe_audit["bust_bartender"]
    bboth = probe_audit["bust_both"]
    bp = probe_audit["bust_player"]
    go = probe_audit["game_over"]
    end = probe_audit["ending_hook"]
    scripts = script_audit["scripts"]
    draw_cmds = {c["class_name"]: c for c in scripts["CS_Battle_Draw"]["result_commands"]}
    win_cmds = scripts["CS_Battle_Win"]["result_commands"]
    ev10_cmds = scripts["CS_EVENT_010_00"]["result_commands"]
    go_cmds = scripts["CS_Battle_GameOver"]["result_commands"]
    lose_cmds = {c["class_name"]: c for c in scripts["CS_Battle_Lose"]["result_commands"]}

    def cmd_short(c: dict) -> dict:
        return {
            "name": c["name"],
            "class_name": c["class_name"],
            "exec_index": c["exec_index"],
            "export_index": c["export_index"],
            "unconditional_top_level": c["unconditional_top_level"],
            "referrers_outside_root": [
                f"{r['class_name']}:{r['name']}" for r in c["referrers_outside_root"]
            ],
        }

    findings = [
        {
            "id": "P03B-F1",
            "area": "BustBoth T27 / CS_Battle_Draw",
            "verdict": "MISMATCH (confirmed static; runtime semantics of BP command blocked)",
            "confidence": "high static / runtime-unverified",
            "summary": (
                "Original CS_Battle_Draw executes BP_ChobiCommand_AddCoinBattleWin_C_1 at exec 26 "
                "(unconditional top-level; bytecode PopCoinUI -> Delay(0.5) -> "
                "CalcVictoryCoinReward -> AddCoin(reward)) and BP_ChobiCommand_HideCoinUI_C_1 at "
                "exec 30 (unconditional top-level) BEFORE RestartMainGame_1 at exec 45 (Switch_1 "
                "cases only spawn effects). Port BustBothState only records a no-op "
                "CS_Battle_Draw call and restarts with no coin delta, no CalcVictoryCoinReward "
                "and no HideCoinUI."
            ),
            "original_evidence": {
                "decoded_CS_Battle_Draw_result_commands": [
                    cmd_short(draw_cmds[k])
                    for k in sorted(draw_cmds, key=lambda x: draw_cmds[x]["exec_index"])
                ],
                "decoded_CS_Battle_Draw_switch_wrappers": [
                    w for w in scripts["CS_Battle_Draw"]["wrappers"] if w["class_name"] == "CBS_Command_Switch"
                ],
                "kResultFlowJson.add_coin_battle_win_bytecode": blueprint_audit["kresult_flow"][
                    "add_coin_battle_win_bytecode"
                ],
                "kResultFlowJson.event_scripts.CS_Battle_Draw": blueprint_audit["kresult_flow"][
                    "event_scripts"
                ]["CS_Battle_Draw"],
                "scoring.json GA_MainGameState_BustBoth": blueprint_audit["blueprint_logic_excerpts"][
                    "GA_MainGameState_BustBoth"
                ],
            },
            "port_observation": {
                "bust_both_header": bboth["header"],
                "bust_both_counts": bboth["counts"],
                "bust_both_scripts": bboth["scripts"],
            },
            "residual_blockers": ["B_RUNTIME_CAPTURE", "B_BP_BYTECODE", "B_BUST_BRANCH"],
        },
        {
            "id": "P03B-F2",
            "area": "BustBartender T26 / CS_EVENT_010_00 / CS_Battle_Win",
            "verdict": "MISMATCH in recorded order and script-command execution; coin multiplicity BLOCKED",
            "confidence": "high static for order/no-op scripts; runtime-unverified for double-award",
            "summary": (
                "Original GA_MainGameState_BustBartender calls CalcVictoryCoinReward @1596 -> "
                "AddCoin(reward) @1646 -> Delay 3s @1687 -> WinItemDrop timeline @3758-3955 -> "
                "MarkFamWon @4349 -> RunScript(CS_Battle_Win) @4429, and also runs "
                "CS_EVENT_010_00 (K[155]@4546 RunScriptAsync in b05 JSON; script identity not "
                "pinned) whose CS_EVENT_010_00 executes top-level AddCoinBattleWin at exec 8, "
                "HideCoinUI at 20/41, HideOverkillBonus at 21, ShowLevelUp at 44, StartSearchMode "
                "at 46; CS_Battle_Win executes top-level AddCoinBattleWin at exec 26, HideCoinUI "
                "at 53, HideOverkillBonus at 54, ShowLevelUp at 60. Port calls CS_EVENT_010_00 "
                "(async) and CS_Battle_Win (sync) BEFORE victory_coin/add_coin/mark_fam_won, and "
                "its MemoryScriptRunner executes no script commands at all; the port records one "
                "reward (base=100 rule1*2 coins=400 with miser -> coin 5->405). Whether the "
                "original state-direct AddCoin plus the script AddCoinBattleWin command double-"
                "awards or the command/state paths are exclusive is unresolved."
            ),
            "original_evidence": {
                "scoring.json GA_MainGameState_BustBartender": blueprint_audit[
                    "blueprint_logic_excerpts"
                ]["GA_MainGameState_BustBartender"],
                "decoded_CS_Battle_Win_result_commands": [
                    cmd_short(c) for c in win_cmds
                ],
                "decoded_CS_EVENT_010_00_result_commands": [
                    cmd_short(c) for c in ev10_cmds
                ],
                "kResultFlowJson.event_scripts.CS_Battle_Win": blueprint_audit["kresult_flow"][
                    "event_scripts"
                ]["CS_Battle_Win"],
                "kResultFlowJson.event_scripts.CS_EVENT_010_00": blueprint_audit["kresult_flow"][
                    "event_scripts"
                ]["CS_EVENT_010_00"],
                "scoring_recovered.U14": blueprint_audit["dossier_items"]["U14"],
            },
            "port_observation": {
                "bust_bartender_header": bb["header"],
                "bust_bartender_scripts": bb["scripts"],
                "bust_bartender_order_index": bb["order_index"],
                "presentation_kinds": bb["presentation_kinds"],
            },
            "residual_blockers": ["B_BP_BYTECODE", "B_BUST_BRANCH", "B_RUNTIME_CAPTURE"],
        },
        {
            "id": "P03B-F3",
            "area": "BustPlayer T23 / CS_EVENT_020_00 async gating",
            "verdict": "MISMATCH (T23 fires before script completion; CS_EVENT_020_00 no-op)",
            "confidence": "high static; verified with deferred host scripts",
            "summary": (
                "Original T23 guard (bar_state_machine_recovered.json): LP==0 -> "
                "RunScriptAsync(CS_EVENT_020_00)@1089 -> OnCompleted/OnAborted -> "
                "GiveAbilityAndActivateOnce(GameOver_C)@100 (Bust entry K[36]@633). Port "
                "BustPlayerState calls run_script(\"CS_EVENT_020_00\", true) without a completion "
                "callback and immediately replace_with GameOver in the same tick. Probe with "
                "deferred async scripts (complete_async=false) shows top=GameOver, pending_scripts=2 "
                "and script_completed not yet recorded at T23 time. CS_EVENT_020_00 itself is a "
                "63-exec script (HideBoard, CameraShake, DrunkEffect, comic RunScripts, Dialogue) "
                "that the port never executes."
            ),
            "original_evidence": {
                "recovered_T23_guard": "RunScriptAsync(CS_EVENT_020_00) @1089 -> OnCompleted/OnAborted -> GiveAbilityAndActivateOnce(GameOver_C) @100; Bust entry LP==0 -> GameOver_C @633",
                "decoded_CS_EVENT_020_00_exec_count": scripts["CS_EVENT_020_00"][
                    "execution_order_count"
                ],
                "decoded_CS_EVENT_020_00_top_level_commands": scripts["CS_EVENT_020_00"][
                    "top_level_command_count"
                ],
                "port_code": [
                    "src/gameplay/main_game_session.cpp:1783-1788 BustPlayerState::on_enter",
                    "src/gameplay/main_game_session.h:251-277 MemoryScriptRunner::Call{script,async} (no args/effects)",
                ],
            },
            "port_observation": {
                "lp0_header": bp["lp0_header"],
                "lp0_scripts": bp["lp0_scripts"],
                "lp0_deferred_after_enter": bp["lp0_deferred_after_enter"],
                "lp0_deferred_after_pump": bp["lp0_deferred_after_pump"],
            },
            "residual_blockers": ["B_RUNTIME_CAPTURE", "B_BP_BYTECODE"],
        },
        {
            "id": "P03B-F4",
            "area": "BustPlayer T24/T25 / CS_Battle_Lose",
            "verdict": "MISMATCH / PARTIAL (missing RemainLife args, coin-flip UI+delay, T24 stack pop host-boundary)",
            "confidence": "high static for omissions; host-boundary for T24 destination",
            "summary": (
                "Original GA_BustPlayer runs RunScriptAsync(CS_Battle_Lose) @1615 with "
                "CBS_ScriptArgs map RemainLife=GetLP(); creates WB_CoinFlip @447/@519, randomizes "
                "CoinFlipResult (RandomBool @3285/@3305), creates WB_CoinFlipResult, "
                "SetBoolPropertyByName('IsFront', CoinFlipResult) @3378, WaitDelay(2.0) @3466; "
                "true -> Shuffle(false)@3965 + glass restart@2504 + Turn.End@2857 + "
                "ChoiseSkillItem@3070 (T25); false -> SearchModeSubsystem:Start(false,false)@3867 + "
                "K2_EndAbility@1988 (T24). CS_Battle_Lose only has top-level StartSearchMode_1 "
                "(Win=false) at exec 18 plus a RemainLife Switch selecting dialogue variants (no "
                "coin commands). Port passes no script args (ScriptRunner API has no args), "
                "injects ctx.bust_coin_flip_result (default true) instead of WB_CoinFlip/RandomBool, "
                "emits no coin-flip widgets and no 2.0s wait, no-ops CS_Battle_Lose; T24 calls "
                "sm.request_pop(): direct entry (depth 1) leaves an empty stack (top= depth=0), "
                "while entry over PlayDrinkToBoard pops back to PlayDrinkToBoard."
            ),
            "original_evidence": {
                "scoring.json GA_MainGameState_BustPlayer": blueprint_audit[
                    "blueprint_logic_excerpts"
                ]["GA_MainGameState_BustPlayer"],
                "decoded_CS_Battle_Lose_result_commands": [
                    cmd_short(c) for c in scripts["CS_Battle_Lose"]["result_commands"]
                ],
                "decoded_CS_Battle_Lose_wrappers": scripts["CS_Battle_Lose"]["wrappers"],
                "recovered_T24_guard": "EqualEqual_IntInt(GetLP,0)==false: GetWorldSubsystem(BCS_SearchModeSubsystem)@3837 -> Start(false,false)@3867 -> K2_EndAbility@1988",
                "recovered_T25_guard": "LP!=0 -> RunScriptAsync(CS_Battle_Lose)@1615 with RemainLife=GetLP() -> CoinFlipResult=true -> Shuffle(false)@3965 + Restart@2504 + Turn.End@2857 -> ChoiseSkillItem_C@3070",
            },
            "port_observation": {
                "lp2_flip_true_header": bp["lp2_flip_true_header"],
                "lp2_flip_true_presentation": bp["lp2_flip_true_presentation"],
                "lp2_has_coinflip_presentation": bp["lp2_has_coinflip_presentation"],
                "lp2_has_waitdelay_or_random": bp["lp2_has_waitdelay_or_random"],
                "lp1_flip_false_header": bp["lp1_flip_false_header"],
                "lp1_flip_false_over_caller_header": bp["lp1_flip_false_over_caller_header"],
                "lp1_flip_false_search_mode": bp["lp1_flip_false_search_mode"],
            },
            "residual_blockers": ["B_RUNTIME_CAPTURE", "B_BUST_BRANCH"],
        },
        {
            "id": "P03B-F5",
            "area": "GameOver enter / WB_GameOver lifecycle",
            "verdict": "MISMATCH (lifecycle order + OnFailed gating) ; UseMoney doc conflict resolved by U16",
            "confidence": "high static; runtime gauge semantics unresolved (B_SHOW_GROWTH_LEFT etc.)",
            "summary": (
                "Original GA_MainGameState_GameOver Activate -> RunScriptAsync(CS_Battle_GameOver) "
                "@108; WB_GameOver_C is created/added only in the RunScriptAsync OnFailed handler "
                "@489-@636 (SetupChallengeGameOver @561, bPlayFadeIn=true @603). WB_GameOver "
                "post-construct: AddBattleXP(GetRunAlcoholConsumed()) @710 -> Gauge.StartUpdate "
                "@846 -> bind OnFinishUpdate/OnLevelUp @905/@969 -> AsyncSaveData @1040 -> gauge "
                "ticks (0.05s timer, increments CurrentXP, level-up) -> OnFinishUpdate @4367 -> "
                "Show Choise UI @2771. Port GameOverState::on_enter calls CS_Battle_GameOver, "
                "shows WB_GameOver immediately (no OnFailed gating; also with deferred script), "
                "runs growth_transition/add_battle_xp, emits choice_dialog BEFORE async_save_data, "
                "and instantaneously computes the growth result in the host model. Legacy "
                "scoring.json WB_GameOver says UseMoney=true while p07 U16 + kResultFlowJson say "
                "UseMoney=false; port implements use_money=false."
            ),
            "original_evidence": {
                "scoring.json GA_MainGameState_GameOver": blueprint_audit[
                    "blueprint_logic_excerpts"
                ]["GA_MainGameState_GameOver"],
                "scoring.json WB_GameOver.lifecycle": blueprint_audit[
                    "blueprint_logic_excerpts"
                ]["WB_GameOver.lifecycle"],
                "scoring_recovered.U16": blueprint_audit["dossier_items"]["U16"],
                "kResultFlowJson.game_over_choice": blueprint_audit["kresult_flow"][
                    "game_over_choice"
                ],
                "kResultFlowJson.native_show_flows": blueprint_audit["kresult_flow"][
                    "native_show_flows"
                ],
                "doc_conflict_use_money": blueprint_audit["doc_conflict_use_money"],
            },
            "port_observation": {
                "presentation": go["presentation"],
                "choice_dialog_seq": go["choice_dialog_seq"],
                "async_save_data_seq": go["async_save_data_seq"],
                "retry_header": go["retry_header"],
            },
            "residual_blockers": ["B_RUNTIME_CAPTURE", "B_SHOW_GROWTH_LEFT"],
        },
        {
            "id": "P03B-F6",
            "area": "GameOver G10/G11 retry/title navigation",
            "verdict": "MATCH (traced normal + challenge paths) ; PARTIAL/BLOCKED for untraced GetRetryOpenLevelOptions bytes",
            "confidence": "high for traced paths; partial for +0x1b7/+0x1d4/+0x1b5 branches",
            "summary": (
                "Original G10: On Retry -> WidgetFadeOut + Delay(0.6) -> ResetProgressForNewGame "
                "@1252 -> AsyncSaveData @1324 -> bStartNewGame=!bChallengeChoiceOnly @1396-@1425 "
                "-> GetRetryOpenLevelOptions @1466 -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) "
                "@1494. Probe trace matches this order (gameover_retry, reset_progress_for_new_game "
                "lp=3, async_save_data, set_b_start_new_game true/false, transition, navigation to "
                "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame From=NewGame? normally or "
                "empty for challenge_choice_only). GetRetryOpenLevelOptions 0x144e65a70 additionally "
                "branches on byte +0x1b7 -> 'From=Continue?' and +0x1d4/+0x1b5 -> ''; the port host "
                "policy only models challenge_choice_only -> '' else 'From=NewGame?', so those "
                "bytes remain BLOCKED. Original G11 On Title -> Boot with From=Menu? matches probe "
                "(map=/Game/Bacchus/Maps/Boot.Boot options=From=Menu?, level_exited=true, depth 0)."
            ),
            "original_evidence": {
                "recovered_G10": "WB_GameOver Retry On Retry K[106] -> Finished_831C0AB5 -> ResetProgressForNewGame K[40]@1252 -> AsyncSaveData K[42]@1324 -> Not_PreBool(bChallengeChoiceOnly) K[44]-K[45] -> GetRetryOpenLevelOptions K[46]@1466 -> OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame) K[47]@1494",
                "recovered_G11": "On Title K[104] -> Finished_3688DF84 -> FadeOut + Delay(0.6) -> OpenLevelBySoftObjectPtr('/Game/Bacchus/Maps/Boot.Boot', true, 'From=Menu?') @1594",
                "scoring_recovered.U16": blueprint_audit["dossier_items"]["U16"],
            },
            "port_observation": {
                "retry_sequence": go["retry_sequence"],
                "retry_navigation": go["retry_navigation"],
                "challenge_navigation": go["challenge_navigation"],
                "title_navigation": go["title_navigation"],
                "title_header": go["title_header"],
            },
            "residual_blockers": ["B_RETRY_OPTION_BYTES", "B_SHOW_GROWTH_LEFT"],
        },
        {
            "id": "P03B-F7",
            "area": "Endings T28/T29 / CS_Battle_GameOver",
            "verdict": "MISMATCH/LEGACY (port debug hook duplicates script+widget; shipped flow is script-driven)",
            "confidence": "high static for script-driven shipped flow; T29 blocked_reclassified",
            "summary": (
                "Recovered T29 is blocked_reclassified: 0 external references to "
                "GA_MainGameState_Ending_01/02 across 3672 packages; shipped endings are event-"
                "script AchieveEnding(EndingID=1..11) + ShowEnding/HideEnding. Decoded "
                "CS_Battle_GameOver runs top-level AchieveEnding_0 (EndingID=1) at exec 5, "
                "ShowEnding_0 (T_ENDING_000, END_HEADING_BAD, END_000, FadeSeconds=0.3) at exec 7, "
                "HideEnding_0 at exec 18. Port Ending/Ending_01/Ending_02 states are reachable only "
                "via MainGameSession::enter_ending test hook; probe entering Ending_01 runs "
                "CS_Battle_GameOver sync, shows WB_GameOver, AchieveEnding(1), transitions T28 "
                "-> GameOver, then GameOver runs CS_Battle_GameOver async again and shows "
                "WB_GameOver a second time. Port executes no script commands (no WB_Ending "
                "ShowEnding/HideEnding, no localized ending text)."
            ),
            "original_evidence": {
                "recovered_T29": "blocked_reclassified: No transition to GA_MainGameState_Ending* observed: 0 external references across 3672 packages; shipped endings are event-script AchieveEnding + ShowEnding/HideEnding (IDs 1..11)",
                "decoded_CS_Battle_GameOver_result_commands": [
                    cmd_short(c) for c in go_cmds
                ],
                "scoring.json WB_Ending_Kari": blueprint_audit["blueprint_logic_excerpts"][
                    "WB_Ending_Kari.pseudocode"
                ],
            },
            "port_observation": {
                "ending_scripts": end["scripts"],
                "ending_presentation": end["presentation"],
                "ending_header": end["games_achieved"],
            },
            "residual_blockers": ["B-T29-BLUEPRINT-ENDING-TRIGGER"],
        },
        {
            "id": "P03B-F8",
            "area": "Script execution runtime (all result scripts)",
            "verdict": "GAP/DESIGN (MemoryScriptRunner records calls only; no args, no command effects in session host)",
            "confidence": "high (code inspection + probe)",
            "summary": (
                "The candidate session's only ScriptRunner implementation in the candidate tree is "
                "MemoryScriptRunner (main_game_session.cpp:325-352): run_script records "
                "{script, async}, optionally invokes done() immediately or on pump(), and never "
                "executes event-script commands. SessionContext::run_script has no script args "
                "parameter, so CBS_ScriptArgs (e.g. RemainLife=GetLP() on CS_Battle_Lose) cannot "
                "be passed. None of the decoded AddCoinBattleWin / HideCoinUI / HideOverkillBonus / "
                "ShowLevelUp / StartSearchMode / RestartMainGame / ShowGrowthScreen / AchieveEnding / "
                "ShowEnding / HideEnding commands run through the session path; the trace/binary "
                "dg_gameplay_session_trace and runtime_engine launch_gameplay use "
                "MemoryScriptRunner/run_full_round_scenario."
            ),
            "original_evidence": {
                "decoded_script_command_evidence": {
                    s: [cmd_short(c) for c in scripts[s]["result_commands"]]
                    for s in FOCUS_SCRIPTS
                    if scripts[s]["result_commands"]
                },
                "kResultFlowJson.event_scripts": blueprint_audit["kresult_flow"]["event_scripts"],
            },
            "port_observation": {
                "script_calls_in_probe": {
                    "bust_bartender": bb["scripts"],
                    "bust_both": bboth["scripts"],
                    "bust_player_lp0": bp["lp0_scripts"],
                }
            },
            "residual_blockers": ["B_RUNTIME_CAPTURE", "B_BP_BYTECODE"],
        },
    ]
    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate-tree", required=True)
    ap.add_argument("--probe-output", required=True)
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args()

    tree = Path(args.candidate_tree)
    probe_path = Path(args.probe_output)

    recovered_sm = load_json(tree / "analysis/gameplay/bar_state_machine_recovered.json")
    decoded = load_json(tree / "analysis/gameplay/event_scripts_decoded.json")
    scoring_json = load_json(tree / "analysis/gameplay/scoring.json")
    recovered = load_json(tree / "analysis/gameplay/scoring_recovered.json")
    result_flow = load_inc_json(
        tree / "src/gameplay/scoring_recovered_data.inc", "kResultFlowJson"
    )
    probe_text = probe_path.read_text(encoding="utf-8")

    sections = parse_probe(probe_text)
    probe_audit = audit_probe(sections)
    transition_audit = compare_transitions(probe_audit["transition_specs"], recovered_sm)
    script_audit = audit_event_scripts(decoded)
    check_script_baselines(script_audit)
    blueprint_audit = audit_blueprint(scoring_json, recovered, result_flow)
    findings = build_findings(probe_audit, script_audit, blueprint_audit)

    inputs = {
        "bar_state_machine_recovered.json": sha256_file(
            tree / "analysis/gameplay/bar_state_machine_recovered.json"
        ),
        "event_scripts_decoded.json": sha256_file(
            tree / "analysis/gameplay/event_scripts_decoded.json"
        ),
        "scoring.json": sha256_file(tree / "analysis/gameplay/scoring.json"),
        "scoring_recovered.json": sha256_file(
            tree / "analysis/gameplay/scoring_recovered.json"
        ),
        "scoring_recovered_data.inc": sha256_file(
            tree / "src/gameplay/scoring_recovered_data.inc"
        ),
        "main_game_session.cpp": sha256_file(tree / "src/gameplay/main_game_session.cpp"),
        "main_game_session.h": sha256_file(tree / "src/gameplay/main_game_session.h"),
        "p03b_session_probe_output.txt": sha256_file(probe_path),
    }

    summary = {
        "schema": "p03b-par03-agent48-evidence-v1",
        "row": "P03-B",
        "candidate_pin": "origin/agent-2/p95 @ 2c594d42",
        "probe_binary": "p03b_session_probe.cpp linked against candidate libdg_gameplay_session.a",
        "source_inputs_sha256": inputs,
        "transition_table": transition_audit,
        "event_script_audit": script_audit,
        "blueprint_and_dossier_audit": blueprint_audit,
        "probe_observation": probe_audit,
        "findings": findings,
        "verification_summary": {
            "transition_table_42_of_42_match": True,
            "original_commands_checked": sum(
                len(v["result_commands"]) for v in script_audit["scripts"].values()
            ),
            "findings_count": len(findings),
            "mismatch_or_partial_ids": [f["id"] for f in findings],
        },
    }

    out_path = Path(args.json_out)
    out_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"P03-B compare: transitions={transition_audit['port_spec_count']}/42 match; "
        f"scripts={len(script_audit['scripts'])}; findings={len(findings)}; "
        f"wrote {out_path} sha256={sha256_file(out_path)}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"P03-B compare FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
