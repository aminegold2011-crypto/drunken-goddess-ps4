#!/usr/bin/env python3
"""fix12a helper (agent-6): HideCoinUI occurrence-count + result-command order audit.

Independent check of the decoded original result-script bytecode
(analysis/gameplay/event_scripts_decoded.json) against the port's
BattleCoinFlowPlan (src/gameplay/scoring.cpp) and result-command emission
order (src/gameplay/main_game_session.cpp).

Decoded facts (top-level exec index in execution_order_export_indices):
  * CS_EVENT_010_00: ShowOverkillBonus nested in If_1 @7 -> AddCoinBattleWin @8
    -> HideCoinUI export 35 @20 -> HideOverkillBonus @21 -> HideCoinUI
    export 36 @41 -> ShowLevelUp @44 -> StartSearchMode @46.
    => HideCoinUI runs TWICE; the 2nd occurrence is AFTER HideOverkillBonus.
  * CS_Battle_Win: ShowOverkillBonus nested in If_9 @25 -> AddCoinBattleWin @26
    -> HideCoinUI export 126 @53 -> HideOverkillBonus @54 -> ShowLevelUp @60
    -> StartSearchMode @66.  (single HideCoinUI BEFORE HideOverkillBonus)
  * CS_Battle_Draw: AddCoinBattleWin @26 -> HideCoinUI export 27 @30 ->
    RestartMainGame @45.  (no HideOverkillBonus)
  * CS_Search_GetKey_Gold / CS_Search_GetKey_Silver: single HideCoinUI @10.
  * CS_Battle_Lose: no HideCoinUI.

The port must therefore (a) count HideCoinUI occurrences per script, (b) keep
the decoded placement of the occurrences relative to HideOverkillBonus, and
(c) map each occurrence to out_coin_ui(WB_MainGame) (BP_ChobiCommand_HideCoinUI_C
-> GetWidgetsOfClass(WB_MainGame_C) -> OutCoinUI), never hide WB_MainGame.

Exit codes: 0 all checks pass, 1 mismatch, 2 input/harness error.
No third-party imports; deterministic JSON (no timestamps).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12a.agent6_coin_flow_order_audit/1"

# Independent expected facts read off the original decoded bytecode. These are
# hard-coded here (NOT derived from the JSON at runtime) so the tool fails if
# the decoded asset or the port drifts.
EXPECTED = {
    "CS_EVENT_010_00": {
        "hide_coin_ui": [20, 41],
        "hide_coin_ui_exports": [35, 36],
        "hide_after_overkill": 1,
        "hide_overkill": 21,
        "order": [
            "ShowOverkillBonus@7",
            "AddCoinBattleWin@8",
            "HideCoinUI@20",
            "HideOverkillBonus@21",
            "HideCoinUI@41",
            "ShowLevelUp@44",
            "StartSearchMode@46",
        ],
        "restart": None,
    },
    "CS_Battle_Win": {
        "hide_coin_ui": [53],
        "hide_coin_ui_exports": [126],
        "hide_after_overkill": 0,
        "hide_overkill": 54,
        "order": [
            "ShowOverkillBonus@25",
            "AddCoinBattleWin@26",
            "HideCoinUI@53",
            "HideOverkillBonus@54",
            "ShowLevelUp@60",
            "StartSearchMode@66",
            "StartSearchMode@79",
            "StartSearchMode@92",
        ],
        "restart": None,
    },
    "CS_Battle_Draw": {
        "hide_coin_ui": [30],
        "hide_coin_ui_exports": [27],
        "hide_after_overkill": 0,
        "hide_overkill": None,
        "order": [
            "AddCoinBattleWin@26",
            "HideCoinUI@30",
            "RestartMainGame@45",
        ],
        "restart": 45,
    },
    "CS_Search_GetKey_Gold": {
        "hide_coin_ui": [10],
        "hide_coin_ui_exports": [32],
        "hide_after_overkill": 0,
        "hide_overkill": None,
        "order": ["HideCoinUI@10"],
        "restart": None,
    },
    "CS_Search_GetKey_Silver": {
        "hide_coin_ui": [10],
        "hide_coin_ui_exports": [29],
        "hide_after_overkill": 0,
        "hide_overkill": None,
        "order": ["HideCoinUI@10"],
        "restart": None,
    },
    "CS_Battle_Lose": {
        "hide_coin_ui": [],
        "hide_coin_ui_exports": [],
        "hide_after_overkill": 0,
        "hide_overkill": None,
        "order": ["StartSearchMode@18"],
        "restart": None,
    },
}

CLASS_EFFECTS = [
    ("BP_ChobiCommand_AddCoinBattleWin_C", "AddCoinBattleWin"),
    ("BP_ChobiCommand_HideCoinUI_C", "HideCoinUI"),
    ("BCS_ChobiCommand_HideOverkillBonus", "HideOverkillBonus"),
    ("BCS_ChobiCommand_HideOverkillBonus_C", "HideOverkillBonus"),
    ("BCS_ChobiCommand_ShowLevelUp", "ShowLevelUp"),
    ("BCS_ChobiCommand_ShowLevelUp_C", "ShowLevelUp"),
    ("BCS_ChobiCommand_StartSearchMode", "StartSearchMode"),
    ("BCS_ChobiCommand_StartSearchMode_C", "StartSearchMode"),
    ("BCS_ChobiCommand_RestartMainGame", "RestartMainGame"),
    ("BCS_ChobiCommand_RestartMainGame_C", "RestartMainGame"),
]


def effect_name(class_name: str) -> str | None:
    for cls, name in CLASS_EFFECTS:
        if class_name == cls or class_name.startswith(cls):
            return name
    if "ShowOverkillBonus" in class_name:
        return "ShowOverkillBonus"
    return None


def load_scripts(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    by_name = {}
    for asset in doc["assets"]:
        name = asset["asset_path"].split("/")[-1]
        by_name[name] = asset
    return by_name, hashlib.sha256(raw).hexdigest()


def analyze_script(asset: dict) -> dict:
    exports = {e["export_index"]: e for e in asset["exports"]}
    order = asset["execution_order_export_indices"]
    top_pos = {ei: i for i, ei in enumerate(order)}
    effects = []  # (exec_index, sub_index, name, export_index)

    hide_occ = []
    for e in asset["exports"]:
        eff = effect_name(e["class_name"])
        if eff is None:
            continue
        ei = e["export_index"]
        if ei in top_pos:
            effects.append((top_pos[ei], 0, eff, ei))
            if eff == "HideCoinUI":
                hide_occ.append((top_pos[ei], ei))
        else:
            # Nested command (ShowOverkillBonus under a top-level If). The
            # containing top-level If gives its execution position.
            outer = e.get("outer_export_index")
            guard = 0
            while outer is not None and outer not in top_pos and guard < 8:
                outer = exports.get(outer, {}).get("outer_export_index")
                guard += 1
            if outer in top_pos:
                effects.append((top_pos[outer], 1, eff, ei))

    effects.sort(key=lambda t: (t[0], t[1]))
    hide_occ.sort()
    hide_overkill_pos = None
    for exec_idx, _, eff, _ in effects:
        if eff == "HideOverkillBonus" and hide_overkill_pos is None:
            hide_overkill_pos = exec_idx
    return {
        "hide_coin_ui": [idx for idx, _ in hide_occ],
        "hide_coin_ui_exports": [ei for _, ei in hide_occ],
        "hide_after_overkill": (
            sum(1 for idx, _ in hide_occ if hide_overkill_pos is not None and idx > hide_overkill_pos)
        ),
        "hide_overkill": hide_overkill_pos,
        "order": [f"{eff}@{idx}" for idx, _, eff, _ in effects],
        "restart": next((idx for idx, _, eff, _ in effects if eff == "RestartMainGame"), None),
        "nested_show_overkill": any(
            eff == "ShowOverkillBonus" and top_pos.get(ei) is None for _, _, eff, ei in effects
        ),
    }


def extract_branch(scoring_src: str, marker: str, end_markers: list[str]) -> str:
    start = scoring_src.find(marker)
    if start < 0:
        return ""
    end = len(scoring_src)
    for em in end_markers:
        p = scoring_src.find(em, start + len(marker))
        if p >= 0:
            end = min(end, p)
    return scoring_src[start:end]


def parse_plan_branch(branch: str) -> dict:
    def flag(name: str) -> bool | None:
        m = re.search(rf"out\.{name}\s*=\s*(true|false)\s*;", branch)
        return (m.group(1) == "true") if m else None

    def num(name: str) -> int:
        m = re.search(rf"out\.{name}\s*=\s*(\d+)\s*;", branch)
        return int(m.group(1)) if m else 0

    return {
        "hide_coin_ui_count": num("hide_coin_ui_count"),
        "hide_coin_ui_after_overkill_count": num("hide_coin_ui_after_overkill_count"),
        "runs_add_coin_battle_win": flag("runs_add_coin_battle_win"),
        "runs_hide_coin_ui": flag("runs_hide_coin_ui"),
        "runs_hide_overkill_bonus": flag("runs_hide_overkill_bonus"),
        "runs_show_overkill_bonus": flag("runs_show_overkill_bonus"),
        "runs_show_level_up": flag("runs_show_level_up"),
        "runs_start_search_mode": flag("runs_start_search_mode"),
        "start_search_mode_win": flag("start_search_mode_win"),
        "runs_restart_main_game": flag("runs_restart_main_game"),
    }


def expected_plan_from_decoded(facts: dict) -> dict:
    order = facts["order"]
    names = [o.split("@")[0] for o in order]
    return {
        "hide_coin_ui_count": len(facts["hide_coin_ui"]),
        "hide_coin_ui_after_overkill_count": facts["hide_after_overkill"],
        "runs_add_coin_battle_win": "AddCoinBattleWin" in names,
        "runs_hide_coin_ui": "HideCoinUI" in names,
        "runs_hide_overkill_bonus": "HideOverkillBonus" in names,
        "runs_show_overkill_bonus": "ShowOverkillBonus" in names,
        "runs_show_level_up": "ShowLevelUp" in names,
        "runs_start_search_mode": "StartSearchMode" in names,
        "runs_restart_main_game": "RestartMainGame" in names,
    }


def audit(repo: Path) -> dict:
    decoded_path = repo / "analysis" / "gameplay" / "event_scripts_decoded.json"
    scoring_path = repo / "src" / "gameplay" / "scoring.cpp"
    session_path = repo / "src" / "gameplay" / "main_game_session.cpp"
    if not decoded_path.exists():
        raise FileNotFoundError(decoded_path)
    scripts, decoded_sha = load_scripts(decoded_path)
    scoring_src = scoring_path.read_text(encoding="utf-8")
    session_src = session_path.read_text(encoding="utf-8")

    checks = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    facts_out = {}
    for name, exp in EXPECTED.items():
        if name not in scripts:
            check(f"decoded.{name}.present", False, "script missing from decoded JSON")
            continue
        facts = analyze_script(scripts[name])
        facts_out[name] = facts
        check(f"decoded.{name}.hide_coin_ui",
              facts["hide_coin_ui"] == exp["hide_coin_ui"],
              f"exec indices {facts['hide_coin_ui']} vs expected {exp['hide_coin_ui']}")
        check(f"decoded.{name}.hide_coin_ui_exports",
              facts["hide_coin_ui_exports"] == exp["hide_coin_ui_exports"],
              f"exports {facts['hide_coin_ui_exports']} vs expected {exp['hide_coin_ui_exports']}")
        check(f"decoded.{name}.hide_after_overkill",
              facts["hide_after_overkill"] == exp["hide_after_overkill"],
              f"after_count {facts['hide_after_overkill']} vs expected {exp['hide_after_overkill']}")
        check(f"decoded.{name}.order",
              facts["order"] == exp["order"],
              f"order {facts['order']} vs expected {exp['order']}")

    # Port BattleCoinFlowPlan parity (src/gameplay/scoring.cpp).
    plan_branches = {
        "CS_Battle_Win": extract_branch(scoring_src, 'script_name == "CS_Battle_Win"',
                                        ['} else if (script_name == "CS_Battle_Draw")']),
        "CS_Battle_Draw": extract_branch(scoring_src, 'script_name == "CS_Battle_Draw"',
                                         ['} else if (script_name == "CS_Battle_Lose")']),
        "CS_Battle_Lose": extract_branch(scoring_src, 'script_name == "CS_Battle_Lose"',
                                         ['} else if (script_name == "CS_EVENT_010_00")']),
        "CS_EVENT_010_00": extract_branch(scoring_src, 'script_name == "CS_EVENT_010_00"',
                                          ['} else if (script_name == "CS_EVENT_110_00")']),
        "CS_Search_GetKey_Gold": extract_branch(
            scoring_src, 'script_name == "CS_Search_GetKey_Gold"',
            ['} else if (script_name == "CS_Search_StartFromLose")']),
    }
    port_plans = {}
    # Port StartSearchMode polarity is not serialized in the decoded command
    # class; the port models Win/EVENT_010_00 as win=true and Lose as false.
    expected_win_polarity = {
        "CS_Battle_Win": True,
        "CS_Battle_Draw": None,
        "CS_Battle_Lose": False,
        "CS_EVENT_010_00": True,
        "CS_Search_GetKey_Gold": None,
    }
    for name, branch in plan_branches.items():
        check(f"port.{name}.branch_found", bool(branch), "plan_battle_coin_flow branch located")
        if not branch:
            continue
        actual = parse_plan_branch(branch)
        port_plans[name] = actual
        expected = expected_plan_from_decoded(facts_out[name])
        for key, exp_val in expected.items():
            got = actual.get(key)
            if isinstance(exp_val, bool):
                got = bool(got)  # struct default is false when not assigned
            check(f"port.{name}.{key}", got == exp_val,
                  f"port={got!r} decoded={exp_val!r}")
        if expected_win_polarity[name] is not None:
            exp_win = expected_win_polarity[name]
            check(f"port.{name}.start_search_mode_win", actual.get("start_search_mode_win") is exp_win,
                  f"port={actual.get('start_search_mode_win')!r} expected={exp_win!r}")
    if "CS_Search_GetKey_Gold" in port_plans:
        silver = dict(port_plans["CS_Search_GetKey_Gold"])
        expected_silver = expected_plan_from_decoded(facts_out["CS_Search_GetKey_Silver"])
        for key, exp_val in expected_silver.items():
            got = silver.get(key)
            if isinstance(exp_val, bool):
                got = bool(got)
            check(f"port.CS_Search_GetKey_Silver.{key}", got == exp_val,
                  f"shared branch port={got!r} decoded={exp_val!r}")

    # Port emission order (src/gameplay/main_game_session.cpp): HideCoinUI
    # calls must bracket the HideOverkillBonus emission.
    f_start = session_src.find("void apply_battle_result_script_commands(")
    f_end = session_src.find("// BustBartender (T26)", f_start if f_start >= 0 else 0)
    fn = session_src[f_start:f_end] if f_start >= 0 else ""
    check("port.session.apply_fn_found", bool(fn), "apply_battle_result_script_commands located")
    if fn:
        pos_total = fn.find("plan.hide_coin_ui_count")
        pos_after = fn.find("plan.hide_coin_ui_after_overkill_count")
        pos_before_loop = fn.find("for (int i = 0; i < hide_coin_ui_before; ++i)")
        pos_hide_overkill = fn.find('ctx.record("script_command", state, tick, "HideOverkillBonus")')
        pos_after_loop = fn.find("for (int i = 0; i < hide_coin_ui_after; ++i)")
        check("port.session.counts_plan_occurrences", pos_total >= 0 and pos_after >= 0,
              "hide_coin_ui_count + hide_coin_ui_after_overkill_count read")
        check("port.session.hide_coin_before_overkill",
              pos_before_loop >= 0 and pos_hide_overkill >= 0 and pos_before_loop < pos_hide_overkill,
              "first HideCoinUI occurrences run before HideOverkillBonus")
        check("port.session.hide_coin_after_overkill",
              pos_hide_overkill >= 0 and pos_after_loop > pos_hide_overkill,
              "remaining HideCoinUI occurrences run after HideOverkillBonus")
        check("port.session.out_coin_ui_sink",
              'out_coin_ui("WB_MainGame")' in fn,
              "BP_ChobiCommand_HideCoinUI_C -> out_coin_ui(WB_MainGame)")
        check("port.session.no_widget_hide",
              'hide_widget("WB_MainGame")' not in fn,
              "HideCoinUI never hides the WB_MainGame widget itself")
        check("port.session.hide_coin_before_levelup",
              pos_after_loop >= 0 and
              fn.find('ctx.record("script_command", state, tick, "ShowLevelUp")') > pos_after_loop,
              "after-overkill HideCoinUI runs before ShowLevelUp")

    passed = sum(1 for c in checks if c["ok"])
    return {
        "schema": SCHEMA,
        "source": {
            "event_scripts_decoded_sha256": decoded_sha,
            "scoring_cpp_sha256": hashlib.sha256(scoring_src.encode("utf-8")).hexdigest(),
            "main_game_session_cpp_sha256": hashlib.sha256(session_src.encode("utf-8")).hexdigest(),
        },
        "decoded": facts_out,
        "port_plans": port_plans,
        "checks": checks,
        "summary": {"passed": passed, "total": len(checks), "ok": passed == len(checks)},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository root")
    ap.add_argument("--json", dest="json_out", default="", help="write audit JSON to file")
    ap.add_argument("--quiet", action="store_true", help="only print the summary line")
    args = ap.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        result = audit(repo)
    except Exception as exc:  # harness/input error
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8", newline="\n")
    s = result["summary"]
    if not args.quiet:
        for c in result["checks"]:
            if not c["ok"]:
                print(f"FAIL {c['id']}: {c['detail']}")
        print(json.dumps(result["decoded"], indent=2, sort_keys=True))
    print(f"{'PASS' if s['ok'] else 'FAIL'}: {s['passed']}/{s['total']} checks "
          f"decoded_sha256={result['source']['event_scripts_decoded_sha256']}")
    return 0 if s["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
