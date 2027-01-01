#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate the recovered Q8 native event-script effect table (p15 helper).

Source of truth:
  analysis/gameplay/event_scripts_decoded.json  (decoded properties + execution
  order for all 126 event-script assets, 6547 exports).

The table covers every decoded export whose class is one of the six Q8 native
commands:
  BCS_ChobiCommand_StartMainGame
  BCS_ChobiCommand_RestartMainGame
  BCS_ChobiCommand_StartSearchMode
  BCS_ChobiCommand_AchieveEnding
  BCS_ChobiCommand_ShowEnding
  BCS_ChobiCommand_HideEnding

Nested exports that exist in an asset but are absent from its decoded
execution-order chain are retained with exec_order=-1 (see EVENT_END02 in
Q2/p05: exports 0/34/61 are outside the execution chain).

Run from the repository root:
  python tools/gameplay/gen_native_script_effects.py
  python tools/gameplay/gen_native_script_effects.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE = REPO_ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
P05 = REPO_ROOT / "analysis" / "gameplay" / "bar_state_machine_recovered.json"
OUTPUT = REPO_ROOT / "src" / "gameplay" / "native_script_effects_data.inc"

CLASS_TO_KIND = {
    "BCS_ChobiCommand_StartMainGame": "StartMainGame",
    "BCS_ChobiCommand_RestartMainGame": "RestartMainGame",
    "BCS_ChobiCommand_StartSearchMode": "StartSearchMode",
    "BCS_ChobiCommand_AchieveEnding": "AchieveEnding",
    "BCS_ChobiCommand_ShowEnding": "ShowEnding",
    "BCS_ChobiCommand_HideEnding": "HideEnding",
}

KIND_ORDER = [
    "StartMainGame",
    "RestartMainGame",
    "StartSearchMode",
    "AchieveEnding",
    "ShowEnding",
    "HideEnding",
]


def c_bool(value: bool) -> str:
    return "true" if value else "false"


def c_string(value: str | None) -> str:
    if value is None:
        return "nullptr"
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )
    return f'"{escaped}"'


def c_double(value: float | None) -> str:
    if value is None:
        return "0.0"
    return repr(float(value))


def text_field(props: dict, name: str) -> tuple[str | None, str | None]:
    value = props.get(name)
    if not isinstance(value, dict):
        return None, None
    table = value.get("table_id")
    key = value.get("key")
    return (str(table) if table is not None else None,
            str(key) if key is not None else None)


def image_path(props: dict) -> str | None:
    value = props.get("Image")
    if not isinstance(value, dict):
        return None
    inst = value.get("instanced_struct")
    if isinstance(inst, dict):
        inner = inst.get("properties")
        if isinstance(inner, dict) and isinstance(inner.get("Path"), str):
            return inner["Path"]
    if isinstance(value.get("Path"), str):
        return value["Path"]
    return None


def collect() -> tuple[list[dict], list[dict], dict]:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    assets = data["assets"]

    scripts: list[dict] = []
    commands: list[dict] = []
    per_kind = {kind: 0 for kind in KIND_ORDER}

    for asset in sorted(assets, key=lambda a: a["event_script_relative_path"]):
        exec_indices = asset.get("execution_order_export_indices", [])
        exec_order = {idx: pos for pos, idx in enumerate(exec_indices)}
        first = len(commands)
        script_commands = 0
        for export in sorted(asset["exports"], key=lambda e: e["export_index"]):
            cls = export.get("class_name", "")
            if cls not in CLASS_TO_KIND:
                continue
            kind = CLASS_TO_KIND[cls]
            props = {p["name"]: p.get("value") for p in export.get("properties", [])}
            idx = export["export_index"]
            cmd = {
                "script_id": asset["event_script_relative_path"].split("/")[-1],
                "script_rel_path": asset["event_script_relative_path"],
                "asset_path": asset["asset_path"],
                "export_index": idx,
                "exec_order": exec_order.get(idx, -1),
                "command_name": export["name"],
                "class_name": cls,
                "kind": kind,
                "has_win": False,
                "win": False,
                "has_event_scene": False,
                "event_scene": False,
                "ending_id": 0,
                "image_path": None,
                "heading_table": None,
                "heading_key": None,
                "voice_key": None,
                "name_key": None,
                "fade_seconds": None,
                "keep_back_seconds": None,
                "layout": None,
                "has_zoom": False,
                "zoom": 0.0,
                "focus_x": 0.0,
                "focus_y": 0.0,
            }
            if kind in ("StartMainGame", "StartSearchMode"):
                if "EventScene" in props:
                    cmd["has_event_scene"] = True
                    cmd["event_scene"] = bool(props["EventScene"])
            if kind == "StartSearchMode":
                if "Win" in props:
                    cmd["has_win"] = True
                    cmd["win"] = bool(props["Win"])
            if kind == "AchieveEnding":
                cmd["ending_id"] = int(props.get("EndingID", 0))
            if kind == "ShowEnding":
                cmd["image_path"] = image_path(props)
                cmd["heading_table"], cmd["heading_key"] = text_field(props, "Heading")
                _, cmd["voice_key"] = text_field(props, "Voice")
                _, cmd["name_key"] = text_field(props, "Name")
                if "FadeSeconds" in props:
                    cmd["fade_seconds"] = float(props["FadeSeconds"])
                if isinstance(props.get("Layout"), str):
                    cmd["layout"] = props["Layout"]
                if "Zoom" in props:
                    cmd["has_zoom"] = True
                    cmd["zoom"] = float(props["Zoom"])
                if "FocusX" in props:
                    cmd["focus_x"] = float(props["FocusX"])
                if "FocusY" in props:
                    cmd["focus_y"] = float(props["FocusY"])
            if kind == "HideEnding":
                if "FadeSeconds" in props:
                    cmd["fade_seconds"] = float(props["FadeSeconds"])
                if "KeepBackSeconds" in props:
                    cmd["keep_back_seconds"] = float(props["KeepBackSeconds"])

            commands.append(cmd)
            script_commands += 1
            per_kind[kind] += 1

        if script_commands:
            scripts.append({
                "script_id": asset["event_script_relative_path"].split("/")[-1],
                "script_rel_path": asset["event_script_relative_path"],
                "asset_path": asset["asset_path"],
                "first_command": first,
                "command_count": script_commands,
            })

    stats = {
        "source_assets": len(assets),
        "source_exports": sum(len(a["exports"]) for a in assets),
        "scripts": len(scripts),
        "commands": len(commands),
        "per_kind": per_kind,
        "in_execution_order": sum(1 for c in commands if c["exec_order"] >= 0),
        "outside_execution_order": sum(1 for c in commands if c["exec_order"] < 0),
    }
    return scripts, commands, stats


def render(scripts: list[dict], commands: list[dict], stats: dict) -> str:
    source_sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    lines: list[str] = []
    lines.append("// GENERATED by tools/gameplay/gen_native_script_effects.py -- do not edit.")
    lines.append(f"// Source: analysis/gameplay/event_scripts_decoded.json sha256={source_sha}")
    lines.append(
        "// Q8 native effect commands: "
        f"{stats['commands']} commands across {stats['scripts']} scripts "
        f"({stats['in_execution_order']} in execution order, "
        f"{stats['outside_execution_order']} nested/outside chain)."
    )
    lines.append("// Requires NativeScriptKind and ScriptEffectCommand from "
                 "gameplay/native_script_effects.h.")
    lines.append("")
    lines.append("inline constexpr std::array<NativeEffectScript, "
                 f"{len(scripts)}> kNativeEffectScripts{{{{")
    for s in scripts:
        lines.append(
            "    {" + c_string(s["script_id"]) + ", " + c_string(s["script_rel_path"]) + ", "
            + c_string(s["asset_path"]) + f", {s['first_command']}, {s['command_count']}"
            + "},"
        )
    lines.append("}};")
    lines.append("")
    lines.append("inline constexpr std::array<ScriptEffectCommand, "
                 f"{len(commands)}> kNativeEffectCommands{{{{")
    for c in commands:
        lines.append(
            "    {"
            + f"NativeScriptKind::{c['kind']}, "
            + c_string(c["script_id"]) + ", "
            + c_string(c["script_rel_path"]) + ", "
            + c_string(c["asset_path"]) + ", "
            + f"{c['export_index']}, {c['exec_order']}, "
            + c_string(c["command_name"]) + ", "
            + c_string(c["class_name"]) + ", "
            + c_bool(c["has_win"]) + ", " + c_bool(c["win"]) + ", "
            + c_bool(c["has_event_scene"]) + ", " + c_bool(c["event_scene"]) + ", "
            + f"{c['ending_id']}, "
            + c_string(c["image_path"]) + ", "
            + c_string(c["heading_table"]) + ", "
            + c_string(c["heading_key"]) + ", "
            + c_string(c["voice_key"]) + ", "
            + c_string(c["name_key"]) + ", "
            + c_double(c["fade_seconds"]) + ", "
            + c_double(c["keep_back_seconds"]) + ", "
            + c_string(c["layout"]) + ", "
            + c_bool(c["has_zoom"]) + ", " + c_double(c["zoom"]) + ", "
            + c_double(c["focus_x"]) + ", " + c_double(c["focus_y"])
            + "},"
        )
    lines.append("}};")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="verify the committed .inc matches regenerated output")
    parser.add_argument("--json", action="store_true", help="print stats JSON")
    args = parser.parse_args()

    scripts, commands, stats = collect()
    rendered = render(scripts, commands, stats)
    stats["source_sha256"] = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    stats["output_sha256"] = hashlib.sha256(rendered.encode("utf-8")).hexdigest()

    if args.check:
        if not OUTPUT.exists():
            print(f"MISSING {OUTPUT}", file=sys.stderr)
            return 1
        committed = OUTPUT.read_text(encoding="utf-8")
        drift = committed != rendered
        stats["output"] = str(OUTPUT.relative_to(REPO_ROOT)).replace("\\", "/")
        stats["status"] = "DRIFT" if drift else "PASS"
        if args.json:
            print(json.dumps(stats, indent=2, ensure_ascii=False))
        else:
            print(
                f"gen_native_script_effects --check: status={stats['status']} "
                f"scripts={stats['scripts']} commands={stats['commands']} "
                f"in_order={stats['in_execution_order']} "
                f"outside={stats['outside_execution_order']} "
                f"output_sha256={stats['output_sha256']}"
            )
            print("  per_kind=" + json.dumps(stats["per_kind"], ensure_ascii=False))
        if drift:
            print("DRIFT: committed native_script_effects_data.inc differs from "
                  "generated output", file=sys.stderr)
            return 1
        return 0

    OUTPUT.write_text(rendered, encoding="utf-8", newline="\n")
    stats["output"] = str(OUTPUT.relative_to(REPO_ROOT)).replace("\\", "/")
    stats["status"] = "WROTE"
    if args.json:
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    else:
        print(
            f"gen_native_script_effects: wrote {stats['output']} "
            f"scripts={stats['scripts']} commands={stats['commands']} "
            f"in_order={stats['in_execution_order']} "
            f"outside={stats['outside_execution_order']} "
            f"output_sha256={stats['output_sha256']}"
        )
        print("  per_kind=" + json.dumps(stats["per_kind"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
