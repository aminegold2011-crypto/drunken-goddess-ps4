#!/usr/bin/env python3
"""Deterministic evidence generator for the p18 ButtonGuide glyph slice.

Recovered from the original shipping UE 5.8 executable (not from the iOS port):

  * BCS_DeveloperSettings_ButtonGuide CDO constructor 0x144e4acd0 builds the
    default Glyphs TMap (settings +0x58, entry stride 0x50, key byte +0 and four
    FStrings at +0x00 Keyboard, +0x10 Xbox, +0x20 PlayStation, +0x30 Switch).
  * BCS_ButtonGuideLibrary lookup 0x144e4b7c0 / map find 0x144e4b750 applies the
    empty-family -> Keyboard fallback.
  * BCS_ButtonGuideGlyph::RefreshGlyph 0x144e4a0f0 resolves the action byte
    [this+0x348] (default 0 = Menu) through the device-family function
    0x144e4a5e0 (host / CDO / no local input device -> Keyboard = 0).
  * BCS_OperateGuideItem::SetAction 0x144e4bdd0 forwards an instance Action to
    its embedded glyph through BCS_ButtonGuideGlyph::SetAction 0x144e4a3c0.

The script cross-checks the shipped C++ table in src/ui/runtime/ui_button_guide.cpp
against the recovered bytes, inventories every extracted BCS_ButtonGuideGlyph
widget, checks PromptFont atlas coverage for all 16 required codepoints and
emits analysis/ui/runtime/p18_agent23_button_guide.json.

Usage:
  python tools/ui/p18_agent23_button_guide.py
  python tools/ui/p18_agent23_button_guide.py --check
"""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / "analysis/ui/runtime/p18_agent23_button_guide.json"
TABLE_SOURCE = REPO_ROOT / "src/ui/runtime/ui_button_guide.cpp"
LAYOUTS_ROOT = REPO_ROOT / "analysis/ui/layouts/widgets"
ATLAS_MANIFEST = REPO_ROOT / "analysis/fonts/font_atlas_manifest.json"
FONT_MANIFEST = REPO_ROOT / "data/ui/font_manifest.json"

EXE_REL = (
    "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = "0x140000000"

ACTIONS = ["Menu", "Confirm", "Select", "Interact", "Move", "Back"]
FAMILIES = ["Keyboard", "Xbox", "PlayStation", "Switch"]

# Exact UTF-8 strings decoded from the CDO constructor 0x144e4acd0
# (mov edx, <codepoint> immediate stores in scratch/ctor.txt).
EXPECTED_GLYPHS = [
    ["\u242f", "\u21fb", "\u21e8", "\u21fe"],  # Menu
    ["\u242e", "\u21d3", "\u21e3", "\u21d2"],  # Confirm
    ["\u2424", "\u21ce", "\u21ce", "\u21ce"],  # Select
    ["\uff25", "\u21d3", "\u21e3", "\u21d2"],  # Interact
    ["\uff37\uff21\uff33\uff24", "\u21f1", "\u21f1", "\u21f1"],  # Move
    ["", "", "", ""],  # Back: empty in all four families
]

EXE_EVIDENCE = {
    "binary": EXE_REL,
    "sha256": EXE_SHA256,
    "image_base": IMAGE_BASE,
    "functions": {
        "BCS_ButtonGuideGlyph::RefreshGlyph": "0x144e4a0f0",
        "BCS_ButtonGuideGlyph::SetAction": "0x144e4a3c0",
        "BCS_ButtonGuideLibrary::GetButtonGuideText": "0x144e4a480",
        "BCS_ButtonGuideLibrary::GetButtonGuideTextForFamily": "0x144e4a550",
        "BCS_ButtonGuideLibrary::GetCurrentDeviceFamily": "0x144e4a5e0",
        "BCS_ButtonGuideLibrary::MakeMoveKeysGlyph": "0x144e4a760",
        "helper_lookup_glyph_0x144e4b7c0": "0x144e4b7c0",
        "helper_find_action_row_0x144e4b750": "0x144e4b750",
        "BCS_DeveloperSettings_ButtonGuide::Ctor": "0x144e4acd0",
        "BCS_OperateGuideItem::SetAction": "0x144e4bdd0",
    },
    "rdata_strings": {
        "BCS_DeveloperSettings_ButtonGuide (UTF-16)": "0x1478baec0",
        "Glyphs_Key (ASCII)": "0x1478b3f38",
        "GlyphFont (ASCII)": "0x1478b3f20",
        "ButtonGuideText (ASCII)": "0x14784f7f3",
        "BCS_ButtonGuideAction::Menu (ASCII)": "0x14783e081",
        "BCS_ButtonGuideAction::Confirm (ASCII)": "0x14783e0a1",
        "BCS_ButtonGuideAction::Select (ASCII)": "0x14783e101",
        "BCS_ButtonGuideAction::Interact (ASCII)": "0x14783e121",
        "BCS_ButtonGuideAction::Move (ASCII)": "0x14783e149",
        "BCS_ButtonGuideAction::Back (ASCII)": "0x14783e169",
        "BCS_ButtonGuideDeviceFamily::Keyboard (ASCII)": "0x14783e3d1",
        "BCS_ButtonGuideDeviceFamily::Xbox (ASCII)": "0x14783e3f9",
        "BCS_ButtonGuideDeviceFamily::PlayStation (ASCII)": "0x14783e421",
        "BCS_ButtonGuideDeviceFamily::Switch (ASCII)": "0x14783e491",
    },
}

LOOKUP_SEMANTICS = {
    "map": "settings +0x58; 0x50-byte entry stride; key byte +0; Keyboard +0x00, Xbox +0x10, PlayStation +0x20, Switch +0x30",
    "action_out_of_range": "missing TMap row -> empty FString (0x144e4b750)",
    "family_out_of_range": "family 0/1/2/3 -> +0/+0x10/+0x20/+0x30; any other value -> +0 Keyboard",
    "empty_family_value": "cmp dword [selected+8], 1; cmovle -> Keyboard value (empty selected FString falls back to Keyboard)",
    "empty_keyboard_value": "if the Keyboard fallback is empty, result is empty",
    "back_action": "all four families empty in the shipped CDO; RefreshGlyph collapses the widget on empty FText",
    "host_device_family": "GetCurrentDeviceFamily 0x144e4a5e0 maps device ids 0..8 via jump table to [0,0,1,1,1,2,1,1,1]; CDO/template/no local player -> Keyboard (0). Device id 5 -> PlayStation (2).",
    "move_keys": "Action=4 with Keyboard family calls MakeMoveKeysGlyph (0x144e4a760): gamepad/key preset keys -> fullwidth uppercase A-Z (char - 0x120) / U+FF0C comma; default WASD preset yields U+FF37 U+FF21 U+FF33 U+FF24",
}


def decode_cpp_literal(raw: str) -> bytes:
    out = bytearray()
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch != "\\":
            out.extend(ch.encode("utf-8"))
            i += 1
            continue
        if i + 1 >= len(raw):
            raise ValueError(f"truncated escape in C++ literal: {raw!r}")
        nxt = raw[i + 1]
        if nxt == "x":
            j = i + 2
            while j < len(raw) and raw[j] in "0123456789abcdefABCDEF":
                j += 1
            if j == i + 2:
                raise ValueError(f"empty \\x escape in C++ literal: {raw!r}")
            out.append(int(raw[i + 2 : j], 16))
            i = j
        elif nxt == "n":
            out.append(0x0A)
            i += 2
        elif nxt == "t":
            out.append(0x09)
            i += 2
        elif nxt == "\\":
            out.append(0x5C)
            i += 2
        elif nxt == '"':
            out.append(0x22)
            i += 2
        else:
            raise ValueError(f"unsupported escape \\{nxt} in C++ literal: {raw!r}")
    return bytes(out)


def parse_cpp_default_table() -> list[list[str]]:
    source = TABLE_SOURCE.read_text(encoding="utf-8")
    marker = "kDefaultGlyphs"
    start = source.find(marker)
    if start < 0:
        raise ValueError(f"{marker} not found in {TABLE_SOURCE}")
    block_start = source.find("{", start)
    block_end = source.find("};", block_start)
    if block_start < 0 or block_end < 0:
        raise ValueError("kDefaultGlyphs initializer block not found")
    block = source[block_start:block_end]
    literals = re.findall(r'"((?:[^"\\]|\\.)*)"', block)
    expected_count = len(ACTIONS) * len(FAMILIES)
    if len(literals) != expected_count:
        raise ValueError(
            f"expected {expected_count} string literals in kDefaultGlyphs, found {len(literals)}"
        )
    values = [decode_cpp_literal(lit).decode("utf-8") for lit in literals]
    table: list[list[str]] = []
    for a in range(len(ACTIONS)):
        row = values[a * len(FAMILIES) : (a + 1) * len(FAMILIES)]
        table.append(row)
    if table != EXPECTED_GLYPHS:
        raise ValueError(
            "src/ui/runtime/ui_button_guide.cpp default table drifted from the "
            f"recovered exe bytes: {table!r} != {EXPECTED_GLYPHS!r}"
        )
    return table


def codepoints(text: str) -> list[str]:
    return [f"U+{ord(ch):04X}" for ch in text]


def parse_action_value(raw: str | None) -> tuple[str, int | None]:
    if raw is None:
        return "Menu", 0
    tail = raw.split("::")[-1]
    if tail not in ACTIONS:
        raise ValueError(f"unknown ButtonGuide action value: {raw!r}")
    return tail, ACTIONS.index(tail)


def color_from_props(props: dict) -> dict | None:
    value = props.get("ColorAndOpacity")
    if not isinstance(value, dict):
        return None
    spec = value.get("SpecifiedColor")
    if not isinstance(spec, dict):
        return None
    return {
        "r": spec.get("r"),
        "g": spec.get("g"),
        "b": spec.get("b"),
        "a": spec.get("a"),
        "hex": spec.get("hex"),
    }


def layout_asset_path(doc: dict, file_path: Path) -> str:
    rel = file_path.relative_to(REPO_ROOT).as_posix()
    return rel


def scan_glyph_widgets(table: list[list[str]]) -> tuple[list[dict], dict]:
    widgets: list[dict] = []
    files = sorted(LAYOUTS_ROOT.rglob("*.json"))
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        asset_name = doc.get("asset_name") or path.stem
        for node in doc.get("widgets", []):
            if node.get("class") != "BCS_ButtonGuideGlyph":
                continue
            props = node.get("properties") or {}
            raw_action = props.get("Action")
            action_name, action_value = parse_action_value(raw_action)
            assert action_value is not None
            glyph = table[action_value][0]  # host device family: Keyboard
            text = node.get("text") or {}
            if text.get("key") != "TextBlockDefaultValue":
                raise ValueError(
                    f"{asset_name} {node.get('path')}: expected TextBlockDefaultValue key, "
                    f"got {text.get('key')!r}"
                )
            font = node.get("font") or {}
            font_obj = font.get("FontObject") if isinstance(font, dict) else None
            font_name = font_obj.get("name", "") if isinstance(font_obj, dict) else ""
            font_full_path = font_obj.get("path", "") if isinstance(font_obj, dict) else ""
            slot = node.get("slot") or {}
            widgets.append(
                {
                    "asset": asset_name,
                    "layout_file": layout_asset_path(doc, path),
                    "path": node.get("path"),
                    "class": node.get("class"),
                    "slot_class": slot.get("class"),
                    "visibility": node.get("visibility"),
                    "serialized_action": raw_action,
                    "action": action_name,
                    "action_value": action_value,
                    "resolved_device_family": "Keyboard",
                    "resolved_utf8": glyph,
                    "resolved_codepoints": codepoints(glyph),
                    "font_name": font_name,
                    "font_object_path": font_full_path,
                    "font_size": font.get("Size") if isinstance(font, dict) else None,
                    "color": color_from_props(props),
                    "text_key": text.get("key"),
                    "text_namespace": text.get("namespace"),
                    "text_source_string": text.get("source_string"),
                }
            )
    widgets.sort(key=lambda w: (w["asset"], w["path"]))
    return widgets, {"scanned_layout_files": len(files)}


def build_embedded_expansion(table: list[list[str]]) -> dict:
    parent_path = LAYOUTS_ROOT / "Bacchus/Art/UI/OperateGuide/WB_Common_OperateGuide.json"
    item_path = LAYOUTS_ROOT / "Bacchus/Art/UI/OperateGuide/WB_Common_OperateGuideItem.json"
    parent_doc = json.loads(parent_path.read_text(encoding="utf-8"))
    item_doc = json.loads(item_path.read_text(encoding="utf-8"))

    design_glyph = next(
        n for n in item_doc["widgets"] if n.get("class") == "BCS_ButtonGuideGlyph"
    )
    design_glyph_action, design_glyph_value = parse_action_value(
        (design_glyph.get("properties") or {}).get("Action")
    )
    assert design_glyph_value is not None
    design_text = next(
        n
        for n in item_doc["widgets"]
        if n.get("class") == "TextBlock" and n.get("name") == "TextBlock_54"
    )
    design_text_spec = design_text.get("text") or {}

    items: list[dict] = []
    for node in parent_doc["widgets"]:
        if node.get("class") != "WB_Common_OperateGuideItem_C":
            continue
        props = node.get("properties") or {}
        raw_action = props.get("Action")
        outer_action, outer_value = (
            parse_action_value(raw_action) if raw_action is not None else (None, None)
        )
        in_text = props.get("In Text") if isinstance(props.get("In Text"), dict) else None
        effective_action, effective_value = (
            (outer_action, outer_value)
            if outer_action is not None
            else (design_glyph_action, design_glyph_value)
        )
        assert effective_value is not None
        glyph = table[effective_value][0]
        label_source = (
            in_text.get("source_string") if in_text is not None else design_text_spec.get("source_string")
        )
        label_key = (
            in_text.get("key") if in_text is not None else design_text_spec.get("key")
        )
        base = node.get("path")
        items.append(
            {
                "instance_path": base,
                "serialized_action": raw_action,
                "outer_action": outer_action,
                "glyph_path": f"{base}/GlyphText",
                "effective_glyph_action": effective_action,
                "effective_glyph_action_value": effective_value,
                "glyph_utf8": glyph,
                "glyph_codepoints": codepoints(glyph),
                "label_target_path": f"{base}/TextBlock_54",
                "label_key": label_key,
                "label_source_string": label_source,
                "label_origin": "In Text" if in_text is not None else "embedded design default",
            }
        )
    return {
        "parent_asset": "WB_Common_OperateGuide",
        "embedded_asset": "WB_Common_OperateGuideItem",
        "embedded_design_glyph_action": design_glyph_action,
        "embedded_design_glyph_utf8": table[design_glyph_value][0],
        "embedded_design_label_key": design_text_spec.get("key"),
        "embedded_design_label_source_string": design_text_spec.get("source_string"),
        "native_forwarding": "BCS_OperateGuideItem::SetAction 0x144e4bdd0 stores [this+0x328]=action and tail-calls BCS_ButtonGuideGlyph::SetAction 0x144e4a3c0 on [this+0x330]",
        "blueprint_text_binding": "WB_Common_OperateGuideItem_C ExecuteUbergraph: TextBlock_54.SetText(In Text); promoted In Text must target TextBlock_54, not GlyphText",
        "items": items,
    }


def build_promptfont_coverage(table: list[list[str]]) -> dict:
    atlas = json.loads(ATLAS_MANIFEST.read_text(encoding="utf-8"))
    fonts = json.loads(FONT_MANIFEST.read_text(encoding="utf-8"))
    wrapper = fonts.get("wrappers", {}).get("promptfont_Font")
    if wrapper != "promptfont":
        raise ValueError(f"font_manifest wrappers.promptfont_Font != promptfont: {wrapper!r}")
    face = atlas["faces"]["promptfont"]
    sizes = face["sizes"]
    required_codepoints: set[int] = set()
    for row in table:
        for glyph in row:
            for ch in glyph:
                required_codepoints.add(ord(ch))
    coverage = {}
    all_covered = True
    for cp in sorted(required_codepoints):
        by_size = {}
        for size_key in sorted(sizes, key=lambda s: int(s)):
            glyph_cps = {entry[0] for entry in sizes[size_key]["glyphs"]}
            present = cp in glyph_cps
            by_size[size_key] = present
            all_covered = all_covered and present
        coverage[f"U+{cp:04X}"] = {
            "char": chr(cp),
            "present_in_sizes": by_size,
        }
    single_tiers = atlas.get("tiers", {}).get("single_q4", {}).get("promptfont")
    if single_tiers != [112, 120]:
        raise ValueError(f"unexpected promptfont single_q4 tiers: {single_tiers!r}")
    for size_key in ("112", "120"):
        if len(sizes[size_key]["glyphs"]) != 1339:
            raise ValueError(f"promptfont size {size_key} glyph count changed")
    return {
        "wrapper": "promptfont_Font",
        "face": "promptfont",
        "single_q4_tiers": single_tiers,
        "atlas_glyph_counts": {s: len(sizes[s]["glyphs"]) for s in sorted(sizes, key=lambda s: int(s))},
        "source_payload": face.get("source_payload"),
        "source_sha256": face.get("source_sha256"),
        "source_bytes": face.get("source_bytes"),
        "required_codepoints": [f"U+{cp:04X}" for cp in sorted(required_codepoints)],
        "required_count": len(required_codepoints),
        "coverage": coverage,
        "all_covered": all_covered,
    }


def build_evidence() -> dict:
    table = parse_cpp_default_table()
    widgets, scan_meta = scan_glyph_widgets(table)
    expansion = build_embedded_expansion(table)
    promptfont = build_promptfont_coverage(table)

    if len(widgets) != 12:
        raise ValueError(f"expected 12 BCS_ButtonGuideGlyph widgets, found {len(widgets)}")
    packages = sorted({w["asset"] for w in widgets})
    if len(packages) != 12:
        raise ValueError(f"expected 12 BCS_ButtonGuideGlyph packages, found {len(packages)}")
    if not promptfont["all_covered"]:
        missing = [
            cp for cp, info in promptfont["coverage"].items()
            if not all(info["present_in_sizes"].values())
        ]
        raise ValueError(f"PromptFont atlas is missing required codepoints: {missing}")

    default_glyphs = {}
    for a, action in enumerate(ACTIONS):
        default_glyphs[action] = {}
        for f, family in enumerate(FAMILIES):
            glyph = table[a][f]
            default_glyphs[action][family] = {
                "utf8": glyph,
                "codepoints": codepoints(glyph),
            }

    return {
        "schema": "dg.ui.p18_agent23_button_guide.v1",
        "task": "p18",
        "helper": "agent-23",
        "slice": "BCS_ButtonGuideGlyph / BCS_ButtonGuideLibrary default Glyphs recovery",
        "source": "original shipping Windows UE 5.8 executable + extracted cooked widget layouts + PromptFont atlas manifest",
        "exe_evidence": EXE_EVIDENCE,
        "enums": {
            "EBCS_ButtonGuideAction": {name: i for i, name in enumerate(ACTIONS)},
            "EBCS_ButtonGuideDeviceFamily": {name: i for i, name in enumerate(FAMILIES)},
        },
        "default_glyphs": default_glyphs,
        "lookup_semantics": LOOKUP_SEMANTICS,
        "promptfont": promptfont,
        "widgets": widgets,
        "widget_scan": scan_meta,
        "embedded_expansion": expansion,
        "host_integration": {
            "files": [
                "src/ui/runtime/ui_button_guide.h",
                "src/ui/runtime/ui_button_guide.cpp",
                "src/ui/runtime/ui_model.h",
                "src/ui/runtime/ui_extracted.cpp",
                "src/ui/real/real_screen_renderer.cpp",
                "src/ui/real/real_screen_renderer.h",
                "src/ui/tests/test_ui_button_guide.cpp",
            ],
            "behavior": [
                "Parses serialized Action (EBCS_ButtonGuideAction) on BCS_ButtonGuideGlyph and WB_Common_OperateGuideItem_C instances; absent Action defaults to Menu (0).",
                "Preserves DesignPreviewFamily when serialized but does not use it for runtime resolution (no recovered runtime reference).",
                "Forwards an outer WB_Common_OperateGuideItem_C Action to its embedded BCS_ButtonGuideGlyph (native SetAction 0x144e4bdd0 -> 0x144e4a3c0).",
                "Excludes BCS_ButtonGuideGlyph from promoted FText target selection so WB_Common_OperateGuideItem In Text lands on TextBlock_54.",
                "Resolves BCS_ButtonGuideGlyph resolved_text from the recovered default table with Keyboard family; keeps raw text.key == TextBlockDefaultValue.",
                "RealScreenRenderer draws non-empty resolved glyph text through the node's real promptfont_Font and skips only empty unresolved placeholders (Back), keeping default_texts_skipped accounting.",
            ],
            "deviations_and_blockers": [
                "Host has no live input device or move-key preset: GetCurrentDeviceFamily is emulated as Keyboard (0); other families are implemented in the table/API and unit-tested.",
                "Default Action is treated as Menu (0) when the extracted widget properties omit Action (native zero-initialized byte at [this+0x348]); no explicit CDO Action store was observed in the decoded refresh path.",
                "RefreshGlyph dynamically collapses empty Back glyphs and restores prior visibility when non-empty; host keeps the node non-collapsed and skips drawing empty text so existing layout/paint-order and WB_Setting stats remain stable.",
                "The initial native override/preview block in RefreshGlyph (0x144e4a10d..0x144e4a1dd, calls 0x144ceb800/0x14282dc20/0x143d87300/0x141621b00/0x143d9cfe0) was not identified with certainty; design-time preview/override semantics are not emulated.",
                "No local C:/dgps4-cache/bundle or PromptFont atlas page binary exists on agent-23, so real-asset pixel rendering tests skip locally; PromptFont cmap coverage is verified from analysis/fonts/font_atlas_manifest.json.",
            ],
        },
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed JSON matches generated evidence instead of writing",
    )
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)

    evidence = build_evidence()
    serialized = json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    output_path: Path = args.output
    if args.check:
        if not output_path.exists():
            print(f"missing evidence file: {output_path}", file=sys.stderr)
            return 1
        existing = output_path.read_text(encoding="utf-8")
        if existing != serialized:
            print(f"evidence file is stale: {output_path}", file=sys.stderr)
            return 1
        print(f"OK: {output_path.relative_to(REPO_ROOT)} is current")
        return 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(serialized, encoding="utf-8", newline="\n")
    print(
        f"wrote {output_path.relative_to(REPO_ROOT)}: "
        f"{len(evidence['widgets'])} glyph widgets, "
        f"{evidence['promptfont']['required_count']} codepoints all covered"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
