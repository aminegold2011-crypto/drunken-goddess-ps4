#!/usr/bin/env python3
"""Extract the Drunken Goddess Reflux Steam Input action manifest.

Source of truth (external host cache, never committed):
  <cache>/PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/
      game_actions_4150720.vdf
      ps4_controller.vdf, xbox_controller.vdf, ... (9 controller VDFs)

The script parses Valve KeyValues text deterministically, validates that all
controller VDF files agree on the canonical action bindings, and emits:
  data/input/steaminput_manifest.json               (derived manifest)
  src/input/steaminput_manifest_generated.hpp       (C++ tables)

Run:
  python tools/input/extract_steaminput_manifest.py \
      --cache C:\\dgps4-cache\\original
  python tools/input/extract_steaminput_manifest.py \
      --cache C:\\dgps4-cache\\original --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA = "dg-steaminput-manifest-v1"
MANIFEST_FILENAME = "game_actions_4150720.vdf"
STEAMINPUT_SUBPATH = Path("PUKEY_GODDESS_SHOT_TRICK") / "Config" / "SteamInput"

# Canonical set/action contract compiled into src/input/actions.cpp. If the
# original VDF differs from this contract, extraction fails loudly instead of
# silently generating mismatched tables.
EXPECTED_SETS = ["GameControls", "SearchControls"]
EXPECTED_ACTION_SETS: dict[str, list[str]] = {
    "GameControls": [
        "Camera",
        "Up",
        "Down",
        "Left",
        "Right",
        "Interact",
        "Back",
        "Menu",
        "TabLeft",
        "TabRight",
    ],
    "SearchControls": [
        "Move",
        "Search_Camera",
        "Search_Up",
        "Search_Down",
        "Search_Left",
        "Search_Right",
        "Search_Interact",
        "Search_Back",
        "Search_Menu",
        "Search_TabLeft",
        "Search_TabRight",
    ],
}
EXPECTED_CONTROLLER_COUNT = 9


class VdfError(ValueError):
    """Raised on malformed KeyValues input."""


class VdfNode:
    """KeyValues object that preserves duplicate keys and insertion order."""

    def __init__(self, pairs=None):
        self.pairs: list[tuple[str, object]] = list(pairs or [])

    def get(self, key: str, default=None):
        for k, v in self.pairs:
            if k == key:
                return v
        return default

    def getall(self, key: str):
        return [v for k, v in self.pairs if k == key]

    def require(self, key: str, context: str = "") -> object:
        for k, v in self.pairs:
            if k == key:
                return v
        where = f" in {context}" if context else ""
        raise VdfError(f"missing key {key!r}{where}")

    def keys(self):
        return [k for k, _ in self.pairs]

    def as_dict(self) -> dict:
        return {k: v for k, v in self.pairs}

    def __getitem__(self, key: str):
        return self.require(key)


def tokenize_kv(text: str):
    """Yield tokens: '{', '}', ('str', value). Supports // comments and escapes."""
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
        elif c in "{}":
            yield c
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    nxt = text[j + 1]
                    if nxt == "n":
                        buf.append("\n")
                    elif nxt == "t":
                        buf.append("\t")
                    else:
                        buf.append(nxt)
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            if j >= n:
                raise VdfError(f"unterminated string at offset {i}")
            yield ("str", "".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n{}"':
                j += 1
            yield ("str", text[i:j])
            i = j


def parse_kv(text: str) -> VdfNode:
    toks = list(tokenize_kv(text))
    pos = 0

    def parse_value():
        nonlocal pos
        if pos >= len(toks):
            raise VdfError("unexpected end of input")
        t = toks[pos]
        if t == "{":
            pos += 1
            pairs = []
            while True:
                if pos >= len(toks):
                    raise VdfError("unterminated object")
                if toks[pos] == "}":
                    pos += 1
                    return VdfNode(pairs)
                if not isinstance(toks[pos], tuple):
                    raise VdfError(f"expected key at token {pos}, got {toks[pos]!r}")
                key = toks[pos][1]
                pos += 1
                val = parse_value()
                pairs.append((key, val))
        if isinstance(t, tuple):
            pos += 1
            return t[1]
        raise VdfError(f"unexpected token {t!r} at token {pos}")

    pairs = []
    while pos < len(toks):
        if not isinstance(toks[pos], tuple):
            raise VdfError(f"expected top-level key at token {pos}, got {toks[pos]!r}")
        key = toks[pos][1]
        pos += 1
        val = parse_value()
        pairs.append((key, val))
    return VdfNode(pairs)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_steaminput_dir(cache_dir: str | None, steaminput_dir: str | None) -> Path:
    if steaminput_dir:
        d = Path(steaminput_dir)
        if not (d / MANIFEST_FILENAME).is_file():
            raise FileNotFoundError(f"{MANIFEST_FILENAME} not found in --steaminput-dir {d}")
        return d
    if cache_dir:
        root = Path(cache_dir)
    else:
        env = os.environ.get("DG_ORIGINAL_CACHE")
        if env:
            root = Path(env)
        else:
            root = Path(r"C:\dgps4-cache\original")
    candidates = [root / STEAMINPUT_SUBPATH, root / "Config" / "SteamInput", root]
    for d in candidates:
        if (d / MANIFEST_FILENAME).is_file():
            return d
    raise FileNotFoundError(
        f"{MANIFEST_FILENAME} not found under cache {root}; pass --steaminput-dir or run bin/ps4-fetch.py ensure"
    )


def parse_manifest_text(text: str) -> dict:
    root = parse_kv(text)
    manifest = root.get("Action Manifest")
    if manifest is None:
        raise VdfError("manifest root is not 'Action Manifest'")
    if not isinstance(manifest, VdfNode):
        raise VdfError("'Action Manifest' is not an object")

    configurations_node = manifest.require("configurations", "manifest")
    if not isinstance(configurations_node, VdfNode):
        raise VdfError("manifest configurations is not an object")
    configurations = []
    for controller_type, slots in configurations_node.pairs:
        if not isinstance(slots, VdfNode):
            raise VdfError(f"configuration {controller_type} is not an object")
        for slot, slot_node in slots.pairs:
            path = slot_node.require("path", f"config {controller_type}/{slot}")
            configurations.append(
                {"controller_type": controller_type, "slot": slot, "path": str(path)}
            )

    localization_node = manifest.require("localization", "manifest")
    if not isinstance(localization_node, VdfNode):
        raise VdfError("manifest localization is not an object")
    localization: dict[str, dict[str, str]] = {}
    for lang, entries in localization_node.pairs:
        if not isinstance(entries, VdfNode):
            raise VdfError(f"localization {lang} is not an object")
        localization[lang] = {k: str(v) for k, v in entries.pairs}

    actions_node = manifest.require("actions", "manifest")
    if not isinstance(actions_node, VdfNode):
        raise VdfError("manifest actions is not an object")

    action_sets = []
    for set_name, set_body in actions_node.pairs:
        if not isinstance(set_body, VdfNode):
            raise VdfError(f"action set {set_name} is not an object")
        title_key = str(set_body.require("title", f"action set {set_name}"))
        legacy_raw = set_body.get("legacy_set", "0")
        try:
            legacy_set = bool(int(str(legacy_raw)))
        except ValueError as exc:
            raise VdfError(f"invalid legacy_set for {set_name}: {legacy_raw!r}") from exc
        set_actions = []
        for section, section_body in set_body.pairs:
            if section in ("title", "legacy_set"):
                continue
            if section == "StickPadGyro":
                if not isinstance(section_body, VdfNode):
                    raise VdfError(f"{set_name}/StickPadGyro is not an object")
                for action_name, action_body in section_body.pairs:
                    if not isinstance(action_body, VdfNode):
                        raise VdfError(f"{set_name}/{action_name} is not an object")
                    set_actions.append(
                        {
                            "name": action_name,
                            "kind": "StickPadGyro",
                            "title_key": str(action_body.require("title", f"{set_name}/{action_name}")),
                            "input_mode": str(
                                action_body.require("input_mode", f"{set_name}/{action_name}")
                            ),
                        }
                    )
            elif section == "Button":
                if not isinstance(section_body, VdfNode):
                    raise VdfError(f"{set_name}/Button is not an object")
                for action_name, title in section_body.pairs:
                    set_actions.append(
                        {
                            "name": action_name,
                            "kind": "Button",
                            "title_key": str(title),
                            "input_mode": "button",
                        }
                    )
            else:
                raise VdfError(f"unexpected action section {section!r} in {set_name}")
        action_sets.append(
            {
                "name": set_name,
                "title_key": title_key,
                "legacy_set": legacy_set,
                "actions": set_actions,
            }
        )

    def localize(title_key: str) -> tuple[str, str]:
        key = title_key[1:] if title_key.startswith("#") else title_key
        english = localization.get("english", {}).get(key)
        japanese = localization.get("japanese", {}).get(key)
        if english is None or japanese is None:
            raise VdfError(f"localization missing for {title_key!r} (key {key!r})")
        return english, japanese

    for action_set in action_sets:
        en, ja = localize(action_set["title_key"])
        action_set["title_english"] = en
        action_set["title_japanese"] = ja
        for action in action_set["actions"]:
            aen, aja = localize(action["title_key"])
            action["title_english"] = aen
            action["title_japanese"] = aja

    # Contract validation against the C++ enum layout.
    actual_set_names = [s["name"] for s in action_sets]
    if actual_set_names != EXPECTED_SETS:
        raise VdfError(f"unexpected action sets {actual_set_names!r}, expected {EXPECTED_SETS!r}")
    for action_set in action_sets:
        names = [a["name"] for a in action_set["actions"]]
        expected = EXPECTED_ACTION_SETS[action_set["name"]]
        if names != expected:
            raise VdfError(
                f"unexpected actions for {action_set['name']}: {names!r}, expected {expected!r}"
            )

    return {
        "configurations": configurations,
        "localization": localization,
        "action_sets": action_sets,
    }


# Map VDF physical input names to canonical source identifiers used by C++.
INPUT_TO_SOURCE = {
    "button_a": "button_a",
    "button_b": "button_b",
    "button_x": "button_x",
    "button_y": "button_y",
    "dpad_north": "dpad_north",
    "dpad_south": "dpad_south",
    "dpad_east": "dpad_east",
    "dpad_west": "dpad_west",
    "left_bumper": "left_bumper",
    "right_bumper": "right_bumper",
    "button_escape": "button_escape",
    "button_back": "button_back",
}
STICK_SOURCE = {
    "joystick": "left_stick",
    "right_joystick": "right_stick",
}
STICK_SOURCE_ENUM = {
    "left_stick": "LeftStick",
    "right_stick": "RightStick",
}
# Ordering of binding kinds/sources for deterministic C++ output.
KIND_ORDER = {"button": 0, "stick_digital": 1, "stick_analog": 2}


def parse_game_action_binding(binding: str) -> tuple[str, str] | None:
    parts = binding.split()
    if len(parts) == 3 and parts[0] == "game_action":
        return parts[1], parts[2]
    return None


def parse_controller_text(text: str, filename: str) -> dict:
    root = parse_kv(text)
    mappings = root.get("controller_mappings")
    if mappings is None or not isinstance(mappings, VdfNode):
        raise VdfError(f"{filename}: root is not controller_mappings")
    title = str(mappings.require("title", filename))
    controller_type = str(mappings.require("controller_type", filename))
    version = str(mappings.get("version", ""))
    revision = str(mappings.get("revision", ""))

    groups: dict[str, dict] = {}
    for group in mappings.getall("group"):
        if not isinstance(group, VdfNode):
            raise VdfError(f"{filename}: group is not an object")
        gid = str(group.require("id", filename))
        if gid in groups:
            raise VdfError(f"{filename}: duplicate group id {gid}")
        groups[gid] = {
            "id": gid,
            "mode": str(group.require("mode", f"{filename} group {gid}")),
            "inputs": group.get("inputs"),
            "gameactions": group.get("gameactions"),
            "settings": group.get("settings"),
        }

    presets: list[dict] = []
    for preset in mappings.getall("preset"):
        if not isinstance(preset, VdfNode):
            raise VdfError(f"{filename}: preset is not an object")
        pid = str(preset.require("id", filename))
        name = str(preset.require("name", filename))
        gsb = preset.require("group_source_bindings", f"{filename} preset {name}")
        if not isinstance(gsb, VdfNode):
            raise VdfError(f"{filename}: preset {name} group_source_bindings is not an object")
        source_bindings: list[tuple[str, str]] = []
        for gid, raw in gsb.pairs:
            tokens = str(raw).split()
            if not tokens:
                raise VdfError(f"{filename}: empty source binding for group {gid}")
            source = tokens[0]
            state = tokens[1] if len(tokens) > 1 else ""
            if state != "active":
                raise VdfError(f"{filename}: preset {name} group {gid} state {state!r} not handled")
            source_bindings.append((str(gid), source))
        presets.append({"id": pid, "name": name, "group_source_bindings": source_bindings})

    return {
        "file": filename,
        "title": title,
        "controller_type": controller_type,
        "version": version,
        "revision": revision,
        "groups": groups,
        "presets": presets,
    }


def extract_bindings(controller: dict) -> tuple[list[dict], list[dict]]:
    """Return (canonical bindings, extra bindings) for one controller VDF."""
    filename = controller["file"]
    bindings: list[dict] = []
    extras: list[dict] = []

    for preset in controller["presets"]:
        preset_name = preset["name"]
        for gid, source in preset["group_source_bindings"]:
            group = controller["groups"].get(gid)
            if group is None:
                raise VdfError(f"{filename}: preset {preset_name} references missing group {gid}")
            mode = group["mode"]
            inputs = group["inputs"]
            gameactions = group["gameactions"]

            if mode == "four_buttons":
                if not isinstance(inputs, VdfNode):
                    raise VdfError(f"{filename}: group {gid} four_buttons has no inputs")
                for input_name, input_node in inputs.pairs:
                    if input_name not in INPUT_TO_SOURCE:
                        raise VdfError(f"{filename}: unknown input {input_name!r} in group {gid}")
                    for act in input_node.getall("activators"):
                        for act_name, act_node in act.pairs:
                            for bnode in act_node.getall("bindings"):
                                for _bk, bv in bnode.pairs:
                                    ga = parse_game_action_binding(str(bv))
                                    if ga is None:
                                        raise VdfError(f"{filename}: unhandled binding {bv!r}")
                                    set_name, action_name = ga
                                    bindings.append(
                                        {
                                            "preset": preset_name,
                                            "source": INPUT_TO_SOURCE[input_name],
                                            "kind": "button",
                                            "direction": "none",
                                            "set": set_name,
                                            "action": action_name,
                                        }
                                    )
            elif mode == "dpad":
                if source == "joystick":
                    source_id = "left_stick"
                    kind = "stick_digital"
                elif source == "dpad":
                    source_id = None  # per-input dpad_*
                    kind = "button"
                else:
                    raise VdfError(f"{filename}: unexpected dpad mode source {source!r}")
                if not isinstance(inputs, VdfNode):
                    raise VdfError(f"{filename}: group {gid} dpad has no inputs")
                direction_by_input = {
                    "dpad_north": "up",
                    "dpad_south": "down",
                    "dpad_east": "right",
                    "dpad_west": "left",
                }
                for input_name, input_node in inputs.pairs:
                    if input_name not in direction_by_input:
                        raise VdfError(f"{filename}: unexpected dpad input {input_name!r}")
                    direction = direction_by_input[input_name]
                    for act in input_node.getall("activators"):
                        for _act_name, act_node in act.pairs:
                            for bnode in act_node.getall("bindings"):
                                for _bk, bv in bnode.pairs:
                                    ga = parse_game_action_binding(str(bv))
                                    if ga is None:
                                        raise VdfError(f"{filename}: unhandled binding {bv!r}")
                                    set_name, action_name = ga
                                    bid = {
                                        "preset": preset_name,
                                        "source": source_id
                                        if source_id is not None
                                        else INPUT_TO_SOURCE[input_name],
                                        "kind": kind,
                                        "direction": direction if kind == "stick_digital" else "none",
                                        "set": set_name,
                                        "action": action_name,
                                    }
                                    bindings.append(bid)
            elif mode == "switches":
                if not isinstance(inputs, VdfNode):
                    raise VdfError(f"{filename}: group {gid} switches has no inputs")
                for input_name, input_node in inputs.pairs:
                    if input_name not in INPUT_TO_SOURCE:
                        raise VdfError(f"{filename}: unknown switch input {input_name!r}")
                    for act in input_node.getall("activators"):
                        for _act_name, act_node in act.pairs:
                            for bnode in act_node.getall("bindings"):
                                for _bk, bv in bnode.pairs:
                                    ga = parse_game_action_binding(str(bv))
                                    if ga is None:
                                        raise VdfError(f"{filename}: unhandled binding {bv!r}")
                                    set_name, action_name = ga
                                    bindings.append(
                                        {
                                            "preset": preset_name,
                                            "source": INPUT_TO_SOURCE[input_name],
                                            "kind": "button",
                                            "direction": "none",
                                            "set": set_name,
                                            "action": action_name,
                                        }
                                    )
            elif mode == "joystick_move":
                if source not in STICK_SOURCE:
                    raise VdfError(
                        f"{filename}: unexpected joystick_move source {source!r} in group {gid}"
                    )
                if not isinstance(gameactions, VdfNode) or not gameactions.pairs:
                    raise VdfError(f"{filename}: group {gid} joystick_move has no gameactions")
                for set_name, action_name in gameactions.pairs:
                    bindings.append(
                        {
                            "preset": preset_name,
                            "source": STICK_SOURCE[source],
                            "kind": "stick_analog",
                            "direction": "none",
                            "set": str(set_name),
                            "action": str(action_name),
                        }
                    )
            elif mode == "absolute_mouse":
                if not isinstance(inputs, VdfNode):
                    raise VdfError(f"{filename}: group {gid} absolute_mouse has no inputs")
                for input_name, input_node in inputs.pairs:
                    for act in input_node.getall("activators"):
                        for _act_name, act_node in act.pairs:
                            for bnode in act_node.getall("bindings"):
                                for _bk, bv in bnode.pairs:
                                    extras.append(
                                        {
                                            "preset": preset_name,
                                            "source": "right_trackpad",
                                            "input": input_name,
                                            "binding": str(bv),
                                        }
                                    )
            else:
                raise VdfError(f"{filename}: unsupported group mode {mode!r} (group {gid})")

    # Deduplicate and sort canonical bindings deterministically.
    def binding_key(b: dict):
        return (
            b["preset"],
            KIND_ORDER[b["kind"]],
            b["source"],
            b["direction"],
            b["set"],
            b["action"],
        )

    unique = {binding_key(b): b for b in bindings}
    canonical = [unique[k] for k in sorted(unique)]
    extras_sorted = sorted(extras, key=lambda e: (e["preset"], e["source"], e["input"], e["binding"]))
    return canonical, extras_sorted


def extract(steaminput_dir: Path) -> dict:
    manifest_path = steaminput_dir / MANIFEST_FILENAME
    manifest_bytes = manifest_path.read_bytes()
    manifest = parse_manifest_text(manifest_bytes.decode("utf-8"))

    controller_files = []
    controller_mappings = []
    canonical_bindings = None
    canonical_source = None

    seen_paths = set()
    for cfg in manifest["configurations"]:
        path = cfg["path"]
        seen_paths.add(path)
        cpath = steaminput_dir / path
        if not cpath.is_file():
            raise FileNotFoundError(f"controller VDF missing from cache: {cpath}")
        raw = cpath.read_bytes()
        parsed = parse_controller_text(raw.decode("utf-8"), path)
        if parsed["controller_type"] != cfg["controller_type"]:
            raise VdfError(
                f"{path}: controller_type {parsed['controller_type']!r} != manifest {cfg['controller_type']!r}"
            )
        canonical, extras = extract_bindings(parsed)
        if canonical_source is None:
            canonical_source = path
            canonical_bindings = canonical
        elif canonical != canonical_bindings:
            raise VdfError(
                f"{path}: canonical bindings differ from {canonical_source}; refusing to flatten"
            )
        controller_files.append(
            {
                "file": path,
                "controller_type": parsed["controller_type"],
                "title": parsed["title"],
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
                "version": parsed["version"],
                "revision": parsed["revision"],
                "preset_names": [p["name"] for p in parsed["presets"]],
            }
        )
        controller_mappings.append(
            {
                "file": path,
                "controller_type": parsed["controller_type"],
                "title": parsed["title"],
                "sha256": sha256_bytes(raw),
                "preset_names": [p["name"] for p in parsed["presets"]],
                "extra_bindings": extras,
            }
        )

    # Any extra *.vdf in the folder that the manifest did not reference is suspicious.
    discovered = sorted(p.name for p in steaminput_dir.glob("*.vdf"))
    unreferenced = [name for name in discovered if name != MANIFEST_FILENAME and name not in seen_paths]
    if unreferenced:
        raise VdfError(f"unreferenced controller VDF(s) in cache folder: {unreferenced}")
    if len(controller_files) != EXPECTED_CONTROLLER_COUNT:
        raise VdfError(
            f"expected {EXPECTED_CONTROLLER_COUNT} controller VDFs, found {len(controller_files)}"
        )

    return {
        "schema": SCHEMA,
        "source": {
            "manifest_file": MANIFEST_FILENAME,
            "manifest_bytes": len(manifest_bytes),
            "manifest_sha256": sha256_bytes(manifest_bytes),
            "cache_relative_dir": STEAMINPUT_SUBPATH.as_posix(),
            "controller_count": len(controller_files),
        },
        "action_sets": manifest["action_sets"],
        "localization": manifest["localization"],
        "configurations": manifest["configurations"],
        "controller_files": controller_files,
        "controller_mappings": controller_mappings,
        "canonical_bindings": canonical_bindings,
    }


def render_json(manifest: dict) -> str:
    return json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"


def cpp_str(value: str) -> str:
    # Emit ASCII-only ordinary string literals containing UTF-8 bytes escaped
    # as \xNN for MSVC/Linux portability. Do not use the u8 prefix here: in
    # C++20 u8 literals have type const char8_t* and cannot initialize the
    # generated const char* fields, while ordinary literals work in C++17 and
    # C++20. Hex escapes consume unlimited hex digits, so close and reopen the
    # literal after each non-ASCII byte run.
    out = ['"']
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            for b in ch.encode("utf-8"):
                out.append(f"\\x{b:02x}")
            # \x consumes unlimited hex digits; close and reopen to be safe.
            out.append('" "')
    out.append('"')
    return "".join(out)


def cpp_enum_source(source: str) -> str:
    mapping = {
        "button_a": "ButtonA",
        "button_b": "ButtonB",
        "dpad_north": "DpadNorth",
        "dpad_south": "DpadSouth",
        "dpad_east": "DpadEast",
        "dpad_west": "DpadWest",
        "left_bumper": "LeftBumper",
        "right_bumper": "RightBumper",
        "button_escape": "ButtonEscape",
        "left_stick": "LeftStick",
        "right_stick": "RightStick",
    }
    return mapping[source]


def cpp_enum_direction(direction: str) -> str:
    return {"none": "None", "up": "Up", "down": "Down", "left": "Left", "right": "Right"}[direction]


def cpp_enum_kind(kind: str) -> str:
    return {"button": "Button", "stick_digital": "StickDigital", "stick_analog": "StickAnalog"}[kind]


def render_header(manifest: dict) -> str:
    lines: list[str] = []
    add = lines.append
    add("// Generated by tools/input/extract_steaminput_manifest.py. DO NOT EDIT.")
    add("// Source: original game cache Config/SteamInput (external; never committed).")
    add("#pragma once")
    add("")
    add("#include <cstddef>")
    add("#include <cstdint>")
    add("")
    add("namespace dg::input::generated {")
    add("")
    add(f"inline constexpr const char* kSchema = {cpp_str(manifest['schema'])};")
    src = manifest["source"]
    add(f"inline constexpr const char* kManifestFile = {cpp_str(src['manifest_file'])};")
    add(f"inline constexpr const char* kManifestSha256 = {cpp_str(src['manifest_sha256'])};")
    add(f"inline constexpr std::size_t kManifestBytes = {src['manifest_bytes']}u;")
    add(f"inline constexpr std::size_t kControllerCount = {src['controller_count']}u;")
    add("")
    add("struct LocalizedString {")
    add("  const char* key;")
    add("  const char* english;")
    add("  const char* japanese;")
    add("};")
    add("inline constexpr LocalizedString kLocalization[] = {")
    en = manifest["localization"].get("english", {})
    ja = manifest["localization"].get("japanese", {})
    for key in en:
        add(f"  {{{cpp_str(key)}, {cpp_str(en[key])}, {cpp_str(ja.get(key, ''))}}},")
    add("};")
    add("inline constexpr std::size_t kLocalizationCount =")
    add("    sizeof(kLocalization) / sizeof(kLocalization[0]);")
    add("")
    add("struct ActionSetInfo {")
    add("  const char* name;")
    add("  const char* title_key;")
    add("  const char* title_english;")
    add("  const char* title_japanese;")
    add("  bool legacy_set;")
    add("};")
    add("inline constexpr ActionSetInfo kActionSets[] = {")
    for s in manifest["action_sets"]:
        legacy = "true" if s["legacy_set"] else "false"
        add(
            f"  {{{cpp_str(s['name'])}, {cpp_str(s['title_key'])}, "
            f"{cpp_str(s['title_english'])}, {cpp_str(s['title_japanese'])}, {legacy}}},"
        )
    add("};")
    add("inline constexpr std::size_t kActionSetCount =")
    add("    sizeof(kActionSets) / sizeof(kActionSets[0]);")
    add("")
    add("enum class ActionKind : std::uint8_t { Button = 0, StickPadGyro = 1 };")
    add("")
    add("struct VdfActionInfo {")
    add("  const char* set_name;")
    add("  const char* name;")
    add("  ActionKind kind;")
    add("  const char* title_key;")
    add("  const char* title_english;")
    add("  const char* title_japanese;")
    add("  const char* input_mode;")
    add("};")
    add("inline constexpr VdfActionInfo kVdfActions[] = {")
    for s in manifest["action_sets"]:
        for a in s["actions"]:
            kind = "ActionKind::StickPadGyro" if a["kind"] == "StickPadGyro" else "ActionKind::Button"
            add(
                f"  {{{cpp_str(s['name'])}, {cpp_str(a['name'])}, {kind}, "
                f"{cpp_str(a['title_key'])}, {cpp_str(a['title_english'])}, "
                f"{cpp_str(a['title_japanese'])}, {cpp_str(a['input_mode'])}}},"
            )
    add("};")
    add("inline constexpr std::size_t kVdfActionCount =")
    add("    sizeof(kVdfActions) / sizeof(kVdfActions[0]);")
    add("")
    add("enum class BindingSource : std::uint8_t {")
    add("  ButtonA = 0,")
    add("  ButtonB,")
    add("  DpadNorth,")
    add("  DpadSouth,")
    add("  DpadEast,")
    add("  DpadWest,")
    add("  LeftBumper,")
    add("  RightBumper,")
    add("  ButtonEscape,")
    add("  LeftStick,")
    add("  RightStick,")
    add("};")
    add("")
    add("enum class BindingKind : std::uint8_t { Button = 0, StickDigital = 1, StickAnalog = 2 };")
    add("")
    add("enum class BindingDirection : std::uint8_t { None = 0, Up, Down, Left, Right };")
    add("")
    add("struct PadBinding {")
    add("  const char* preset;")
    add("  BindingSource source;")
    add("  BindingKind kind;")
    add("  BindingDirection direction;")
    add("  const char* set_name;")
    add("  const char* action_name;")
    add("};")
    add("inline constexpr PadBinding kPadBindings[] = {")
    for b in manifest["canonical_bindings"]:
        add(
            f"  {{{cpp_str(b['preset'])}, BindingSource::{cpp_enum_source(b['source'])}, "
            f"BindingKind::{cpp_enum_kind(b['kind'])}, "
            f"BindingDirection::{cpp_enum_direction(b['direction'])}, "
            f"{cpp_str(b['set'])}, {cpp_str(b['action'])}}},"
        )
    add("};")
    add("inline constexpr std::size_t kPadBindingCount =")
    add("    sizeof(kPadBindings) / sizeof(kPadBindings[0]);")
    add("")
    add("struct ControllerFileInfo {")
    add("  const char* file;")
    add("  const char* controller_type;")
    add("  const char* title;")
    add("  const char* sha256;")
    add("  std::size_t bytes;")
    add("  const char* version;")
    add("  const char* revision;")
    add("};")
    add("inline constexpr ControllerFileInfo kControllerFiles[] = {")
    for c in manifest["controller_files"]:
        add(
            f"  {{{cpp_str(c['file'])}, {cpp_str(c['controller_type'])}, {cpp_str(c['title'])}, "
            f"{cpp_str(c['sha256'])}, {c['bytes']}u, {cpp_str(c['version'])}, {cpp_str(c['revision'])}}},"
        )
    add("};")
    add("inline constexpr std::size_t kControllerFileCount =")
    add("    sizeof(kControllerFiles) / sizeof(kControllerFiles[0]);")
    add("")
    add("}  // namespace dg::input::generated")
    add("")
    return "\n".join(lines)


def summary_text(manifest: dict) -> str:
    lines = [
        f"schema: {manifest['schema']}",
        f"manifest: {manifest['source']['manifest_file']} bytes={manifest['source']['manifest_bytes']} sha256={manifest['source']['manifest_sha256']}",
        f"controller_files: {manifest['source']['controller_count']}",
    ]
    for s in manifest["action_sets"]:
        lines.append(
            f"action_set {s['name']}: {len(s['actions'])} actions "
            f"(title={s['title_english']!r}, legacy={s['legacy_set']})"
        )
    lines.append(f"canonical_bindings: {len(manifest['canonical_bindings'])}")
    for b in manifest["canonical_bindings"]:
        lines.append(
            f"  [{b['preset']}] {b['source']} ({b['kind']},{b['direction']}) -> {b['set']}/{b['action']}"
        )
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cache", default=None, help="original cache root (contains PUKEY_GODDESS_SHOT_TRICK/...)")
    parser.add_argument("--steaminput-dir", default=None, help="direct path to Config/SteamInput")
    parser.add_argument("--json-out", default="data/input/steaminput_manifest.json")
    parser.add_argument("--header-out", default="src/input/steaminput_manifest_generated.hpp")
    parser.add_argument("--check", action="store_true", help="verify outputs are current; do not write")
    parser.add_argument("--summary", action="store_true", help="print binding summary")
    args = parser.parse_args(argv)

    try:
        steaminput_dir = resolve_steaminput_dir(args.cache, args.steaminput_dir)
        manifest = extract(steaminput_dir)
    except (FileNotFoundError, VdfError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    json_text = render_json(manifest)
    header_text = render_header(manifest)

    json_path = Path(args.json_out)
    header_path = Path(args.header_out)

    if args.check:
        problems = []
        for path, expected in ((json_path, json_text), (header_path, header_text)):
            if not path.is_file():
                problems.append(f"missing generated file: {path}")
                continue
            actual = path.read_text(encoding="utf-8")
            if actual.replace("\r\n", "\n") != expected:
                problems.append(f"stale generated file: {path}")
        if problems:
            for p in problems:
                print(f"ERROR: {p}", file=sys.stderr)
            return 1
        print(f"OK manifest extraction up to date ({steaminput_dir})")
    else:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        header_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json_text, encoding="utf-8", newline="\n")
        header_path.write_text(header_text, encoding="utf-8", newline="\n")
        print(f"wrote {json_path} ({len(json_text.encode('utf-8'))} bytes)")
        print(f"wrote {header_path} ({len(header_text.encode('utf-8'))} bytes)")

    if args.summary:
        print(summary_text(manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
