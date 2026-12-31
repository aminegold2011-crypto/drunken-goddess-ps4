#!/usr/bin/env python3
"""Deterministic evidence extractor/verifier for the p18 agent-8 runtime-content slice.

Reads only committed derived artifacts from the repository (extracted widget
layouts, the combined localization table, the save schema, p44 native UI
function analysis and the recovered UI flow summary) and emits
``analysis/ui/runtime/p18_agent8_content.json`` (schema
``dgps4.ui_runtime_content/1``).

It independently re-implements the embedded-widget expansion of the extracted
layout JSONs (depth <= 8) so the generated artifact proves that every row,
label, value, tab, button and grid path consumed by
``src/ui/flow/ui_runtime_content.{h,cpp}`` exists in the real layouts and that
the expanded node counts match the host tests (WB_Setting 44 -> 191,
WB_LanguageSelect 7 -> 9, WB_Setting_ChoiceButtonLang 5 -> 5).

It also records the read-only PE disassembly probe of the original shipping
executable that agent-8 ran against the cache copy on agent-32 (the original
exe is not available on every agent VM). The probe block is clearly marked and
is recorded evidence, not re-derived from repository artifacts.

Usage:
    python tools/ui/p18_agent8_content_extract.py
    python tools/ui/p18_agent8_content_extract.py --check
    python tools/ui/p18_agent8_content_extract.py --root C:/dgps4-a8/repo --out ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "dgps4.ui_runtime_content/1"
GENERATOR = "tools/ui/p18_agent8_content_extract.py"
DEFAULT_OUT = "analysis/ui/runtime/p18_agent8_content.json"

SETTING_LAYOUT_DIR = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Setting"
BOOT_LAYOUT_DIR = "analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot"
BUNDLE_PATH = "analysis/ui/runtime/ui_layouts_bundle.json"
LOCALIZATION_PATH = "data/localization/localization.json"
SAVE_SCHEMA_PATH = "analysis/gameplay/save_schema.json"
P44_UI_FUNCTIONS_PATH = "analysis/ui/inputs/p44/ui_functions.json"
RECOVERED_FLOW_PATH = "analysis/ui/recovered_ui_flow.json"

# Packages we expand as the top-level evidence screens.
SCREEN_ASSETS = ("WB_Setting", "WB_LanguageSelect", "WB_Setting_ChoiceButtonLang")

# Expected real layout counts (package layout JSON -> counts.widgets and our
# independent embedded expansion; the host tests assert the expanded counts).
EXPECTED_LAYOUTS = {
    "WB_Setting": {"own": 44, "expanded": 191, "texts": 27, "animations": 0, "exports": 94},
    "WB_LanguageSelect": {"own": 7, "expanded": 9, "texts": 1, "animations": 0, "exports": 16},
    "WB_Setting_ChoiceButtonLang": {"own": 5, "expanded": 5, "texts": 1, "animations": 0, "exports": 12},
    "WB_Setting_TabButton": {"own": 5, "expanded": 5, "texts": 2, "animations": 0, "exports": 14},
    "WB_Setting_OptionRow": {"own": 6, "expanded": 6, "texts": 3, "animations": 0, "exports": 14},
    "WB_Setting_VolumeRow": {"own": 11, "expanded": 11, "texts": 4, "animations": 0, "exports": 26},
    "WB_UINavButton_Text": {"own": 3, "expanded": 3, "texts": 2, "animations": 0, "exports": 11},
    "WB_Common_Frame": {"own": 6, "expanded": 6, "texts": 0, "animations": 2, "exports": 42},
    "WB_MainGame_DialogueText": {"own": 15, "expanded": 15, "texts": 3, "animations": 3, "exports": 70},
}

BASE_LEFT = "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicLeft/"
BASE_RIGHT = "Root/PanelOverlay/Content/UINavSwitcher/PageBasic/ColBasicRight/"
SOUND_LEFT = "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundLeft/"
SOUND_RIGHT = "Root/PanelOverlay/Content/UINavSwitcher/PageSound/ColSoundRight/"

TAB_PATHS = {
    0: ("TabBasic", "PageBasic"),
    1: ("TabSound", "PageSound"),
    2: ("TabLanguage", "PageLanguage"),
}

# Expected item table mirroring src/ui/flow/ui_runtime_content.cpp
# build_setting_specs(). Everything here is cross-checked against the real
# layout JSONs and localization table below.
ITEM_SPECS = [
    {
        "index": 0, "name": "Quality", "row_name": "Row_Quality", "column_path": BASE_LEFT,
        "label_key": "SYS_05BTN_SET_030", "row_kind": "option", "value_mode": "option_texts",
        "tab": 0, "item_property": None, "item_inference": "enum_default_zero",
    },
    {
        "index": 1, "name": "WindowMode", "row_name": "Row_WindowMode", "column_path": BASE_LEFT,
        "label_key": "SYS_05BTN_SET_031", "row_kind": "option", "value_mode": "option_texts",
        "tab": 0, "item_property": "EBCS_SettingItem::WindowMode",
    },
    {
        "index": 2, "name": "Resolution", "row_name": "Row_Resolution", "column_path": BASE_LEFT,
        "label_key": "SYS_05BTN_SET_032", "row_kind": "option", "value_mode": "resolution_texts",
        "tab": 0, "item_property": "EBCS_SettingItem::Resolution",
    },
    {
        "index": 3, "name": "FrameRate", "row_name": "Row_FrameRate", "column_path": BASE_LEFT,
        "label_key": "SYS_05BTN_SET_033", "row_kind": "option", "value_mode": "option_texts",
        "tab": 0, "item_property": "EBCS_SettingItem::FrameRate",
    },
    {
        "index": 4, "name": "TextSpeed", "row_name": "Row_TextSpeed", "column_path": BASE_LEFT,
        "label_key": "SYS_05BTN_SET_034", "row_kind": "option", "value_mode": "option_texts",
        "tab": 0, "item_property": "EBCS_SettingItem::TextSpeed",
    },
    {
        "index": 5, "name": "VolumeMaster", "row_name": "Row_VolumeMaster", "column_path": SOUND_LEFT,
        "label_key": "SYS_05BTN_SET_040", "row_kind": "volume", "value_mode": "numeric_plain",
        "tab": 1, "item_property": None, "item_inference": "volume_row_default",
        "range_source": "native_constant", "min": 0, "max": 100, "step": 1,
        "raw_range": {"min": 0, "max": 100, "step": 1},
    },
    {
        "index": 6, "name": "VolumeBGM", "row_name": "Row_VolumeBGM", "column_path": SOUND_LEFT,
        "label_key": "SYS_05BTN_SET_041", "row_kind": "volume", "value_mode": "numeric_plain",
        "tab": 1, "item_property": "EBCS_SettingItem::VolumeBGM",
        "range_source": "native_constant", "min": 0, "max": 100, "step": 1,
        "raw_range": {"min": 0, "max": 100, "step": 1},
    },
    {
        "index": 7, "name": "VolumeSE", "row_name": "Row_VolumeSE", "column_path": SOUND_RIGHT,
        "label_key": "SYS_05BTN_SET_042", "row_kind": "volume", "value_mode": "numeric_plain",
        "tab": 1, "item_property": "EBCS_SettingItem::VolumeSE",
        "range_source": "native_constant", "min": 0, "max": 100, "step": 1,
        "raw_range": {"min": 0, "max": 100, "step": 1},
    },
    {
        "index": 8, "name": "VolumeVoice", "row_name": "Row_VolumeVoice", "column_path": SOUND_RIGHT,
        "label_key": "SYS_05BTN_SET_043", "row_kind": "volume", "value_mode": "numeric_plain",
        "tab": 1, "item_property": "EBCS_SettingItem::VolumeVoice",
        "range_source": "native_constant", "min": 0, "max": 100, "step": 1,
        "raw_range": {"min": 0, "max": 100, "step": 1},
    },
    {
        "index": 9, "name": "Language", "row_name": None, "column_path": None,
        "label_key": None, "row_kind": "none", "value_mode": "language_texts",
        "tab": 2, "item_property": None, "item_inference": "no_row_page_language",
    },
    {
        "index": 10, "name": "LookSensitivity", "row_name": "Row_LookSensitivity", "column_path": BASE_RIGHT,
        "label_key": "SYS_05BTN_SET_035", "row_kind": "volume", "value_mode": "numeric_plain",
        "tab": 0, "item_property": "EBCS_SettingItem::LookSensitivity",
        "range_source": "native_constant", "min": 10, "max": 100, "step": 10,
        "raw_range": {"min": 10, "max": 100, "step": 10},
        "extracted_row_range": {"MinValue": 10, "MaxValue": None, "Interval": 10},
    },
    {
        "index": 11, "name": "LookInvert", "row_name": "Row_LookInvert", "column_path": BASE_RIGHT,
        "label_key": "SYS_05BTN_SET_036", "row_kind": "option", "value_mode": "option_texts",
        "tab": 0, "item_property": "EBCS_SettingItem::LookInvert",
    },
    {
        "index": 12, "name": "KeyboardLayout", "row_name": "Row_KeyboardLayout", "column_path": BASE_RIGHT,
        "label_key": "SYS_05BTN_SET_070", "row_kind": "option", "value_mode": "keyboard_layouts",
        "tab": 0, "item_property": "EBCS_SettingItem::KeyboardLayout",
    },
    {
        "index": 13, "name": "SpecialScreenEffect", "row_name": "Row_SpecialScreenEffect",
        "column_path": BASE_LEFT, "label_key": "SYS_05BTN_SET_ADD_000", "row_kind": "option",
        "value_mode": "option_texts", "tab": 0, "item_property": "EBCS_SettingItem::SpecialScreenEffect",
    },
    {
        "index": 14, "name": "SearchFieldOfView", "row_name": "Row_SearchFieldOfView",
        "column_path": BASE_RIGHT, "label_key": "SYS_05BTN_SET_ADD_010", "row_kind": "volume",
        "value_mode": "numeric_plain", "tab": 0,
        "item_property": "EBCS_SettingItem::SearchFieldOfView",
        "range_source": "extracted_row_default", "min": 70, "max": 110, "step": None,
        "raw_range": {"min": 70, "max": 110, "step": None},
        "extracted_row_range": {"MinValue": 70, "MaxValue": 110, "Interval": None},
    },
    {
        "index": 15, "name": "SearchMoveSpeed", "row_name": "Row_SearchMoveSpeed",
        "column_path": BASE_RIGHT, "label_key": "SYS_05BTN_SET_ADD_020", "row_kind": "volume",
        "value_mode": "numeric_percent", "tab": 0,
        "item_property": "EBCS_SettingItem::SearchMoveSpeed",
        "range_source": "extracted_row_default", "min": 50, "max": 130, "step": 10,
        "raw_range": {"min": 50, "max": 130, "step": 10},
        "extracted_row_range": {"MinValue": 50, "MaxValue": 130, "Interval": 10},
    },
]

# Sort order of OptionRow vs VolumeRow paths is checked via layout-derived rows.
OPTION_VALUE_REL = "/NavButton/HBox/ValueText"
OPTION_LABEL_REL = "/NavButton/HBox/NavText"
VOLUME_VALUE_REL = "/Overlay_Root/HBox/NavText"
VOLUME_LABEL_REL = "/Overlay_Root/HBox/Label"
VOLUME_SLIDER_REL = "/Overlay_Root/HBox/Slider"

TAB_LABEL_KEYS = ["SYS_05BTN_SET_010", "SYS_05BTN_SET_011", "SYS_05BTN_SET_012"]
TAB_DESCRIPTION_KEYS = ["SYS_05BTN_SET_020", "SYS_05BTN_SET_021", "SYS_05BTN_SET_022"]

# Static option key orders (GetOptionTexts, see exe probe below).
STATIC_OPTION_KEY_ORDERS = {
    1: ["SYS_05BTN_SET_078", "SYS_05BTN_SET_079", "SYS_05BTN_SET_080"],
    3: ["SYS_05BTN_SET_081", "SYS_05BTN_SET_082", "SYS_05BTN_SET_083"],
    4: ["SYS_05BTN_SET_084", "SYS_05BTN_SET_085", "SYS_05BTN_SET_086", "SYS_05BTN_SET_087"],
    11: ["SYS_05BTN_SET_038", "SYS_05BTN_SET_037"],
    13: ["SYS_05BTN_SET_038", "SYS_05BTN_SET_037"],
}
QUALITY_THREE_KEYS = ["SYS_05BTN_SET_075", "SYS_05BTN_SET_076", "SYS_05BTN_SET_077"]
KEYBOARD_FALLBACK_KEYS = [
    "SYS_05BTN_SET_071", "SYS_05BTN_SET_072", "SYS_05BTN_SET_073", None, "SYS_05BTN_SET_074"
]
KEYBOARD_FALLBACK_LITERAL = "ZQSD"
KEYBOARD_ENUM_ORDER = ["QWERTY", "COLEMAK", "DVORAK", "ZQSD", "AZERTY"]

# Expected English strings for the keys the module semantics rely on.
EXPECTED_EN = {
    "SYS_05BTN_SET_000": "SETTINGS",
    "SYS_05BTN_SET_010": "General Settings",
    "SYS_05BTN_SET_011": "Sound Settings",
    "SYS_05BTN_SET_012": "Language Settings",
    "SYS_05BTN_SET_020": "Change general settings.",
    "SYS_05BTN_SET_021": "Change sound settings.",
    "SYS_05BTN_SET_022": "Change language settings.",
    "SYS_05BTN_SET_030": "Graphics Quality",
    "SYS_05BTN_SET_031": "Display Settings",
    "SYS_05BTN_SET_032": "Resolution",
    "SYS_05BTN_SET_033": "Frame Rate",
    "SYS_05BTN_SET_034": "Text Speed",
    "SYS_05BTN_SET_035": "Camera Sensitivity",
    "SYS_05BTN_SET_036": "Invert Camera",
    "SYS_05BTN_SET_037": "On",
    "SYS_05BTN_SET_038": "Off",
    "SYS_05BTN_SET_040": "Master Volume",
    "SYS_05BTN_SET_041": "Music",
    "SYS_05BTN_SET_042": "Sound Effects",
    "SYS_05BTN_SET_043": "Voice",
    "SYS_05BTN_SET_050": "Default",
    "SYS_05BTN_SET_051": "Confirm",
    "SYS_05BTN_SET_052": "Back",
    "SYS_05BTN_SET_070": "Keyboard",
    "SYS_05BTN_SET_071": "QWERTY",
    "SYS_05BTN_SET_072": "COLEMAK",
    "SYS_05BTN_SET_073": "DVORAK",
    "SYS_05BTN_SET_074": "AZERTY",
    "SYS_05BTN_SET_075": "LOW",
    "SYS_05BTN_SET_076": "MEDIUM",
    "SYS_05BTN_SET_077": "HIGH",
    "SYS_05BTN_SET_078": "WINDOWED",
    "SYS_05BTN_SET_079": "FULLSCREEN",
    "SYS_05BTN_SET_080": "BORDERLESS",
    "SYS_05BTN_SET_081": "30FPS",
    "SYS_05BTN_SET_082": "60FPS",
    "SYS_05BTN_SET_083": "V-Sync",
    "SYS_05BTN_SET_084": "Slow",
    "SYS_05BTN_SET_085": "Normal",
    "SYS_05BTN_SET_086": "Fast",
    "SYS_05BTN_SET_087": "MAX",
    "SYS_05BTN_SET_ADD_000": "Special Effects",
    "SYS_05BTN_SET_ADD_010": "Exploration FOV",
    "SYS_05BTN_SET_ADD_020": "Movement Speed",
}

# Recorded read-only probe of the original shipping executable (see docs).
# Every string and jump-table target below was read from the exe on agent-32.
EXE_PROBE = {
    "recorded_by": "agent-8",
    "provenance": (
        "Read-only PE slice of the original shipping exe from agent-32's "
        "C:/dgps4-cache/original cache, linear-disassembled with "
        "C:/mingw64/bin/objdump.exe -D -b binary -m i386:x86-64 "
        "--adjust-vma=0x144e951e0; string literals decoded as UTF-16LE. "
        "This block is recorded evidence and is not re-derived from repo artifacts."
    ),
    "binary": {
        "relative_cache_path": (
            "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
            "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
        ),
        "size_bytes": 151393064,
        "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        "image_base": "0x140000000",
    },
    "slice": {
        "va": "0x144e951e0", "size": "0x3040",
        "functions_disassembled": [
            "0x144e951e0..0x144e96a70 (BCS_ViewModel_Setting methods)",
            "0x144e96ce0..0x144e96e20 (range helper)",
            "0x144e96f30..0x144e970e0 (GetValueText)",
            "0x144e96a70..0x144e96bf0 (GetScreenResolutionOptions)",
            "0x144e960a0..0x144e96141 (GetFramerateOptions)",
            "0x144e96e20..0x144e96f29 (GetTextSpeedOptions)",
            "0x144e970e0..0x144e971c3 (GetWindowModeOptions)",
        ],
        "literal_slices": [
            "0x147940860+0x100 (window mode, resolution, framerate, %d×%d literals)",
            "0x146f11ef8+0x30 (FULLSCREEN)",
            "0x147159dd8+0x30 (Slow)",
            "0x146927410+0x30 (Normal)",
            "0x1469266c8+0x30 (Fast)",
            "0x1469a7960+0x30 (MAX)",
        ],
    },
    "GetOptionTexts": {
        "va": "0x144e96200",
        "disassembled_range": ["0x144e96200", "0x144e96a70"],
        "next_function_va": "0x144e96a70",
        "jump_table_va": "0x144e96a38",
        "jump_table_entries": 14,
        "p44_analyzed_size": 1696,
        "p44_analyzed_size_note": (
            "p44 records analyzed_size 1696 (0x6a0); the probe observed branch "
            "code and the 14-entry relative jump table through 0x144e96a68, "
            "with the next function starting at 0x144e96a70."
        ),
        "jump_targets": {
            "0": "0x144e9626e", "1": "0x144e96384", "2": "0x144e96470",
            "3": "0x144e96524", "4": "0x144e96610", "5": "0x144e96a01",
            "6": "0x144e96a01", "7": "0x144e96a01", "8": "0x144e96a01",
            "9": "0x144e9677f", "10": "0x144e96a01", "11": "0x144e967f7",
            "12": "0x144e968da", "13": "0x144e967f7",
        },
        "items_above_13": "cmp $0xd,%r8b; ja -> return empty array at 0x144e96a19",
        "literals": {
            "0x14793cb30": "DA_LocalizeTextData_UI",
            "0x147940958": "%d\u00d7%d",
            "0x147940968": "SYS_05BTN_SET_075",
            "0x147940990": "SYS_05BTN_SET_076",
            "0x1479409b8": "SYS_05BTN_SET_077",
            "0x1479409e0": "LEVEL %d",
            "0x1479409f8": "SYS_05BTN_SET_078",
            "0x147940a20": "SYS_05BTN_SET_079",
            "0x147940a48": "SYS_05BTN_SET_080",
            "0x147940a70": "SYS_05BTN_SET_081",
            "0x147940a98": "SYS_05BTN_SET_082",
            "0x147940ac0": "SYS_05BTN_SET_083",
            "0x147940ae8": "SYS_05BTN_SET_084",
            "0x147940b10": "SYS_05BTN_SET_085",
            "0x147940b38": "SYS_05BTN_SET_086",
            "0x147940b60": "SYS_05BTN_SET_087",
            "0x147940b88": "SYS_05BTN_SET_038",
            "0x147940bb0": "SYS_05BTN_SET_037",
        },
        "quality_key_table_0x14874f7a0": [
            {"key": "SYS_05BTN_SET_075", "string_va": "0x147940968"},
            {"key": "SYS_05BTN_SET_076", "string_va": "0x147940990"},
            {"key": "SYS_05BTN_SET_077", "string_va": "0x1479409b8"},
        ],
        "item_branches": {
            "0": {
                "kind": "quality",
                "count_field": "source_object+0x40 (source_object from 0x144db6930)",
                "count_le_zero": "empty array",
                "count_eq_3": "key table 0x14874f7a0 -> 075, 076, 077",
                "otherwise": "format literal 'LEVEL %d' with 1..count",
            },
            "1": {"kind": "keys", "keys": ["SYS_05BTN_SET_078", "SYS_05BTN_SET_079", "SYS_05BTN_SET_080"]},
            "2": {
                "kind": "runtime_resolution_pairs",
                "format": "%d\u00d7%d (U+00D7)",
                "array_bases": ["this+0x110", "this+0x120"],
                "selector": "this+0xd0 == 2 selects this+0x120, else this+0x110",
                "element": "8-byte pair of int32 (width, height) formatted as width\u00d7height",
            },
            "3": {"kind": "keys", "keys": ["SYS_05BTN_SET_081", "SYS_05BTN_SET_082", "SYS_05BTN_SET_083"]},
            "4": {"kind": "keys", "keys": ["SYS_05BTN_SET_084", "SYS_05BTN_SET_085", "SYS_05BTN_SET_086", "SYS_05BTN_SET_087"]},
            "5": {"kind": "default_empty"},
            "6": {"kind": "default_empty"},
            "7": {"kind": "default_empty"},
            "8": {"kind": "default_empty"},
            "9": {
                "kind": "runtime_language_list",
                "source": "source_object+0x208 pointer, +0x210 count, 0x30-byte entries",
            },
            "10": {"kind": "default_empty"},
            "11": {"kind": "keys", "keys": ["SYS_05BTN_SET_038", "SYS_05BTN_SET_037"]},
            "12": {
                "kind": "runtime_keyboard_layout_list",
                "source": "source_object+0x128 pointer, +0x130 count, 0x58-byte entries",
                "entry_rule": "entry+0x20 > 1 -> localize key via DA_LocalizeTextData_UI, else raw text",
            },
            "13": {"kind": "keys", "keys": ["SYS_05BTN_SET_038", "SYS_05BTN_SET_037"]},
        },
    },
    "range_helper_0x144e96ce0": {
        "va": "0x144e96ce0",
        "end_va": "0x144e96e20",
        "signature_observed": "item in cl, out_min in rdx, out_max in r8, out_step in r9, returns bool in al",
        "callers_in_p44": [
            "BCS_ViewModel_Setting::GetValueText (0x144e96f30)",
            "BCS_ViewModel_Setting::SetSelectedIndex (0x144e97dd0)",
            "BCS_ViewModel_Setting::StepSelectedIndex (0x144e98050)",
        ],
        "outputs": {
            "items_5_to_8": {"returns": True, "min": 0, "max": 100, "step": 1},
            "item_10": {"returns": True, "min": 10, "max": 100, "step": 10},
            "item_14": {
                "returns": True,
                "source": "source_object+0x100 (min), +0x104 (max), +0x108 (step)",
                "formula": "step=max(1,step); max=min+max(1,(max-min)/step)*step",
            },
            "item_15": {
                "returns": True,
                "source": "source_object+0x114 (min), +0x118 (max), +0x11c (step)",
                "formula": "step=max(1,step); max=min+max(1,(max-min)/step)*step",
            },
            "other_items": {"returns": False},
        },
    },
    "GetValueText": {
        "va": "0x144e96f30",
        "end_va": "0x144e970e0",
        "signature_observed": "rcx=this, rdx=out FString*, r8b=item index",
        "format_literals": {"0x14793f808": "%d%%"},
        "numeric_branch": {
            "item_15": "formats literal '%d%%' with GetSelectedIndex(15)",
            "other_numeric_items_5_8_10_14": (
                "calls 0x1411f1e40 with the selected integer and a zeroed context "
                "then copies the resulting FString; helper role is not symbol-resolved "
                "(decimal number text, assumed FText::AsNumber-like)"
            ),
        },
        "discrete_branch": (
            "GetOptionTexts(item) then GetSelectedIndex(item); copies options[index] "
            "when in [0,Num), otherwise calls 0x1411ffe80 (empty text)"
        ),
    },
    "option_list_functions": {
        "note": (
            "Each Get*Options method builds a local TArray<FString> from a fixed "
            "number of UTF-16LE string literals and copies it into the return value. "
            "The counts below are the array-length immediates in the probe "
            "disassembly; literal addresses and decoded text (UTF-16LE) come from "
            "small PE slices of the same exe."
        ),
        "GetWindowModeOptions": {
            "va": "0x144e970e0", "size": 227, "count": 3,
            "entries": [
                {"va": "0x147940868", "text": "WINDOWED"},
                {"va": "0x147940880", "text": "BORDERLESS"},
                {"va": "0x146f11ef8", "text": "FULLSCREEN"},
            ],
        },
        "GetScreenResolutionOptions": {
            "va": "0x144e96a70", "size": 379, "count": 7,
            "entries": [
                {"va": "0x147940898", "text": "854x480"},
                {"va": "0x1479408a8", "text": "1024x576"},
                {"va": "0x1479408c0", "text": "1280x720"},
                {"va": "0x1479408d8", "text": "1600x900"},
                {"va": "0x1479408f0", "text": "1920x1080"},
                {"va": "0x147940908", "text": "2560x1440"},
                {"va": "0x147940920", "text": "3840x2160"},
            ],
        },
        "GetFramerateOptions": {
            "va": "0x144e960a0", "size": 161, "count": 2,
            "entries": [
                {"va": "0x147940938", "text": "30FPS"},
                {"va": "0x147940948", "text": "60FPS"},
            ],
        },
        "GetTextSpeedOptions": {
            "va": "0x144e96e20", "size": 265, "count": 4,
            "entries": [
                {"va": "0x147159dd8", "text": "Slow"},
                {"va": "0x146927410", "text": "Normal"},
                {"va": "0x1469266c8", "text": "Fast"},
                {"va": "0x1469a7960", "text": "MAX"},
            ],
        },
        "GetCurrentScreenResolution": {
            "va": "0x144e95f20", "size": 118,
            "p44_strings": ["%dx%d", "UNKNOWN"],
            "note": (
                "GetCurrentScreenResolution formats with lowercase ASCII x; "
                "GetOptionTexts(2) formats with U+00D7 (0x147940958)."
            ),
        },
    },
}

# Detailed unresolved / conflict notes emitted with the artifact.
CONFLICTS_AND_UNRESOLVED = [
    {
        "id": "window_mode_order_conflict",
        "status": "conflict_documented",
        "detail": (
            "GetOptionTexts(1) (UI-facing, 0x144e96200) loads SYS_05BTN_SET_078, "
            "079, 080 = WINDOWED, FULLSCREEN, BORDERLESS (verified by exe probe), "
            "while GetWindowModeOptions (0x144e970e0) literal order is WINDOWED, "
            "BORDERLESS, FULLSCREEN. ui_runtime_content follows GetOptionTexts "
            "for the OptionRow value text and keeps selected index 2 = BORDERLESS. "
            "The resolution pair selector at this+0xd0 == 2 is mapped to the same "
            "selected WindowMode index; +0xd0 identity is inferred from "
            "GetSelectedIndex field offsets."
        ),
    },
    {
        "id": "row_volume_master_item_omitted",
        "status": "inferred_high_confidence",
        "detail": (
            "Row_VolumeMaster in WB_Setting.json has no Item property; it is a "
            "WB_Setting_VolumeRow_C row with LabelText SYS_05BTN_SET_040 (Master "
            "Volume). ui_runtime_content treats it as EBCS_SettingItem::VolumeMaster "
            "(5). The serialized layout does not carry the default explicitly."
        ),
    },
    {
        "id": "row_quality_item_omitted",
        "status": "inferred",
        "detail": (
            "Row_Quality has no Item property; treated as EBCS_SettingItem::Quality "
            "(0), the first enum member, matching the Quality count branch in "
            "GetOptionTexts(0)."
        ),
    },
    {
        "id": "quality_level_count_runtime",
        "status": "runtime_dependent",
        "detail": (
            "GetOptionTexts(0) reads the level count from source_object+0x40. "
            "SettingsContentState defaults quality_level_count to 3, matching "
            "the only quality localization keys (075/076/077 LOW/MEDIUM/HIGH); "
            "other positive counts format LEVEL 1..N and <=0 yields no options."
        ),
    },
    {
        "id": "resolution_pair_lists_runtime",
        "status": "runtime_dependent",
        "detail": (
            "GetOptionTexts(2) formats %d\u00d7%d pairs from runtime arrays at "
            "this+0x110 / this+0x120; pairs are caller-supplied in "
            "SettingsContentState. The separate GetScreenResolutionOptions "
            "(0x144e96a70, 379 bytes) builds a 7-entry literal list with ASCII x: "
            "854x480, 1024x576, 1280x720, 1600x900, 1920x1080, 2560x1440, 3840x2160 "
            "(literals 0x147940898..0x147940920, confirmed by probe). "
            "GetCurrentScreenResolution (0x144e95f20) uses ASCII '%dx%d' too, "
            "whereas the GetOptionTexts(2) format literal 0x147940958 is U+00D7 "
            "multiplication sign. analysis/ui/recovered_ui_flow.json lists "
            "3200x1800 instead of 1024x576; p44 strings and the probe agree on "
            "1024x576."
        ),
    },
    {
        "id": "keyboard_layout_list_runtime",
        "status": "partially_verified",
        "detail": (
            "GetOptionTexts(12) reads a 0x58-byte-entry list from "
            "source_object+0x128. The layout enum order QWERTY, COLEMAK, DVORAK, "
            "ZQSD, AZERTY and keys 071..074 are confirmed in save_schema; ZQSD "
            "has no distinct localization key, so the fallback uses the literal "
            "ZQSD at index 3 and key 074 (AZERTY) at index 4. Callers can "
            "override keyboard_layout_options at runtime."
        ),
    },
    {
        "id": "search_fov_step_runtime",
        "status": "runtime_dependent",
        "detail": (
            "Row_SearchFieldOfView has MinValue 70 and MaxValue 110 but no "
            "Interval property. The native range helper reads min/max/step from "
            "source_object+0x100/+0x104/+0x108; ui_runtime_content carries a "
            "caller default step of 1 (not extracted from the game). "
            "Row_SearchMoveSpeed carries MinValue 50, MaxValue 130, Interval 10 "
            "(helper reads +0x114/+0x118/+0x11c)."
        ),
    },
    {
        "id": "numeric_text_helper_role",
        "status": "unresolved_symbol",
        "detail": (
            "For numeric items other than 15 GetValueText calls helper 0x1411f1e40 "
            "with the selected integer (likely localized number formatting). "
            "The module renders invariant decimal digits; all supported ranges "
            "(0..130) and the 15 supported locales use ASCII decimal digits."
        ),
    },
    {
        "id": "language_list_runtime",
        "status": "verified_inventory_runtime_order",
        "detail": (
            "GetOptionTexts(9) builds option texts from source_object+0x208 "
            "(0x30-byte entries). ui_runtime_content uses the 15 "
            "DefaultGame.ini supported_languages order paired with "
            "SYS_05BTN_LNG_000..140; each LNG value is identical across all 15 "
            "localization locales."
        ),
    },
    {
        "id": "text_speed_option_count",
        "status": "confirmed_consistent",
        "detail": (
            "GetOptionTexts(4) exposes 4 keys (084 Slow, 085 Normal, 086 Fast, "
            "087 MAX), matching EBCS_TextSpeedType Slow/Normal/Fast/Maximum. "
            "Direct disassembly of GetTextSpeedOptions (0x144e96e20, 265 bytes) "
            "shows it builds a 4-entry array (length immediate 4) with literals "
            "Slow (0x147159dd8), Normal (0x146927410), Fast (0x1469266c8), MAX "
            "(0x1469a7960). p44's auto summary strings listed only 3 entries and "
            "recovered_ui_flow lists only 3; the probe corrects both."
        ),
    },
    {
        "id": "frame_rate_option_count",
        "status": "conflict_documented",
        "detail": (
            "GetOptionTexts(3) exposes 3 keys (081 30FPS, 082 60FPS, 083 V-Sync), "
            "while GetFramerateOptions (0x144e960a0, 161 bytes) builds a 2-entry "
            "array (length immediate 2) with literals 30FPS (0x147940938) and "
            "60FPS (0x147940948), confirmed by probe; p44 strings agree with the "
            "2-entry list. ui_runtime_content follows GetOptionTexts for the "
            "value row."
        ),
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rel_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.cache: dict[str, object] = {}
        self.input_hashes: dict[str, dict[str, object]] = {}

    def read_bytes(self, rel: str) -> bytes:
        path = self.root / rel
        data = path.read_bytes()
        self.input_hashes[rel] = {"bytes": len(data), "sha256": sha256_bytes(data)}
        return data

    def read_json(self, rel: str):
        if rel not in self.cache:
            self.cache[rel] = json.loads(self.read_bytes(rel).decode("utf-8"))
        return self.cache[rel]


def normalize_locale(code: str) -> str:
    out = code.replace("_", "-").lower()
    if out == "es-es":
        return "es"
    return out


def normalized_entry_texts(entry: dict) -> dict[str, str]:
    """Localization entry with locale keys normalised like LocalizationStore."""
    return {normalize_locale(k): v for k, v in entry.items() if isinstance(v, str)}


def localize_entry(entry: dict, locale: str) -> str:
    """Mirror LocalizationStore::resolve: locale text, else en, else empty."""
    texts = normalized_entry_texts(entry)
    lang = normalize_locale(locale)
    if lang in texts:
        return texts[lang]
    return texts.get("en", "")


def build_expander(repo: Repo, bundle: dict):
    packages = bundle["packages"]
    class_to_asset = {pkg["class"]: name for name, pkg in packages.items()}
    expand_cache: dict[str, dict] = {}
    layout_cache: dict[str, dict] = {}
    used_layout_files: set[str] = set()

    def layout_rel(asset: str) -> str:
        file_field = packages[asset]["file"]
        if not file_field.endswith(".uasset"):
            raise ValueError(f"unexpected layout file path for {asset}: {file_field}")
        return f"analysis/ui/layouts/widgets/{file_field[:-len('.uasset')]}.json"

    def get_layout(asset: str) -> dict:
        rel = layout_rel(asset)
        used_layout_files.add(rel)
        if rel not in layout_cache:
            layout_cache[rel] = repo.read_json(rel)
        return layout_cache[rel]

    def expand(asset: str) -> dict[str, str]:
        if asset in expand_cache:
            return expand_cache[asset]
        result: dict[str, str] = {}

        def rec(current_asset: str, prefix: str, depth: int, stack: tuple[str, ...]):
            if depth > 8:
                raise ValueError(f"embedded widget expansion exceeded depth 8: {stack + (current_asset,)}")
            if current_asset in stack:
                raise ValueError(f"embedded widget cycle: {stack + (current_asset,)}")
            layout = get_layout(current_asset)
            widgets = layout["widgets"]
            root_path = widgets[0]["path"]
            root_name = widgets[0]["name"]
            if root_path != root_name:
                raise ValueError(f"{current_asset}: root widget path {root_path} != name {root_name}")
            child_entries = []
            for widget in widgets:
                rel = widget["path"]
                if rel == root_path:
                    full = prefix if prefix else root_name
                else:
                    if depth == 0 and not rel.startswith(root_path + "/"):
                        raise ValueError(f"{current_asset}: widget {rel} not under root {root_path}")
                    tail = rel[len(root_path) + 1:]
                    base = prefix if prefix else root_name
                    full = base + "/" + tail
                if full in result:
                    if full == prefix and rel == root_path:
                        pass
                    else:
                        raise ValueError(f"{current_asset}: duplicate expanded path {full}")
                else:
                    result[full] = widget["class"]
                cls = widget["class"]
                embedded_asset = class_to_asset.get(cls)
                if embedded_asset and embedded_asset != current_asset:
                    if rel == root_path and not prefix:
                        child_entries.append((embedded_asset, full, depth + 1))
                    elif rel != root_path:
                        child_entries.append((embedded_asset, full, depth + 1))
            for embedded_asset, full, next_depth in child_entries:
                child_map = expand_embedded(embedded_asset, full, next_depth, stack + (current_asset,))
                for child_path, child_class in child_map.items():
                    result[child_path] = child_class

        def expand_embedded(asset_name: str, prefix: str, depth: int, stack: tuple[str, ...]) -> dict[str, str]:
            # Expand a child widget layout under an existing placeholder path.
            # The embedded root maps onto the placeholder itself (not overwritten).
            if depth > 8:
                raise ValueError(f"embedded widget expansion exceeded depth 8: {stack + (asset_name,)}")
            if asset_name in stack:
                raise ValueError(f"embedded widget cycle: {stack + (asset_name,)}")
            layout = get_layout(asset_name)
            widgets = layout["widgets"]
            root_path = widgets[0]["path"]
            if root_path != widgets[0]["name"]:
                raise ValueError(f"{asset_name}: root widget path mismatch")
            out: dict[str, str] = {}
            nested = []
            for widget in widgets:
                rel = widget["path"]
                if rel == root_path:
                    continue
                tail = rel[len(root_path) + 1:]
                full = prefix + "/" + tail
                if full in out:
                    raise ValueError(f"{asset_name}: duplicate expanded path {full}")
                out[full] = widget["class"]
                embedded_asset = class_to_asset.get(widget["class"])
                if embedded_asset and embedded_asset != asset_name:
                    nested.append((embedded_asset, full, depth + 1))
            for embedded_asset, full, next_depth in nested:
                sub = expand_embedded(embedded_asset, full, next_depth, stack + (asset_name,))
                for sub_path, sub_class in sub.items():
                    if sub_path in out:
                        raise ValueError(f"{asset_name}: duplicate nested path {sub_path}")
                    out[sub_path] = sub_class
            return out

        rec(asset, "", 0, ())
        expand_cache[asset] = result
        return result

    return get_layout, expand, used_layout_files, layout_rel


def build_document(root: Path):
    repo = Repo(root)
    bundle = repo.read_json(BUNDLE_PATH)
    localization = repo.read_json(LOCALIZATION_PATH)
    save_schema = repo.read_json(SAVE_SCHEMA_PATH)
    p44 = repo.read_json(P44_UI_FUNCTIONS_PATH)
    recovered_flow = repo.read_json(RECOVERED_FLOW_PATH)

    get_layout, expand, used_layout_files, layout_rel = build_expander(repo, bundle)

    checks: list[dict[str, object]] = []

    def check(name: str, ok: bool, detail: str = "") -> bool:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    # ---- localization helpers ----
    entries = localization["entries"]
    loc_languages = list(localization["languages"])
    loc_default = localization["default_language"]

    def loc_entry(table: str, key: str):
        return entries.get(f"{table}.{key}")

    def resolve(table: str, key: str, locale: str) -> str:
        entry = loc_entry(table, key)
        if not isinstance(entry, dict):
            return ""
        return localize_entry(entry, locale)

    check("localization.default_language_is_en", loc_default == "en", str(loc_default))
    check("localization.has_15_languages", len(loc_languages) == 15, ",".join(loc_languages))

    # ---- layout expansion counts ----
    layout_facts = {}
    expanded_maps: dict[str, dict[str, str]] = {}
    for asset, expected in EXPECTED_LAYOUTS.items():
        layout = get_layout(asset)
        expanded = expand(asset)
        expanded_maps[asset] = expanded
        own = len(layout["widgets"])
        counts = layout.get("counts", {})
        layout_facts[asset] = {
            "layout_file": layout_rel(asset),
            "class": bundle["packages"][asset]["class"],
            "own_widgets": own,
            "expanded_nodes": len(expanded),
            "texts": len(layout.get("texts", [])),
            "animations": len(layout.get("animations", [])),
            "reported_counts": counts,
            "root_widget": layout["root_widget"],
        }
        check(f"layout.{asset}.own_widgets", own == expected["own"], f"{own} vs {expected['own']}")
        check(f"layout.{asset}.expanded_nodes", len(expanded) == expected["expanded"],
              f"{len(expanded)} vs {expected['expanded']}")
        check(f"layout.{asset}.texts", len(layout.get("texts", [])) == expected["texts"],
              f"{len(layout.get('texts', []))} vs {expected['texts']}")
        check(f"layout.{asset}.animations", len(layout.get("animations", [])) == expected["animations"],
              f"{len(layout.get('animations', []))} vs {expected['animations']}")
        check(f"layout.{asset}.counts_widgets", counts.get("widgets") == own,
              f"{counts.get('widgets')} vs {own}")
        check(f"layout.{asset}.counts_exports", counts.get("exports") == expected["exports"],
              f"{counts.get('exports')} vs {expected['exports']}")

    setting_layout = get_layout("WB_Setting")
    setting_widgets = {w["path"]: w for w in setting_layout["widgets"]}
    setting_expanded = expanded_maps["WB_Setting"]
    language_select_layout = get_layout("WB_LanguageSelect")
    language_select_widgets = {w["path"]: w for w in language_select_layout["widgets"]}
    language_select_expanded = expanded_maps["WB_LanguageSelect"]
    choice_layout = get_layout("WB_Setting_ChoiceButtonLang")
    choice_widgets = {w["path"]: w for w in choice_layout["widgets"]}
    choice_expanded = expanded_maps["WB_Setting_ChoiceButtonLang"]

    # Embedded instances inside WB_Setting / WB_LanguageSelect for the artifact.
    class_to_asset = {pkg["class"]: name for name, pkg in bundle["packages"].items()}

    def embedded_instances(layout: dict) -> list[dict]:
        out = []
        for widget in layout["widgets"]:
            cls = widget["class"]
            asset = class_to_asset.get(cls)
            if asset:
                sub = expand(asset)
                out.append({
                    "widget_path": widget["path"],
                    "class": cls,
                    "layout_asset": asset,
                    "added_nodes": len(sub) - 1,
                })
        return out

    layout_facts["WB_Setting"]["embedded_instances"] = embedded_instances(setting_layout)
    layout_facts["WB_LanguageSelect"]["embedded_instances"] = embedded_instances(language_select_layout)
    added = sum(item["added_nodes"] for item in layout_facts["WB_Setting"]["embedded_instances"])
    check("layout.WB_Setting.embedded_added_nodes",
          layout_facts["WB_Setting"]["own_widgets"] + added == 191,
          f"44 + {added} = {layout_facts['WB_Setting']['own_widgets'] + added}")

    # ---- expanded targets ----
    targets: list[dict] = []

    def require_expanded(scope: str, expanded: dict, path: str, role: str, expected_class: str | None = None):
        actual = expanded.get(path)
        found = actual is not None
        if expected_class is not None:
            ok = actual == expected_class
        else:
            ok = found
        targets.append({
            "scope": scope, "path": path, "role": role,
            "expected_class": expected_class, "actual_class": actual, "found": ok,
        })
        check(f"target.{scope}.{role}", ok,
              f"{path}: actual={actual!r} expected={expected_class!r}")
        return actual

    # ---- global settings targets ----
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/Content/UINavSwitcher", "switcher", "WidgetSwitcher")
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/Content/HeaderOverlay/DescriptionText", "description", "TextBlock")
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/WB_Common_Frame/HeadingRoot/HeadingTextBlock", "heading", "TextBlock")
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/Content/FooterOverlay/DecideButton/NavButton/NavText",
                     "decide_text", "TextBlock")
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/Content/FooterOverlay/BackButton/NavButton/NavText",
                     "back_text", "TextBlock")
    require_expanded("WB_Setting", setting_expanded,
                     "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage/SizeBox_0/LanguageButtonPanel",
                     "language_panel", "UniformGridPanel")

    # ---- tabs ----
    tabs = []
    tab_descriptions = setting_layout["widget_blueprint"]["defaults"]["TabDescriptions"]
    check("tabs.description_count", len(tab_descriptions) == 3, str(len(tab_descriptions)))
    nav_panel = setting_expanded.get("Root/PanelOverlay/Content/UINavSectionsPanel")
    check("tabs.section_panel_class", nav_panel == "HorizontalBox", str(nav_panel))
    for index in range(3):
        tab_name, page_name = TAB_PATHS[index]
        tab_path = f"Root/PanelOverlay/Content/UINavSectionsPanel/{tab_name}"
        widget = setting_widgets.get(tab_path)
        label_key = None
        if widget is not None:
            label_key = widget.get("properties", {}).get("LabelText", {}).get("key")
        desc_entry = tab_descriptions[index] if index < len(tab_descriptions) else {}
        desc_key = desc_entry.get("key") if isinstance(desc_entry, dict) else None
        check(f"tabs.{tab_name}.widget_class",
              widget is not None and widget["class"] == "WB_Setting_TabButton_C",
              str(widget["class"] if widget else None))
        check(f"tabs.{tab_name}.label_key", label_key == TAB_LABEL_KEYS[index],
              f"{label_key} vs {TAB_LABEL_KEYS[index]}")
        check(f"tabs.{tab_name}.description_key", desc_key == TAB_DESCRIPTION_KEYS[index],
              f"{desc_key} vs {TAB_DESCRIPTION_KEYS[index]}")
        label_path = tab_path + "/Overlay_Root/Label"
        selected_path = tab_path + "/Overlay_Root/SelectedImage"
        require_expanded("WB_Setting", setting_expanded, tab_path, f"tab.{tab_name}.root",
                         "WB_Setting_TabButton_C")
        require_expanded("WB_Setting", setting_expanded, label_path, f"tab.{tab_name}.label", "TextBlock")
        require_expanded("WB_Setting", setting_expanded, selected_path, f"tab.{tab_name}.selected_image", "Image")
        require_expanded("WB_Setting", setting_expanded, tab_path + "/Overlay_Root/SectionButton",
                         f"tab.{tab_name}.section_button", "Button")
        page_path = f"Root/PanelOverlay/Content/UINavSwitcher/{page_name}"
        require_expanded("WB_Setting", setting_expanded, page_path, f"page.{page_name}", None)
        tabs.append({
            "index": index,
            "name": tab_name,
            "page": page_name,
            "page_path": page_path,
            "tab_path": tab_path,
            "label_key": label_key,
            "label_en": resolve("SYS_05BTN_SET", label_key, "en") if label_key else "",
            "description_key": desc_key,
            "description_en": resolve("SYS_05BTN_SET", desc_key, "en") if desc_key else "",
            "label_path": label_path,
            "selected_image_path": selected_path,
            "description_path": "Root/PanelOverlay/Content/HeaderOverlay/DescriptionText",
        })
        check(f"tabs.{tab_name}.label_en",
              bool(label_key) and resolve("SYS_05BTN_SET", label_key, "en") == EXPECTED_EN.get(label_key),
              f"{label_key} -> {resolve('SYS_05BTN_SET', label_key, 'en') if label_key else ''}")
        check(f"tabs.{tab_name}.description_en",
              bool(desc_key) and resolve("SYS_05BTN_SET", desc_key, "en") == EXPECTED_EN.get(desc_key),
              f"{desc_key} -> {resolve('SYS_05BTN_SET', desc_key, 'en') if desc_key else ''}")

    # switcher pages 0..2
    switcher_widget = setting_widgets.get("Root/PanelOverlay/Content/UINavSwitcher")
    switcher_children = switcher_widget.get("children", []) if switcher_widget else []
    check("switcher.has_three_pages", len(switcher_children) == 3, str(switcher_children))
    check("switcher.page_order",
          switcher_children == [
              "Root/PanelOverlay/Content/UINavSwitcher/PageBasic",
              "Root/PanelOverlay/Content/UINavSwitcher/PageSound",
              "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage",
          ],
          str(switcher_children))

    # ---- rows and items ----
    row_re = re.compile(
        r"^Root/PanelOverlay/Content/UINavSwitcher/(PageBasic|PageSound|PageLanguage)/(Col\w+)/(Row_\w+)$"
    )
    layout_rows: dict[str, dict] = {}
    for widget in setting_layout["widgets"]:
        if widget["class"] not in ("WB_Setting_OptionRow_C", "WB_Setting_VolumeRow_C"):
            continue
        m = row_re.match(widget["path"])
        if not m:
            check(f"row.path_pattern.{widget['path']}", False)
            continue
        page, column, row_name = m.group(1), m.group(2), m.group(3)
        layout_rows[row_name] = {
            "widget": widget,
            "page": page,
            "column": column,
            "row_path": widget["path"],
            "row_class": widget["class"],
        }
    check("rows.count_15", len(layout_rows) == 15, str(len(layout_rows)))
    option_rows = [r for r in layout_rows.values() if r["row_class"] == "WB_Setting_OptionRow_C"]
    volume_rows = [r for r in layout_rows.values() if r["row_class"] == "WB_Setting_VolumeRow_C"]
    check("rows.option_rows_8", len(option_rows) == 8, str(len(option_rows)))
    check("rows.volume_rows_7", len(volume_rows) == 7, str(len(volume_rows)))

    enum_items = save_schema["game_user_settings_schema"]["enums"]["EBCS_SettingItem"]
    enum_names = [m["name"].split("::")[-1] for m in enum_items["members_in_offset_order"]]
    check("enum.setting_item_count_16", len(enum_names) == 16, ",".join(enum_names))
    check("enum.setting_item_order",
          enum_names == [s["name"] for s in ITEM_SPECS],
          ",".join(enum_names))

    items_out = []
    used_set_keys: set[str] = set()
    for spec in ITEM_SPECS:
        index = spec["index"]
        item_out = {
            "index": index,
            "name": spec["name"],
            "enum_name": enum_names[index] if index < len(enum_names) else None,
            "row_kind": spec["row_kind"],
            "value_mode": spec["value_mode"],
            "tab": spec["tab"],
        }
        if spec["row_kind"] == "none":
            check(f"item.{index}.no_row",
                  all(r["widget"]["path"].rsplit("/", 1)[1] != spec["row_name"] or spec["row_name"] is None
                      for r in layout_rows.values()) and spec["row_name"] is None)
            items_out.append(item_out)
            continue

        row_info = layout_rows.get(spec["row_name"])
        check(f"item.{index}.row_exists", row_info is not None, str(spec["row_name"]))
        if row_info is None:
            items_out.append(item_out)
            continue
        widget = row_info["widget"]
        props = widget.get("properties", {})
        expected_class = "WB_Setting_OptionRow_C" if spec["row_kind"] == "option" else "WB_Setting_VolumeRow_C"
        expected_path = spec["column_path"] + spec["row_name"]
        check(f"item.{index}.row_path", row_info["row_path"] == expected_path,
              f"{row_info['row_path']} vs {expected_path}")
        check(f"item.{index}.row_class", row_info["row_class"] == expected_class,
              f"{row_info['row_class']} vs {expected_class}")
        page_expected = TAB_PATHS[spec["tab"]][1]
        check(f"item.{index}.row_page", row_info["page"] == page_expected,
              f"{row_info['page']} vs {page_expected}")

        label_prop = "ComponentText" if spec["row_kind"] == "option" else "LabelText"
        label_obj = props.get(label_prop)
        label_key = label_obj.get("key") if isinstance(label_obj, dict) else None
        check(f"item.{index}.label_key", label_key == spec["label_key"],
              f"{label_key} vs {spec['label_key']}")
        if label_key:
            used_set_keys.add(label_key)
            label_en = resolve("SYS_05BTN_SET", label_key, "en")
            check(f"item.{index}.label_en",
                  label_en == EXPECTED_EN.get(label_key),
                  f"{label_key} -> {label_en!r} vs {EXPECTED_EN.get(label_key)!r}")
        else:
            label_en = ""

        item_prop = props.get("Item")
        if spec["item_property"] is not None:
            check(f"item.{index}.item_property", item_prop == spec["item_property"],
                  f"{item_prop} vs {spec['item_property']}")
        else:
            check(f"item.{index}.item_property_omitted", item_prop is None, str(item_prop))

        if spec["row_kind"] == "option":
            label_path = row_info["row_path"] + OPTION_LABEL_REL
            value_path = row_info["row_path"] + OPTION_VALUE_REL
            slider_path = None
            require_expanded("WB_Setting", setting_expanded, label_path,
                             f"row.{spec['row_name']}.label", "BCS_FitTextBlock")
            require_expanded("WB_Setting", setting_expanded, value_path,
                             f"row.{spec['row_name']}.value", "TextBlock")
            check(f"item.{index}.optionrow_child_count", len(widget.get("children", [])) == 0)
        else:
            label_path = row_info["row_path"] + VOLUME_LABEL_REL
            value_path = row_info["row_path"] + VOLUME_VALUE_REL
            slider_path = row_info["row_path"] + VOLUME_SLIDER_REL
            require_expanded("WB_Setting", setting_expanded, label_path,
                             f"row.{spec['row_name']}.label", "BCS_FitTextBlock")
            require_expanded("WB_Setting", setting_expanded, value_path,
                             f"row.{spec['row_name']}.value", "TextBlock")
            require_expanded("WB_Setting", setting_expanded, slider_path,
                             f"row.{spec['row_name']}.slider", "Slider")

        extracted_range = None
        if any(k in props for k in ("MinValue", "MaxValue", "Interval")):
            extracted_range = {
                "MinValue": props.get("MinValue"),
                "MaxValue": props.get("MaxValue"),
                "Interval": props.get("Interval"),
            }
            expected_range = spec.get("extracted_row_range")
            check(f"item.{index}.extracted_range", extracted_range == expected_range,
                  f"{extracted_range} vs {expected_range}")

        item_out.update({
            "row_name": spec["row_name"],
            "row_path": row_info["row_path"],
            "row_class": row_info["row_class"],
            "row_page": row_info["page"],
            "row_column": row_info["column"],
            "item_property": item_prop,
            "item_inference": spec.get("item_inference"),
            "label_property": label_prop,
            "label_key": label_key,
            "label_en": label_en,
            "label_path": label_path,
            "value_path": value_path,
            "slider_path": slider_path,
            "extracted_row_range": extracted_range,
        })
        if "range_source" in spec:
            item_out["range"] = {
                "source": spec["range_source"],
                "min": spec["min"],
                "max": spec["max"],
                "step": spec["step"],
            }
        items_out.append(item_out)

    # ---- option table semantics ----
    def key_entry(key: str):
        used_set_keys.add(key)
        entry = loc_entry("SYS_05BTN_SET", key)
        check(f"localization.set_key.{key}", isinstance(entry, dict), key)
        en = resolve("SYS_05BTN_SET", key, "en")
        expected = EXPECTED_EN.get(key)
        if expected is not None:
            check(f"localization.set_en.{key}", en == expected, f"{en!r} vs {expected!r}")
        return {"key": key, "en": en}

    for item_out in items_out:
        index = item_out["index"]
        if item_out["row_kind"] == "none":
            continue
        if index == 0:
            item_out["options"] = {
                "kind": "quality",
                "count_source": "runtime source_object+0x40; state.quality_level_count default 3",
                "three_keys": [key_entry(k) for k in QUALITY_THREE_KEYS],
                "fallback_format": "LEVEL %d",
                "fallback_values": "1..count when count != 3 and count > 0",
            }
        elif index in STATIC_OPTION_KEY_ORDERS:
            item_out["options"] = {
                "kind": "static_keys",
                "entries": [key_entry(k) for k in STATIC_OPTION_KEY_ORDERS[index]],
            }
        elif index == 2:
            item_out["options"] = {
                "kind": "runtime_resolution_pairs",
                "format": "%d\u00d7%d",
                "multiplication_sign_codepoint": "U+00D7",
                "pair_arrays": ["this+0x110", "this+0x120"],
                "selector": "this+0xd0 == 2 selects this+0x120, else this+0x110",
                "elements": "int32 width/height pairs supplied by the caller",
            }
        elif index == 9:
            item_out["options"] = {
                "kind": "languages",
                "display_table": "SYS_05BTN_LNG",
                "display_keys": ["SYS_05BTN_LNG_%03d" % (i * 10) for i in range(15)],
                "runtime_source": "source_object+0x208 (0x30-byte entries)",
            }
        elif index == 12:
            fallback = []
            for key in KEYBOARD_FALLBACK_KEYS:
                if key is None:
                    fallback.append({"key": None, "literal": KEYBOARD_FALLBACK_LITERAL})
                else:
                    entry = key_entry(key)
                    entry["literal"] = None
                    fallback.append(entry)
            item_out["options"] = {
                "kind": "keyboard_layouts",
                "enum_order": KEYBOARD_ENUM_ORDER,
                "runtime_source": "source_object+0x128 (0x58-byte entries)",
                "fallback_entries": fallback,
                "fallback_note": (
                    "ZQSD has no distinct localization key; the fallback uses the literal "
                    "ZQSD between DVORAK (073) and AZERTY (074)."
                ),
            }
        elif index in (5, 6, 7, 8, 10, 14, 15):
            item_out["options"] = {"kind": "none", "note": "GetOptionTexts returns empty; numeric value text"}
        else:
            item_out["options"] = {"kind": "none"}

    # verify keyboard layout enum order in save_schema
    kb = save_schema["game_user_settings_schema"]["enums"].get("keyboard_layouts")
    check("keyboard_layouts.present", isinstance(kb, dict))
    if isinstance(kb, dict):
        kb_names = [m["name"] for m in kb["members_in_offset_order"]]
        check("keyboard_layouts.enum_order", kb_names == KEYBOARD_ENUM_ORDER,
              f"{kb_names} vs {KEYBOARD_ENUM_ORDER}")

    # ---- languages ----
    default_schema = save_schema["developer_defaults_schema"]
    supported = default_schema["supported_languages"]
    check("languages.supported_count_15", len(supported) == 15, str(len(supported)))
    loc_lang_norm = {normalize_locale(x) for x in loc_languages}
    languages_out = []
    for i, lang in enumerate(supported):
        display_key = lang["display_key"]
        check(f"languages.{i}.display_key", display_key == "SYS_05BTN_LNG_%03d" % (i * 10), display_key)
        entry = loc_entry("SYS_05BTN_LNG", display_key)
        check(f"languages.{i}.entry", isinstance(entry, dict), display_key)
        if not isinstance(entry, dict):
            continue
        en_name = entry.get("en", "")
        identical = len(set(entry.values())) == 1 and len(entry) == 15
        check(f"languages.{i}.all_locales_identical", identical,
              f"{len(entry)} locales, {len(set(entry.values()))} distinct")
        normalized = normalize_locale(lang["culture_name"])
        check(f"languages.{i}.normalized_locale_present", normalized in loc_lang_norm, normalized)
        key_suffix = display_key.rsplit("_", 1)[-1]
        languages_out.append({
            "index": i,
            "culture_name": lang["culture_name"],
            "localization_code": normalized,
            "steam_language": lang["steam_language"],
            "display_table": lang["display_table"],
            "display_key": display_key,
            "display_name": en_name,
            "display_name_same_in_all_15_locales": identical,
            "config_line": lang["config_line"],
            "child_name": "Lang_" + key_suffix,
            "settings_button_path": (
                "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage/SizeBox_0/"
                "LanguageButtonPanel/Lang_" + key_suffix
            ),
            "language_select_button_path": (
                "Root/Content/LanguageSizeBox/LanguageButtonBox/Lang_" + key_suffix
            ),
        })
    check("languages.count_15", len(languages_out) == 15, str(len(languages_out)))

    # ---- choice button layout / language grids ----
    defaults = setting_layout["widget_blueprint"]["defaults"]
    check("defaults.language_button_class",
          defaults.get("LanguageButtonClass", {}).get("name") == "WB_Setting_ChoiceButtonLang_C",
          str(defaults.get("LanguageButtonClass")))
    check("defaults.option_list_class",
          defaults.get("OptionListClass", {}).get("name") == "WB_Setting_OptionList_C",
          str(defaults.get("OptionListClass")))
    check("defaults.confirm_dialog_class",
          defaults.get("ConfirmDialogClass", {}).get("name") == "WB_Setting_Confirm_C",
          str(defaults.get("ConfirmDialogClass")))
    ls_defaults = language_select_layout["widget_blueprint"]["defaults"]
    check("defaults.language_select_button_class",
          ls_defaults.get("LanguageButtonClass", {}).get("name") == "WB_Setting_ChoiceButtonLang_C",
          str(ls_defaults.get("LanguageButtonClass")))

    # language select targets
    require_expanded("WB_LanguageSelect", language_select_expanded,
                     "Root/Content/LanguageSizeBox/LanguageButtonBox", "language_button_box",
                     "UniformGridPanel")
    require_expanded("WB_LanguageSelect", language_select_expanded,
                     "Root/Content/DecideButton/NavButton/NavText", "decide_text", "TextBlock")
    ls_decide_widget = language_select_widgets.get("Root/Content/DecideButton")
    ls_decide_key = None
    if ls_decide_widget:
        ls_decide_key = ls_decide_widget.get("properties", {}).get("ComponentText", {}).get("key")
    check("language_select.decide_key", ls_decide_key == "SYS_05BTN_SET_051", str(ls_decide_key))
    check("language_select.decide_en",
          resolve("SYS_05BTN_SET", "SYS_05BTN_SET_051", "en") == "Confirm",
          resolve("SYS_05BTN_SET", "SYS_05BTN_SET_051", "en"))
    used_set_keys.add("SYS_05BTN_SET_051")

    # choice button children, via relative suffix paths used after expansion
    choice_root = choice_layout["widgets"][0]
    check("choice_button.root", choice_root["path"] == "SizeBox_Root" and choice_root["class"] == "SizeBox",
          f"{choice_root['path']} {choice_root['class']}")
    root_props = choice_root.get("properties", {})
    for name, expected_value in (
        ("WidthOverride", 300.0), ("HeightOverride", 56.0), ("MinDesiredWidth", 300.0),
        ("bOverride_HeightOverride", True), ("bOverride_MinDesiredWidth", True),
    ):
        check(f"choice_button.root.{name}", root_props.get(name) == expected_value,
              f"{root_props.get(name)!r} vs {expected_value!r}")
    selected_image = choice_widgets.get("SizeBox_Root/Overlay_Root/SelectedImage")
    check("choice_button.selected_image_present", selected_image is not None)
    if selected_image:
        check("choice_button.selected_image_collapsed",
              selected_image.get("visibility") == "ESlateVisibility::Collapsed",
              str(selected_image.get("visibility")))
        brush_tex = (selected_image.get("properties", {}).get("Brush", {})
                     .get("ResourceObject", {}).get("name"))
        check("choice_button.selected_image_brush", brush_tex == "Base_Button_Hovered_", str(brush_tex))
    require_expanded("WB_Setting_ChoiceButtonLang", choice_expanded,
                     "SizeBox_Root/Overlay_Root/SelectedImage", "relative.selected_image", "Image")
    require_expanded("WB_Setting_ChoiceButtonLang", choice_expanded,
                     "SizeBox_Root/Overlay_Root/NavButton/NavText", "relative.nav_text", "TextBlock")
    # appending N choice buttons adds 5 nodes each (root + 4 children)
    check("choice_button.added_nodes_per_button",
          len(choice_expanded) == 5,
          f"{len(choice_expanded)} nodes per appended button")
    check("expected_node_count.settings",
          191 + 15 * len(choice_expanded) == 266,
          f"191 + 15*{len(choice_expanded)}")
    check("expected_node_count.language_select",
          9 + 15 * len(choice_expanded) == 84,
          f"9 + 15*{len(choice_expanded)}")

    # grid geometry facts
    def grid_facts(scope: str, expanded: dict, panel_path: str, parent_size_path: str) -> dict:
        panel_widget = None
        for w in (setting_layout["widgets"] if scope == "WB_Setting" else language_select_layout["widgets"]):
            if w["path"] == panel_path:
                panel_widget = w
                break
        check(f"grid.{scope}.panel_widget", panel_widget is not None, panel_path)
        padding = panel_widget.get("properties", {}).get("SlotPadding", {}) if panel_widget else {}
        padding_uniform = (
            padding.get("Left") == 10.0 and padding.get("Top") == 10.0
            and padding.get("Right") == 10.0 and padding.get("Bottom") == 10.0
        )
        check(f"grid.{scope}.slot_padding_10", padding_uniform, json.dumps(padding))
        parent_widget = None
        for w in (setting_layout["widgets"] if scope == "WB_Setting" else language_select_layout["widgets"]):
            if w["path"] == parent_size_path:
                parent_widget = w
                break
        check(f"grid.{scope}.parent_sizebox", parent_widget is not None, parent_size_path)
        parent_props = parent_widget.get("properties", {}) if parent_widget else {}
        check(f"grid.{scope}.parent_width_1500", parent_props.get("WidthOverride") == 1500.0,
              str(parent_props.get("WidthOverride")))
        check(f"grid.{scope}.parent_height_350", parent_props.get("HeightOverride") == 350.0,
              str(parent_props.get("HeightOverride")))
        panel_children = panel_widget.get("children", []) if panel_widget else []
        check(f"grid.{scope}.layout_children_empty", panel_children == [], str(panel_children))
        return {
            "panel_path": panel_path,
            "panel_class": panel_widget["class"] if panel_widget else None,
            "parent_path": parent_size_path,
            "parent_size_override": {
                "width": parent_props.get("WidthOverride"),
                "height": parent_props.get("HeightOverride"),
            },
            "slot_padding": padding,
            "layout_child_count": len(panel_children),
            "appended_button_count": 15,
            "grid_columns": 4,
            "grid_rows": 4,
            "row_occupancy": [4, 4, 4, 3],
            "cell_formula": "cell_w = panel_w / 4, cell_h = panel_h / 4",
            "button_rect_formula": (
                "x = panel.x + (i % 4) * cell_w + 10, y = panel.y + (i / 4) * cell_h + 10, "
                "w = cell_w - 20, h = cell_h - 20 (verified by test_ui_runtime_content.cpp)"
            ),
        }

    grid_geometry = {
        "WB_Setting.LanguageButtonPanel": grid_facts(
            "WB_Setting", setting_expanded,
            "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage/SizeBox_0/LanguageButtonPanel",
            "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage/SizeBox_0",
        ),
        "WB_LanguageSelect.LanguageButtonBox": grid_facts(
            "WB_LanguageSelect", language_select_expanded,
            "Root/Content/LanguageSizeBox/LanguageButtonBox",
            "Root/Content/LanguageSizeBox",
        ),
        "WB_Setting.ChoiceButtonLang": {
            "root": "SizeBox_Root",
            "root_width_override": root_props.get("WidthOverride"),
            "root_height_override": root_props.get("HeightOverride"),
            "root_min_desired_width": root_props.get("MinDesiredWidth"),
            "selected_image_default_visibility": (
                selected_image.get("visibility") if selected_image else None
            ),
            "selected_image_brush_texture": (
                selected_image.get("properties", {}).get("Brush", {})
                .get("ResourceObject", {}).get("name") if selected_image else None
            ),
            "relative_nav_text_path": "Overlay_Root/NavButton/NavText",
            "relative_selected_image_path": "Overlay_Root/SelectedImage",
            "appended_named_child_prefix": "Lang_",
        },
        "WB_Setting.ContentSlotPadding": (
            setting_widgets.get("Root/PanelOverlay/Content", {}).get("slot", {}).get("padding")
        ),
    }

    # ---- settings text defaults ----
    settings_global_keys = {
        "heading_key": "SYS_05BTN_SET_000",
        "decide_key": "SYS_05BTN_SET_051",
        "back_key": "SYS_05BTN_SET_052",
        "default_button_key": "SYS_05BTN_SET_050",
    }
    for role, key in settings_global_keys.items():
        used_set_keys.add(key)
        check(f"settings_global.{role}.en",
              resolve("SYS_05BTN_SET", key, "en") == EXPECTED_EN.get(key),
              f"{key} -> {resolve('SYS_05BTN_SET', key, 'en')!r}")

    setting_default_texts = {
        "description_default_key": "SYS_05BTN_SET_020",
    }
    # verify widget properties that carry the global keys
    heading_widget = setting_widgets.get("Root/PanelOverlay/WB_Common_Frame")
    heading_key_prop = None
    if heading_widget:
        heading_key_prop = heading_widget.get("properties", {}).get("HeadingText", {}).get("key")
    check("settings_global.heading_widget_key", heading_key_prop == "SYS_05BTN_SET_000", str(heading_key_prop))
    decide_widget = setting_widgets.get("Root/PanelOverlay/Content/FooterOverlay/DecideButton")
    decide_key_prop = None
    if decide_widget:
        decide_key_prop = decide_widget.get("properties", {}).get("ComponentText", {}).get("key")
    check("settings_global.decide_widget_key", decide_key_prop == "SYS_05BTN_SET_051", str(decide_key_prop))
    back_widget = setting_widgets.get("Root/PanelOverlay/Content/FooterOverlay/BackButton")
    back_key_prop = None
    if back_widget:
        back_key_prop = back_widget.get("properties", {}).get("ComponentText", {}).get("key")
    check("settings_global.back_widget_key", back_key_prop == "SYS_05BTN_SET_052", str(back_key_prop))

    # ---- localization coverage ----
    set_entries = {k.split(".", 1)[1] for k in entries if k.startswith("SYS_05BTN_SET.")}
    lng_entries = {k.split(".", 1)[1] for k in entries if k.startswith("SYS_05BTN_LNG.")}
    check("localization.set_entry_count_47", len(set_entries) == 47, str(len(set_entries)))
    check("localization.lng_entry_count_15", len(lng_entries) == 15, str(len(lng_entries)))
    check("localization.every_used_set_key_present", used_set_keys <= set_entries,
          ",".join(sorted(used_set_keys - set_entries)))
    coverage = {"supported_locales": len(loc_languages), "used_set_keys": len(used_set_keys),
                "used_lng_keys": 15}
    for locale in sorted({normalize_locale(x) for x in loc_languages}):
        missing_labels = []
        for key in sorted(used_set_keys):
            if not resolve("SYS_05BTN_SET", key, locale):
                missing_labels.append(key)
        for i in range(15):
            key = "SYS_05BTN_LNG_%03d" % (i * 10)
            if not resolve("SYS_05BTN_LNG", key, locale):
                missing_labels.append(key)
        check(f"localization.locale.{locale}.all_keys_resolve", not missing_labels,
              ",".join(missing_labels))
    # Direct (non-fallback) coverage counters for transparency. Entry locale
    # keys are normalised exactly like LocalizationStore::load_combined_file
    # (so "pt-BR"/"zh-Hans"/"zh-Hant" match the lower-cased lookup codes).
    direct_locales = {normalize_locale(x) for x in loc_languages}
    direct_set = {key: 0 for key in used_set_keys}
    direct_lng = {f"SYS_05BTN_LNG_{i * 10:03d}": 0 for i in range(15)}
    for locale in direct_locales:
        for key in used_set_keys:
            entry = loc_entry("SYS_05BTN_SET", key) or {}
            if locale in normalized_entry_texts(entry):
                direct_set[key] += 1
        for key in direct_lng:
            entry = loc_entry("SYS_05BTN_LNG", key) or {}
            if locale in normalized_entry_texts(entry):
                direct_lng[key] += 1
    fallback_keys = sorted(k for k, v in direct_set.items() if v < len(direct_locales))
    fallback_lng = sorted(k for k, v in direct_lng.items() if v < len(direct_locales))
    coverage["used_set_keys_direct_in_all_15_locales"] = sum(
        1 for k, v in direct_set.items() if v == len(direct_locales)
    )
    coverage["used_set_keys_with_locale_fallback"] = fallback_keys
    coverage["used_lng_keys_direct_in_all_15_locales"] = sum(
        1 for k, v in direct_lng.items() if v == len(direct_locales)
    )
    coverage["used_lng_keys_with_locale_fallback"] = fallback_lng
    check("localization.all_used_set_keys_direct_in_all_locales", not fallback_keys,
          ",".join(fallback_keys))
    check("localization.all_used_lng_keys_direct_in_all_locales", not fallback_lng,
          ",".join(fallback_lng))
    en_mismatches = [
        key for key, expected in EXPECTED_EN.items() if resolve("SYS_05BTN_SET", key, "en") != expected
    ]
    check("localization.expected_en_strings", not en_mismatches, ",".join(en_mismatches))

    # ---- native function evidence ----
    def compact_functions(class_name: str):
        cls = p44.get("classes", {}).get(class_name)
        if not cls:
            check(f"p44.class.{class_name}", False, "missing")
            return []
        funcs = []
        for fn in cls.get("functions", []):
            summary = fn.get("summary", {})
            funcs.append({
                "name": fn.get("name"),
                "analyzed_va": fn.get("analyzed_va"),
                "analyzed_size": fn.get("analyzed_size"),
                "curated_disassembly": fn.get("curated_disassembly"),
                "instruction_count": summary.get("instruction_count"),
                "direct_call_targets": summary.get("direct_call_targets", []),
                "named_calls": summary.get("named_calls", []),
                "strings": summary.get("strings", []),
                "immediate_stores": summary.get("immediate_stores", []),
                "field_offsets": summary.get("field_offsets", []),
            })
        return funcs

    vm_funcs = compact_functions("BCS_ViewModel_Setting")
    vm_by_name = {f["name"]: f for f in vm_funcs}
    check("p44.viewmodel_setting_26_functions", len(vm_funcs) == 26, str(len(vm_funcs)))
    check("p44.GetOptionTexts_present",
          vm_by_name.get("GetOptionTexts", {}).get("analyzed_va") == "0x144e96200")
    check("p44.GetValueText_present",
          vm_by_name.get("GetValueText", {}).get("analyzed_va") == "0x144e96f30")
    check("p44.GetValueText_calls_helper",
          "0x144e96ce0" in vm_by_name.get("GetValueText", {}).get("direct_call_targets", []))
    check("p44.SetSelectedIndex_calls_helper",
          "0x144e96ce0" in vm_by_name.get("SetSelectedIndex", {}).get("direct_call_targets", []))
    check("p44.StepSelectedIndex_calls_helper",
          "0x144e96ce0" in vm_by_name.get("StepSelectedIndex", {}).get("direct_call_targets", []))
    check("p44.GetOptionTexts_quality_keys",
          all(k in (vm_by_name.get("GetOptionTexts", {}).get("strings", []))
              for k in ("SYS_05BTN_SET_078", "SYS_05BTN_SET_079", "SYS_05BTN_SET_080")))
    # p44's curated string list has an encoding artifact for the multiplication
    # sign: U+00D7 (UTF-8 C3 97) was decoded as CP437-ish "├ù", so the recorded
    # string is "%d├ù%d". The direct exe probe at 0x147940958 decoded "%d×%d".
    p44_get_option_strings = vm_by_name.get("GetOptionTexts", {}).get("strings", [])
    resolution_fmt_in_p44 = any(
        s.startswith("%d") and s.endswith("%d") and len(s) == 6
        for s in p44_get_option_strings
    )
    check("p44.GetOptionTexts_resolution_format", resolution_fmt_in_p44,
          "p44 strings encode U+00D7 as '├ù' (CP437 artifact): "
          + repr([s for s in p44_get_option_strings if s.startswith("%d") and s.endswith("%d")]))
    check("p44.GetValueText_percent_format",
          "%d%%" in vm_by_name.get("GetValueText", {}).get("strings", []))
    check("p44.GetScreenResolutionOptions_7_entries",
          vm_by_name.get("GetScreenResolutionOptions", {}).get("strings")
          == ["854x480", "1024x576", "1280x720", "1600x900", "1920x1080", "2560x1440",
              "3840x2160"],
          repr(vm_by_name.get("GetScreenResolutionOptions", {}).get("strings")))
    check("p44.GetWindowModeOptions_order",
          vm_by_name.get("GetWindowModeOptions", {}).get("strings")
          == ["WINDOWED", "BORDERLESS", "FULLSCREEN"],
          repr(vm_by_name.get("GetWindowModeOptions", {}).get("strings")))
    check("p44.GetFramerateOptions_order",
          vm_by_name.get("GetFramerateOptions", {}).get("strings") == ["30FPS", "60FPS"],
          repr(vm_by_name.get("GetFramerateOptions", {}).get("strings")))
    check("p44.StepSelectedIndex_calls_option_count_helper",
          "0x144e96160" in vm_by_name.get("StepSelectedIndex", {}).get("direct_call_targets", []))

    native = {
        "source": P44_UI_FUNCTIONS_PATH,
        "classes": {
            "BCS_ViewModel_Setting": vm_funcs,
            "BCS_SettingVolumeRow": compact_functions("BCS_SettingVolumeRow"),
            "BCS_SettingMenuWidget": compact_functions("BCS_SettingMenuWidget"),
            "BCS_SettingChoiceButton": compact_functions("BCS_SettingChoiceButton"),
        },
        "range_helper": {
            "va": "0x144e96ce0",
            "in_p44_function_table": False,
            "callers": ["GetValueText", "SetSelectedIndex", "StepSelectedIndex"],
            "probe_outputs": EXE_PROBE["range_helper_0x144e96ce0"]["outputs"],
        },
        "option_count_helper": {
            "va": "0x144e96160",
            "in_p44_function_table": False,
            "callers": ["StepSelectedIndex", "SetSelectedIndex"],
            "note": (
                "Address falls between GetFramerateOptions (0x144e960a0, 161 B) and "
                "GetOptionTexts (0x144e96200); inferred option-count accessor used by "
                "the cyclic/range clamp paths of StepSelectedIndex/SetSelectedIndex."
            ),
        },
        "recovered_ui_flow_setting_viewmodel": (
            recovered_flow.get("native_evidence", {}).get("setting_viewmodel")
        ),
    }

    # verify recovered flow's resolution list and option strings for context
    rv = recovered_flow.get("native_evidence", {}).get("setting_viewmodel", {})
    resolutions = rv.get("screen_resolutions", [])
    check("recovered_flow.screen_resolutions_7", len(resolutions) == 7, str(resolutions))
    check("recovered_flow.window_mode_conflict",
          rv.get("window_mode_options") == ["WINDOWED", "BORDERLESS", "FULLSCREEN"],
          str(rv.get("window_mode_options")))

    # Direct exe probe consistency for the fixed option-list functions.
    opt_probe = EXE_PROBE["option_list_functions"]
    probe_expected = {
        "GetWindowModeOptions": ["WINDOWED", "BORDERLESS", "FULLSCREEN"],
        "GetScreenResolutionOptions": ["854x480", "1024x576", "1280x720", "1600x900",
                                       "1920x1080", "2560x1440", "3840x2160"],
        "GetFramerateOptions": ["30FPS", "60FPS"],
        "GetTextSpeedOptions": ["Slow", "Normal", "Fast", "MAX"],
    }
    for fn_name, expected_entries in probe_expected.items():
        info = opt_probe[fn_name]
        entries = [e["text"] for e in info["entries"]]
        check(f"exe_probe.{fn_name}.count_and_entries",
              info["count"] == len(expected_entries) == len(entries)
              and entries == expected_entries,
              f"count={info['count']} entries={entries}")
    check("exe_probe.GetCurrentScreenResolution_ascii_x",
          "%dx%d" in opt_probe["GetCurrentScreenResolution"]["p44_strings"])
    check("recovered_flow.resolution_summary_conflicts_with_p44",
          "3200x1800" in resolutions and "1024x576" not in resolutions,
          str(resolutions))
    check("recovered_flow.text_speed_summary_incomplete",
          rv.get("text_speed_options") == ["Slow", "Normal", "Fast"],
          str(rv.get("text_speed_options")))

    # summary
    summary = {
        "setting_items": len(items_out),
        "settings_rows": sum(1 for i in items_out if i["row_kind"] != "none"),
        "option_rows": len(option_rows),
        "volume_rows": len(volume_rows),
        "tabs": len(tabs),
        "supported_languages": len(languages_out),
        "used_set_keys": len(used_set_keys),
        "used_lng_keys": 15,
        "WB_Setting_own_widgets": layout_facts["WB_Setting"]["own_widgets"],
        "WB_Setting_expanded_nodes": layout_facts["WB_Setting"]["expanded_nodes"],
        "WB_LanguageSelect_own_widgets": layout_facts["WB_LanguageSelect"]["own_widgets"],
        "WB_LanguageSelect_expanded_nodes": layout_facts["WB_LanguageSelect"]["expanded_nodes"],
        "choice_button_nodes": layout_facts["WB_Setting_ChoiceButtonLang"]["expanded_nodes"],
        "settings_after_append_nodes": 266,
        "language_select_after_append_nodes": 84,
        "checks_total": len(checks),
        "checks_failed": sum(1 for c in checks if not c["ok"]),
    }

    # Input list: all repo artifacts actually read during this run.
    inputs = [
        {"path": path, "bytes": meta["bytes"], "sha256": meta["sha256"]}
        for path, meta in sorted(repo.input_hashes.items())
    ]

    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "summary": summary,
        "inputs": inputs,
        "layouts": layout_facts,
        "tabs": tabs,
        "setting_items": items_out,
        "settings_global_keys": settings_global_keys,
        "setting_default_texts": setting_default_texts,
        "languages": languages_out,
        "layout_targets": targets,
        "layout_geometry": grid_geometry,
        "localization_coverage": coverage,
        "native_functions": native,
        "native_exe_probe": EXE_PROBE,
        "conflicts_and_unresolved": CONFLICTS_AND_UNRESOLVED,
        "checks": checks,
    }
    return doc, repo, used_set_keys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=None,
                        help="repository root (default: two levels above this script)")
    parser.add_argument("--out", default=None,
                        help=f"output JSON path (default: <root>/{DEFAULT_OUT})")
    parser.add_argument("--check", action="store_true",
                        help="compare against existing output instead of writing")
    parser.add_argument("--quiet", action="store_true", help="only print errors")
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    root = Path(args.root).resolve() if args.root else script_dir.parents[1]
    out_path = Path(args.out).resolve() if args.out else (root / DEFAULT_OUT)

    if not (root / BUNDLE_PATH).is_file():
        print(f"error: not a repo root (missing {BUNDLE_PATH}): {root}", file=sys.stderr)
        return 2

    try:
        doc, repo, used_set_keys = build_document(root)
    except Exception as exc:  # noqa: BLE001 - top-level deterministic failure
        print(f"error: extraction failed: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    data = text.encode("utf-8")
    failed = [c for c in doc["checks"] if not c["ok"]]

    if failed:
        print(f"FAIL: {len(failed)} of {len(doc['checks'])} checks failed", file=sys.stderr)
        for item in failed[:40]:
            print(f"  - {item['name']}: {item['detail']}", file=sys.stderr)
        return 1

    if args.check:
        if not out_path.is_file():
            print(f"FAIL: output missing: {out_path}", file=sys.stderr)
            return 1
        existing = out_path.read_bytes()
        if existing != data:
            print(f"FAIL: {out_path} is out of date with {GENERATOR}", file=sys.stderr)
            return 1
        if not args.quiet:
            s = doc["summary"]
            print(f"OK: {out_path} matches {GENERATOR} "
                  f"({s['checks_total']} checks, {len(data)} bytes)")
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    if not args.quiet:
        s = doc["summary"]
        print(f"wrote {out_path} ({len(data)} bytes)")
        print(f"checks: {s['checks_total']} passed, {s['checks_failed']} failed")
        print(f"settings: WB_Setting {s['WB_Setting_own_widgets']} widgets -> "
              f"{s['WB_Setting_expanded_nodes']} expanded nodes; "
              f"{s['settings_rows']} rows ({s['option_rows']} option, {s['volume_rows']} volume); "
              f"{s['tabs']} tabs; {s['supported_languages']} languages")
        print(f"language select: WB_LanguageSelect {s['WB_LanguageSelect_own_widgets']} widgets -> "
              f"{s['WB_LanguageSelect_expanded_nodes']} expanded nodes; "
              f"choice button {s['choice_button_nodes']} nodes -> 266 / 84 after 15 appends")
    return 0


if __name__ == "__main__":
    sys.exit(main())
