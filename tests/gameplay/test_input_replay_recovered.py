#!/usr/bin/env python3
"""Deterministic checks for p11 recovered input mapping + DGRP v1 replay round-trip.

Stdlib only. Validates:
  * the committed input-map artifacts against each other and the recovered
    UINavSettings/UINavPCComponent defaults in analysis/gameplay/input_recovered.json;
  * the DGRP v1 replay specification (data/config/replay_version.json);
  * the real dg_replay CLI: binary + JSON record/replay, canonical trace parity,
    binary header/body/CRC/end-marker layout, all 5 event kinds, and malformed
    replay rejection (version, CRC, end marker, unknown/missing keys, hash mismatch).

Build the CLI first (standalone replay project, no root build required):
  cmake -S tests/replay -B build/replay-p11 -G Ninja -DCMAKE_BUILD_TYPE=Release
  cmake --build build/replay-p11
  python tests/gameplay/test_input_replay_recovered.py

Or point at an existing binary with --cli PATH or DG_REPLAY_BIN.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_JSON_PATH = REPO_ROOT / "tests" / "replay" / "golden" / "boot_flow.replay.json"
INPUT_MAP_PATH = REPO_ROOT / "data" / "config" / "input_map.json"
REPLAY_VERSION_PATH = REPO_ROOT / "data" / "config" / "replay_version.json"
ANALYSIS_INPUT_MAP_PATH = REPO_ROOT / "analysis" / "input" / "input_map.json"
PS4_MAPPING_PATH = REPO_ROOT / "analysis" / "input" / "ps4_mapping.json"
RECOVERED_PATH = REPO_ROOT / "analysis" / "gameplay" / "input_recovered.json"

SHIPPING_EXE_BYTES = 151393064
SHIPPING_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
GOLDEN_HASH = "c98739e891b8a8738a7ab12618994b55dc4751f6d2c97bcf9c4e6e7f14c12d07"
GOLDEN_EVENT_COUNTS = {"keyboard": 43, "gamepad": 3, "action_set": 2, "logical": 68, "core_event": 0}

CONFIG_SHA256 = {
    "Config/DefaultInput.ini": "846ec0925e84ef78b0e1390b87b846c2efa2fd1401c3e84da4890765b107b1cb",
    "Config/DefaultUINavSettings.ini": "caaceb01e1b06acef0345d18dd6a331e73b48da835a472bf17ea1627a9a6a817",
    "Config/DefaultEngine.ini": "ac22925ab4df4e7d8af1da520c006d22429ddb55fe28f8a6248a4077972c98f8",
    "Config/DefaultGame.ini": "186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881",
}

EXPECTED_ACTION_SETS = {
    "GameControls": [
        ("Camera", "CameraStick", "StickPadGyro", ["right_stick"]),
        ("Up", "Up", "Button", ["dpad_north", "left_stick"]),
        ("Down", "Down", "Button", ["dpad_south", "left_stick"]),
        ("Left", "Left", "Button", ["dpad_west", "left_stick"]),
        ("Right", "Right", "Button", ["dpad_east", "left_stick"]),
        ("Interact", "Confirm", "Button", ["button_a"]),
        ("Back", "Cancel", "Button", ["button_b"]),
        ("Menu", "Menu", "Button", ["button_escape"]),
        ("TabLeft", "TabLeft", "Button", ["left_bumper"]),
        ("TabRight", "TabRight", "Button", ["right_bumper"]),
    ],
    "SearchControls": [
        ("Move", "MoveStick", "StickPadGyro", ["left_stick"]),
        ("Search_Camera", "CameraStick", "StickPadGyro", ["right_stick"]),
        ("Search_Up", "Up", "Button", ["dpad_north"]),
        ("Search_Down", "Down", "Button", ["dpad_south"]),
        ("Search_Left", "Left", "Button", ["dpad_west"]),
        ("Search_Right", "Right", "Button", ["dpad_east"]),
        ("Search_Interact", "Confirm", "Button", ["button_a"]),
        ("Search_Back", "Cancel", "Button", ["button_b"]),
        ("Search_Menu", "Menu", "Button", ["button_escape"]),
        ("Search_TabLeft", "TabLeft", "Button", ["left_bumper"]),
        ("Search_TabRight", "TabRight", "Button", ["right_bumper"]),
    ],
}

# VDF source -> (control_id, OpenOrbis constant, mask or None)
EXPECTED_DS4 = {
    "button_a": ("cross", "ORBIS_PAD_BUTTON_CROSS", "0x00004000"),
    "button_b": ("circle", "ORBIS_PAD_BUTTON_CIRCLE", "0x00002000"),
    "dpad_north": ("dpad_up", "ORBIS_PAD_BUTTON_UP", "0x00000010"),
    "dpad_south": ("dpad_down", "ORBIS_PAD_BUTTON_DOWN", "0x00000040"),
    "dpad_east": ("dpad_right", "ORBIS_PAD_BUTTON_RIGHT", "0x00000020"),
    "dpad_west": ("dpad_left", "ORBIS_PAD_BUTTON_LEFT", "0x00000080"),
    "left_bumper": ("l1", "ORBIS_PAD_BUTTON_L1", "0x00000400"),
    "right_bumper": ("r1", "ORBIS_PAD_BUTTON_R1", "0x00000800"),
    "button_escape": ("options", "ORBIS_PAD_BUTTON_OPTIONS", "0x00000008"),
    "left_stick": ("left_stick", None, None),
    "right_stick": ("right_stick", None, None),
}

EXPECTED_IMC_COUNTS = {
    "IMC_Common": 20,
    "IMC_MainGame": 6,
    "IMC_Search": 15,
    "IMC_Menu": 18,
    "IC_UINav": 18,
    "IMC_SettingMenu": 3,
    "IMC_Debug": 3,
}


class Checks:
    def __init__(self) -> None:
        self.count = 0

    def ok(self, cond: bool, label: str) -> None:
        self.count += 1
        if not cond:
            raise AssertionError(label)

    def eq(self, actual, expected, label: str) -> None:
        self.count += 1
        if actual != expected:
            raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_provenance(ck: Checks) -> None:
    analysis = load_json(ANALYSIS_INPUT_MAP_PATH)
    prov = analysis["provenance"]
    ck.eq(prov["shipping_exe"]["bytes"], SHIPPING_EXE_BYTES, "shipping exe size")
    ck.eq(prov["shipping_exe"]["sha256"], SHIPPING_EXE_SHA256, "shipping exe sha256")
    staged = {e["file"]: e["sha256"] for e in prov["staged_configs"]}
    for rel, digest in CONFIG_SHA256.items():
        ck.eq(staged.get(rel), digest, f"staged config hash {rel}")
    ck.eq(prov["steaminput"]["manifest"]["sha256"],
          "008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4",
          "Steam Input manifest sha256")
    ck.eq(prov["steaminput"]["controller_vdfs"][0]["sha256"],
          "5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17",
          "ps4_controller.vdf sha256")

    config_map = load_json(INPUT_MAP_PATH)
    sources = {s["path"]: s for s in config_map["provenance"]["sources"]}
    for rel, expected in (
        ("analysis/input/input_map.json", "26189d1c3826cfc3be2b68d73a665d7c35c1a612a118febadc18308883485add"),
        ("analysis/input/ps4_mapping.json", "bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75"),
    ):
        actual = sha256_file(REPO_ROOT / rel)
        ck.eq(actual, expected, f"actual sha256 {rel}")
        ck.eq(sources[rel]["sha256"], actual, f"declared provenance sha256 {rel}")
        ck.eq(sources[rel]["bytes"], (REPO_ROOT / rel).stat().st_size, f"declared provenance bytes {rel}")

    recovered = load_json(RECOVERED_PATH)
    ck.eq(recovered["schema"], "dgps4.input_recovered.v1", "input_recovered schema")
    ck.eq(recovered["provenance"]["shipping_exe"]["sha256"], SHIPPING_EXE_SHA256,
          "input_recovered exe sha256")
    ck.eq(recovered["provenance"]["shipping_exe"]["bytes"], SHIPPING_EXE_BYTES,
          "input_recovered exe bytes")
    ck.eq(recovered["provenance"]["input_map_config"]["sha256"],
          sha256_file(INPUT_MAP_PATH), "input_recovered input_map sha256")
    ck.eq(recovered["provenance"]["input_map_config"]["bytes"],
          INPUT_MAP_PATH.stat().st_size, "input_recovered input_map bytes")
    ck.eq(recovered["provenance"]["replay_version_config"]["sha256"],
          sha256_file(REPLAY_VERSION_PATH), "input_recovered replay_version sha256")
    ck.eq(recovered["provenance"]["replay_version_config"]["bytes"],
          REPLAY_VERSION_PATH.stat().st_size, "input_recovered replay_version bytes")


def check_mapping(ck: Checks) -> None:
    d = load_json(INPUT_MAP_PATH)
    an = load_json(ANALYSIS_INPUT_MAP_PATH)
    pm = load_json(PS4_MAPPING_PATH)

    ck.eq(d["dataset"], "input_map", "input_map dataset")
    ck.eq(d["schema"], "dg.config.input_map/1", "input_map schema")
    ck.eq(d["cross_references"]["counts"]["action_sets"], 2, "action set count")
    ck.eq(d["cross_references"]["counts"]["action_set_actions"], 21, "action set action count")
    ck.eq(d["cross_references"]["counts"]["action_set_bindings"], 25, "action set binding count")
    ck.eq(d["cross_references"]["counts"]["logical_actions"], 15, "logical action count")
    ck.eq(d["cross_references"]["counts"]["vdf_logical_actions"], 11, "VDF logical action count")
    ck.eq(d["cross_references"]["counts"]["ds4_mapped_controls"], 11, "mapped DS4 control count")
    ck.eq(d["cross_references"]["counts"]["ds4_unbound_controls"], 9, "unbound DS4 control count")
    ck.eq(d["cross_references"]["counts"]["ds4_unavailable_controls"], 1, "unavailable DS4 control count")
    for name, passed in d["cross_references"]["checks"].items():
        ck.ok(passed is True, f"input_map cross-reference check {name}")

    # Action sets and exact canonical binding -> logical action -> DS4 sources.
    sets = {s["name"]: s for s in d["action_sets"]}
    ck.eq(sorted(sets), ["GameControls", "SearchControls"], "action set names")
    bindings = 0
    for set_name, expected_actions in EXPECTED_ACTION_SETS.items():
        actual = [
            (a["name"], a["logical_action"], a["kind"], a["ds4_sources"])
            for a in sets[set_name]["actions"]
        ]
        ck.eq(actual, expected_actions, f"{set_name} actions")
        ck.eq(sets[set_name]["action_count"], len(expected_actions), f"{set_name} action_count")
        for a in sets[set_name]["actions"]:
            bindings += len(a["ds4_sources"])
            ck.ok(a["ds4_sources"], f"{set_name}.{a['name']} has DS4 sources")
            for src in a["ds4_sources"]:
                ck.ok(src in EXPECTED_DS4, f"{set_name}.{a['name']} DS4 source known: {src}")
    ck.eq(bindings, 25, "canonical binding total")

    # 15 logical actions; every VDF-mapped logical action names one of the 11.
    canonical = {
        "Up", "Down", "Left", "Right", "Confirm", "Cancel", "Menu",
        "TabLeft", "TabRight", "CameraStick", "MoveStick",
    }
    logical_ids = [la["id"] for la in d["logical_actions"]]
    ck.eq(len(logical_ids), 15, "logical_actions length")
    ck.eq(len(set(logical_ids)), 15, "logical_actions unique ids")
    vdf_logical = {la["vdf_logical_action"] for la in d["logical_actions"] if la.get("vdf_logical_action")}
    ck.eq(vdf_logical, canonical, "logical_actions VDF logical names")
    by_id = {la["id"]: la for la in d["logical_actions"]}

    def keys_for(logical_id: str):
        return {
            (k.get("kind"), k.get("key"), tuple(u.get("action") for u in k.get("uses", [])))
            for k in by_id[logical_id]["keyboard_mouse"]
        }

    ck.ok(("keyboard", "W", ("IA_Select_Up", "IA_MenuUp", "IA_MenuUp")) in keys_for("up"), "W -> select/menu up")
    ck.ok(("keyboard", "Escape", ("IA_MenuReturn", "IA_MenuReturn")) in keys_for("back"),
          "Escape -> menu return")
    ck.ok(("keyboard", "Escape", ("IA_OpenSettingMenu",)) in keys_for("menu"),
          "Escape -> open setting menu")
    ck.ok(("keyboard", "O", ("IA_OpenSettingMenu",)) in keys_for("menu"), "O -> open setting menu")
    ck.ok(("keyboard", "LeftMouseButton", ("IA_Common_Next",)) in keys_for("ui_common_next"),
          "LMB -> common next")
    ck.ok(("keyboard", "Enter", ("IA_MenuSelect", "IA_MenuSelect")) in keys_for("ui_menu_select"),
          "Enter -> menu select")
    ck.ok(("mouse", "Mouse2D", ("IA_MouseMove",)) in keys_for("ui_mouse_move"), "Mouse2D -> UI pointer")
    ck.ok(("keyboard", "LeftShift", ("IA_ToggleDebugMenu_Hold",)) in keys_for("debug_toggle_menu"),
          "LeftShift -> debug hold")
    ck.ok(("keyboard", "Enter", ("IA_ToggleDebugMenu_Trigger",)) in keys_for("debug_toggle_menu"),
          "Enter -> debug trigger")

    # DS4 concrete mapping (OpenOrbis masks).
    mapped = {c["vdf_source"]: c for c in d["ds4_controls"]["mapped_controls"]}
    ck.eq(len(mapped), 11, "data/config mapped controls")
    for src, (control_id, const, mask) in EXPECTED_DS4.items():
        c = mapped.get(src)
        ck.ok(c is not None, f"mapped control present for {src}")
        ck.eq(c["control_id"], control_id, f"{src} control_id")
        if mask is not None:
            ck.eq(c["openorbis_constant"], const, f"{src} OpenOrbis constant")
            ck.eq(c["openorbis_mask_hex"], mask, f"{src} OpenOrbis mask")
        else:
            ck.ok(c["openorbis_mask_hex"] is None, f"{src} analog has no button mask")
    ck.eq({c["control_id"] for c in d["ds4_controls"]["unbound_controls"]},
          {"square", "triangle", "l3", "r3", "l2", "r2", "touchpad_click",
           "touchpad_surface", "motion_gyro_accel"}, "unbound DS4 controls")
    ck.eq([c["control_id"] for c in d["ds4_controls"]["unavailable_system_buttons"]],
          ["share_ps"], "unavailable system buttons")

    # ps4_mapping.json agrees with the compiled table.
    ck.eq(pm["coverage"]["vdf_actions_total"], 21, "ps4_mapping VDF actions")
    ck.eq(pm["coverage"]["vdf_actions_covered"], 21, "ps4_mapping covered actions")
    ck.eq(pm["coverage"]["vdf_bindings_total"], 25, "ps4_mapping bindings total")
    ck.eq(pm["coverage"]["vdf_bindings_mapped_to_ds4"], 25, "ps4_mapping mapped bindings")
    ck.eq(pm["coverage"]["vdf_actions_uncovered"], [], "ps4_mapping uncovered actions")
    ck.ok(all(chk["passed"] for chk in pm["coverage"]["checks"]), "ps4_mapping checks all pass")
    pm_controls = {c["vdf_source"]: c for c in pm["ds4_controls"]["mapped_controls"]}
    ck.eq(sorted(pm_controls), sorted(EXPECTED_DS4), "ps4_mapping mapped source set")
    for src, (control_id, const, mask) in EXPECTED_DS4.items():
        ck.eq(pm_controls[src]["control_id"], control_id, f"ps4_mapping {src} id")
        if mask is not None:
            ck.eq(pm_controls[src]["openorbis_mask_hex"], mask, f"ps4_mapping {src} mask")

    # Native Enhanced Input: 21 actions, 7 contexts, 83 mappings, config bindings.
    ne = an["native_enhanced_input"]
    ck.eq(an["summary"]["native_input_actions"], 21, "native input actions count")
    ck.eq(an["summary"]["native_input_mapping_contexts"], 7, "native mapping contexts count")
    ck.eq(an["summary"]["native_mappings"], 83, "native mapping count")
    domains = {}
    for ia in ne["input_actions"]:
        domains[ia["domain"]] = domains.get(ia["domain"], 0) + 1
    ck.eq(domains, {"gameplay": 13, "uinavigation": 8}, "native action domains")
    contexts = {mc["name"]: mc for mc in ne["mapping_contexts"]}
    ck.eq({name: mc["mapping_count"] for name, mc in contexts.items()},
          EXPECTED_IMC_COUNTS, "mapping context counts")
    ck.eq(sum(mc["mapping_count"] for mc in contexts.values()), 83, "mapping context total")
    ck.eq(
        [(m["action"], m["key"]) for m in contexts["IMC_SettingMenu"]["mappings"]],
        [("IA_OpenSettingMenu", "Escape"),
         ("IA_OpenSettingMenu", "Gamepad_Special_Right"),
         ("IA_OpenSettingMenu", "O")],
        "IMC_SettingMenu hotkey mappings",
    )
    debug = {(m["action"], m["key"], m["triggers"][0]["class"]) for m in contexts["IMC_Debug"]["mappings"]}
    ck.eq(
        debug,
        {
            ("IA_ToggleDebugMenu_Trigger", "Enter", "InputTriggerChordAction"),
            ("IA_ToggleDebugMenu_Hold", "LeftShift", "InputTriggerHold"),
            ("IA_ToggleDebugMenu_Hold", "RightShift", "InputTriggerHold"),
        },
        "IMC_Debug chord mappings",
    )
    trigger = next(m for m in contexts["IMC_Debug"]["mappings"]
                   if m["action"] == "IA_ToggleDebugMenu_Trigger")
    ck.eq(trigger["triggers"][0]["chord_action"], "IA_ToggleDebugMenu_Hold", "debug chord action")
    ck.eq({m["action"] for m in contexts["IMC_Menu"]["mappings"]},
          {"IA_MenuUp", "IA_MenuDown", "IA_MenuLeft", "IA_MenuRight", "IA_MenuSelect",
           "IA_MenuReturn", "IA_MenuNext", "IA_MenuPrevious"}, "IMC_Menu actions")
    menu_pairs = {(m["action"], m["key"]) for m in contexts["IMC_Menu"]["mappings"]}
    for pair in (
        ("IA_MenuUp", "W"), ("IA_MenuDown", "S"), ("IA_MenuLeft", "A"), ("IA_MenuRight", "D"),
        ("IA_MenuSelect", "Enter"), ("IA_MenuSelect", "SpaceBar"),
        ("IA_MenuReturn", "Escape"), ("IA_MenuReturn", "Tab"),
        ("IA_MenuNext", "E"), ("IA_MenuPrevious", "Q"),
        ("IA_MenuSelect", "Gamepad_FaceButton_Bottom"),
        ("IA_MenuReturn", "Gamepad_FaceButton_Right"),
        ("IA_MenuNext", "Gamepad_RightShoulder"),
        ("IA_MenuPrevious", "Gamepad_LeftShoulder"),
    ):
        ck.ok(pair in menu_pairs, f"IMC_Menu mapping {pair}")

    ui_ini = ne["default_ui_nav_settings_ini"]
    ck.eq(ui_ini["sha256"], CONFIG_SHA256["Config/DefaultUINavSettings.ini"],
          "DefaultUINavSettings.ini sha256")
    ck.eq(ui_ini["values"], {
        "EnhancedInputContext": "/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu",
        "MoveMouseToButtonPosition": "Position_Center",
        "MoveMouseToButtonOffset": "(X=0,Y=0)",
    }, "DefaultUINavSettings.ini overrides")

    ge = ne["default_game_evidence"]
    ck.eq(ge["sha256"], CONFIG_SHA256["Config/DefaultGame.ini"], "DefaultGame.ini sha256")
    bridge = ge["steam_input_bridge_settings"]["values"]
    ck.eq(bridge["InGameActionSetName"], "GameControls", "Steam in-game action set")
    ck.eq(bridge["MenuActionSetName"], "GameControls", "Steam menu action set")
    ck.eq(bridge["SearchActionSetName"], "SearchControls", "Steam search action set")
    ck.eq(bridge["DefaultActionMappings"],
          "/Game/Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.DA_SteamInputMappings_Player",
          "Steam default action mappings asset")
    user_settings = {
        e["key"]: (e["value"], e["line"]) for e in ge["evidence"]
        if e.get("section") == "/Script/Bacchus.BCS_DeveloperSettings_UserSettings"
    }
    ck.eq(user_settings["OpenSettingMenuAction"],
          ("/Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu.IA_OpenSettingMenu", 528),
          "OpenSettingMenuAction")
    ck.eq(user_settings["OpenSettingMenuMappingContext"],
          ("/Game/Bacchus/Gameplay/Input/IMC_SettingMenu.IMC_SettingMenu", 529),
          "OpenSettingMenuMappingContext")
    ck.eq(user_settings["OpenSettingMenuMappingPriority"], ("-10", 530),
          "OpenSettingMenuMappingPriority")
    ck.eq(user_settings["DebugMappingContext"],
          ("/Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug", 531), "DebugMappingContext")
    ck.eq(user_settings["DebugMappingPriority"], ("100", 532), "DebugMappingPriority")
    boot = load_json(REPO_ROOT / "analysis" / "gameplay" / "boot_sequence.json")
    boot_widgets = {
        e["key"]: (e["line"], e["value"])
        for e in boot["config_evidence"]["DefaultGame.ini"]
        if e["key"] in ("SettingMenuWidgetClass", "GameMenuWidgetClass")
    }
    ck.eq(boot_widgets, {
        "SettingMenuWidgetClass": (524, "/Game/Bacchus/Art/UI/Setting/WB_Setting.WB_Setting_C"),
        "GameMenuWidgetClass": (525, "/Game/Bacchus/Art/UI/GameMenu/WB_GameMenu.WB_GameMenu_C"),
    }, "DefaultGame.ini GameMenu/Setting widget classes")


def check_recovered(ck: Checks) -> None:
    rec = load_json(RECOVERED_PATH)
    exe = rec["exe"]
    us = exe["uinav_settings"]
    ck.eq(us["wide_name"], "UINavSettings", "UINavSettings wide name")
    ck.eq(us["class_z_construct_va"], "0x144c84f50", "UINavSettings Z_Construct VA")
    ck.eq(us["cdo_ctor_va"], "0x144c88940", "UINavSettings CDO ctor VA")
    ck.eq(us["property_descriptor_count"], 28, "UINavSettings property count")
    ck.eq(us["cd_object_size"], 280, "UINavSettings CDO size")
    us_defaults = {
        "bForceNavigation": ("0x28", True),
        "bUseFocusSystemNavigationInputs": ("0x29", True),
        "bAllowNavigationWhilePressing": ("0x2a", False),
        "bSetFocusOnRelease": ("0x2b", True),
        "bPlayOnNavigatedSoundOnFirstUINavComponent": ("0x2c", False),
        "bStopNextPreviousNavigation": ("0x34", True),
        "bIgnoreDisabledButton": ("0x35", True),
        "bReturnOnPress": ("0x36", False),
        "bRemoveWidgetOnReturn": ("0x37", True),
        "bRemoveActiveWidgetsOnEndPlay": ("0x38", True),
        "bAllowFocusOnViewportInGameAndUI": ("0x39", False),
        "bLoadInputIconsAsync": ("0x3a", False),
        "WidgetTransitionInputCooldown": ("0x30", 0.2),
        "MouseMoveRebindThreshold": ("0x3c", 2.0),
        "HoldRebindThreshold": ("0x40", 0.5),
        "MouseInputChangeThreshold": ("0x44", 0.5),
        "AnalogInputChangeThreshold": ("0x48", 0.1),
        "MoveMouseToButtonPosition": ("0x4c", 0),
        "MoveMouseToButtonOffset": ("0x50", [-1.0, 1.0]),
        "CurrentInputVersion": ("0x70", 0),
    }
    got_defaults = {name: (v["offset"], v["value"]) for name, v in us["defaults"].items()}
    ck.eq(got_defaults, us_defaults, "UINavSettings recovered defaults")
    ck.eq(us["config_overrides"]["values"], {
        "EnhancedInputContext": "/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu",
        "MoveMouseToButtonPosition": "Position_Center",
        "MoveMouseToButtonOffset": "(X=0,Y=0)",
    }, "UINavSettings config overrides")
    ck.eq(us["enhanced_input_defaults"], {
        "EnhancedInputContext": "/UINavigation/Input/IC_UINav.IC_UINav",
        "EnhancedInputActions": "/UINavigation/Input/UINavEnhancedInputActions.UINavEnhancedInputActions",
    }, "UINavSettings plugin defaults")

    pc = exe["uinav_pc_component"]
    ck.eq(pc["wide_name"], "UINavPCComponent", "UINavPCComponent wide name")
    ck.eq(pc["class_z_construct_va"], "0x144c84a90", "UINavPCComponent Z_Construct VA")
    ck.eq(pc["cdo_ctor_va"], "0x144ca7090", "UINavPCComponent CDO ctor VA")
    ck.eq(pc["property_descriptor_count"], 33, "UINavPCComponent property count")
    pc_defaults = {
        "CurrentInputType": ("0x378", 2),
        "bUseAnalogDirectionalInput": ("0x379", True),
        "bChainNavigation": ("0x37a", True),
        "InputHeldWaitTime": ("0x37c", 0.5),
        "NavigationChainFrequency": ("0x380", 0.15),
        "UseThumbstickAsMouse": ("0x384", False),
        "ThumbstickCursorSensitivity": ("0x388", 10.0),
        "ThumbstickCursorDeadzone": ("0x38c", 0.1),
        "bScrollWithRightThumbstick": ("0x398", True),
        "RightThumbstickScrollDeadzone": ("0x39c", 0.1),
        "AutoHideMouse": ("0x3a0", False),
        "RightThumbstickScrollSensitivity": ("0x3a4", 20.0),
        "RebindThreshold": ("0x3a8", 0.5),
    }
    got_pc = {name: (v["offset"], v["value"]) for name, v in pc["defaults"].items()}
    ck.eq(got_pc, pc_defaults, "UINavPCComponent recovered defaults")
    chain = pc["chain_repeat"]
    ck.eq(chain["tick_va"], "0x144cb37a9", "chain repeat tick VA")
    ck.eq(chain["gate_offset"], "0x37a", "chain gate offset")
    ck.eq(chain["timer_offset"], "0x124", "chain timer offset")
    ck.eq(chain["state_offset"], "0x110", "chain state offset")
    ck.eq(chain["wait_time_offset"], "0x37c", "chain wait time offset")
    ck.eq(chain["frequency_offset"], "0x380", "chain frequency offset")
    ck.eq(chain["first_repeat_delay_seconds"], 0.5, "original first repeat delay")
    ck.eq(chain["subsequent_interval_seconds"], 0.15, "original repeat interval")

    nav = rec["navigation"]
    consumers = {c["setting"]: c for c in nav["consumers"]}
    ck.eq(consumers["WidgetTransitionInputCooldown"]["consumer_va"], "0x144cb10e4",
          "cooldown consumer VA")
    ck.eq(consumers["WidgetTransitionInputCooldown"]["setting_offset"], "0x30", "cooldown offset")
    ck.eq(consumers["WidgetTransitionInputCooldown"]["value"], 0.2, "cooldown value")
    ck.eq(consumers["AnalogInputChangeThreshold"]["compare_va"], "0x144cae0ab",
          "analog threshold compare VA")
    ck.eq(consumers["AnalogInputChangeThreshold"]["setting_offset"], "0x48", "analog threshold offset")
    ck.eq(consumers["AnalogInputChangeThreshold"]["value"], 0.1, "analog threshold value")
    ck.eq(nav["host_policy"]["repeat_delay_frames"], 12, "host repeat delay frames")
    ck.eq(nav["host_policy"]["repeat_interval_frames"], 4, "host repeat interval frames")
    ck.eq(nav["host_policy"]["at_60hz_seconds"], [0.2, 0.06666666666666667],
          "host repeat seconds at 60 Hz")

    pause = rec["pause_and_hotkeys"]
    ck.eq(pause["open_setting_menu"]["action"], "IA_OpenSettingMenu", "pause action")
    ck.eq(pause["open_setting_menu"]["mapping_context"], "IMC_SettingMenu", "pause context")
    ck.eq(pause["open_setting_menu"]["mapping_priority"], -10, "pause priority")
    ck.eq(pause["open_setting_menu"]["config_lines"], [528, 529, 530], "pause config lines")
    ck.eq(pause["open_setting_menu"]["keyboard_keys"], ["Escape", "O"], "pause keyboard keys")
    ck.eq(pause["open_setting_menu"]["gamepad_key"], "Gamepad_Special_Right",
          "pause gamepad key")
    ck.eq(pause["ds4_menu"]["logical_action"], "Menu", "DS4 menu logical action")
    ck.eq(pause["ds4_menu"]["vdf_source"], "button_escape", "DS4 menu VDF source")
    ck.eq(pause["ds4_menu"]["vdf_action"],
          "GameControls.Menu / SearchControls.Search_Menu", "DS4 menu VDF action")
    ck.eq(pause["ds4_menu"]["control"], "Options", "DS4 menu control")
    ck.eq(pause["ds4_menu"]["openorbis_constant"], "ORBIS_PAD_BUTTON_OPTIONS", "DS4 menu constant")
    ck.eq(pause["ds4_menu"]["openorbis_mask_hex"], "0x00000008", "DS4 menu mask")
    ck.eq(pause["debug_chord"]["mapping_context"], "IMC_Debug", "debug context")
    ck.eq(pause["debug_chord"]["mapping_priority"], 100, "debug priority")
    ck.eq(pause["debug_chord"]["hold_keys"], ["LeftShift", "RightShift"], "debug hold keys")
    ck.eq(pause["debug_chord"]["trigger_key"], "Enter", "debug trigger key")
    ck.eq(pause["game_menu_widget"]["widget_class"],
          "/Game/Bacchus/Art/UI/GameMenu/WB_GameMenu.WB_GameMenu_C", "GameMenu widget")
    ck.eq(pause["game_menu_widget"]["setting_widget_class"],
          "/Game/Bacchus/Art/UI/Setting/WB_Setting.WB_Setting_C", "Setting widget")
    ck.eq(pause["game_menu_widget"]["blocked_states"], ["DrawCard", "Cheer"],
          "GameMenu blocked states")
    ck.ok(pause["native_pause_handler"]["status"] == "blocker",
          "native pause handler labelled blocker")

    ue = rec["ue_replay_semantics"]
    ck.eq(ue["engine_classes_present_in_shipping_exe"]["UReplaySubsystem"]["utf16le"],
          ["0x14708dcb2", "0x1470a41a0"], "UReplaySubsystem anchors")
    ck.ok(ue["game_use"]["status"] == "no_game_specific_replay_config_or_asset_found",
          "UE replay game-use status")
    ck.eq(ue["game_use"]["boot_sequence_replay_mentions"], 0, "boot_sequence replay mentions")
    host = rec["host_replay_dgrp_v1"]
    ck.eq(host["format_version"], 1, "host replay version")
    ck.eq(host["magic"], "DGRP", "host replay magic")
    ck.eq(host["end_magic"], "DGRPEND\\0", "host replay end magic")
    ck.eq(len(host["event_kinds"]), 5, "host replay event kinds")
    ck.ok(host["definition_status"].startswith("project-defined host"),
          "host replay labelled project-defined")

    # Guard against the p11 analysis golden metadata drifting from the committed
    # boot_flow golden/manifest (fix01 changed the boot flow scenario).
    golden = load_json(GOLDEN_JSON_PATH)
    manifest = load_json(REPO_ROOT / "tests" / "replay" / "golden" / "manifest.json")
    manifest_entry = next(e for e in manifest["entries"] if e["id"] == "boot_flow")
    golden_frames = len(golden["frames"])
    golden_events = sum(len(frame["events"]) for frame in golden["frames"])
    golden_counts = {kind: 0 for kind in GOLDEN_EVENT_COUNTS}
    for frame in golden["frames"]:
        for event in frame["events"]:
            golden_counts[event["kind"]] += 1
    golden_meta = host["golden"]
    ck.eq(golden_meta["scenario"], golden["scenario"], "input_recovered golden scenario")
    ck.eq(golden_meta["frames"], golden_frames, "input_recovered golden frames")
    ck.eq(golden_meta["events"], golden_events, "input_recovered golden events")
    ck.eq(golden_meta["event_counts"], golden_counts, "input_recovered golden event counts")
    ck.eq(golden_meta["trace_hash"], golden["expected_trace_hash"],
          "input_recovered golden trace hash")
    ck.eq(golden_meta["trace_hash"], manifest_entry["expected_hash"],
          "input_recovered golden manifest hash")
    ck.eq(rec["verification"]["results"]["golden_trace_hash"],
          golden["expected_trace_hash"], "input_recovered results golden hash")


def check_replay_spec(ck: Checks) -> None:
    rv = load_json(REPLAY_VERSION_PATH)
    im = load_json(INPUT_MAP_PATH)
    ck.eq(rv["schema"], "dg.config.replay_version/1", "replay_version schema")
    ck.eq(rv["dataset"], "replay_version", "replay_version dataset")
    ck.eq(rv["replay_format_version"], 1, "replay format version")
    ck.eq(rv["formats"]["binary"]["format_version"], 1, "binary format version")
    ck.eq(rv["formats"]["binary"]["header_fields"][0]["value"], "DGRP", "binary magic")
    ck.eq(rv["formats"]["binary"]["end_magic_hex"], "44475250454e4400", "binary end magic hex")
    ck.eq(rv["formats"]["json"]["format_string"], "dg-replay", "json format tag")
    ck.eq(rv["formats"]["binary"]["format_version"], 1, "binary format_version")
    kinds = rv["event_kinds"]
    ck.eq([k["id"] for k in kinds], [1, 2, 3, 4, 5], "event kind ids dense 1..5")
    ck.eq([k["json_kind"] for k in kinds],
          ["keyboard", "gamepad", "action_set", "logical", "core_event"], "event json kinds")
    ck.eq(rv["cross_references"]["counts"]["header_fields"], 18, "header field count")
    ck.eq(rv["cross_references"]["counts"]["json_root_keys"], 6, "JSON root key count")
    ck.eq(rv["cross_references"]["logical_action_names"],
          ["Up", "Down", "Left", "Right", "Confirm", "Cancel", "Menu",
           "TabLeft", "TabRight", "CameraStick", "MoveStick"], "replay logical action names")
    ck.eq(rv["cross_references"]["action_set_names"], ["GameControls", "SearchControls"],
          "replay action set names")
    ck.ok(all(v is True for v in rv["cross_references"]["checks"].values()),
          "replay_version cross-reference checks")
    ck.eq(rv["input_config_defaults"], im["input_config_defaults"], "replay/input config defaults")
    ck.eq(rv["header_defaults"]["input_config"], im["input_config_defaults"],
          "replay header defaults input config")
    ck.eq(rv["limits"], {"max_events_per_frame": 4096, "max_frames": 1000000,
                         "max_scenario_length": 128}, "replay limits")


def find_cli(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    env = os.environ.get("DG_REPLAY_BIN")
    if env:
        p = Path(env)
        return p if p.is_file() else None
    roots = [REPO_ROOT / "build", Path.cwd() / "build"]
    for root in roots:
        if not root.is_dir():
            continue
        for name in ("dg_replay.exe", "dg_replay"):
            hits = sorted(p for p in root.rglob(name) if p.is_file())
            if hits:
                return hits[0]
    return None


def run_cli(cli: Path, args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        [str(cli)] + [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    return proc.returncode, proc.stdout, proc.stderr


def parse_binary_replay(data: bytes) -> dict:
    """Independent parser of the docs/replay_format.md DGRP v1 layout."""
    if data[:4] != b"DGRP":
        raise ValueError("bad magic")
    version, reserved = struct.unpack_from("<HH", data, 4)
    off = 8

    def read_str() -> str:
        nonlocal off
        n = struct.unpack_from("<H", data, off)[0]
        off += 2
        s = data[off:off + n].decode("ascii")
        off += n
        return s

    scenario = read_str()
    fixed_dt = struct.unpack_from("<d", data, off)[0]
    off += 8
    max_steps = struct.unpack_from("<I", data, off)[0]
    off += 4
    max_frame_dt = struct.unpack_from("<d", data, off)[0]
    off += 8
    stop_on_empty = data[off]
    off += 1
    deadzone_fields = struct.unpack_from("<4f", data, off)
    off += 16
    repeat_delay, repeat_interval = struct.unpack_from("<II", data, off)
    off += 8
    expected_hash = read_str()
    frame_count, body_size, body_crc = struct.unpack_from("<III", data, off)
    off += 12
    body = data[off:off + body_size]
    body_offset = off
    crc = zlib.crc32(body) & 0xFFFFFFFF
    off += body_size
    end_magic = data[off:off + 8]
    off += 8
    if off != len(data):
        raise ValueError("trailing bytes")

    boff = 0
    counts = {name: 0 for name in GOLDEN_EVENT_COUNTS}
    kind_ids = {"keyboard": 1, "gamepad": 2, "action_set": 3, "logical": 4, "core_event": 5}
    id_to_name = {v: k for k, v in kind_ids.items()}
    frames = []
    for _ in range(frame_count):
        ts = struct.unpack_from("<Q", body, boff)[0]
        boff += 8
        real_dt = struct.unpack_from("<d", body, boff)[0]
        boff += 8
        flags = body[boff]
        boff += 1
        event_count = struct.unpack_from("<H", body, boff)[0]
        boff += 2
        events = []
        prev_ts = ts
        for _e in range(event_count):
            ets = struct.unpack_from("<Q", body, boff)[0]
            boff += 8
            kind = body[boff]
            boff += 1
            name = id_to_name.get(kind)
            if name is None:
                raise ValueError(f"unknown kind {kind}")
            if name == "keyboard":
                val = struct.unpack_from("<Q", body, boff)[0]
                boff += 8
            elif name == "gamepad":
                val = struct.unpack_from("<I6fB", body, boff)
                boff += 4 + 24 + 1
            elif name == "action_set":
                val = body[boff]
                boff += 1
            elif name == "logical":
                val = struct.unpack_from("<BBB I 3f".replace(" ", ""), body, boff)
                boff += 19
            else:
                etype, psize = struct.unpack_from("<IB", body, boff)
                boff += 5
                payload = body[boff:boff + psize]
                boff += psize
                val = (etype, psize, payload)
            counts[name] += 1
            events.append((ets, kind, val))
            if ets < prev_ts:
                raise ValueError("event timestamp decreased")
            prev_ts = ets
        frames.append((ts, real_dt, flags, events))

    if boff != len(body):
        raise ValueError(f"body leftover {len(body) - boff}")
    return {
        "version": version,
        "reserved": reserved,
        "scenario": scenario,
        "fixed_dt": fixed_dt,
        "max_steps": max_steps,
        "max_frame_dt": max_frame_dt,
        "stop_on_empty": stop_on_empty,
        "deadzone_fields": deadzone_fields,
        "repeat_delay": repeat_delay,
        "repeat_interval": repeat_interval,
        "expected_hash": expected_hash,
        "frame_count": frame_count,
        "body_size": body_size,
        "body_crc": body_crc,
        "computed_crc": crc,
        "end_magic": end_magic,
        "body_offset": body_offset,
        "event_counts": counts,
        "frames": frames,
    }


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=True), encoding="utf-8")


def check_cli(ck: Checks, cli: Path) -> None:
    golden = load_json(GOLDEN_JSON_PATH)
    with tempfile.TemporaryDirectory(prefix="dg_p11_") as td:
        tmp = Path(td)
        bin_path = tmp / "golden.dgrp"
        json_path = tmp / "golden.json"
        rec_trace = tmp / "recorded.trace"
        rep_trace = tmp / "replayed.trace"

        # --- record binary + JSON ------------------------------------------
        rc, out, err = run_cli(cli, ["record", "--out", bin_path, "--format", "binary",
                                     "--trace-out", rec_trace])
        ck.eq(rc, 0, f"record binary exit (stderr={err!r})")
        ck.ok(f"trace_hash={GOLDEN_HASH}" in out, "record binary trace hash")
        ck.ok("frames=132" in out and "events=116" in out and "ticks=695" in out,
              "record binary counters")

        rc, out, err = run_cli(cli, ["record", "--out", json_path, "--format", "json"])
        ck.eq(rc, 0, f"record json exit (stderr={err!r})")
        ck.ok(f"trace_hash={GOLDEN_HASH}" in out, "record json trace hash")
        recorded_json = load_json(json_path)
        ck.eq(recorded_json, golden, "recorded JSON equals committed golden replay")

        # --- binary layout independent parse --------------------------------
        raw = bin_path.read_bytes()
        parsed = parse_binary_replay(raw)
        ck.eq(parsed["version"], 1, "binary version")
        ck.eq(parsed["reserved"], 0, "binary reserved")
        ck.eq(parsed["scenario"], "boot_flow", "binary scenario")
        ck.eq(parsed["fixed_dt"], golden["config"]["fixed_dt"], "binary fixed_dt")
        ck.eq(parsed["max_steps"], golden["config"]["max_fixed_steps_per_frame"],
              "binary max_fixed_steps_per_frame")
        ck.eq(parsed["max_frame_dt"], golden["config"]["max_frame_dt"], "binary max_frame_dt")
        ck.eq(parsed["stop_on_empty"], 1, "binary stop_on_empty_stack")
        cfg_in = golden["config"]["input"]
        ck.eq(struct.pack("<4f", *parsed["deadzone_fields"]),
              struct.pack("<4f", cfg_in["stick_deadzone"], cfg_in["stick_outer_deadzone"],
                          cfg_in["stick_as_dpad_threshold"], cfg_in["trigger_deadzone"]),
              "binary float32 input config bits")
        ck.eq((parsed["repeat_delay"], parsed["repeat_interval"]),
              (cfg_in["repeat_delay_frames"], cfg_in["repeat_interval_frames"]),
              "binary repeat timing")
        ck.eq(parsed["expected_hash"], GOLDEN_HASH, "binary expected trace hash")
        ck.eq(parsed["frame_count"], 132, "binary frame_count")
        ck.eq(parsed["body_size"], len(raw) - parsed["body_offset"] - 8, "binary body_size")
        ck.eq(parsed["body_crc"], parsed["computed_crc"], "binary body CRC-32")
        ck.eq(parsed["end_magic"], b"DGRPEND\x00", "binary end marker")
        ck.eq(parsed["event_counts"], GOLDEN_EVENT_COUNTS, "binary event kind counts")
        ck.eq(len(parsed["frames"]), 132, "parsed frame count")

        # --- replay both encodings + canonical trace parity -----------------
        rc, out, err = run_cli(cli, ["replay", "--in", bin_path, "--trace-out", rep_trace])
        ck.eq(rc, 0, f"replay binary exit (stderr={err!r})")
        ck.ok("replay ok hash_match=yes" in out, "replay binary ok line")
        ck.ok(f"actual_trace_hash={GOLDEN_HASH}" in out, "replay binary actual hash")
        ck.ok("frames=132" in out and "ticks=695" in out and "events=21" in out
              and "transitions=8" in out and "renders=125" in out and "quit=1" in out,
              "replay binary counters")
        ck.eq(rep_trace.read_bytes(), rec_trace.read_bytes(), "replayed trace equals recorded trace")
        ck.ok(rec_trace.read_bytes().startswith(b"HDR trace=1 format=1 scenario=boot_flow"),
              "trace HDR line")
        ck.ok(b"\nEND frames=132 ticks=695 " in rec_trace.read_bytes(), "trace END line")

        rc, out, err = run_cli(cli, ["replay", "--in", json_path, "--expect-hash", GOLDEN_HASH])
        ck.eq(rc, 0, f"replay json exit (stderr={err!r})")
        ck.ok("replay ok hash_match=yes" in out, "replay json ok line")

        rc, out, err = run_cli(cli, ["inspect", "--in", bin_path])
        ck.eq(rc, 0, f"inspect exit (stderr={err!r})")
        for token in ("scenario=boot_flow", "version=1", "frames=132", "events=116",
                      f"expected_trace_hash={GOLDEN_HASH}"):
            ck.ok(token in out, f"inspect output has {token}")

        # --- custom scenario -------------------------------------------------
        custom_path = tmp / "custom.dgrp"
        rc, out, err = run_cli(cli, ["record", "--out", custom_path, "--scenario", "custom_run"])
        ck.eq(rc, 0, f"record custom scenario exit (stderr={err!r})")
        rc, out, err = run_cli(cli, ["replay", "--in", custom_path])
        ck.eq(rc, 0, f"replay custom scenario exit (stderr={err!r})")
        ck.ok("scenario=custom_run" in out and "replay ok hash_match=yes" in out,
              "custom scenario replay ok")
        ck.ok(GOLDEN_HASH not in out, "custom scenario hash differs from golden")

        # --- synthetic JSON containing all 5 event kinds ---------------------
        all_kinds = json.loads(json.dumps(golden))
        all_kinds["expected_trace_hash"] = ""
        all_kinds["frames"][0]["events"].insert(0, {
            "t_ns": 0, "kind": "core_event", "type": 10, "payload": "0102",
        })
        all_path = tmp / "all_kinds.json"
        write_json(all_path, all_kinds)
        all_trace = tmp / "all_kinds.trace"
        rc, out, err = run_cli(cli, ["replay", "--in", all_path, "--trace-out", all_trace])
        ck.eq(rc, 0, f"replay all-kinds JSON exit (stderr={err!r})")
        ck.ok("replay ok hash_match=yes" in out, "all-kinds replay ok line")
        trace_text = all_trace.read_text(encoding="utf-8")
        ck.ok("IN frame=0 t_ns=0 kind=core_event type=10 payload_size=2 payload=0102" in trace_text,
              "all-kinds trace has core_event")
        for kind_name in ("keyboard", "gamepad", "action_set", "logical"):
            ck.ok(f"kind={kind_name}" in trace_text, f"all-kinds trace has {kind_name}")

        # --- malformed binary negatives --------------------------------------
        bad_version = bytearray(raw)
        bad_version[4:6] = struct.pack("<H", 2)
        p_bad_version = tmp / "bad_version.dgrp"
        p_bad_version.write_bytes(bytes(bad_version))
        rc, out, err = run_cli(cli, ["replay", "--in", p_bad_version])
        ck.eq(rc, 1, "binary bad version exit 1")
        ck.ok("unsupported version" in err, "binary bad version diagnostic")

        bad_crc = bytearray(raw)
        bad_crc[parsed["body_offset"] + 8] ^= 0x40
        p_bad_crc = tmp / "bad_crc.dgrp"
        p_bad_crc.write_bytes(bytes(bad_crc))
        rc, out, err = run_cli(cli, ["replay", "--in", p_bad_crc])
        ck.eq(rc, 1, "binary bad CRC exit 1")
        ck.ok("CRC-32" in err, "binary bad CRC diagnostic")

        bad_end = bytearray(raw)
        bad_end[-1] ^= 0x01
        p_bad_end = tmp / "bad_end.dgrp"
        p_bad_end.write_bytes(bytes(bad_end))
        rc, out, err = run_cli(cli, ["replay", "--in", p_bad_end])
        ck.eq(rc, 1, "binary bad end marker exit 1")
        ck.ok("end marker" in err, "binary bad end marker diagnostic")

        bad_reserved = bytearray(raw)
        bad_reserved[6:8] = struct.pack("<H", 1)
        p_bad_reserved = tmp / "bad_reserved.dgrp"
        p_bad_reserved.write_bytes(bytes(bad_reserved))
        rc, out, err = run_cli(cli, ["replay", "--in", p_bad_reserved])
        ck.eq(rc, 1, "binary bad reserved exit 1")
        ck.ok("reserved" in err, "binary bad reserved diagnostic")

        # --- malformed JSON negatives ----------------------------------------
        def replay_bad_json(name: str, obj, expected_stderr: str):
            p = tmp / name
            write_json(p, obj)
            r, o, e = run_cli(cli, ["replay", "--in", p])
            ck.eq(r, 1, f"{name} exit 1")
            ck.ok(expected_stderr in e, f"{name} stderr has {expected_stderr!r} (got {e!r})")
            return r, o, e

        bad_ver_json = json.loads(json.dumps(golden))
        bad_ver_json["version"] = 2
        replay_bad_json("bad_version.json", bad_ver_json, "unsupported version")

        unknown_key = json.loads(json.dumps(golden))
        unknown_key["bogus"] = unknown_key.pop("frames")
        replay_bad_json("unknown_key.json", unknown_key, "unknown key")

        extra_root_key = json.loads(json.dumps(golden))
        extra_root_key["extra"] = 1
        replay_bad_json("extra_root_key.json", extra_root_key, "wrong number of keys")

        missing_key = json.loads(json.dumps(golden))
        del missing_key["frames"]
        replay_bad_json("missing_key.json", missing_key, "wrong number of keys")

        missing_event_key = json.loads(json.dumps(golden))
        first_event = next(f["events"][0] for f in missing_event_key["frames"] if f["events"])
        del first_event["kind"]
        replay_bad_json("missing_event_key.json", missing_event_key, "missing t_ns or kind")

        bad_core = json.loads(json.dumps(all_kinds))
        bad_core["frames"][0]["events"][0]["type"] = 0
        replay_bad_json("bad_core_type.json", bad_core, "type")

        tampered = json.loads(json.dumps(golden))
        tampered["scenario"] = "tampered_demo"
        p_tampered = tmp / "tampered.json"
        write_json(p_tampered, tampered)
        rc, out, err = run_cli(cli, ["replay", "--in", p_tampered])
        ck.eq(rc, 1, "tampered replay exit 1")
        ck.ok("mismatch" in err, "tampered replay mismatch diagnostic")
        ck.ok("hash_match=no" in out, "tampered replay hash_match=no")

        rc, out, err = run_cli(cli, ["replay", "--in", bin_path, "--expect-hash", "0" * 64])
        ck.eq(rc, 1, "wrong --expect-hash exit 1")
        ck.ok("mismatch" in err, "wrong --expect-hash mismatch diagnostic")

        rc, out, err = run_cli(cli, ["bogus-command"])
        ck.eq(rc, 2, "unknown command exit 2")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="path to dg_replay binary (or set DG_REPLAY_BIN)")
    args = parser.parse_args()

    ck = Checks()
    try:
        check_provenance(ck)
        check_mapping(ck)
        check_recovered(ck)
        check_replay_spec(ck)
        cli = find_cli(args.cli)
        if cli is None:
            raise AssertionError(
                "dg_replay binary not found; build tests/replay or pass --cli / DG_REPLAY_BIN"
            )
        check_cli(ck, cli)
    except AssertionError as exc:
        print(f"FAIL after {ck.count} checks: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: {ck.count} checks (input mapping + recovered UINav evidence + DGRP v1 CLI)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
