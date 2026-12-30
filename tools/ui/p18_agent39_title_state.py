#!/usr/bin/env python3
"""Recover/verify WB_Title state rules (task p18, helper agent-39).

Reads committed repository data only:

  * analysis/ui/umg_bytecode_lift.json       (WB_Title Blueprint pseudocode)
  * analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json
  * analysis/ui/runtime/p18_flow_bindings.json

and emits a deterministic machine-readable spec
(analysis/ui/runtime/p18_agent39_title_state.json) describing what the original
title screen does with its save/challenge state:

  * Button_Continue.SetIsEnabled(BCS_PlayerProgressSubsystem.DoesSaveDataExist())
    on title construction (ExecuteUbergraph_WB_Title block L7348 -> L7583) and
    again inside Clear SaveData;
  * RefreshChallengeButton(): IsChallengeUnlocked() ->
    Button_Challenge.SetVisibility(4 = SelfHitTestInvisible) and
    ChallengeNewBadge.SetVisibility(3 = HitTestInvisible if IsChallengeNew()
    else 1 = Collapsed); not unlocked -> both SetVisibility(1 = Collapsed);
  * New Game click: DoesSaveDataExist() -> OpenConfirmDialog("NewGame") else
    OpenDifficultySelect;
  * Button_DeleteSaveGame has no SetIsEnabled call anywhere in the lifted
    WB_Title pseudocode (explicitly recorded as not recovered, not guessed);
  * layout/CDO style facts for the affected widgets;
  * audit of the committed p18 flow bindings against those rules.

Usage (from the repository root):

  python tools/ui/p18_agent39_title_state.py --check
  python tools/ui/p18_agent39_title_state.py --write
  python tools/ui/p18_agent39_title_state.py --pixels-dir C:/path/to/p02/shots

`--pixels-dir` optionally re-measures the two referenced p02 title captures
(006_video_05.png, 139_title_after_save_b.png) with tools/parity/dgimage.py and
compares them against the committed derived metrics. The captures themselves
are NOT committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.ui_title_state_spec/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent39_title_state.json"
LIFT_REL = "analysis/ui/umg_bytecode_lift.json"
TITLE_REL = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Title/WB_Title.json"
BINDINGS_REL = "analysis/ui/runtime/p18_flow_bindings.json"

VISIBILITY_ENUM = {
    "Visible": 0,
    "Collapsed": 1,
    "Hidden": 2,
    "HitTestInvisible": 3,
    "SelfHitTestInvisible": 4,
}
ENUM_BY_VALUE = {v: k for k, v in VISIBILITY_ENUM.items()}

WIDGETS = {
    "Button_Continue": "Root/VerticalBox_0/Button_Continue",
    "Button_Challenge": "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge",
    "ChallengeNewBadge": "Root/VerticalBox_0/Overlay_Challenge/ChallengeNewBadge",
    "Button_DeleteSaveGame": "Root/Button_DeleteSaveGame",
}

P02_FILES = {
    "title_no_save": "006_video_05.png",
    "title_has_save": "139_title_after_save_b.png",
}
# Region used for the Continue label in both 960x540 p02 captures.
P02_LABEL_REGION = {"x0": 440, "x1": 525, "y0": 344, "y1": 367}
P02_RED_CRITERIA = "r > g + 25 and r > 70"
# Derived measurements of the two external p02 captures (files are not committed;
# regenerate/verify with --pixels-dir against the original capture cache).
P02_COMMITTED_METRICS = {
    "title_no_save": {
        "file": P02_FILES["title_no_save"],
        "sha256": "7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3",
        "resolution": [960, 540],
        "label_region": P02_LABEL_REGION,
        "red_pixel_criteria": P02_RED_CRITERIA,
        "red_pixel_count": 274,
        "peak_rgb": [141, 24, 67],
        "peak_xy": [477, 351],
    },
    "title_has_save": {
        "file": P02_FILES["title_has_save"],
        "sha256": "85575c7d5d6b3427130bc15cd50bb8ead9fa2e292224f7a8c5371d666a51b002",
        "resolution": [960, 540],
        "label_region": P02_LABEL_REGION,
        "red_pixel_criteria": P02_RED_CRITERIA,
        "red_pixel_count": 275,
        "peak_rgb": [255, 0, 90],
        "peak_xy": [501, 359],
    },
}


def _load_utf8(rel: str):
    path = REPO_ROOT / rel
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _line_label(pseudocode: list[str], index: int) -> str | None:
    """Most recent 'Lxxxx:' label at or before `index`."""
    for i in range(index, -1, -1):
        line = pseudocode[i].strip()
        if re.fullmatch(r"L\d+:", line):
            return line[:-1]
    return None


def _find_function(pkg: dict, name: str) -> dict:
    for fn in pkg["functions"]:
        if fn["name"] == name:
            return fn
    raise ValueError(f"WB_Title function not found in lift: {name}")


def _pcode(pkg: dict, name: str) -> list[str]:
    return list(_find_function(pkg, name).get("pseudocode", []))


def _locate(pseudocode: list[str], needle: str) -> list[int]:
    return [i for i, line in enumerate(pseudocode) if needle in line]


def _must_locate(pseudocode: list[str], needle: str, where: str, count: int = 1) -> list[int]:
    hits = _locate(pseudocode, needle)
    if len(hits) != count:
        raise ValueError(f"{where}: expected {count} occurrence(s) of {needle!r}, found {len(hits)}")
    return hits


def _evidence_line(fn_name: str, pseudocode: list[str], index: int) -> dict:
    return {
        "function": fn_name,
        "pseudocode_index": index,
        "line_label": _line_label(pseudocode, index),
        "code": pseudocode[index],
    }


def _linear_to_srgb8(value: float) -> int:
    v = max(0.0, min(1.0, float(value)))
    if v <= 0.0031308:
        s = 12.92 * v
    else:
        s = 1.055 * (v ** (1.0 / 2.4)) - 0.055
    return int(round(max(0.0, min(1.0, s)) * 255.0))


def _spec_color(obj: dict | None) -> dict | None:
    """Normalise a recovered FSlateColor/SpecifiedColor-ish dict."""
    if not isinstance(obj, dict) or not obj:
        return None
    if "SpecifiedColor" in obj and isinstance(obj["SpecifiedColor"], dict):
        c = obj["SpecifiedColor"]
    else:
        c = obj
    if not all(k in c for k in ("r", "g", "b")):
        return None
    linear = [c.get("r"), c.get("g"), c.get("b")]
    out = {
        "stored_rgba": [c.get("r"), c.get("g"), c.get("b"), c.get("a", 1.0)],
        "stored_hex": c.get("hex"),
        "linear_to_srgb8": [_linear_to_srgb8(x) for x in linear],
        "use_rule": obj.get("ColorUseRule") if isinstance(obj, dict) else None,
    }
    if out["use_rule"] is None:
        out.pop("use_rule")
    return out


def _widget_layout_facts(layout: dict) -> dict:
    by_name = {w["name"]: w for w in layout["widgets"]}
    facts = {}
    for name in ("Button_Continue", "Button_Challenge", "ChallengeNewBadge", "Button_DeleteSaveGame"):
        w = by_name.get(name)
        if w is None:
            raise ValueError(f"WB_Title layout is missing widget {name}")
        if w["path"] != WIDGETS[name]:
            raise ValueError(f"WB_Title widget {name} path changed: {w['path']!r} != {WIDGETS[name]!r}")
        props = w.get("properties", {}) or {}
        entry = {
            "path": w["path"],
            "class": w.get("class"),
            "default_visibility": w.get("visibility"),
            "default_render_opacity": w.get("render_opacity"),
        }
        text_obj = props.get("ComponentText") or w.get("text")
        if isinstance(text_obj, dict):
            entry["text_key"] = text_obj.get("key")
            entry["text_table"] = text_obj.get("table")
        if "bUseTextColor" in props:
            entry["use_text_color"] = props.get("bUseTextColor")
        if "TextDefaultColor" in props:
            entry["text_default_color"] = _spec_color(props.get("TextDefaultColor"))
        if "TextNavigatedColor" in props:
            entry["text_navigated_color"] = _spec_color(props.get("TextNavigatedColor"))
        if "In Width Override" in props:
            entry["width_override"] = props.get("In Width Override")
        if "In Height Override" in props:
            entry["height_override"] = props.get("In Height Override")
        style = props.get("Button Style")
        if isinstance(style, dict):
            states = {}
            for st in ("Normal", "Hovered", "Pressed", "Disabled"):
                if st not in style:
                    continue
                sd = style[st]
                res = sd.get("ResourceObject") if isinstance(sd, dict) else None
                states[st] = {
                    "brush": res.get("name") if isinstance(res, dict) else None,
                    "brush_path": res.get("path") if isinstance(res, dict) else None,
                    "tint": _spec_color(sd.get("TintColor")) if isinstance(sd, dict) else None,
                }
            entry["button_style_states"] = states
            entry["has_disabled_brush"] = "Disabled" in states
            fg = {}
            for st in ("NormalForeground", "HoveredForeground", "PressedForeground", "DisabledForeground"):
                if st not in style:
                    continue
                col = _spec_color(style[st])
                fg[st] = col if col is not None else {"unspecified": True}
            entry["foreground_states"] = fg
        if name == "ChallengeNewBadge":
            font = w.get("font") or {}
            if isinstance(font, dict):
                entry["font_name"] = (font.get("FontObject") or {}).get("name")
                entry["font_size"] = font.get("Size")
        facts[name] = entry
    return facts


def _extract_continue_rule(pkg: dict) -> dict:
    calls = []
    for fn in pkg["functions"]:
        pc = fn.get("pseudocode", [])
        for i, line in enumerate(pc):
            m = re.fullmatch(r"Button_Continue\.SetIsEnabled\(([^)]+)\)", line.strip())
            if not m:
                continue
            arg = m.group(1).strip()
            assign_idx = None
            for j in range(i - 1, max(-1, i - 8), -1):
                if re.fullmatch(re.escape(arg) + r"\s*=\s*.*DoesSaveDataExist\(\)", pc[j].strip()):
                    assign_idx = j
                    break
            if assign_idx is None:
                raise ValueError(f"{fn['name']}[{i}]: SetIsEnabled arg {arg!r} not tied to DoesSaveDataExist()")
            calls.append({
                "function": fn["name"],
                "pseudocode_index": i,
                "line_label": _line_label(pc, i),
                "code": line.strip(),
                "predicate_variable": arg,
                "predicate_assignment": _evidence_line(fn["name"], pc, assign_idx),
            })
    if len(calls) != 2:
        raise ValueError(f"expected exactly 2 Button_Continue.SetIsEnabled calls in WB_Title, found {len(calls)}")
    calls.sort(key=lambda c: (c["function"] != "ExecuteUbergraph_WB_Title", c["pseudocode_index"]))
    ub_pc = _pcode(pkg, "ExecuteUbergraph_WB_Title")
    construct_pc = _pcode(pkg, "Construct")
    entry_hits = [i for i, l in enumerate(construct_pc) if "ExecuteUbergraph_WB_Title(7348)" in l]
    if len(entry_hits) != 1:
        raise ValueError("Construct no longer dispatches ExecuteUbergraph_WB_Title(7348)")
    label7348 = _must_locate(ub_pc, "L7348:", "ExecuteUbergraph_WB_Title", 1)[0]
    ub_call = [c for c in calls if c["function"] == "ExecuteUbergraph_WB_Title"][0]
    idx = ub_call["pseudocode_index"]
    if not (label7348 < idx):
        raise ValueError("SetIsEnabled site is not after L7348")
    # The construct block returns at the first return_from_flow after the call;
    # the only branch before the call jumps to L7511, which is still before it.
    ret_hits = [i for i in range(idx + 1, len(ub_pc)) if ub_pc[i].strip() == "return_from_flow"]
    if not ret_hits:
        raise ValueError("no return_from_flow after ExecuteUbergraph SetIsEnabled")
    l7511 = _must_locate(ub_pc, "L7511:", "ExecuteUbergraph_WB_Title", 1)[0]
    if not (label7348 < l7511 < idx):
        raise ValueError("unexpected branch structure before SetIsEnabled")
    ub_call["reached_from"] = [
        "Construct -> WB_Title_C.ExecuteUbergraph_WB_Title(7348)",
        "block L7348 -> L7511 -> SetIsEnabled site (every path; FadeInV2 validity branch rejoins at L7511)",
    ]
    clear_call = [c for c in calls if c["function"] == "Clear SaveData"][0]
    clear_call["reached_from"] = [
        "Clear SaveData (defined as calling subclass of WB_Title)",
        "ExecuteUbergraph_WB_Title OnConfirmDialogResult DeleteSaveData branch -> Clear SaveData",
    ]
    ub_pc_evidence = [
        _evidence_line("ExecuteUbergraph_WB_Title", ub_pc, label7348),
        _evidence_line("ExecuteUbergraph_WB_Title", ub_pc, l7511),
        _evidence_line("ExecuteUbergraph_WB_Title", ub_pc, idx),
    ]
    return {
        "name": "continue_enabled",
        "status": "confirmed",
        "confidence": "confirmed from lifted Blueprint pseudocode",
        "widget": "Button_Continue",
        "path": WIDGETS["Button_Continue"],
        "predicate": "BCS_PlayerProgressSubsystem.DoesSaveDataExist()",
        "operation": "SetIsEnabled(DoesSaveDataExist())",
        "state_mapping": "has_save=true -> enabled; has_save=false -> disabled",
        "calls": calls,
        "evidence_block": ub_pc_evidence,
    }


def _extract_challenge_rule(pkg: dict) -> dict:
    pc = _pcode(pkg, "RefreshChallengeButton")
    expected = [
        "IsChallengeUnlocked()",
        "if (!CallFunc_IsChallengeUnlocked_ReturnValue) goto L253",
        "Button_Challenge.SetVisibility(4)",
        "IsChallengeNew()",
        "if (!CallFunc_IsChallengeNew_ReturnValue) goto L296",
        "ChallengeNewBadge.SetVisibility(3)",
        "Button_Challenge.SetVisibility(1)",
        "ChallengeNewBadge.SetVisibility(1)",
    ]
    joined = "\n".join(pc)
    for needle in expected:
        if needle not in joined:
            raise ValueError(f"RefreshChallengeButton no longer contains {needle!r}")
    ops = []
    for i, line in enumerate(pc):
        m = re.fullmatch(r"(\w+)\.SetVisibility\((\d+)\)", line.strip())
        if m:
            widget, value = m.group(1), int(m.group(2))
            if value not in ENUM_BY_VALUE:
                raise ValueError(f"unknown visibility value {value}")
            if widget not in WIDGETS:
                raise ValueError(f"RefreshChallengeButton targets unknown widget {widget}")
            ops.append({
                "widget": widget,
                "path": WIDGETS[widget],
                "op": "SetVisibility",
                "value": value,
                "value_enum": ENUM_BY_VALUE[value],
                "pseudocode_index": i,
                "code": line.strip(),
            })
    got = [(o["widget"], o["value"]) for o in ops]
    want = [("Button_Challenge", 4), ("ChallengeNewBadge", 3), ("Button_Challenge", 1), ("ChallengeNewBadge", 1)]
    if got != want:
        raise ValueError(f"RefreshChallengeButton visibility sequence changed: {got} != {want}")
    callers = []
    for fn in pkg["functions"]:
        fpc = fn.get("pseudocode", [])
        for i, line in enumerate(fpc):
            if re.fullmatch(r"RefreshChallengeButton\(\)", line.strip()):
                callers.append(_evidence_line(fn["name"], fpc, i))
    caller_names = sorted(c["function"] for c in callers)
    if caller_names != ["Clear SaveData", "ExecuteUbergraph_WB_Title"]:
        raise ValueError(f"unexpected RefreshChallengeButton callers: {caller_names}")
    branches = [
        {
            "when": {"predicate": "IsChallengeUnlocked()", "value": True},
            "ops": [
                ops[0],
                {"when": {"predicate": "IsChallengeNew()", "value": True}, "ops": [ops[1]]},
                {"when": {"predicate": "IsChallengeNew()", "value": False}, "ops": [ops[3]]},
            ],
        },
        {
            "when": {"predicate": "IsChallengeUnlocked()", "value": False},
            "ops": [ops[2], ops[3]],
        },
    ]
    return {
        "name": "refresh_challenge_button",
        "status": "confirmed",
        "confidence": "confirmed from lifted Blueprint pseudocode",
        "function": "RefreshChallengeButton",
        "callers": callers,
        "predicates": ["BCS_PlayerProgressSubsystem.IsChallengeUnlocked()", "BCS_PlayerProgressSubsystem.IsChallengeNew()"],
        "branches": branches,
        "pseudocode": pc,
        "visibility_ops": ops,
    }


def _extract_new_game_guard(pkg: dict) -> dict:
    pc = _pcode(pkg, "ExecuteUbergraph_WB_Title")
    exists = _must_locate(pc, "CallFunc_DoesSaveDataExist_ReturnValue = ", "ExecuteUbergraph_WB_Title", 1)
    i = exists[0]
    window = pc[i:i + 12]
    if not any("OpenConfirmDialog" in l and 'Name("NewGame")' in l for l in window):
        raise ValueError("New Game DoesSaveDataExist branch no longer opens NewGame confirmation")
    if not any("OpenDifficultySelect" in l for l in window):
        raise ValueError("New Game DoesSaveDataExist branch no longer opens difficulty select")
    cond = next(j for j in range(i, min(i + 4, len(pc))) if "if (!" in pc[j] and "DoesSaveDataExist_ReturnValue" in pc[j])
    confirm = next(j for j in range(i, min(i + 8, len(pc))) if "OpenConfirmDialog" in pc[j] and 'Name("NewGame")' in pc[j])
    difficulty = next(j for j in range(i, min(i + 12, len(pc))) if "OpenDifficultySelect" in pc[j])
    evidence = [
        _evidence_line("ExecuteUbergraph_WB_Title", pc, i),
        _evidence_line("ExecuteUbergraph_WB_Title", pc, cond),
        _evidence_line("ExecuteUbergraph_WB_Title", pc, confirm),
        _evidence_line("ExecuteUbergraph_WB_Title", pc, difficulty),
    ]
    return {
        "name": "new_game_confirm_guard",
        "status": "confirmed",
        "confidence": "confirmed from lifted Blueprint pseudocode",
        "predicate": "BCS_PlayerProgressSubsystem.DoesSaveDataExist()",
        "when_true": "OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, Name(\"NewGame\"), 120) -> return",
        "when_false": "OpenDifficultySelect(WB_DifficultySelect_C, 120)",
        "evidence": evidence,
    }


def _extract_delete_flow(pkg: dict) -> dict:
    pc = _pcode(pkg, "ExecuteUbergraph_WB_Title")
    dlg = _must_locate(pc, "DeleteSaveConfirmMessage", "ExecuteUbergraph_WB_Title", 1)[0]
    if 'Name("DeleteSaveData")' not in pc[dlg]:
        raise ValueError("DeleteSaveData dialog branch changed")
    clear_any = _must_locate(pc, "Clear SaveData()", "ExecuteUbergraph_WB_Title", 1)[0]
    clear_pc = _pcode(pkg, "Clear SaveData")
    clear_ops = {
        "delete_save_data": _must_locate(clear_pc, ".DeleteSaveData()", "Clear SaveData", 1)[0],
        "does_save_exist": _must_locate(clear_pc, ".DoesSaveDataExist()", "Clear SaveData", 1)[0],
        "set_enabled": _must_locate(clear_pc, "Button_Continue.SetIsEnabled(", "Clear SaveData", 1)[0],
        "refresh_challenge": _must_locate(clear_pc, "RefreshChallengeButton()", "Clear SaveData", 1)[0],
    }
    return {
        "name": "clear_save_data",
        "status": "confirmed",
        "confidence": "confirmed from lifted Blueprint pseudocode",
        "trigger": "Title Delete Save Data button opens WB_Setting_Confirm with request id DeleteSaveData; confirmed DeleteSaveData branch calls Clear SaveData",
        "evidence": {
            "delete_dialog": _evidence_line("ExecuteUbergraph_WB_Title", pc, dlg),
            "caller": _evidence_line("ExecuteUbergraph_WB_Title", pc, clear_any),
            "function_body": clear_pc,
            "function_indices": clear_ops,
        },
        "post_conditions": [
            "BCS_PlayerProgressSubsystem.DeleteSaveData()",
            "Button_Continue.SetIsEnabled(DoesSaveDataExist())",
            "RefreshChallengeButton()",
        ],
    }


def _extract_delete_save_enabled(pkg: dict) -> dict:
    hits = []
    total_set_enabled = 0
    for fn in pkg["functions"]:
        for i, line in enumerate(fn.get("pseudocode", [])):
            if ".SetIsEnabled(" in line:
                total_set_enabled += 1
                if "Button_DeleteSaveGame" in line:
                    hits.append(_evidence_line(fn["name"], fn.get("pseudocode", []), i))
    if total_set_enabled != 2 or hits:
        raise ValueError(
            f"unexpected SetIsEnabled inventory: total={total_set_enabled}, DeleteSaveGame hits={hits}"
        )
    return {
        "name": "delete_save_button_enabled",
        "status": "not_recovered",
        "confidence": "negative evidence: absent from lifted WB_Title pseudocode",
        "widget": "Button_DeleteSaveGame",
        "path": WIDGETS["Button_DeleteSaveGame"],
        "set_is_enabled_sites_in_wb_title": total_set_enabled,
        "sites_targeting_button_delete_save_game": 0,
        "observed": (
            "All 2 SetIsEnabled calls in WB_Title target Button_Continue "
            "(ExecuteUbergraph_WB_Title and Clear SaveData). No lifted WB_Title "
            "function calls SetIsEnabled on Button_DeleteSaveGame. Its layout "
            "Button Style defines Normal/Hovered/Pressed brushes (no Disabled "
            "brush) while DisabledForeground is specified (C0C0C0). Its IsEnabled "
            "state cannot be claimed from the lifted pseudocode alone."
        ),
    }


def _project_title_state(has_save: bool, challenge_unlocked: bool, challenge_new: bool) -> list[dict]:
    """Widget ops implied by the recovered WB_Title rules for one state tuple."""
    ops = [{
        "op": "set_enabled",
        "path": WIDGETS["Button_Continue"],
        "widget": "Button_Continue",
        "enabled": bool(has_save),
        "source": "DoesSaveDataExist()",
    }]
    if challenge_unlocked:
        ops.append({
            "op": "set_visibility",
            "path": WIDGETS["Button_Challenge"],
            "widget": "Button_Challenge",
            "value": VISIBILITY_ENUM["SelfHitTestInvisible"],
            "value_enum": "SelfHitTestInvisible",
            "source": "RefreshChallengeButton IsChallengeUnlocked()==true",
        })
        badge_value = VISIBILITY_ENUM["HitTestInvisible"] if challenge_new else VISIBILITY_ENUM["Collapsed"]
        ops.append({
            "op": "set_visibility",
            "path": WIDGETS["ChallengeNewBadge"],
            "widget": "ChallengeNewBadge",
            "value": badge_value,
            "value_enum": ENUM_BY_VALUE[badge_value],
            "source": "RefreshChallengeButton IsChallengeNew()",
        })
    else:
        for widget in ("Button_Challenge", "ChallengeNewBadge"):
            ops.append({
                "op": "set_visibility",
                "path": WIDGETS[widget],
                "widget": widget,
                "value": VISIBILITY_ENUM["Collapsed"],
                "value_enum": "Collapsed",
                "source": "RefreshChallengeButton IsChallengeUnlocked()==false",
            })
    return ops


def _scenario_state_changes(scenario: dict) -> list[dict]:
    changes = []
    for phase in ("initial", "steps"):
        for st in scenario.get(phase, []) or []:
            if isinstance(st, dict) and st.get("op") == "set_state" and "name" in st:
                changes.append({"phase": phase, "name": st["name"], "value": st.get("value")})
    return changes


def _audit_bindings(bindings: dict) -> dict:
    defaults = bindings.get("initial_state", {}) or {}
    scenarios = bindings.get("scenarios", []) or []
    op_kinds = set()
    state_names_set = set()
    unlocked_true = []
    title_scenarios = []
    for sc in scenarios:
        sc_id = sc.get("id")
        changes = _scenario_state_changes(sc)
        state = {
            "has_save": bool(defaults.get("has_save", False)),
            "challenge_unlocked": bool(defaults.get("challenge_unlocked", False)),
            "challenge_new": bool(defaults.get("challenge_new", False)),
        }
        has_challenge_new_state = "challenge_new" in defaults
        sets_title = any(
            isinstance(s, dict) and s.get("op") == "replace_root" and s.get("screen") == "title"
            for s in (sc.get("initial", []) or []) + (sc.get("steps", []) or [])
        )
        state_effect_ops = []
        for ch in changes:
            state_names_set.add(ch["name"])
            if ch["name"] in state:
                state[ch["name"]] = bool(ch["value"])
                if ch["name"] == "challenge_unlocked" and ch["value"] is True:
                    unlocked_true.append(sc_id)
        for phase in ("initial", "steps"):
            for st in sc.get(phase, []) or []:
                if isinstance(st, dict) and st.get("op"):
                    op_kinds.add(st["op"])
                    if str(st.get("op", "")).startswith("set_") and any(
                        w in json.dumps(st) for w in ("Button_Continue", "Button_Challenge", "ChallengeNewBadge")
                    ):
                        state_effect_ops.append(st)
        if sets_title and any(ch["name"] == "has_save" for ch in changes):
            title_scenarios.append({
                "id": sc_id,
                "state": state,
                "p02_shot": sc.get("p02_shot"),
                "p02_description": sc.get("p02_description"),
                "state_changes": changes,
                "state_effect_ops_in_bindings": state_effect_ops,
                "expected_ops": _project_title_state(state["has_save"], state["challenge_unlocked"], state["challenge_new"]),
                "watch_fields": ["has_save", "challenge_unlocked", "has_challenge_save"],
            })
    # Keep the challenge_new presence flag honest across defaults and scenario state names.
    challenge_new_present = ("challenge_new" in defaults) or ("challenge_new" in state_names_set)
    title_scenarios.sort(key=lambda x: x["id"])
    return {
        "scenario_count": len(scenarios),
        "initial_state_watch_values": {
            k: defaults.get(k) for k in ("has_save", "challenge_unlocked", "has_challenge_save")
        },
        "challenge_new_state_present": challenge_new_present,
        "state_names_set_by_scenarios": sorted(state_names_set),
        "scenario_op_kinds": sorted(op_kinds),
        "scenarios_setting_challenge_unlocked_true": sorted(unlocked_true),
        "title_state_scenarios": title_scenarios,
        "findings": [
            "title_default and title_has_save differ only in the has_save state value; both set challenge_unlocked=false and focus Button_NewGame.",
            "No scenario sets challenge_unlocked=true, so the unlocked branch of RefreshChallengeButton is never exercised by the committed bindings.",
            "No challenge_new state exists in initial_state or scenarios; RefreshChallengeButton's IsChallengeNew() result (badge HitTestInvisible vs Collapsed) cannot be driven by the current bindings.",
            "Scenario steps contain no set_enabled/visibility/brush/color op targeting Button_Continue, Button_Challenge or ChallengeNewBadge; setting has_save only stores state, so the title widgets render identically unless runtime state application is added.",
        ],
    }


def _find_delete_save_flow(bindings: dict) -> dict | None:
    for rule in bindings.get("dispatch_rules", []) or []:
        if rule.get("guard") == "top == title and has_save" and "title.delete_save" in (rule.get("events") or []):
            return {
                "id": rule.get("id"),
                "events": rule.get("events"),
                "guard": rule.get("guard"),
                "actions": rule.get("actions"),
            }
    return None


def _find_clear_state_rules(bindings: dict) -> list[dict]:
    out = []
    for rule in bindings.get("dispatch_rules", []) or []:
        actions = rule.get("actions") or []
        if any(isinstance(a, dict) and a.get("op") == "clear_state" and a.get("target") == "has_save" for a in actions):
            out.append({
                "id": rule.get("id"),
                "events": rule.get("events"),
                "guard": rule.get("guard"),
                "actions": actions,
            })
    out.sort(key=lambda r: str(r.get("id")))
    return out


def measure_p02(shots_dir: Path) -> dict:
    """Measure title Continue label peaks in the two referenced p02 captures."""
    sys.path.insert(0, str(REPO_ROOT / "tools" / "parity"))
    import dgimage  # type: ignore

    result = {}
    reg = P02_LABEL_REGION
    for key, filename in P02_FILES.items():
        path = shots_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"missing p02 capture: {path}")
        raw = path.read_bytes()
        w, h, rgb, _meta = dgimage.decode_image(str(path))
        if (w, h) != (960, 540):
            raise ValueError(f"{filename}: unexpected resolution {w}x{h}, expected 960x540")
        peak = None
        count = 0
        for y in range(reg["y0"], reg["y1"]):
            for x in range(reg["x0"], reg["x1"]):
                i = (y * w + x) * 3
                r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
                if r > g + 25 and r > 70:
                    count += 1
                    cand = (r + g + b, r, g, b, x, y)
                    if peak is None or cand > peak:
                        peak = cand
        if peak is None:
            raise ValueError(f"{filename}: no Continue label pixels matched criteria")
        result[key] = {
            "file": filename,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "resolution": [w, h],
            "label_region": reg,
            "red_pixel_criteria": P02_RED_CRITERIA,
            "red_pixel_count": count,
            "peak_rgb": [peak[1], peak[2], peak[3]],
            "peak_xy": [peak[4], peak[5]],
        }
    return result


def build_spec(p02_metrics: dict | None = None) -> dict:
    lift, lift_sha = _load_utf8(LIFT_REL)
    layout, layout_sha = _load_utf8(TITLE_REL)
    bindings, bindings_sha = _load_utf8(BINDINGS_REL)
    if "WB_Title" not in lift.get("packages", {}):
        raise ValueError("umg_bytecode_lift.json has no WB_Title package")
    pkg = lift["packages"]["WB_Title"]
    if layout.get("asset_name") != "WB_Title":
        raise ValueError("title layout asset_name is not WB_Title")

    rules = {
        "continue_enabled": _extract_continue_rule(pkg),
        "refresh_challenge_button": _extract_challenge_rule(pkg),
        "new_game_confirm_guard": _extract_new_game_guard(pkg),
        "clear_save_data": _extract_delete_flow(pkg),
        "delete_save_button_enabled": _extract_delete_save_enabled(pkg),
    }
    layout_facts = _widget_layout_facts(layout)
    bindings_audit = _audit_bindings(bindings)
    if bindings_audit["title_state_scenarios"]:
        max_count = max(len(s["expected_ops"]) for s in bindings_audit["title_state_scenarios"])
    else:
        max_count = 0
    projections = {}
    for has_save in (False, True):
        for unlocked in (False, True):
            for new in (False, True):
                key = f"has_save={str(has_save).lower()},challenge_unlocked={str(unlocked).lower()},challenge_new={str(new).lower()}"
                projections[key] = _project_title_state(has_save, unlocked, new)

    checks = []

    def check(cid: str, ok: bool, detail: str):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    metrics = p02_metrics if p02_metrics is not None else P02_COMMITTED_METRICS
    cont = rules["continue_enabled"]
    check("continue_has_two_set_enabled_sites", len(cont["calls"]) == 2,
          f"{len(cont['calls'])} Button_Continue.SetIsEnabled sites: " +
          ", ".join(f"{c['function']}[{c['pseudocode_index']}]" for c in cont["calls"]))
    check("continue_predicate_is_does_save_data_exist",
          all("DoesSaveDataExist()" in c["predicate_assignment"]["code"] for c in cont["calls"]),
          "both SetIsEnabled arguments come from BCS_PlayerProgressSubsystem.DoesSaveDataExist()")
    check("construct_block_reaches_set_enabled",
          any("ExecuteUbergraph_WB_Title(7348)" in l for l in _pcode(pkg, "Construct")),
          "Construct dispatches ExecuteUbergraph_WB_Title(7348); SetIsEnabled at L7583 follows L7511 merge")
    ch = rules["refresh_challenge_button"]
    op_pairs = [(o["widget"], o["value"], o["value_enum"]) for o in ch["visibility_ops"]]
    check("refresh_challenge_visibility_mapping",
          op_pairs == [
              ("Button_Challenge", 4, "SelfHitTestInvisible"),
              ("ChallengeNewBadge", 3, "HitTestInvisible"),
              ("Button_Challenge", 1, "Collapsed"),
              ("ChallengeNewBadge", 1, "Collapsed"),
          ],
          f"visibility ops: {op_pairs}")
    check("refresh_challenge_callers",
          sorted(c["function"] for c in ch["callers"]) == ["Clear SaveData", "ExecuteUbergraph_WB_Title"],
          "RefreshChallengeButton called from title construct ubergraph and Clear SaveData")
    check("delete_save_enabled_not_recovered",
          rules["delete_save_button_enabled"]["status"] == "not_recovered" and
          rules["delete_save_button_enabled"]["set_is_enabled_sites_in_wb_title"] == 2,
          "no SetIsEnabled targeting Button_DeleteSaveGame in lifted WB_Title pseudocode")
    check("delete_save_layout_has_no_disabled_brush",
          layout_facts["Button_DeleteSaveGame"].get("has_disabled_brush") is False,
          "Button_DeleteSaveGame Button Style only defines Normal/Hovered/Pressed")
    check("continue_layout_has_disabled_visuals",
          layout_facts["Button_Continue"].get("has_disabled_brush") is True and
          not layout_facts["Button_Continue"]["foreground_states"].get("DisabledForeground", {}).get("unspecified", False),
          "Button_Continue has Disabled brush (Base_Button_Normal_ tint linear 0.1/0.1/0.1 a=0.8) and DisabledForeground")
    check("continue_default_color_srgb_matches_p02_enabled_peak",
          layout_facts["Button_Continue"]["text_default_color"]["linear_to_srgb8"] == [255, 0, 90] and
          layout_facts["Button_Continue"]["text_default_color"]["stored_hex"] == "FF005A",
          "SpecifiedColor linear (1.0, 0.0, 0.1022) encodes to sRGB8 (255, 0, 90), matching p02 139 enabled peak")
    check("bindings_never_set_challenge_unlocked_true",
          bindings_audit["scenarios_setting_challenge_unlocked_true"] == [],
          "no scenario exercises the unlocked RefreshChallengeButton branch")
    check("bindings_have_no_challenge_new_state",
          bindings_audit["challenge_new_state_present"] is False,
          "challenge_new is absent from initial_state and scenario set_state ops")
    title_sc = bindings_audit["title_state_scenarios"]
    by_id = {s["id"]: s for s in title_sc}
    check("bindings_title_scenarios_present",
          "title_default" in by_id and "title_has_save" in by_id,
          f"{len(title_sc)} title has_save scenarios audited: " + ", ".join(sorted(by_id)))
    if "title_default" in by_id and "title_has_save" in by_id:
        td, th = by_id["title_default"], by_id["title_has_save"]
        check("bindings_title_default_continue_disabled",
              td["state"]["has_save"] is False and
              td["expected_ops"][0]["op"] == "set_enabled" and td["expected_ops"][0]["enabled"] is False,
              "title_default implies set_enabled(Button_Continue, false)")
        check("bindings_title_has_save_continue_enabled",
              th["state"]["has_save"] is True and
              th["expected_ops"][0]["op"] == "set_enabled" and th["expected_ops"][0]["enabled"] is True,
              "title_has_save implies set_enabled(Button_Continue, true)")
        check("bindings_title_scenarios_lack_state_effect_ops",
              td["state_effect_ops_in_bindings"] == [] and th["state_effect_ops_in_bindings"] == [],
              "no scenario ops apply Continue/Challenge enabled/visibility state to widgets")
    no_save = metrics["title_no_save"]
    has_save = metrics["title_has_save"]
    check("p02_continue_disabled_dimmer_than_enabled",
          sum(no_save["peak_rgb"]) < sum(has_save["peak_rgb"]),
          f"no-save peak {no_save['peak_rgb']} vs has-save peak {has_save['peak_rgb']}")
    check("p02_enabled_peak_matches_srgb_text_color",
          has_save["peak_rgb"] == [255, 0, 90],
          f"has-save Continue peak {has_save['peak_rgb']} == linear(1,0,0.1022) encoded to sRGB8")
    check("p02_measurements_pinned",
          all(metrics[k]["sha256"] == P02_COMMITTED_METRICS[k]["sha256"] and
              metrics[k]["peak_rgb"] == P02_COMMITTED_METRICS[k]["peak_rgb"]
              for k in P02_FILES),
          "p02 capture hashes and Continue label peaks match the recorded external captures")

    p02_block = {
        "source": "external p02 original captures (not committed; derived metrics only)",
        "region": P02_LABEL_REGION,
        "criteria": P02_RED_CRITERIA,
        "measurements": metrics,
    }

    return {
        "schema": SCHEMA,
        "task": "p18",
        "agent": "agent-39",
        "provenance": {
            "bytecode_lift": {"path": LIFT_REL, "sha256": lift_sha},
            "layout": {"path": TITLE_REL, "sha256": layout_sha},
            "bindings": {"path": BINDINGS_REL, "sha256": bindings_sha},
        },
        "visibility_enum": {
            "values": VISIBILITY_ENUM,
            "confidence": "UE ESlateVisibility order; 1=Collapsed corroborated by layout defaults and collapsible branches, 4/3=visible states corroborated by the unlocked branch showing a Collapsed-by-default button/badge",
        },
        "rules": rules,
        "layout_facts": layout_facts,
        "state_to_widget_projection": {
            "note": "Widget ops implied by recovered WB_Title rules; not yet applied by the committed p18 bindings/runtime.",
            "ops_by_state": projections,
        },
        "bindings_audit": bindings_audit,
        "bindings_delete_save_flow": _find_delete_save_flow(bindings),
        "bindings_clear_state_rules": _find_clear_state_rules(bindings),
        "p02_evidence": p02_block,
        "checks": checks,
        "summary": {
            "check_count": len(checks),
            "checks_passed": sum(1 for c in checks if c["ok"]),
            "all_checks_ok": all(c["ok"] for c in checks),
            "rule_count": len(rules),
            "projection_state_count": len(projections),
        },
    }


def serialize(spec: dict) -> bytes:
    return (json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="write the spec JSON to the default output path")
    ap.add_argument("--check", action="store_true", help="rebuild and compare byte-for-byte with the committed spec")
    ap.add_argument("--pixels-dir", default=None, help="optional directory containing the two p02 captures to re-measure")
    args = ap.parse_args(argv)
    if not args.write and not args.check:
        args.check = True
    try:
        p02_spec_metrics = None
        if args.pixels_dir:
            p02_spec_metrics = measure_p02(Path(args.pixels_dir))
        spec = build_spec(p02_spec_metrics)
        payload = serialize(spec)
        failed = [c for c in spec["checks"] if not c["ok"]]
        if args.write:
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            OUTPUT.write_bytes(payload)
            print(f"wrote {OUTPUT.relative_to(REPO_ROOT).as_posix()} ({len(payload)} bytes, sha256 {hashlib.sha256(payload).hexdigest()})")
        if args.check:
            if not OUTPUT.is_file():
                print(f"FAIL: missing committed spec {OUTPUT}", file=sys.stderr)
                return 1
            current = OUTPUT.read_bytes()
            if current != payload:
                try:
                    cur_obj = json.loads(current.decode("utf-8"))
                    cur_stripped = serialize({k: v for k, v in cur_obj.items() if k != "p02_evidence"})
                except Exception:
                    cur_stripped = b""
                new_stripped = serialize({k: v for k, v in spec.items() if k != "p02_evidence"})
                import difflib
                if cur_stripped != new_stripped:
                    diff = list(difflib.unified_diff(
                        cur_stripped.decode().splitlines(), new_stripped.decode().splitlines(),
                        fromfile="committed", tofile="rebuilt", lineterm=""))
                    print("\n".join(diff[:60]), file=sys.stderr)
                    print("FAIL: committed spec differs from rebuilt spec", file=sys.stderr)
                    return 1
                print("FAIL: committed spec differs only in p02_evidence; regenerate with --pixels-dir or --write", file=sys.stderr)
                return 1
            if failed:
                for c in failed:
                    print(f"FAIL check {c['id']}: {c['detail']}", file=sys.stderr)
                return 1
            print(f"OK: {spec['summary']['check_count']} checks passed, spec {len(payload)} bytes sha256 {hashlib.sha256(payload).hexdigest()}")
        else:
            if failed:
                for c in failed:
                    print(f"FAIL check {c['id']}: {c['detail']}", file=sys.stderr)
                return 1
            print(f"OK: {len(spec['checks'])} checks passed")
        return 0
    except Exception as exc:  # pragma: no cover - CLI error path
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
