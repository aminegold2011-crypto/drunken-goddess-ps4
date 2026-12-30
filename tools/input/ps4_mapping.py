#!/usr/bin/env python3
"""Generate and validate the PS4 DualShock 4 mapping artifact (task c07).

Input (external original-game cache, never committed):
  <cache>/PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/
      game_actions_4150720.vdf      Steam Input action manifest
      ps4_controller.vdf            DualShock 4 controller mapping
      <8 other controller VDFs>     compared for logical binding equivalence

Output (committed derived artifact):
  analysis/input/ps4_mapping.json

The script reuses the deterministic Valve KeyValues parser from
tools/input/extract_steaminput_manifest.py (d07), verifies that every logical
VDF action has a DualShock 4 source, verifies that all nine controller VDFs
produce the same canonical bindings, and renders the mapping/design document
data with OpenOrbis v0.5.4 citations.

Usage:
  python tools/input/ps4_mapping.py
  python tools/input/ps4_mapping.py --check
  python tools/input/ps4_mapping.py --summary
  python tools/input/ps4_mapping.py --steaminput-dir <dir> --out <json>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extract_steaminput_manifest as vdf  # noqa: E402

SCHEMA = "dg-ps4-input-mapping-v1"
DEFAULT_OUT = REPO_ROOT / "analysis" / "input" / "ps4_mapping.json"
MANIFEST_FILENAME = "game_actions_4150720.vdf"
PS4_CONTROLLER_TYPE = "controller_ps4"
PS4_CONTROLLER_FILE = "ps4_controller.vdf"
EXPECTED_SETS = ["GameControls", "SearchControls"]
EXPECTED_ACTION_COUNT = 21
EXPECTED_ACTION_SET_ACTION_COUNTS = {"GameControls": 10, "SearchControls": 11}
EXPECTED_CANONICAL_BINDING_COUNT = 25
EXPECTED_FULL_PRESS_ACTIVATOR_BINDINGS = 22
EXPECTED_CONTROLLER_VDFS = 9

OPENORBIS_REPO = "https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain"
OPENORBIS_RELEASE = "v0.5.4"
OPENORBIS_COMMIT = "b458dfd9d2f5c40aa249b127c9b9b4488afdc686"
OPENORBIS_MASTER_CROSSCHECK = "0a1aaf9dd4a92695538bdeb09fb056d06dd11725"

# Logical actions implemented by src/input/actions.hpp (d07). Used to prove
# that every VDF action lands on a real neutral engine action.
LOGICAL_ACTIONS = {
    "GameControls": {
        "Camera": "CameraStick",
        "Up": "Up",
        "Down": "Down",
        "Left": "Left",
        "Right": "Right",
        "Interact": "Confirm",
        "Back": "Cancel",
        "Menu": "Menu",
        "TabLeft": "TabLeft",
        "TabRight": "TabRight",
    },
    "SearchControls": {
        "Move": "MoveStick",
        "Search_Camera": "CameraStick",
        "Search_Up": "Up",
        "Search_Down": "Down",
        "Search_Left": "Left",
        "Search_Right": "Right",
        "Search_Interact": "Confirm",
        "Search_Back": "Cancel",
        "Search_Menu": "Menu",
        "Search_TabLeft": "TabLeft",
        "Search_TabRight": "TabRight",
    },
}
ANALOG_LOGICAL_ACTIONS = {"CameraStick", "MoveStick"}

# Physical DS4 controls that are referenced by at least one shipped controller
# VDF source key. Values/fields are from OpenOrbis v0.5.4 include/orbis/_types/pad.h.
PHYSICAL_SOURCES = [
    {
        "vdf_source": "button_a",
        "control_id": "cross",
        "ds4_control": "Cross (south/bottom face button)",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_CROSS",
        "mask": 0x00004000,
        "bit": 14,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_CROSS",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::ButtonA",
        "ps4_pad_layout_field": "cross",
        "hook_mapping": "Ps4PadLayout::cross (0x00004000) -> PadButton::ButtonA",
        "openorbis_ref": "include/orbis/_types/pad.h:32 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF source button_a is confirmed; button_a = south face button = Cross follows the Steam Input DS4 convention and d07's hook (Ps4PadLayout::cross -> ButtonA); raw native string Gamepad_FaceButton_Bottom corroborates Cross for confirm. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "button_b",
        "control_id": "circle",
        "ds4_control": "Circle (east/right face button)",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_CIRCLE",
        "mask": 0x00002000,
        "bit": 13,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_CIRCLE",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::ButtonB",
        "ps4_pad_layout_field": "circle",
        "hook_mapping": "Ps4PadLayout::circle (0x00002000) -> PadButton::ButtonB",
        "openorbis_ref": "include/orbis/_types/pad.h:31 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF source button_b is confirmed; button_b = east face button = Circle follows the Steam Input DS4 convention (east -> Back/Cancel) and d07's hook (Ps4PadLayout::circle -> ButtonB). Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "dpad_north",
        "control_id": "dpad_up",
        "ds4_control": "D-pad Up",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_UP",
        "mask": 0x00000010,
        "bit": 4,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_UP",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::DpadNorth",
        "ps4_pad_layout_field": "up",
        "hook_mapping": "Ps4PadLayout::up (0x00000010) -> PadButton::DpadNorth",
        "openorbis_ref": "include/orbis/_types/pad.h:20 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF dpad_north is confirmed in dpad groups 3/8; D-pad Up = ORBIS_PAD_BUTTON_UP (0x0010) follows OpenOrbis naming and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "dpad_south",
        "control_id": "dpad_down",
        "ds4_control": "D-pad Down",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_DOWN",
        "mask": 0x00000040,
        "bit": 6,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_DOWN",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::DpadSouth",
        "ps4_pad_layout_field": "down",
        "hook_mapping": "Ps4PadLayout::down (0x00000040) -> PadButton::DpadSouth",
        "openorbis_ref": "include/orbis/_types/pad.h:22 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF dpad_south is confirmed in dpad groups 3/8; D-pad Down = ORBIS_PAD_BUTTON_DOWN (0x0040) follows OpenOrbis naming and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "dpad_east",
        "control_id": "dpad_right",
        "ds4_control": "D-pad Right",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_RIGHT",
        "mask": 0x00000020,
        "bit": 5,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_RIGHT",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::DpadEast",
        "ps4_pad_layout_field": "right",
        "hook_mapping": "Ps4PadLayout::right (0x00000020) -> PadButton::DpadEast",
        "openorbis_ref": "include/orbis/_types/pad.h:21 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF dpad_east is confirmed in dpad groups 3/8; D-pad Right = ORBIS_PAD_BUTTON_RIGHT (0x0020) follows OpenOrbis naming and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "dpad_west",
        "control_id": "dpad_left",
        "ds4_control": "D-pad Left",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_LEFT",
        "mask": 0x00000080,
        "bit": 7,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_LEFT",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::DpadWest",
        "ps4_pad_layout_field": "left",
        "hook_mapping": "Ps4PadLayout::left (0x00000080) -> PadButton::DpadWest",
        "openorbis_ref": "include/orbis/_types/pad.h:23 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF dpad_west is confirmed in dpad groups 3/8; D-pad Left = ORBIS_PAD_BUTTON_LEFT (0x0080) follows OpenOrbis naming and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "left_bumper",
        "control_id": "l1",
        "ds4_control": "L1 (left shoulder button)",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_L1",
        "mask": 0x00000400,
        "bit": 10,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_L1",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::LeftBumper",
        "ps4_pad_layout_field": "l1",
        "hook_mapping": "Ps4PadLayout::l1 (0x00000400) -> PadButton::LeftBumper",
        "openorbis_ref": "include/orbis/_types/pad.h:27 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF switch left_bumper is confirmed in groups 4/9; left_bumper = L1 follows the Steam Input DS4 convention, with ORBIS_PAD_BUTTON_L1 (0x0400) and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "right_bumper",
        "control_id": "r1",
        "ds4_control": "R1 (right shoulder button)",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_R1",
        "mask": 0x00000800,
        "bit": 11,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_R1",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::RightBumper",
        "ps4_pad_layout_field": "r1",
        "hook_mapping": "Ps4PadLayout::r1 (0x00000800) -> PadButton::RightBumper",
        "openorbis_ref": "include/orbis/_types/pad.h:28 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF switch right_bumper is confirmed in groups 4/9; right_bumper = R1 follows the Steam Input DS4 convention, with ORBIS_PAD_BUTTON_R1 (0x0800) and d07 hook/test. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "button_escape",
        "control_id": "options",
        "ds4_control": "OPTIONS (Start/Menu button)",
        "kind": "button",
        "openorbis_constant": "ORBIS_PAD_BUTTON_OPTIONS",
        "mask": 0x00000008,
        "bit": 3,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_OPTIONS",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_pad_button": "PadButton::ButtonEscape",
        "ps4_pad_layout_field": "options",
        "hook_mapping": "Ps4PadLayout::options (0x00000008) -> PadButton::ButtonEscape",
        "openorbis_ref": "include/orbis/_types/pad.h:19 (enum), :84 (OrbisPadData.buttons)",
        "confidence": "VDF switch button_escape -> Menu is confirmed; button_escape = OPTIONS follows Steam Input's DS4 convention, OpenOrbis ORBIS_PAD_BUTTON_OPTIONS (0x0008) and d07 hook; raw native name Gamepad_Special_Right corroborates the menu/special role. Physical press still unverified on PS4 hardware.",
    },
    {
        "vdf_source": "left_stick",
        "control_id": "left_stick",
        "ds4_control": "Left stick (analog; L3 click is a separate unbound control)",
        "kind": "stick",
        "openorbis_constant": None,
        "mask": None,
        "bit": None,
        "openorbis_read": "state.leftStick.x, state.leftStick.y (uint8 0..255)",
        "ps4_pad_sample_fields": ["left_x", "left_y"],
        "neutral_pad_button": None,
        "ps4_pad_layout_field": None,
        "hook_mapping": "Ps4PadSample.left_x/left_y -> GamepadState.left_stick (x=(raw-128)/127, y=(128-raw)/127; +x right, +y up)",
        "openorbis_ref": "include/orbis/_types/pad.h:56-60 (stick), :85 (OrbisPadData.leftStick)",
        "confidence": "VDF left-stick roles are confirmed (group 1 digital D-pad in GameControls; group 6 analog Move in SearchControls); OpenOrbis leftStick field and d07 normalization are confirmed in code/tests. Raw byte range, center drift and GameControls threshold feel need PS4 hardware measurement.",
    },
    {
        "vdf_source": "right_stick",
        "control_id": "right_stick",
        "ds4_control": "Right stick (analog; R3 click is a separate unbound control)",
        "kind": "stick",
        "openorbis_constant": None,
        "mask": None,
        "bit": None,
        "openorbis_read": "state.rightStick.x, state.rightStick.y (uint8 0..255)",
        "ps4_pad_sample_fields": ["right_x", "right_y"],
        "neutral_pad_button": None,
        "ps4_pad_layout_field": None,
        "hook_mapping": "Ps4PadSample.right_x/right_y -> GamepadState.right_stick (same normalization as left stick)",
        "openorbis_ref": "include/orbis/_types/pad.h:56-60 (stick), :86 (OrbisPadData.rightStick)",
        "confidence": "VDF right-stick role is confirmed (groups 2/7 analog Camera/Search_Camera); OpenOrbis rightStick field and d07 normalization are confirmed in code/tests. Raw byte range, center drift and camera sensitivity need PS4 hardware validation.",
    },
]

# Public OpenOrbis controls that exist in OrbisPadData but are NOT referenced by
# any shipped controller VDF. They are documented and preserved where d07 has a
# neutral field, but no gameplay action is invented for them.
UNBOUND_CONTROLS = [
    {
        "control_id": "square",
        "ds4_control": "Square (west/left face button)",
        "vdf_source": "button_x (VDF input name, never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_SQUARE",
        "openorbis_mask_hex": "0x00008000",
        "bit": 15,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_SQUARE",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_mapping": "Ps4PadLayout::square (0x00008000) -> PadButton::ButtonX",
        "openorbis_ref": "include/orbis/_types/pad.h:33 (enum), :84",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "converted by d07 hook for completeness; no VDF/logical action; do not invent a binding",
    },
    {
        "control_id": "triangle",
        "ds4_control": "Triangle (north/top face button)",
        "vdf_source": "button_y (VDF input name, never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_TRIANGLE",
        "openorbis_mask_hex": "0x00001000",
        "bit": 12,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_TRIANGLE",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_mapping": "Ps4PadLayout::triangle (0x00001000) -> PadButton::ButtonY",
        "openorbis_ref": "include/orbis/_types/pad.h:30 (enum), :84",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "converted by d07 hook for completeness; no VDF/logical action; do not invent a binding",
    },
    {
        "control_id": "l3",
        "ds4_control": "L3 (left stick click)",
        "vdf_source": "left_stick_click / VDF L3 click (never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_L3",
        "openorbis_mask_hex": "0x00000002",
        "bit": 1,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_L3",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_mapping": "Ps4PadLayout::l3 (0x00000002) -> PadButton::LeftStickClick",
        "openorbis_ref": "include/orbis/_types/pad.h:17 (enum), :84",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "converted by d07 hook for completeness; no VDF/logical action; do not invent a binding",
    },
    {
        "control_id": "r3",
        "ds4_control": "R3 (right stick click)",
        "vdf_source": "right_stick_click / VDF R3 click (never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_R3",
        "openorbis_mask_hex": "0x00000004",
        "bit": 2,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_R3",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_mapping": "Ps4PadLayout::r3 (0x00000004) -> PadButton::RightStickClick",
        "openorbis_ref": "include/orbis/_types/pad.h:18 (enum), :84",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "converted by d07 hook for completeness; no VDF/logical action; do not invent a binding",
    },
    {
        "control_id": "l2",
        "ds4_control": "L2 (analog trigger + digital button bit)",
        "vdf_source": "left_trigger / VDF L2 (never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_L2",
        "openorbis_mask_hex": "0x00000100",
        "bit": 8,
        "openorbis_read": "state.analogButtons.l2 (uint8 0..255; state.buttons & ORBIS_PAD_BUTTON_L2 is the digital bit)",
        "ps4_pad_sample_fields": ["l2"],
        "neutral_mapping": "Ps4PadLayout::l2 digital bit (0x00000100) is present; d07 samples analogButtons.l2 -> GamepadState.left_trigger (raw/255)",
        "openorbis_ref": "include/orbis/_types/pad.h:25 (enum), :62-66 (analog), :87 (OrbisPadData.analogButtons)",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "preserve analog trigger byte for future consumers; apply InputConfig trigger deadzone 0.10 only if a future consumer requests it; no VDF action in this port",
    },
    {
        "control_id": "r2",
        "ds4_control": "R2 (analog trigger + digital button bit)",
        "vdf_source": "right_trigger / VDF R2 (never bound)",
        "openorbis_constant": "ORBIS_PAD_BUTTON_R2",
        "openorbis_mask_hex": "0x00000200",
        "bit": 9,
        "openorbis_read": "state.analogButtons.r2 (uint8 0..255; state.buttons & ORBIS_PAD_BUTTON_R2 is the digital bit)",
        "ps4_pad_sample_fields": ["r2"],
        "neutral_mapping": "Ps4PadLayout::r2 digital bit (0x00000200) is present; d07 samples analogButtons.r2 -> GamepadState.right_trigger (raw/255)",
        "openorbis_ref": "include/orbis/_types/pad.h:26 (enum), :62-66 (analog), :87 (OrbisPadData.analogButtons)",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "preserve analog trigger byte for future consumers; apply InputConfig trigger deadzone 0.10 only if a future consumer requests it; no VDF action in this port",
    },
    {
        "control_id": "touchpad_click",
        "ds4_control": "Touchpad click",
        "vdf_source": "not referenced by any VDF",
        "openorbis_constant": "ORBIS_PAD_BUTTON_TOUCH_PAD",
        "openorbis_mask_hex": "0x00100000",
        "bit": 20,
        "openorbis_read": "state.buttons & ORBIS_PAD_BUTTON_TOUCH_PAD",
        "ps4_pad_sample_fields": ["buttons"],
        "neutral_mapping": "Ps4PadLayout::touchpad exists (0x00100000); ps4_pad_sample_to_gamepad intentionally does not convert it (no neutral PadButton)",
        "openorbis_ref": "include/orbis/_types/pad.h:35 (enum), :84",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "not converted to GamepadState (d07 test asserts this); reserved for an optional future menu pointer, disabled by default",
    },
    {
        "control_id": "touchpad_surface",
        "ds4_control": "Touchpad surface (up to 2 touches)",
        "vdf_source": "not referenced by any VDF",
        "openorbis_constant": None,
        "openorbis_mask_hex": None,
        "bit": None,
        "openorbis_read": "state.touch.fingers (0..2), state.touch.touch[0..1].x / .y / .finger",
        "ps4_pad_sample_fields": [],
        "neutral_mapping": None,
        "openorbis_ref": "include/orbis/_types/pad.h:38-39, :68-79 (OrbisPadTouch/OrbisPadTouchData), :92 (OrbisPadData.touch), :121-132 (touch resolution in OrbisPadInformation)",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "not polled/mapped by core input; optional future menu-only pointer behind a feature flag (touch resolution from scePadGetControllerInformation); never required for parity",
    },
    {
        "control_id": "motion_gyro_accel",
        "ds4_control": "Motion sensors (gyroscope orientation/angular velocity + accelerometer)",
        "vdf_source": "not referenced by any VDF (the StickPadGyro action kind is satisfied by sticks only)",
        "openorbis_constant": None,
        "openorbis_mask_hex": None,
        "bit": None,
        "openorbis_read": "state.orientation (vec_float4 quaternion), state.acceleration (vec_float3), state.angularVelocity (vec_float3)",
        "ps4_pad_sample_fields": [],
        "neutral_mapping": None,
        "openorbis_ref": "include/orbis/_types/pad.h:41-54 (vec_float3/vec_float4), :89-91 (OrbisPadData)",
        "status": "unbound_in_all_shipped_vdfs",
        "port_policy": "ignored; no motion enable/calibration calls (several Pad.h motion setters are unreversed, Pad.h:39-108); no VDF action",
    },
]

# DS4 buttons that the public OpenOrbis pad state does not expose at all.
UNAVAILABLE_SYSTEM_BUTTONS = [
    {
        "control_id": "share_ps",
        "ds4_control": "SHARE and PS buttons",
        "vdf_source": "not exposed in OrbisPadData button mask per OpenOrbis Pad.md",
        "openorbis_constant": None,
        "openorbis_mask_hex": None,
        "bit": None,
        "openorbis_read": "unavailable (system-owned; not tracked in normal button state)",
        "ps4_pad_sample_fields": [],
        "neutral_mapping": None,
        "openorbis_ref": "docs/MD/PS4 Libraries/Pad.md:29",
        "status": "unavailable_via_public_pad_state",
        "port_policy": "not mapped; PS button is reserved by the system UI, SHARE is not tracked by the pad library",
    },
]

OPENORBIS_FILES = {
    "pad_api": {
        "path": "include/orbis/Pad.h",
        "sha256": "aba1a03c45155d6a4a926ee78f3cc8261a270e4254b6d0e4ba81b552e9448c0c",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/include/orbis/Pad.h",
    },
    "pad_types": {
        "path": "include/orbis/_types/pad.h",
        "sha256": "4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/include/orbis/_types/pad.h",
    },
    "pad_docs": {
        "path": "docs/MD/PS4 Libraries/Pad.md",
        "sha256": "e1ece4b53955e23a6d8a82c513b8678413c6bd98582e7f16cc5fecc60f9ddaa7",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/docs/MD/PS4%20Libraries/Pad.md",
    },
    "sample_controller": {
        "path": "samples/input/input/controller.cpp",
        "sha256": "c91c83928d47d04996099d9c34a1eba1f0e37664f303ed556df7be916f5784ca",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/samples/input/input/controller.cpp",
    },
    "sample_ootk_cpp": {
        "path": "samples/_common/ootk/ootk_InputManager.cpp",
        "sha256": "062f32e53eb17f7c4c62e96db4bed39033e084749216c3b8dbf8af2b98e10b2f",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/samples/_common/ootk/ootk_InputManager.cpp",
    },
    "sample_ootk_hpp": {
        "path": "samples/_common/ootk/ootk_InputManager.hpp",
        "sha256": "5241cba1ddfa4d74c2050b3c332a7c4725436a96eedbd88344f70f333f88b8bb",
        "url": f"{OPENORBIS_REPO}/blob/{OPENORBIS_RELEASE}/samples/_common/ootk/ootk_InputManager.hpp",
    },
}

OPENORBIS_API = [
    {
        "name": "scePadInit",
        "prototype": "int32_t scePadInit(void);",
        "header_ref": "include/orbis/Pad.h:22",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:70-76",
        "sample_ref": "samples/input/input/controller.cpp:15; samples/_common/ootk/ootk_InputManager.cpp:6-10",
        "call": "if (scePadInit() != 0) { log error; keep feeding idle frames; retry/disable }",
        "notes": "Call once at startup after the Pad system module is loaded (c05 runtime rule). Pad.md says 0=success, non-zero=failure; public samples inconsistently test != 0 vs < 0, so treat any non-zero as failure and log the return code.",
    },
    {
        "name": "scePadOpen",
        "prototype": "int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);",
        "header_ref": "include/orbis/Pad.h:23",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:78-84",
        "sample_ref": "samples/input/input/controller.cpp:22-41; samples/_common/ootk/ootk_InputManager.cpp:27-43",
        "call": "handle = scePadOpen(userId, ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr);",
        "notes": "Resolve userId via sceUserServiceGetInitialUser (sample controller.cpp:27; ootk sample :31) or foreground user when c03/c09 user-service flow exists. ORBIS_PAD_PORT_TYPE_STANDARD == 0 (include/orbis/_types/pad.h:5); sample controller.cpp:35 passes literal 0. index 0 = first standard DualShock 4. Returns negative on failure; keep handle int32_t, retry with backoff on hotplug. scePadGetHandle(userID, controller_type, controller_index) also exists (Pad.h:32, Pad.md:126-132) but Pad.md says it is 'not clear when this is invoked', so use scePadOpen for a deterministic open/close lifecycle.",
    },
    {
        "name": "scePadReadState",
        "prototype": "int32_t scePadReadState(int32_t handle, OrbisPadData *data);",
        "header_ref": "include/orbis/Pad.h:27",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:102-108",
        "sample_ref": "samples/input/input/controller.cpp:54; samples/_common/ootk/ootk_InputManager.cpp:46-55, :77-116",
        "call": "OrbisPadData state{}; if (scePadReadState(handle, &state) == 0) { copy fields } else { treat as disconnected }",
        "notes": "Zero state before each call (ootk sample does std::memset at :50). The ootk sample reads sticks and analogButtons.l2/r2 from the state filled by scePadReadState (:51 then :83-110), while Pad.md:108 claims scePadReadState 'only reads the button state, not any of the analogue data' - documentation drift. Verify on hardware/CI; if sticks/triggers stay zero, switch to scePadRead(handle, &state, 1) (same fields, batched count 1) without changing the rest of the pipeline.",
    },
    {
        "name": "scePadRead",
        "prototype": "int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);",
        "header_ref": "include/orbis/Pad.h:26",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:94-100",
        "sample_ref": "none in public OpenOrbis input/ootk samples",
        "call": "OrbisPadData state{}; scePadRead(handle, &state, 1);",
        "notes": "Documented fallback if scePadReadState does not populate analog fields. ORBIS_PAD_MAX_DATA_NUM is 0x40 (include/orbis/_types/pad.h:39); pass count=1 for per-frame state.",
    },
    {
        "name": "scePadClose",
        "prototype": "int32_t scePadClose(int32_t handle);",
        "header_ref": "include/orbis/Pad.h:25",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:86-92",
        "sample_ref": "samples/_common/ootk/ootk_InputManager.cpp:14",
        "call": "if (handle >= 0) { scePadClose(handle); handle = -1; }",
        "notes": "Call on shutdown and before reopening a dead handle after a disconnect.",
    },
    {
        "name": "scePadGetControllerInformation",
        "prototype": "int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);",
        "header_ref": "include/orbis/Pad.h:30",
        "doc_ref": "none specific in Pad.md",
        "sample_ref": "none",
        "call": "OrbisPadInformation info{}; scePadGetControllerInformation(handle, &info);",
        "notes": "Optional startup diagnostic: log stickDeadzoneL/R, connectionType, deviceClass, touchpadDensity and touchResolutionX/Y (include/orbis/_types/pad.h:121-132). Do not replace InputConfig deadzones with these values without hardware evidence.",
    },
    {
        "name": "scePadSetVibration",
        "prototype": "int32_t scePadSetVibration(int32_t handle, const OrbisPadVibeParam *param);",
        "header_ref": "include/orbis/Pad.h:34",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:142-148",
        "sample_ref": "none",
        "call": "optional: OrbisPadVibeParam vibe{lg, sm}; scePadSetVibration(handle, &vibe);",
        "notes": "Optional output feature only; no VDF action triggers rumble in this port. OrbisPadVibeParam fields are lgMotor/smMotor (uint8) in _types/pad.h:108-111; Pad.md:64-68 calls them largeMotor/smallMotor (doc drift, trust the header). Stop with {0,0} on disconnect/shutdown. Value range is not documented in Pad.md; treat as unverified.",
    },
    {
        "name": "scePadSetLightBar",
        "prototype": "int32_t scePadSetLightBar(int32_t handle, OrbisPadColor *inputColor);",
        "header_ref": "include/orbis/Pad.h:29",
        "doc_ref": "docs/MD/PS4 Libraries/Pad.md:118-124",
        "sample_ref": "none",
        "call": "optional: OrbisPadColor color{r,g,b,a}; scePadSetLightBar(handle, &color);",
        "notes": "Optional cosmetic output (e.g. neutral player color); OrbisPadColor {r,g,b,a} per _types/pad.h:100-106. Reset with scePadResetLightBar(handle) (Pad.h:28) on shutdown. No VDF binding.",
    },
]

ENGINE_FALLBACK_EVIDENCE = {
    "status": "raw byte/name-table scan only, not a cooked-asset property decode",
    "purpose": "Corroborates the Steam Input bridge and a native Enhanced Input fallback; also gives directional keyboard/mouse clues for menus. The authoritative PS4 direct mapping still comes from the VDFs.",
    "observed_file_hashes": {
        "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe": {
            "bytes": 151393064,
            "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        },
        "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc": {
            "bytes": 849459,
            "sha256": "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0",
        },
        "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas": {
            "bytes": 390163568,
            "sha256": "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b",
        },
        "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak": {
            "bytes": 592471391,
            "sha256": "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
        },
        "Content/Paks/global.ucas": {
            "bytes": 3485872,
            "sha256": "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412",
        },
    },
    "exe_strings": [
        {"offset": 125916672, "text": "SIB_SteamDigitalMapping", "encoding": "ascii"},
        {"offset": 125917144, "text": "SIB_SteamAnalogMapping", "encoding": "ascii"},
        {"offset": 125918528, "text": "bEnableSteamInput", "encoding": "ascii"},
        {"offset": 125918568, "text": "ActionManifestRelativePath", "encoding": "ascii"},
        {"offset": 125920888, "text": "GameControls", "encoding": "utf-16le"},
        {"offset": 125920920, "text": "SearchControls", "encoding": "utf-16le"},
        {"offset": 125922552, "text": "/Script/SteamInputBridge", "encoding": "ascii"},
        {"offset": 125922752, "text": "Steam DLLs are not loaded. Falling back to standard Enhanced Input.", "encoding": "utf-16le"},
        {"offset": 125923312, "text": "Steam Input rejected Action Manifest: %s. Initialization will be retried.", "encoding": "utf-16le"},
        {"offset": 125923600, "text": "ActionSet:%s", "encoding": "utf-16le"},
    ],
    "utoc_native_enhanced_input_assets": {
        "input_actions_IA": [
            "IA_Common_Next.uasset",
            "IA_Interact.uasset",
            "IA_Look.uasset",
            "IA_LookGamepad.uasset",
            "IA_MenuDown.uasset",
            "IA_MenuLeft.uasset",
            "IA_MenuNext.uasset",
            "IA_MenuPrevious.uasset",
            "IA_MenuReturn.uasset",
            "IA_MenuRight.uasset",
            "IA_MenuSelect.uasset",
            "IA_MenuUp.uasset",
            "IA_MouseMove.uasset",
            "IA_Move.uasset",
            "IA_OpenSettingMenu.uasset",
            "IA_Select_Down.uasset",
            "IA_Select_Left.uasset",
            "IA_Select_Right.uasset",
            "IA_Select_Up.uasset",
            "IA_ToggleDebugMenu_Hold.uasset",
            "IA_ToggleDebugMenu_Trigger.uasset",
        ],
        "input_mapping_contexts_IMC": [
            "IMC_Common.uasset",
            "IMC_Debug.uasset",
            "IMC_MainGame.uasset",
            "IMC_Menu.uasset",
            "IMC_Search.uasset",
            "IMC_SettingMenu.uasset",
        ],
        "related_assets": [
            "DA_SteamInputMappings_Player.uasset",
            "Data_InputConfig_Player.uasset",
            "UINavEnhancedInputActions.uasset",
            "IC_UINav.uasset",
        ],
    },
    "ucas_name_batch_observations": [
        {
            "offset": 38042013,
            "excerpt": "BackCameraDownGControlspad_DPad_LeftRighUpFaceButton_BottomShoulderXYXYSpecialInteractMenuMoveearch_TabUpUpDA_SteamInputMappings_Player",
            "note": "Raw printable run (leading length byte omitted) of concatenated FName strings ending in the asset name DA_SteamInputMappings_Player; contains fragments such as Back, Camera, GameControlspad, DPad_*, FaceButton_Bottom, Special, Interact, Menu, Move, Tab. Not a decoded binding graph.",
        },
        {
            "offset": 38553776,
            "excerpt": "IA_Interact/Game/Bacchus/Gameplay/Input/IA_Interact",
            "note": "Exact asset-path string for IA_Interact/Game/Bacchus/Gameplay/Input/IA_Interact.",
        },
        {
            "offset": 38554162,
            "excerpt": "EnterGamepad_FaceButton_BottomRight2DMouse2DSparIMC_Main",
            "note": "Raw printable run adjacent to IMC_Main (leading length byte omitted); concatenated FName fragments include Enter, Gamepad_FaceButton_Bottom, Right2D, Mouse2D and IMC_Main. IA_Interact asset path is at offset 38553776.",
        },
        {
            "offset": 38708448,
            "excerpt": "IA_Move/Game/Bacchus/Gameplay/Input/IA_Move",
            "note": "Exact asset-path string for IA_Move/Game/Bacchus/Gameplay/Input/IA_Move.",
        },
        {
            "offset": 38709510,
            "excerpt": "ADDownEEnterGamepad_FaceButton_BottomLeft2DRighMouse2DSSparUpWBCS_Inpudifier_LookSettingsIMC_Search",
            "note": "Raw printable run adjacent to IMC_Search (leading length byte omitted); concatenated FName fragments include Down/E/Enter, Gamepad_FaceButton_Bottom, Left2D, Right, Mouse2D, Up, LookSettings and IMC_Search. Not a decoded binding graph.",
        },
        {
            "offset": 92088918,
            "excerpt": "ADDownEnterGamepad_DPad_LeftRighUpFaceButton_BottomStickUpLeftMous2DSSparWIMC_Common",
            "note": "Raw printable run adjacent to IMC_Common (leading length byte omitted); concatenated FName fragments include Down/Enter, Gamepad_DPad_Left/Right/Up, FaceButton_Bottom, Stick, Up, Left, Mouse2D and IMC_Common.",
        },
        {
            "offset": 109812926,
            "excerpt": "ADEEnterEscapeGamepad_DPad_DownLeftRighUpFaceButton_BottomShoulderQSSarTabWIMC_Menu",
            "note": "Raw printable run adjacent to IMC_Menu (leading length byte omitted); concatenated FName fragments include Enter/Escape, Gamepad_DPad_Down/Left/Right/Up, FaceButton_Bottom, Shoulder, Q/S/Tab/W and IMC_Menu.",
        },
        {
            "offset": 135035006,
            "excerpt": "EnterLeftShiftRighIMC_DebugInputTriggerChordActionHoldPressed",
            "note": "Raw printable run adjacent to IMC_Debug (leading length byte omitted); fragments include Enter, LeftShift, Right, IMC_Debug, InputTrigger, ChordAction, Hold, Pressed. IA_ToggleDebugMenu_Hold exists in the .utoc name table.",
        },
        {
            "offset": 139695166,
            "excerpt": "EscapeGamepad_Special_RightOIMC_SettingMenu",
            "note": "Raw printable run adjacent to IMC_SettingMenu (leading length byte omitted); fragments include Escape, Gamepad_Special_Right and IMC_SettingMenu. Exact IMC_SettingMenu asset path continues after this excerpt; IA_OpenSettingMenu path is at offset 139695457.",
        },
        {
            "offset": 139695457,
            "excerpt": "//Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu",
            "note": "Exact asset-path suffix for IA_OpenSettingMenu in the same name batch as IMC_SettingMenu.",
        },
    ],
    "pak_default_input_ini": {
        "path": "PUKEY_GODDESS_SHOT_TRICK/Config/DefaultInput.ini",
        "pak_offset": 45008896,
        "data_offset": 45008969,
        "compressed_size": 966,
        "uncompressed_size": 8954,
        "compression_method": "Oodle",
        "sha1_from_pak_index": "7d6df5e77885092008ae78459cee768be04564d3",
        "sha1_verified": False,
        "status": "present in analysis/pak/pak_entries.tsv and pak_manifest.json; Oodle-compressed and NOT decoded in c07",
        "note": "Potential source of the original native keyboard/mouse bindings; Oodle decompression is a separate asset-pipeline task.",
    },
    "confirmed": [
        "Original containers reference a complete Enhanced Input fallback set: 21 IA_* actions, 6 IMC_* mapping contexts, DA_SteamInputMappings_Player, Data_InputConfig_Player and UINavEnhancedInputActions.",
        "Raw string batches include Enter, Escape, Gamepad_FaceButton_Bottom, Gamepad_Special_Right, Gamepad_DPad_*, Mouse2D, LeftShift, Q, S, Tab, W, E.",
        "The shipping executable contains Steam Input bridge strings including bEnableSteamInput, ActionManifestRelativePath, /Script/SteamInputBridge, and the fallback message 'Steam DLLs are not loaded. Falling back to standard Enhanced Input.'",
    ],
    "not_confirmed": [
        "Exact per-IMC property-level key/button bindings and modifiers are not decoded by a cooked-asset parser in c07.",
        "DefaultInput.ini content is not decoded (Oodle-compressed in the legacy pak).",
    ],
}

INPUT_PROCESSING = {
    "reference_implementation": "src/input/mappings.hpp (InputConfig), src/input/deadzone.cpp, src/input/ps4_pad_hook.cpp (d07)",
    "status": "clean-room design/policy aligned with d07; configurable; NOT extracted from original game files",
    "stick_normalization": {
        "x": "clamp((raw_x - 128) / 127.0, -1.0, 1.0)",
        "y": "clamp((128 - raw_y) / 127.0, -1.0, 1.0)",
        "convention": "+x = right, +y = up; raw byte 0 = left/up, 128 = center, 255 = right/down",
        "source_refs": [
            "OpenOrbis include/orbis/_types/pad.h:56-60 (stick), :85-86 (OrbisPadData.leftStick/rightStick)",
            "src/input/ps4_pad_hook.cpp:6-15, :45-58 (d07 conversion)",
        ],
    },
    "sticks": {
        "inner_deadzone": 0.20,
        "outer_deadzone": 0.95,
        "shape": "radial (Euclidean magnitude in the normalized 2D stick plane)",
        "rescale": "if |raw| <= 0.20 -> (0,0); if 0.20 < |raw| < 0.95 -> direction * ((|raw| - 0.20) / (0.95 - 0.20)); if |raw| >= 0.95 -> unit direction vector",
        "source_refs": [
            "src/input/mappings.hpp:13-26 (InputConfig defaults)",
            "src/input/deadzone.cpp (apply_radial_deadzone)",
            "sanity check: public OpenOrbis ootk sample default stickDeadzone = 0.2f (samples/_common/ootk/ootk_InputManager.hpp:44) - simple radial magnitude cutoff without angle-aware scaling",
        ],
        "left_stick": {
            "GameControls": "Digital D-pad source (VDF group 1 mode dpad, requires_click=0): after radial deadzone/rescale, per-axis threshold 0.50 selects Up/Down/Left/Right; analog vector is not exposed as Move in this set.",
            "SearchControls": "Analog Move (VDF group 6 mode joystick_move -> logical MoveStick): continuous post-deadzone x/y and magnitude; no repeat.",
        },
        "right_stick": {
            "GameControls": "Analog Camera (VDF group 2 mode joystick_move -> logical CameraStick).",
            "SearchControls": "Analog Camera (VDF group 7 mode joystick_move -> logical CameraStick / VDF Search_Camera).",
        },
    },
    "left_stick_as_dpad": {
        "threshold": 0.50,
        "applied_after_deadzone": True,
        "per_axis": True,
        "diagonal": "two directions can be active on the same frame (e.g. Up + Right); no 8-way quantization in InputManager",
        "conditions": {
            "up": "post-deadzone y >= +0.50",
            "down": "post-deadzone y <= -0.50",
            "left": "post-deadzone x <= -0.50",
            "right": "post-deadzone x >= +0.50",
        },
        "source_ref": "src/input/mappings.cpp:235-258; src/input/mappings.hpp:18-20",
    },
    "triggers": {
        "normalization": "raw byte / 255.0 -> [0.0, 1.0]",
        "deadzone": 0.10,
        "rescale_helper": "apply_trigger_deadzone: v <= 0.10 -> 0; else (v - 0.10) / (1 - 0.10); NOT applied by Ps4PadSample -> GamepadState conversion",
        "vdf_bindings": "none (L2/R2 unbound in every shipped controller VDF)",
        "policy": "copy analogButtons.l2/r2 to left_trigger/right_trigger for future consumers; map no action and never trigger a UI action from a trigger in this port",
        "source_ref": "src/input/mappings.hpp:21-23; src/input/deadzone.cpp (apply_trigger_deadzone); src/input/ps4_pad_hook.cpp:17-19, :60-61",
    },
    "digital_buttons": {
        "activation": "all PS4 VDF button/stick_digital bindings use the Full_Press activator; generator verifies there are no Hold/Chord/Toggle activators in ps4_controller.vdf",
        "sampling": "level sampled once per simulation frame; held/just_pressed/just_released edges computed by InputManager",
        "debounce": "no timer debounce; edge logic and release-based re-arm prevent duplicate confirmation",
    },
}

HOLD_REPEAT = {
    "clock": "fixed simulation frames (InputManager::frame_index_ / held_frames); frame-counted for deterministic tests and replays",
    "defaults": {
        "repeat_delay_frames": 12,
        "repeat_interval_frames": 4,
        "disabled_when": "repeat_delay_frames == 0 or repeat_interval_frames == 0",
        "at_60hz": {"delay_ms": 200.0, "interval_ms": 66.667},
        "note": "If the runtime runs at another fixed rate, convert menu seconds to frames: frames = max(1, round(seconds * fixed_hz)). The shipped InputConfig defaults assume the 60 FPS target.",
    },
    "algorithm": "A digital action is held starting on its first frame (held_frames=1, just_pressed=true). InputManager sets repeated=true only when held && !just_pressed && held_frames > delay && ((held_frames - delay - 1) % interval == 0). just_pressed never also sets repeated. Analog actions never set repeated.",
    "source_ref": "src/input/input_manager.cpp:46-47, :80-93; src/input/mappings.hpp:24-26; tests/input/test_gamepad.cpp / test_scripted.cpp",
    "consumer_rules": [
        {
            "actions": ["Up", "Down", "Left", "Right"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Menu/list navigation: move focus once on just_pressed, then once per repeated (hold-to-repeat). Do not also treat held as a new move every frame.",
        },
        {
            "actions": ["Confirm (Interact/Search_Interact)"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Edge-triggered only: act on just_pressed; ignore repeated. Holding Cross/Enter must not auto-confirm repeatedly.",
        },
        {
            "actions": ["Cancel (Back/Search_Back)"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Edge-triggered only: just_pressed; ignore repeated. Opening/closing a screen consumes exactly one edge.",
        },
        {
            "actions": ["Menu (Menu/Search_Menu)"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Edge-triggered only: just_pressed toggles pause/menu; ignore repeated. Route Escape/Options to one handler per screen so it does not both close and reopen or both cancel and toggle.",
        },
        {
            "actions": ["TabLeft", "TabRight"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Edge-triggered only: just_pressed; ignore repeated. Holding L1/R1 must not spin through tabs unless a future UI explicitly opts in.",
        },
        {
            "actions": ["Move", "Camera"],
            "sets": ["GameControls", "SearchControls"],
            "use": "Analog: read x/y and magnitude every frame while held; never use repeated. Move only exists in SearchControls; Camera exists in both sets.",
        },
    ],
    "note": "InputManager computes repeated for every digital action; consumers select which actions honor it (navigation only by default).",
}

ACTION_SET_SWITCHING = {
    "sets": ["GameControls", "SearchControls"],
    "default_set": "GameControls",
    "search_transition": "Call InputManager::set_action_set(ActionSetId::SearchControls) when entering exploration/search mode (VDF SearchControls title_english is 'Exploration'), and switch back to GameControls on exit.",
    "menu_behavior": "The action manifest defines no third menu set; menus reuse GameControls actions. Do not invent MenuControls actions not present in the VDF.",
    "edge_suppression": "If at least one update has run, set_action_set() suppresses just_pressed/just_released/repeated on the next update (held state carries, held_frames restarts at 1 or 0). Switch before the first update does not suppress first-frame edges.",
    "source_ref": "src/input/input_manager.cpp:23-31, :65-77; src/input/input_manager.hpp",
    "native_bridge_hint": "Shipping exe contains ActionSet:%s plus Steam Input settings names; manifests expose only GameControls and SearchControls.",
    "hotplug": "On read error or state.connected == 0, call InputManager::update() with an idle frame so held->released edges fire, close/reopen the handle with backoff, and never skip update().",
}

KEYBOARD_MOUSE_MENU = {
    "native_enhanced_input_evidence": {
        "status": "raw container evidence only (see engine_fallback_evidence); exact original binding graph not decoded",
        "confirmed_clues": [
            "Menu/UI Enhanced Input assets exist: IA_MenuUp/Down/Left/Right/Next/Previous/Select/Return, IA_Select_*, IA_OpenSettingMenu, IA_Common_Next, IA_MouseMove.",
            "Raw name batches around IMC_Menu/IMC_Common/IMC_Search include Enter, Escape, Gamepad_DPad_*, Gamepad_FaceButton_Bottom, Gamepad_Special_Right, Mouse2D, Q, W, E, S, Tab.",
            "DefaultInput.ini exists inside the pak (8954 bytes uncompressed, Oodle-compressed) but is not decoded.",
        ],
        "caution": "Do not present the clean-room host defaults below as extracted original key bindings until DefaultInput.ini and the IMC assets are actually decoded.",
    },
    "recommended_host_defaults": {
        "status": "clean-room host/ui policy; extends d07 default_keyboard_config(); not extracted from original game",
        "keyboard": [
            {"keys": ["Arrow Up", "Arrow Down", "Arrow Left", "Arrow Right"], "virtual_pad": ["DpadNorth", "DpadSouth", "DpadWest", "DpadEast"], "menu_result": "navigate/focus Up, Down, Left, Right", "gamepad_equivalent": "D-pad"},
            {"keys": ["W", "S", "A", "D"], "virtual_pad": ["LeftStickUp", "LeftStickDown", "LeftStickLeft", "LeftStickRight"], "menu_result": "navigate/focus Up, Down, Left, Right (same as arrows via left stick D-pad mode)", "gamepad_equivalent": "Left stick in GameControls; analog MoveStick in SearchControls"},
            {"keys": ["I", "K", "J", "L"], "virtual_pad": ["RightStickUp", "RightStickDown", "RightStickLeft", "RightStickRight"], "menu_result": "not used for menu focus; camera in gameplay", "gamepad_equivalent": "Right stick CameraStick"},
            {"keys": ["Enter", "Space", "E"], "virtual_pad": ["ButtonA"], "menu_result": "Confirm / activate focused item", "gamepad_equivalent": "Cross (0x00004000)"},
            {"keys": ["Backspace", "X"], "virtual_pad": ["ButtonB"], "menu_result": "Cancel / back", "gamepad_equivalent": "Circle (0x00002000)"},
            {"keys": ["Escape", "M"], "virtual_pad": ["ButtonEscape"], "menu_result": "Toggle menu / pause", "gamepad_equivalent": "OPTIONS (0x00000008)"},
            {"keys": ["Q", "Page Up"], "virtual_pad": ["LeftBumper"], "menu_result": "Previous tab", "gamepad_equivalent": "L1 (0x00000400)"},
            {"keys": ["R", "Page Down"], "virtual_pad": ["RightBumper"], "menu_result": "Next tab", "gamepad_equivalent": "R1 (0x00000800)"},
            {"keys": ["Tab", "B", "C", "F", "G", "H", "N", "O", "P", "T", "U", "V", "Y", "Z"], "virtual_pad": [], "menu_result": "unmapped by d07 default keyboard config", "gamepad_equivalent": "none"},
        ],
        "mouse": [
            {"input": "Left button click", "menu_result": "Confirm: hover/click hit-tests to a menu item, gives it focus if needed, then emits one synthetic ButtonA/Confirm edge", "repeat": "edge only; ignore InputManager repeated", "notes": "Host UI extension; d07 InputManager has no pointer state today."},
            {"input": "Right button click", "menu_result": "Cancel/back: emits one synthetic ButtonB/Cancel edge", "repeat": "edge only", "notes": "Host UI extension."},
            {"input": "Wheel Up / Wheel Down", "menu_result": "Move focus previous/next item by emitting one synthetic DpadNorth/DpadSouth edge per wheel notch", "repeat": "none per notch; OS wheel accumulation handled by host UI", "notes": "Host UI extension."},
            {"input": "Pointer motion (mouse X/Y)", "menu_result": "Menu cursor/hover only; never converted into CameraStick while a menu is open", "repeat": "continuous hover", "notes": "Host UI extension; gameplay camera-with-mouse is optional host-only (raw delta -> CameraStick) and is not part of the PS4 target mapping."},
            {"input": "Middle button", "menu_result": "unmapped", "repeat": "none", "notes": "Reserved; no VDF action."},
        ],
        "not_implemented_in_d07": "RawInputFrame exposes only KeyboardState + GamepadState; mouse fields/pointer UI belong to the host frontend/backend extension. Keyboard defaults are implemented by KeyboardMapper.",
        "ps4_scope": "PS4 target has no mouse; controller or optional touchpad pointer only. Touchpad is unbound in VDF and off by default.",
    },
    "menu_semantics": [
        "Navigation (Up/Down/Left/Right): act on just_pressed and repeated; one focus move per event.",
        "Confirm (Cross / Enter / Space / E / left click): just_pressed only; ignore repeated.",
        "Cancel (Circle / Backspace / X / right click): just_pressed only; ignore repeated.",
        "Menu (Options / Escape / M): just_pressed only; one handler per screen; do not double-handle as both Cancel and Menu.",
        "Tabs (L1/R1 / Q/R / PageUp/PageDown): just_pressed only; ignore repeated.",
        "Reset focus/cooldowns whenever a screen opens/closes or the action set switches; InputManager already suppresses the switch frame edges.",
        "When a modal menu is open, gameplay stick actions (Move/Camera) remain in the state but must not drive the paused game world.",
    ],
}

IMPLEMENTATION = {
    "platform_layer": "PS4-only translation unit under src/platform/ps4/ (c05 isolation rule) includes <orbis/Pad.h> and calls the OpenOrbis scePad* API; shared src/input/ never includes PS4 headers. The exact OpenOrbis link library/archive name is not verified by this task (repo only references lib/libkernel.so and lib/libSceVideoOut.so in scripts/ps4/ci/install-openorbis-ci.sh) and must be confirmed in the CI sysroot.",
    "include": "<orbis/Pad.h> (OpenOrbis v0.5.4; matches samples/_common/ootk/ootk_InputManager.hpp:3)",
    "api_calls": OPENORBIS_API,
    "frame_flow": [
        "Startup: load/ensure Pad system module; call scePadInit(); get userId (sceUserServiceGetInitialUser); call scePadOpen(userId, ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr); handle < 0 => log and retry with backoff while feeding idle frames.",
        "Each simulation frame on the main thread: OrbisPadData state{}; call scePadReadState(handle, &state); if return != 0 or state.connected == 0 => sample.connected = false, close/reopen after threshold, and still call InputManager::update() with an idle frame.",
        "If read OK: copy state.buttons, state.leftStick.x/.y, state.rightStick.x/.y, state.analogButtons.l2/.r2 (NOT state.l2/.r2), state.connected into dg::input::Ps4PadSample.",
        "Call dg::input::ps4_pad_sample_to_gamepad(sample) -> RawInputFrame.gamepad -> InputManager::update(raw). Do not apply deadzone/threshold a second time in platform code.",
        "Switch action set only at gameplay/search mode boundaries (InputManager::set_action_set); suppress edges on the switch frame by d07 behavior.",
        "Shutdown: optional vibration {0,0} / lightbar reset, then scePadClose(handle).",
    ],
    "hotplug_and_disconnect": [
        "A failed read or connected == 0 produces an idle sample; never skip InputManager::update(), so held buttons release cleanly and all just_released edges fire.",
        "After a failed read/open, close the stale handle and retry scePadOpen with a small backoff (e.g. every 60 frames / 1 s at 60 FPS); log once per state transition.",
        "Only slot index 0 (first standard pad) is modeled; multiple controllers would require extending RawInputFrame/InputManager in a future task.",
    ],
    "optional_outputs": {
        "vibration": "Optional only; no VDF action; OrbisPadVibeParam{lgMotor,smMotor} via scePadSetVibration; zero motors on disconnect/shutdown.",
        "lightbar": "Optional cosmetic/player color via scePadSetLightBar(OrbisPadColor{r,g,b,a}); reset with scePadResetLightBar on shutdown.",
        "touchpad_gyro": "Not required; touchpad/gyro/accel fields are returned in OrbisPadData but unbound by VDF and ignored by the core mapping.",
    },
    "corrections_to_existing_d07_docs": [
        "docs/input_ps4_hookup.md adapter sketch uses ScePadData/SCE_PAD_PORT_TYPE_STANDARD and data.l2/data.r2. Public OpenOrbis v0.5.4 uses OrbisPadData, ORBIS_PAD_PORT_TYPE_STANDARD (0), and state.analogButtons.l2/.r2; fix the sketch before compiling it in CI.",
        "The sketch includes <pad.h>; OpenOrbis sample includes <orbis/Pad.h>. Verify the include prefix in the CI sysroot.",
        "Pad.md:108 says scePadReadState does not read analogue data, but OpenOrbis samples use it for buttons + analog; hardware/CI must settle this and fall back to scePadRead(handle,&state,1) if needed.",
        "d07 Ps4PadLayout masks and Ps4PadSample conversion match OpenOrbis v0.5.4 headers in this review; no mask override is needed for v0.5.4.",
    ],
    "hardware_verification_required": [
        "Compile the PS4 adapter in the pinned OpenOrbis v0.5.4 CI sysroot (c01/c03) and resolve any stub/link differences.",
        "On real hardware, verify: Cross/Circle/Options -> Confirm/Cancel/Menu; D-pad; left stick dpad directions in GameControls; left stick analog Move in SearchControls; right stick Camera in both sets.",
        "Measure raw stick byte range, center drift and trigger byte range; confirm 0.20/0.95 and 0.50 thresholds feel acceptable or tune InputConfig.",
        "Confirm whether scePadReadState fills analog sticks/triggers on the pinned firmware; otherwise switch to scePadRead(handle,&state,1).",
        "Confirm OPTIONS press arrives in state.buttons & 0x00000008 and that VDF button_escape physical correspondence is correct.",
    ],
}


class MappingError(ValueError):
    """Raised when the VDF input cannot satisfy the PS4 mapping contract."""


def _sha256(data: bytes) -> str:
    return vdf.sha256_bytes(data)


def _hex(mask: int) -> str:
    return f"0x{mask:08x}"


def _raise_if(condition: bool, message: str) -> None:
    if condition:
        raise MappingError(message)


def _validate_ps4_controller(parsed: dict) -> tuple[list[dict], list[dict], int]:
    """Verify PS4 VDF shape/activators; return canonical bindings, extras, activator binding count."""
    if parsed["controller_type"] != PS4_CONTROLLER_TYPE:
        raise MappingError(
            f"ps4 controller_type {parsed['controller_type']!r} != {PS4_CONTROLLER_TYPE!r}"
        )
    activator_count = 0
    for gid, group in parsed["groups"].items():
        inputs = group.get("inputs")
        if not isinstance(inputs, vdf.VdfNode):
            continue
        for input_name, input_node in inputs.pairs:
            if not isinstance(input_node, vdf.VdfNode):
                raise MappingError(f"ps4 group {gid} input {input_name!r} is not an object")
            for activator_block in input_node.getall("activators"):
                for activator_name, activator_node in activator_block.pairs:
                    if activator_name != "Full_Press":
                        raise MappingError(
                            f"ps4 group {gid} input {input_name!r} uses unsupported activator {activator_name!r}"
                        )
                    if not isinstance(activator_node, vdf.VdfNode):
                        raise MappingError(
                            f"ps4 group {gid} input {input_name!r} activator {activator_name!r} is not an object"
                        )
                    for bindings_block in activator_node.getall("bindings"):
                        if not isinstance(bindings_block, vdf.VdfNode):
                            raise MappingError(
                                f"ps4 group {gid} input {input_name!r} bindings are not an object"
                            )
                        for _bk, bv in bindings_block.pairs:
                            if vdf.parse_game_action_binding(str(bv)) is None:
                                raise MappingError(
                                    f"ps4 group {gid} input {input_name!r} has non-game_action binding {bv!r}"
                                )
                            activator_count += 1
    if activator_count == 0:
        raise MappingError("ps4 controller VDF has no Full_Press bindings")
    canonical, extras = vdf.extract_bindings(parsed)
    if extras:
        raise MappingError(f"ps4 controller VDF has unexpected extra bindings: {extras!r}")
    return canonical, extras, activator_count


def _summarize_vdf_presets(parsed: dict) -> list[dict]:
    presets = []
    for preset in parsed["presets"]:
        groups = []
        for gid, source in preset["group_source_bindings"]:
            group = parsed["groups"].get(gid)
            if group is None:
                raise MappingError(f"ps4 preset {preset['name']} references missing group {gid}")
            entry = {
                "group_id": gid,
                "vdf_source": source,
                "mode": group["mode"],
                "inputs": [],
                "gameactions": {},
                "settings": {},
            }
            inputs = group.get("inputs")
            if isinstance(inputs, vdf.VdfNode):
                entry["inputs"] = [name for name, _ in inputs.pairs]
            gameactions = group.get("gameactions")
            if isinstance(gameactions, vdf.VdfNode):
                entry["gameactions"] = {str(k): str(v) for k, v in gameactions.pairs}
            settings = group.get("settings")
            if isinstance(settings, vdf.VdfNode):
                entry["settings"] = {str(k): str(v) for k, v in settings.pairs}
            groups.append(entry)
        presets.append(
            {
                "preset_id": preset["id"],
                "name": preset["name"],
                "group_source_bindings": groups,
            }
        )
    return presets


def _processing_rule(binding: dict) -> str:
    kind = binding["kind"]
    source = binding["source"]
    direction = binding["direction"]
    if kind == "button":
        mask = PHYS_BY_SOURCE[source]["mask"]
        return (
            f"Full_Press: held = (state.buttons & {_hex(mask)}) != 0; "
            "edges (just_pressed/just_released) and repeat flags are computed by InputManager"
        )
    if kind == "stick_digital":
        conditions = {
            "up": "post-deadzone y >= +0.50",
            "down": "post-deadzone y <= -0.50",
            "left": "post-deadzone x <= -0.50",
            "right": "post-deadzone x >= +0.50",
        }
        _raise_if(direction not in conditions, f"unexpected stick_digital direction {direction!r}")
        return (
            "normalize leftStick to [-1,1] (+x right, +y up); radial deadzone 0.20/0.95 with linear rescale; "
            f"digital {direction} = {conditions[direction]} (per-axis; diagonals may assert two directions)"
        )
    if kind == "stick_analog":
        label = "leftStick" if source == "left_stick" else "rightStick"
        return (
            f"normalize {label}.x/.y to [-1,1] (+x right, +y up); radial deadzone 0.20/0.95 with linear rescale; "
            "output analog x/y + magnitude each frame; no repeat"
        )
    raise MappingError(f"unexpected VDF binding kind {kind!r}")


PHYS_BY_SOURCE = {entry["vdf_source"]: entry for entry in PHYSICAL_SOURCES}


def _build_physical_payload(entry: dict) -> dict:
    out = {
        "vdf_source": entry["vdf_source"],
        "control_id": entry["control_id"],
        "ds4_control": entry["ds4_control"],
        "kind": entry["kind"],
        "openorbis_constant": entry["openorbis_constant"],
        "openorbis_mask_hex": _hex(entry["mask"]) if entry["mask"] is not None else None,
        "bit": entry["bit"],
        "openorbis_read": entry["openorbis_read"],
        "ps4_pad_sample_fields": list(entry["ps4_pad_sample_fields"]),
        "neutral_pad_button": entry["neutral_pad_button"],
        "ps4_pad_layout_field": entry["ps4_pad_layout_field"],
        "hook_mapping": entry["hook_mapping"],
        "openorbis_ref": entry["openorbis_ref"],
        "confidence": entry["confidence"],
    }
    return out


def _build_binding_payload(binding: dict) -> dict:
    source = binding["source"]
    entry = PHYS_BY_SOURCE.get(source)
    if entry is None:
        raise MappingError(
            f"VDF binding {binding['preset']}.{binding['action']} uses source {source!r} with no DS4 mapping"
        )
    kind = binding["kind"]
    direction = binding["direction"]
    activator = "Full_Press" if kind in ("button", "stick_digital") else None
    payload = {
        "preset": binding["preset"],
        "vdf_source": source,
        "vdf_binding_kind": kind,
        "direction": direction,
        "vdf_activator": activator,
        "ds4_control": entry["ds4_control"],
        "openorbis_constant": entry["openorbis_constant"],
        "openorbis_mask_hex": _hex(entry["mask"]) if entry["mask"] is not None else None,
        "bit": entry["bit"],
        "openorbis_read": entry["openorbis_read"],
        "ps4_pad_sample_fields": list(entry["ps4_pad_sample_fields"]),
        "neutral_mapping": entry["hook_mapping"],
        "processing_rule": _processing_rule(binding),
        "openorbis_ref": entry["openorbis_ref"],
    }
    return payload


def build_mapping(steaminput_dir: Path) -> dict:
    """Parse original VDFs and build the complete PS4 mapping object."""
    manifest_path = steaminput_dir / MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise FileNotFoundError(f"action manifest not found: {manifest_path}")
    manifest_bytes = manifest_path.read_bytes()
    manifest = vdf.parse_manifest_text(manifest_bytes.decode("utf-8"))

    action_sets = manifest["action_sets"]
    set_names = [s["name"] for s in action_sets]
    if set_names != EXPECTED_SETS:
        raise MappingError(f"unexpected action sets {set_names!r}; expected {EXPECTED_SETS!r}")
    for s in action_sets:
        expected = LOGICAL_ACTIONS[s["name"]]
        actual = [a["name"] for a in s["actions"]]
        if actual != list(expected.keys()):
            raise MappingError(
                f"{s['name']}: VDF actions {actual!r} do not match mapping contract {list(expected.keys())!r}"
            )
        bidx = EXPECTED_ACTION_SET_ACTION_COUNTS[s["name"]]
        if len(actual) != bidx:
            raise MappingError(f"{s['name']}: expected {bidx} actions, found {len(actual)}")
    total_actions = sum(len(s["actions"]) for s in action_sets)
    if total_actions != EXPECTED_ACTION_COUNT:
        raise MappingError(f"expected {EXPECTED_ACTION_COUNT} VDF actions, found {total_actions}")

    # Find and parse the DualShock 4 controller VDF named by the manifest.
    ps4_cfg = None
    for cfg in manifest["configurations"]:
        if cfg["controller_type"] == PS4_CONTROLLER_TYPE:
            ps4_cfg = cfg
            break
    if ps4_cfg is None:
        raise MappingError(f"manifest has no configuration for {PS4_CONTROLLER_TYPE!r}")
    if ps4_cfg["path"] != PS4_CONTROLLER_FILE:
        raise MappingError(
            f"manifest maps {PS4_CONTROLLER_TYPE} to unexpected file {ps4_cfg['path']!r}"
        )
    ps4_path = steaminput_dir / ps4_cfg["path"]
    ps4_bytes = ps4_path.read_bytes()
    ps4_parsed = vdf.parse_controller_text(ps4_bytes.decode("utf-8"), ps4_cfg["path"])
    ps4_canonical, _ps4_extras, ps4_activator_bindings = _validate_ps4_controller(ps4_parsed)
    if len(ps4_canonical) != EXPECTED_CANONICAL_BINDING_COUNT:
        raise MappingError(
            f"expected {EXPECTED_CANONICAL_BINDING_COUNT} canonical PS4 bindings, "
            f"found {len(ps4_canonical)}"
        )
    if ps4_activator_bindings != EXPECTED_FULL_PRESS_ACTIVATOR_BINDINGS:
        raise MappingError(
            f"expected {EXPECTED_FULL_PRESS_ACTIVATOR_BINDINGS} Full_Press activator bindings, "
            f"found {ps4_activator_bindings}"
        )
    if len(ps4_canonical) - ps4_activator_bindings != 3:
        raise MappingError(
            "expected 3 analog StickPadGyro joystick_move bindings, "
            f"found {len(ps4_canonical) - ps4_activator_bindings}"
        )

    # Compare all nine controller VDFs against the PS4 canonical binding list.
    controller_comparison = []
    extra_by_controller = {}
    for cfg in manifest["configurations"]:
        cpath = steaminput_dir / cfg["path"]
        if not cpath.is_file():
            raise FileNotFoundError(f"controller VDF missing from cache: {cpath}")
        raw = cpath.read_bytes()
        parsed = vdf.parse_controller_text(raw.decode("utf-8"), cfg["path"])
        if parsed["controller_type"] != cfg["controller_type"]:
            raise MappingError(
                f"{cfg['path']}: controller_type {parsed['controller_type']!r} != manifest {cfg['controller_type']!r}"
            )
        canonical, extras = vdf.extract_bindings(parsed)
        match = canonical == ps4_canonical
        entry = {
            "file": cfg["path"],
            "controller_type": cfg["controller_type"],
            "title": parsed["title"],
            "version": parsed["version"],
            "revision": parsed["revision"],
            "bytes": len(raw),
            "sha256": _sha256(raw),
            "preset_names": [p["name"] for p in parsed["presets"]],
            "canonical_binding_count": len(canonical),
            "logical_match_to_ps4": match,
            "extra_bindings": extras,
        }
        controller_comparison.append(entry)
        if extras:
            extra_by_controller[cfg["path"]] = extras
    if len(controller_comparison) != EXPECTED_CONTROLLER_VDFS:
        raise MappingError(
            f"expected {EXPECTED_CONTROLLER_VDFS} controller VDFs, found {len(controller_comparison)}"
        )
    if not all(c["logical_match_to_ps4"] for c in controller_comparison):
        bad = [c["file"] for c in controller_comparison if not c["logical_match_to_ps4"]]
        raise MappingError(f"controller VDFs with non-PS4 canonical bindings: {bad!r}")

    # Build action coverage entries from parsed VDF bindings + DS4 table.
    actions_by_set = []
    used_by = {entry["vdf_source"]: [] for entry in PHYSICAL_SOURCES}
    mapping_rows = []
    bound_total = 0
    for s in action_sets:
        set_name = s["name"]
        action_entries = []
        for action in s["actions"]:
            action_name = action["name"]
            logical = LOGICAL_ACTIONS[set_name][action_name]
            is_analog = action["kind"] == "StickPadGyro"
            if is_analog != (logical in ANALOG_LOGICAL_ACTIONS):
                raise MappingError(
                    f"{set_name}/{action_name}: kind {action['kind']!r} conflicts with logical action {logical!r}"
                )
            if is_analog and action["input_mode"] != "joystick_move":
                raise MappingError(
                    f"{set_name}/{action_name}: analog action input_mode {action['input_mode']!r} != joystick_move"
                )
            if not is_analog and action["input_mode"] != "button":
                raise MappingError(
                    f"{set_name}/{action_name}: button action input_mode {action['input_mode']!r} != button"
                )
            bindings = [
                b
                for b in ps4_canonical
                if b["preset"] == set_name and b["set"] == set_name and b["action"] == action_name
            ]
            if not bindings:
                raise MappingError(
                    f"VDF action {set_name}/{action_name} has no PS4 binding in ps4_controller.vdf"
                )
            binding_payloads = []
            sources = []
            for b in bindings:
                if is_analog:
                    if b["kind"] != "stick_analog":
                        raise MappingError(
                            f"{set_name}/{action_name}: analog action has non-analog binding {b!r}"
                        )
                elif b["kind"] not in ("button", "stick_digital"):
                    raise MappingError(
                        f"{set_name}/{action_name}: button action has unexpected binding kind {b['kind']!r}"
                    )
                payload = _build_binding_payload(b)
                binding_payloads.append(payload)
                sources.append(b["source"])
                used_by[b["source"]].append(f"{set_name}.{action_name}")
                bound_total += 1
            action_entries.append(
                {
                    "name": action_name,
                    "kind": action["kind"],
                    "title_key": action["title_key"],
                    "title_english": action["title_english"],
                    "title_japanese": action["title_japanese"],
                    "input_mode": action["input_mode"],
                    "logical_action": logical,
                    "signal": "analog" if is_analog else "digital",
                    "ds4_sources": sources,
                    "bindings": binding_payloads,
                    "covered": True,
                }
            )
            mapping_rows.append(
                {
                    "set": set_name,
                    "action": action_name,
                    "kind": action["kind"],
                    "logical_action": logical,
                    "signal": "analog" if is_analog else "digital",
                    "ds4_sources": sources,
                    "covered": True,
                }
            )
        actions_by_set.append(
            {
                "name": set_name,
                "title_key": s["title_key"],
                "title_english": s["title_english"],
                "title_japanese": s["title_japanese"],
                "legacy_set": s["legacy_set"],
                "action_count": len(action_entries),
                "actions": action_entries,
            }
        )

    if bound_total != EXPECTED_CANONICAL_BINDING_COUNT:
        raise MappingError(
            f"expected {EXPECTED_CANONICAL_BINDING_COUNT} mapped bindings, counted {bound_total}"
        )
    # Every canonical PS4 binding must have been consumed by exactly one action.
    expected_binding_keys = sorted(
        (b["preset"], b["set"], b["action"], b["source"], b["kind"], b["direction"])
        for b in ps4_canonical
    )
    consumed_binding_keys = []
    for s in actions_by_set:
        for action in s["actions"]:
            for binding in action["bindings"]:
                consumed_binding_keys.append(
                    (
                        binding["preset"],
                        s["name"],
                        action["name"],
                        binding["vdf_source"],
                        binding["vdf_binding_kind"],
                        binding["direction"],
                    )
                )
    consumed_binding_keys.sort()
    if consumed_binding_keys != expected_binding_keys:
        raise MappingError("internal error: consumed PS4 bindings do not match canonical binding list")
    if set(used_by) != set(PHYS_BY_SOURCE):
        raise MappingError(
            f"DS4 physical table has unused rows: {sorted(set(PHYS_BY_SOURCE) - set(used_by))!r}"
        )
    for source, users in used_by.items():
        if not users:
            raise MappingError(f"DS4 physical source {source!r} is not used by any VDF action")

    # Coverage contract: every logical action in every set must be covered.
    covered_rows = [row for row in mapping_rows if row["covered"] and row["ds4_sources"]]
    if len(covered_rows) != total_actions:
        raise MappingError(
            f"only {len(covered_rows)} of {total_actions} VDF actions have DS4 sources"
        )
    uncovered = [
        f"{row['set']}/{row['action']}" for row in mapping_rows if not (row["covered"] and row["ds4_sources"])
    ]
    if uncovered:
        raise MappingError(f"uncovered VDF actions: {uncovered!r}")

    manifest_source = {
        "cache_relative_dir": vdf.STEAMINPUT_SUBPATH.as_posix(),
        "manifest": {
            "file": MANIFEST_FILENAME,
            "bytes": len(manifest_bytes),
            "sha256": _sha256(manifest_bytes),
        },
        "controller": {
            "file": ps4_cfg["path"],
            "controller_type": ps4_parsed["controller_type"],
            "title": ps4_parsed["title"],
            "version": ps4_parsed["version"],
            "revision": ps4_parsed["revision"],
            "bytes": len(ps4_bytes),
            "sha256": _sha256(ps4_bytes),
        },
        "vdf_profile": {
            "groups": len(ps4_parsed["groups"]),
            "presets": _summarize_vdf_presets(ps4_parsed),
        },
        "controller_vdf_comparison": controller_comparison,
        "vdf_equivalence": {
            "controller_vdfs_checked": len(controller_comparison),
            "canonical_binding_count": len(ps4_canonical),
            "all_canonical_bindings_equal_to_ps4": all(
                c["logical_match_to_ps4"] for c in controller_comparison
            ),
            "extra_non_game_bindings": extra_by_controller,
            "note": "Canonical game-action bindings are logically identical across all 9 controller VDFs; only Steam Deck / Steam Controller (2026) add right_trackpad click -> mouse_button LEFT as an extra non-game binding.",
        },
        "manifest_configurations": manifest["configurations"],
        "localization_languages": sorted(manifest["localization"].keys()),
    }

    mapped_physical = []
    for entry in PHYSICAL_SOURCES:
        row = _build_physical_payload(entry)
        row["used_by"] = list(used_by[entry["vdf_source"]])
        mapped_physical.append(row)

    checklist = []
    for row in mapping_rows:
        checklist.append(
            f"[x] {row['set']} / {row['action']} ({row['kind']}) -> "
            f"{', '.join(row['ds4_sources'])} -> {row['logical_action']}"
        )
    checklist.append(
        f"[x] All {total_actions} VDF actions covered across {len(action_sets)} action sets "
        f"({len(ps4_canonical)} canonical physical bindings mapped)"
    )

    coverage = {
        "action_set_count": len(action_sets),
        "vdf_actions_total": total_actions,
        "vdf_actions_digital": sum(1 for row in mapping_rows if row["signal"] == "digital"),
        "vdf_actions_analog": sum(1 for row in mapping_rows if row["signal"] == "analog"),
        "vdf_actions_covered": len(covered_rows),
        "vdf_actions_uncovered": uncovered,
        "vdf_bindings_total": len(ps4_canonical),
        "vdf_bindings_mapped_to_ds4": bound_total,
        "vdf_bindings_without_ds4_mapping": [],
        "unbound_ds4_controls_are_not_vdf_actions": [
            entry["control_id"] for entry in UNBOUND_CONTROLS
        ],
        "unavailable_system_buttons": [
            entry["control_id"] for entry in UNAVAILABLE_SYSTEM_BUTTONS
        ],
        "checks": [
            {
                "id": "manifest_action_sets",
                "passed": set_names == EXPECTED_SETS,
                "detail": f"2 action sets: {', '.join(set_names)}",
            },
            {
                "id": "every_vdf_action_has_ds4_source",
                "passed": len(uncovered) == 0,
                "detail": f"{len(covered_rows)}/{total_actions} actions covered",
            },
            {
                "id": "every_ps4_binding_has_ds4_conversion",
                "passed": len(consumed_binding_keys) == len(expected_binding_keys) == bound_total,
                "detail": f"{bound_total}/{len(ps4_canonical)} canonical bindings mapped",
            },
            {
                "id": "all_controller_vdfs_logically_equal",
                "passed": all(c["logical_match_to_ps4"] for c in controller_comparison),
                "detail": f"{len(controller_comparison)} controller VDFs compared; extras tracked separately",
            },
            {
                "id": "ps4_activators_full_press_only",
                "passed": ps4_activator_bindings == EXPECTED_FULL_PRESS_ACTIVATOR_BINDINGS
                and len(ps4_canonical) - ps4_activator_bindings == 3,
                "detail": (
                    f"ps4_controller.vdf uses Full_Press activators only: {ps4_activator_bindings} "
                    f"Full_Press digital bindings + {len(ps4_canonical) - ps4_activator_bindings} "
                    f"analog joystick_move links = {len(ps4_canonical)} canonical bindings"
                ),
            },
            {
                "id": "all_logical_actions_are_valid_engine_actions",
                "passed": all(row["logical_action"] for row in mapping_rows),
                "detail": "logical names match src/input/actions.hpp (d07)",
            },
        ],
        "checklist": checklist,
        "actions": mapping_rows,
    }

    mapping = {
        "schema": SCHEMA,
        "task": "c07",
        "title": "DualShock 4 direct input mapping and OpenOrbis PS4 input implementation plan",
        "generated_by": "tools/input/ps4_mapping.py",
        "status": {
            "vdf_extraction": "verified against original cache by this generator",
            "ds4_mapping": "complete for all 21 VDF actions with bitmasks/API fields and citations",
            "openorbis_headers": "read from public OpenOrbis v0.5.4; constants cross-checked against d07 tests/headers",
            "hardware_and_sdk_compile": "NOT run in c07: no PS4 hardware and no OpenOrbis compile on this Windows host; see implementation.hardware_verification_required",
        },
        "evidence_labels": {
            "verified_local_vdf": "Parsed from C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Config\\SteamInput by tools/input/ps4_mapping.py",
            "verified_local_container_scan": "Observed by raw byte/string scan of original cache files; not a cooked-asset property decode",
            "verified_public": "Read from public OpenOrbis v0.5.4 headers/docs/samples cited by path:line and sha256",
            "clean_room_design": "Chosen by this port (deadzones, repeat, host keyboard/mouse defaults); not extracted from original game",
            "hypothesis_or_blocker": "Not yet proven on hardware/CI; listed explicitly",
        },
        "source": manifest_source,
        "action_sets": actions_by_set,
        "coverage": coverage,
        "ds4_controls": {
            "mapped_controls": mapped_physical,
            "unbound_controls": UNBOUND_CONTROLS,
            "unavailable_system_buttons": UNAVAILABLE_SYSTEM_BUTTONS,
            "note": "Mapped controls are exactly the 11 VDF sources referenced by ps4_controller.vdf. Unbound controls are exposed by OrbisPadData (or their VDF input names exist) but referenced by no shipped VDF; they are not assigned invented actions. Unavailable system buttons are not exposed by the public pad state at all.",
        },
        "input_processing": INPUT_PROCESSING,
        "hold_repeat": HOLD_REPEAT,
        "action_set_switching": ACTION_SET_SWITCHING,
        "keyboard_mouse_menu_translation": KEYBOARD_MOUSE_MENU,
        "engine_fallback_evidence": ENGINE_FALLBACK_EVIDENCE,
        "openorbis_implementation": {
            "repository": OPENORBIS_REPO,
            "release": OPENORBIS_RELEASE,
            "commit": OPENORBIS_COMMIT,
            "master_crosscheck_commit": OPENORBIS_MASTER_CROSSCHECK,
            "cited_files": OPENORBIS_FILES,
            **IMPLEMENTATION,
        },
        "confirmed_findings": [
            "VDF manifest has 2 action sets (GameControls, SearchControls) and 21 actions: 18 Button + 3 StickPadGyro; PS4 VDF binds all 21 through 25 canonical bindings.",
            "All 9 controller VDFs have logically identical canonical bindings (25); only Steam Deck and Steam Controller (2026) add right_trackpad click -> mouse_button LEFT.",
            "PS4 VDF uses four_buttons, dpad, joystick_move and switches modes only; no touchpad, gyro, accelerometer or trigger binding exists in it.",
            "GameControls left stick is a digital D-pad source (group 1, mode dpad, joystick source, requires_click=0); SearchControls left stick is analog Move (group 6, joystick_move); right stick is analog Camera / Search_Camera in both sets.",
            "OpenOrbis v0.5.4 include/orbis/_types/pad.h contains all DS4 button bitmasks at 0x0002..0x00100000; d07 Ps4PadLayout matches them exactly.",
            "Original containers contain native Enhanced Input fallback assets (21 IA_*, 6 IMC_*, DA_SteamInputMappings_Player, Data_InputConfig_Player, UINavEnhancedInputActions) and raw names such as Enter/Escape/Gamepad_FaceButton_Bottom/Gamepad_Special_Right/Mouse2D.",
        ],
        "hypotheses_and_blockers": [
            "No OpenOrbis compilation or PS4 hardware execution was possible in c07; adapter field names/signatures are verified only against public v0.5.4 headers and samples.",
            "button_escape -> OPTIONS is the standard Steam Input DS4 switch convention and matches d07's hook plus native Special_Right raw name, but has not been observed by pressing a physical controller under the port.",
            "Pad.md:108 says scePadReadState does not read analog data while OpenOrbis samples use it for analog state; verify on hardware and fall back to scePadRead(handle,&state,1) if needed.",
            "The original native keyboard/mouse binding table is not fully decoded; DefaultInput.ini is Oodle-compressed in the legacy pak and the IMC assets were only seen in raw name tables.",
            "d07 docs/input_ps4_hookup.md adapter sketch must be corrected from ScePadData/SCE_PAD_PORT_TYPE_STANDARD/data.l2/data.r2 to OrbisPadData/ORBIS_PAD_PORT_TYPE_STANDARD/state.analogButtons.l2/.r2 and <orbis/Pad.h> before CI compile.",
            "Deadzones (0.20/0.95), stick-as-dpad threshold (0.50), trigger deadzone (0.10) and repeat timing (12/4 frames) are clean-room defaults aligned with d07; hardware feel/tuning is still required.",
        ],
    }
    validate_mapping(mapping)
    return mapping


def validate_mapping(mapping: dict) -> None:
    """Independent structural validation of the built/serialized mapping object."""
    if mapping.get("schema") != SCHEMA:
        raise MappingError(f"unexpected schema {mapping.get('schema')!r}")
    action_sets = mapping.get("action_sets")
    if not isinstance(action_sets, list) or len(action_sets) != 2:
        raise MappingError("mapping must contain exactly 2 action sets")
    seen = []
    for action_set in action_sets:
        if not isinstance(action_set, dict):
            raise MappingError("action set entry is not an object")
        for action in action_set.get("actions", []):
            key = f"{action_set['name']}/{action['name']}"
            seen.append(key)
            if not action.get("covered"):
                raise MappingError(f"action {key} is not marked covered")
            bindings = action.get("bindings")
            if not isinstance(bindings, list) or not bindings:
                raise MappingError(f"action {key} has no bindings")
            for binding in bindings:
                if not isinstance(binding.get("ds4_control"), str) or not binding["ds4_control"]:
                    raise MappingError(f"action {key} binding lacks ds4_control")
                if binding.get("openorbis_constant") is None and not binding.get("openorbis_read"):
                    raise MappingError(f"action {key} binding lacks OpenOrbis read source")
            if action.get("signal") == "analog":
                if not any(b.get("vdf_binding_kind") == "stick_analog" for b in bindings):
                    raise MappingError(f"analog action {key} has no stick_analog binding")
            else:
                if not any(b.get("vdf_binding_kind") in ("button", "stick_digital") for b in bindings):
                    raise MappingError(f"digital action {key} has no button/stick_digital binding")
    coverage = mapping.get("coverage", {})
    if coverage.get("vdf_actions_total") != EXPECTED_ACTION_COUNT:
        raise MappingError(f"coverage total != {EXPECTED_ACTION_COUNT}")
    if coverage.get("vdf_actions_covered") != EXPECTED_ACTION_COUNT:
        raise MappingError("coverage count does not equal 21")
    if coverage.get("vdf_actions_uncovered"):
        raise MappingError(f"uncovered actions: {coverage['vdf_actions_uncovered']!r}")
    if sorted(row["set"] + "/" + row["action"] for row in coverage.get("actions", [])) != sorted(seen):
        raise MappingError("coverage.actions rows do not match action_sets actions")
    if len(coverage.get("checklist", [])) != EXPECTED_ACTION_COUNT + 1:
        raise MappingError("coverage checklist must list all 21 actions + summary")
    for item in coverage.get("checklist", []):
        if not item.startswith("[x] "):
            raise MappingError(f"coverage checklist item is not checked: {item!r}")
    for check in coverage.get("checks", []):
        if not check.get("passed"):
            raise MappingError(f"coverage check failed: {check.get('id')}")
    physical = mapping.get("ds4_controls", {}).get("mapped_controls", [])
    if len(physical) != 11:
        raise MappingError(f"expected 11 mapped physical controls, found {len(physical)}")
    for entry in physical:
        if entry["kind"] == "button":
            mask = entry.get("openorbis_mask_hex")
            if not isinstance(mask, str) or not mask.startswith("0x"):
                raise MappingError(f"button {entry['vdf_source']} lacks a hex bitmask")
    # Ensure all values are JSON-serializable (catches accidental sets/tuples).
    json.dumps(mapping, ensure_ascii=False)


def render_json(mapping: dict) -> str:
    return json.dumps(mapping, indent=2, ensure_ascii=False) + "\n"


def summary_text(mapping: dict) -> str:
    cov = mapping["coverage"]
    src = mapping["source"]
    lines = [
        f"schema: {mapping['schema']}",
        f"manifest: {src['manifest']['file']} bytes={src['manifest']['bytes']} sha256={src['manifest']['sha256']}",
        f"ps4 controller: {src['controller']['file']} title={src['controller']['title']} "
        f"bytes={src['controller']['bytes']} sha256={src['controller']['sha256']}",
        f"action sets: {cov['action_set_count']}",
    ]
    for s in mapping["action_sets"]:
        print_actions = ", ".join(a["name"] for a in s["actions"])
        lines.append(f"  {s['name']}: {s['action_count']} actions ({print_actions})")
    lines.extend(
        [
            f"actions covered: {cov['vdf_actions_covered']}/{cov['vdf_actions_total']} "
            f"(analog={cov['vdf_actions_analog']}, digital={cov['vdf_actions_digital']})",
            f"bindings mapped: {cov['vdf_bindings_mapped_to_ds4']}/{cov['vdf_bindings_total']}",
            f"controller VDFs compared: {src['vdf_equivalence']['controller_vdfs_checked']} "
            f"(all equal: {src['vdf_equivalence']['all_canonical_bindings_equal_to_ps4']})",
            f"mapped DS4 controls: {len(mapping['ds4_controls']['mapped_controls'])}; "
            f"unbound controls documented: {len(mapping['ds4_controls']['unbound_controls'])}; "
            f"unavailable system buttons documented: {len(mapping['ds4_controls'].get('unavailable_system_buttons', []))}",
            f"repeat defaults: delay={mapping['hold_repeat']['defaults']['repeat_delay_frames']} frames, "
            f"interval={mapping['hold_repeat']['defaults']['repeat_interval_frames']} frames",
            f"deadzones: inner={mapping['input_processing']['sticks']['inner_deadzone']} "
            f"outer={mapping['input_processing']['sticks']['outer_deadzone']} "
            f"dpad_threshold={mapping['input_processing']['left_stick_as_dpad']['threshold']}",
        ]
    )
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", default=None, help="original cache root (default: env DG_ORIGINAL_CACHE or C:\\dgps4-cache\\original)")
    parser.add_argument("--steaminput-dir", default=None, help="direct path to Config/SteamInput (overrides --cache)")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="output JSON path (default: analysis/input/ps4_mapping.json)")
    parser.add_argument("--check", action="store_true", help="verify the committed JSON is byte-identical to a fresh render; do not write")
    parser.add_argument("--summary", action="store_true", help="print a short mapping/coverage summary")
    args = parser.parse_args(argv)

    try:
        steaminput_dir = vdf.resolve_steaminput_dir(args.cache, args.steaminput_dir)
        mapping = build_mapping(steaminput_dir)
    except (MappingError, FileNotFoundError, vdf.VdfError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    text = render_json(mapping)
    out_path = Path(args.out)
    if args.check:
        if not out_path.is_file():
            print(f"ERROR: committed mapping not found: {out_path}", file=sys.stderr)
            return 1
        committed = out_path.read_bytes()
        fresh = text.encode("utf-8")
        if committed != fresh:
            print(
                f"ERROR: {out_path} is not up to date (committed {len(committed)} bytes, fresh {len(fresh)} bytes); "
                "rerun python tools/input/ps4_mapping.py",
                file=sys.stderr,
            )
            return 1
        print(f"OK ps4 mapping up to date: {out_path} ({len(fresh)} bytes, sha256={_sha256(fresh)})")
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fresh = text.encode("utf-8")
        out_path.write_bytes(fresh)
        print(f"Wrote {out_path} ({len(fresh)} bytes, sha256={_sha256(fresh)})")
    if args.summary:
        print(summary_text(mapping))
    return 0


if __name__ == "__main__":
    sys.exit(main())
