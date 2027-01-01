#!/usr/bin/env python3
"""Build analysis/gameplay/classes.json for Drunken Goddess Reflux (task b01).

Combines three independent, reproducible evidence sources:

1. Native UE reflection registrations mined from the shipping executable
   ``PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe``.  Every UClass/UStruct
   registration record in ``.rdata`` has the 0x20-byte layout
   ``[registration_func_va, name_string_va, class_slot_va, 0]`` with a UTF-16
   null-terminated name in ``.rdata``.  UClass registration functions reference
   their static-class thunks (``33 c9 e9 rel32`` -> another class registration
   function), giving package (``/Script/...``) and direct superclass evidence.
   All 533 ``/Script/Bacchus`` classes and 56 ``/Script/ChobiScript`` classes
   are resolved; 103 structs and 51 enums (no thunks) are recorded separately.
2. ``analysis/gameplay/blueprint_probe.json`` (tools/ue5/blueprint_probe),
   which loads all cooked packages with CUE4Parse and reads the exact cooked
   superclass of every Blueprint/WidgetBlueprint generated class from its CDO
   export's ``Class.Super``.
3. ``analysis/gameplay/asset_probe.json`` (tools/ue5/cue4parse_probe) for the
   full cooked package census, data-asset classes and asset-family counts, plus
   ``analysis/iostore/packages.jsonl`` for package prefix counts.

Only derived metadata is written; no original game bytes are copied.

Usage (from the repo root):

    python tools/gameplay/extract_classes.py

    python tools/gameplay/extract_classes.py \
        --exe "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
        --out analysis/gameplay/classes.json

Deterministic: no timestamps, all collections sorted, LF newlines.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.gameplay.classes/1"
TOOL = "tools/gameplay/extract_classes.py"
TOOL_VERSION = "1.0.0"

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
REPO_ROOT = Path(__file__).resolve().parents[2]

NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
ENGINE_MODULES = {
    "/Script/Engine",
    "/Script/CoreUObject",
    "/Script/UMG",
    "/Script/GameplayAbilities",
    "/Script/GameplayTasks",
    "/Script/EnhancedInput",
    "/Script/GameplayCameras",
    "/Script/DeveloperSettings",
    "/Script/ModelViewViewModel",
    "/Script/PaperZD",
    "/Script/TargetingSystem",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def runtime_name(record_name: str) -> str:
    """UE strips a leading U/A from reflected class record names."""
    if len(record_name) > 1 and record_name[0] in "UA" and record_name[1].isupper():
        return record_name[1:]
    return record_name


class PEImage:
    """Minimal PE32+ section reader (no external dependencies)."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
        if data[e_lfanew : e_lfanew + 4] != b"PE\0\0":
            raise ValueError("not a PE file (missing PE signature)")
        self.coff_off = e_lfanew + 4
        self.machine, self.num_sections = struct.unpack_from("<HH", data, self.coff_off)
        opt_size = struct.unpack_from("<H", data, self.coff_off + 16)[0]
        opt = self.coff_off + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic == 0x20B:
            self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        elif magic == 0x10B:
            self.image_base = struct.unpack_from("<I", data, opt + 28)[0]
        else:
            raise ValueError(f"unsupported optional header magic {magic:#x}")
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.sections = {}
        sec_off = opt + opt_size
        for i in range(self.num_sections):
            base = sec_off + i * 40
            raw_name = data[base : base + 8].split(b"\0", 1)[0].decode("ascii", "replace")
            vsize, vaddr, raw_size, raw_off = struct.unpack_from("<IIII", data, base + 8)
            self.sections[raw_name] = {
                "name": raw_name,
                "va": vaddr,
                "vsize": vsize,
                "raw_offset": raw_off,
                "raw_size": raw_size,
            }
        for req in (".text", ".rdata", ".data", ".pdata"):
            if req not in self.sections:
                raise ValueError(f"expected PE section {req} not found")

    def rva_to_offset(self, rva: int) -> int | None:
        for sec in self.sections.values():
            if sec["va"] <= rva < sec["va"] + sec["raw_size"]:
                return sec["raw_offset"] + (rva - sec["va"])
        return None

    def va_to_offset(self, va: int) -> int | None:
        return self.rva_to_offset(va - self.image_base)

    def read_utf16z_va(self, va: int, max_chars: int = 260) -> str | None:
        off = self.va_to_offset(va)
        if off is None:
            return None
        max_bytes = max_chars * 2
        chunk = self.data[off : off + max_bytes]
        end = 0
        while end + 1 < len(chunk):
            if chunk[end] == 0 and chunk[end + 1] == 0:
                break
            end += 2
        if end + 1 >= len(chunk):
            return None
        try:
            return chunk[:end].decode("utf-16le")
        except UnicodeDecodeError:
            return None


def scan_reflection_registrations(pe: PEImage):
    """Scan .rdata for [func_va, name_va, class_slot_va, 0] records."""
    data = pe.data
    text = pe.sections[".text"]
    rdata = pe.sections[".rdata"]
    data_sec = pe.sections[".data"]
    ib = pe.image_base
    text_lo, text_hi = ib + text["va"], ib + text["va"] + text["vsize"]
    rdata_lo, rdata_hi = ib + rdata["va"], ib + rdata["va"] + rdata["vsize"]
    # Uninitialized (BSS) tail of .data: starts after the raw-initialized part.
    bss_lo = ib + data_sec["va"] + data_sec["raw_size"]
    bss_hi = ib + data_sec["va"] + data_sec["vsize"]
    raw_off = rdata["raw_offset"]
    raw_size = rdata["raw_size"]
    records = {}
    for off in range(0, raw_size - 0x20, 8):
        func_va, name_va, slot_va, zero = struct.unpack_from("<QQQQ", data, raw_off + off)
        if zero != 0:
            continue
        if not (text_lo <= func_va < text_hi):
            continue
        if not (rdata_lo <= name_va < rdata_hi):
            continue
        if not (bss_lo <= slot_va < bss_hi):
            continue
        name = pe.read_utf16z_va(name_va)
        if not name or not NAME_RE.fullmatch(name):
            continue
        if name in records:
            raise ValueError(f"duplicate registration record name {name!r}")
        records[name] = {
            "name": name,
            "func_va": func_va,
            "name_va": name_va,
            "slot_va": slot_va,
            "record_file_offset": raw_off + off,
            "record_rva": rdata["va"] + off,
        }
    return records


def parse_function_sizes(pe: PEImage):
    """Map function VA -> byte length using the .pdata RUNTIME_FUNCTION table."""
    data = pe.data
    text = pe.sections[".text"]
    pdata = pe.sections[".pdata"]
    ib = pe.image_base
    text_lo = text["va"]
    text_hi = text["va"] + text["vsize"]
    sizes = {}
    count = pdata["raw_size"] // 12
    for i in range(count):
        begin, end, _unwind = struct.unpack_from("<III", data, pdata["raw_offset"] + i * 12)
        if not begin or end <= begin:
            continue
        if text_lo <= begin < text_hi and end <= text_hi:
            sizes[ib + begin] = end - begin
    return sizes, count


def extract_metadata(pe: PEImage, records: dict, func_sizes: dict):
    """For each record, extract static-class thunk references and module LEA."""
    data = pe.data
    text = pe.sections[".text"]
    ib = pe.image_base
    func_to_record = {rec["func_va"]: name for name, rec in records.items()}
    if len(func_to_record) != len(records):
        raise ValueError("duplicate registration function addresses encountered")
    text_lo, text_hi = text["va"], text["va"] + text["vsize"]

    result = {}
    for name in sorted(records):
        rec = records[name]
        func = rec["func_va"]
        size = func_sizes.get(func, 0)
        file_off = pe.va_to_offset(func)
        thunks = []
        module = None
        module_va = None
        if file_off is not None and size >= 8:
            end = file_off + size
            k = 0
            while k < size - 7:
                b0 = data[file_off + k]
                if b0 in (0x48, 0x4C) and data[file_off + k + 1] == 0x8D and (data[file_off + k + 2] & 0xC7) == 0x05:
                    disp = struct.unpack_from("<i", data, file_off + k + 3)[0]
                    target = func + k + 7 + disp
                    toff = pe.va_to_offset(target)
                    if toff is not None and toff + 8 <= len(data):
                        head = data[toff : toff + 3]
                        if head == b"\x33\xc9\xe9":
                            rel = struct.unpack_from("<i", data, toff + 3)[0]
                            jump_target = target + 7 + rel
                            target_rec = func_to_record.get(jump_target)
                            if target_rec is not None:
                                thunks.append(
                                    {
                                        "thunk_va": hex(target),
                                        "registration_target_va": hex(jump_target),
                                        "record_name": target_rec,
                                        "runtime_name": runtime_name(target_rec),
                                    }
                                )
                        elif module is None:
                            s = pe.read_utf16z_va(target)
                            if s and s.startswith("/Script/"):
                                module = s
                                module_va = hex(target)
                    k += 1
                else:
                    k += 1
        result[name] = {
            "func_va": func,
            "func_rva": func - ib,
            "size": size,
            "thunks": thunks,
            "module": module,
            "module_va": module_va,
        }
    return result


def module_origin(module: str | None) -> str | None:
    if not module:
        return None
    if module == "/Script/Bacchus":
        return "bacchus"
    if module == "/Script/ChobiScript":
        return "chobiscript"
    if module in ENGINE_MODULES:
        return "engine"
    return "plugin"


def classify_class(name: str, chain_runtime: list[str], chain_records: list[str], module: str):
    """Assign a structural primary category and functional tags."""
    cset = set(chain_runtime)
    cat = "object_helper"
    if cset & {"GameModeBase", "PlayerController", "WorldSettings", "GameplayCamerasPlayerCameraManager"}:
        cat = "gameplay_framework"
    elif "SaveGame" in cset:
        cat = "save_game"
    elif cset & {"UserWidget", "TextBlock"}:
        cat = "ui_widget"
    elif cset & {"GameInstanceSubsystem", "WorldSubsystem", "EngineSubsystem", "TickableWorldSubsystem"}:
        cat = "subsystem"
    elif cset & {"DeveloperSettings", "GameUserSettings"}:
        cat = "settings"
    elif cset & {
        "GameplayAbility",
        "AbilityTask",
        "AbilitySystemComponent",
        "GameplayTasksComponent",
        "GameplayTask",
        "TargetingTask",
        "TargetingFilterTask_BasicFilterTemplate",
    }:
        cat = "ability"
    elif ("BCS_InstancedObject" in cset and name != "BCS_InstancedObject") or name == "BCS_InstancedObject":
        cat = "effect" if name != "BCS_InstancedObject" else "object_helper"
    elif (
        cset & {"CBS_Command", "CBS_Condition", "CBS_ExecutionContext", "BCS_EventScriptCommand", "BCS_EventScriptCondition"}
        or name == "CBS_ScriptAsset"
    ):
        cat = "event_script"
    elif "DataAsset" in cset:
        cat = "data_asset"
    elif "BlueprintFunctionLibrary" in cset:
        cat = "function_library"
    elif "BlueprintAsyncActionBase" in cset:
        cat = "async_action"
    elif "InputModifier" in cset:
        cat = "input"
    elif cset & {"ActorComponent", "SceneComponent"}:
        cat = "component"
    elif cset & {"Actor", "Pawn", "Character", "Controller", "Info"}:
        cat = "actor"
    elif "MVVMViewModelBase" in cset:
        cat = "view_model"
    elif "Interface" in cset:
        cat = "interface"
    elif "SoundEffectSubmixPreset" in cset:
        cat = "audio_support"
    elif "AssetUserData" in cset:
        cat = "rendering_support"
    elif "DPICustomScalingRule" in cset:
        cat = "ui_support"
    elif "PaperZDAnimInstance" in cset:
        cat = "animation"

    tags = set()
    tokens = set(name.split("_"))
    if cat in {"ui_widget", "ui_support", "view_model"} or cset & {"UINavWidget", "UINavComponent", "TextBlock"}:
        tags.add("ui")
    if cset & {"UINavWidget", "UINavComponent", "UINavHorizontalComponent", "UINavSectionButton", "UINavSlider"}:
        tags.add("ui_navigation")
    if (
        "Ability" in name
        or name.startswith("BCS_GA_")
        or cset & {"GameplayAbility", "AbilityTask", "AbilitySystemComponent", "TargetingTask"}
    ):
        tags.add("ability")
    if "Skill" in name:
        tags.add("skill")
    if cat == "effect" or "Effect" in name:
        tags.add("effect")
    if "Reward" in name:
        tags.add("reward")
    if "EventScript" in name or "Chobi" in name or module == "/Script/ChobiScript" or cset & {
        "CBS_Command",
        "CBS_Condition",
        "CBS_ExecutionContext",
    }:
        tags.add("event_script")
    if "Chobi" in name or module == "/Script/ChobiScript":
        tags.add("chobi")
    if (
        any(t in {"Audio", "Sound", "BGM", "SE", "Voice", "Submix"} for t in tokens)
        or "Audio" in name
        or "Sound" in name
        or "BGM" in name
        or "Voice" in name
    ):
        tags.add("audio")
    if any(
        key in name
        for key in ("Drink", "Glass", "Board", "Bartender", "Drunk", "Alcohol")
    ):
        tags.add("drink_board")
    if "Fam" in name:
        tags.add("fam")
    if "SearchMode" in name:
        tags.add("search_mode")
    if "MainGame" in name or "GamePhase" in name:
        tags.add("main_game")
    if "Achievement" in name:
        tags.add("achievement")
    if "Save" in name:
        tags.add("save")
    if "Input" in name or "LookSettings" in name:
        tags.add("input")
    if any(k in name for k in ("Movie", "Media", "Flipbook", "Comic")):
        tags.add("media")
    if "StaffRoll" in name:
        tags.add("staff_roll")
    if (
        name
        in {
            "BCS_ImGuiEditorSubsystem",
            "BCS_MCPTestDriver",
            "BCS_DebugFuncLibrary",
            "BCS_DemoBuildLibrary",
            "BCS_DeveloperSettings_Debug",
            "BCS_DeveloperSettings_Demo",
        }
        or "Test" in name
    ):
        tags.add("developer_tooling")
    if "Test" in name:
        tags.add("test")
    if "Localiz" in name or "Localized" in name:
        tags.add("localization")
    if "Dialogue" in name:
        tags.add("dialogue")
    if "Camera" in name or "Look" in name:
        tags.add("camera")
    if cat in {"data_asset", "save_game", "settings"}:
        tags.add("content_or_config")
    if cat == "subsystem":
        tags.add("subsystem")
    return cat, sorted(tags)


def subsystem_scope(chain_runtime: list[str]) -> str | None:
    cset = set(chain_runtime)
    if "GameInstanceSubsystem" in cset:
        return "game_instance"
    if "EngineSubsystem" in cset:
        return "engine"
    if "TickableWorldSubsystem" in cset:
        return "world_tickable"
    if "WorldSubsystem" in cset:
        return "world"
    return None


def package_path_from_file(rel: str) -> str:
    no_ext = rel
    for ext in (".uasset", ".umap"):
        if no_ext.endswith(ext):
            no_ext = no_ext[: -len(ext)]
            break
    parts = no_ext.split("/")
    if parts[0] in ("Bacchus", "_Fab"):
        return "/Game/" + no_ext
    if len(parts) >= 2 and parts[0] == "Engine" and parts[1] == "Content":
        return "/Engine/" + "/".join(parts[2:])
    if len(parts) >= 2 and parts[0] == "Plugins":
        # e.g. Plugins/UINavigation/Content/... -> /UINavigation/...
        if len(parts) >= 3 and parts[2] == "Content":
            return "/" + parts[1] + "/" + "/".join(parts[3:])
        return "/" + "/".join(parts[1:])
    return "/" + no_ext


def load_blueprint_probe(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc, sha256_bytes(path.read_bytes())


def load_asset_probe(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    return doc, sha256_bytes(path.read_bytes())


def load_packages(path: Path):
    pkgs = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                pkgs.append(json.loads(line))
    return pkgs, sha256_bytes(path.read_bytes())


def build_classes(args):
    exe_path = Path(args.exe)
    if not exe_path.is_file():
        raise SystemExit(f"shipping executable not found: {exe_path}")
    exe_bytes = exe_path.read_bytes()
    exe_sha = sha256_bytes(exe_bytes)
    pe = PEImage(exe_bytes)
    records = scan_reflection_registrations(pe)
    func_sizes, runtime_function_count = parse_function_sizes(pe)
    meta = extract_metadata(pe, records, func_sizes)

    # Runtime-name map: unique across all 13,525 records (validated below).
    runtime_to_record = {}
    runtime_collisions = []
    for rec_name in records:
        rt = runtime_name(rec_name)
        if rt in runtime_to_record:
            runtime_collisions.append(rt)
        else:
            runtime_to_record[rt] = rec_name

    def parent_record(rec_name: str):
        if rec_name == "UObject":
            return None
        thunks = meta[rec_name]["thunks"]
        if not thunks:
            return None
        parent = thunks[-1]["record_name"]
        if parent == rec_name:
            return None
        return parent

    chain_cache = {}

    def chain_records(rec_name: str):
        if rec_name in chain_cache:
            return chain_cache[rec_name]
        out = []
        seen = set()
        cur = rec_name
        while cur and cur not in seen and len(out) < 32:
            seen.add(cur)
            out.append(cur)
            cur = parent_record(cur)
        chain_cache[rec_name] = out
        return out

    def chain_runtime(rec_name: str):
        return [runtime_name(x) for x in chain_records(rec_name)]

    bacchus_records = sorted(n for n in records if n.startswith(("UBCS_", "ABCS_")))
    chobi_records = sorted(n for n in records if n.startswith("UCBS_"))
    struct_records = sorted(n for n in records if n.startswith("BCS_") and not n.startswith(("UBCS_", "ABCS_")))
    enum_records = sorted(n for n in records if n.startswith("EBCS_"))

    # Validate every target class has registration metadata, thunks and module.
    validation = {
        "pe_image_base": hex(pe.image_base),
        "pe_sections": {
            k: {
                "rva": hex(v["va"]),
                "vsize": hex(v["vsize"]),
                "raw_offset": hex(v["raw_offset"]),
                "raw_size": hex(v["raw_size"]),
            }
            for k, v in sorted(pe.sections.items())
        },
        "registration_records_scanned_in_rdata": len(records),
        "runtime_name_collisions": len(runtime_collisions),
        "pdata_runtime_functions": runtime_function_count,
        "pdata_function_sizes_extracted": len(func_sizes),
        "bacchus_classes_expected": 533,
        "bacchus_classes_found": len(bacchus_records),
        "chobiscript_classes_found": len(chobi_records),
        "bacchus_struct_records_found": len(struct_records),
        "bacchus_enum_records_found": len(enum_records),
    }

    # Pre-build all native BCS/Chobi class entries.
    class_records = bacchus_records + chobi_records
    target_set = set(class_records)
    parent_errors = []
    module_errors = []
    missing_sizes = []
    for rec_name in class_records:
        m = meta[rec_name]
        if m["size"] == 0:
            missing_sizes.append(rec_name)
        if m["module"] is None:
            module_errors.append(rec_name)
        if parent_record(rec_name) is None or parent_record(rec_name) not in records:
            parent_errors.append(rec_name)
    validation.update(
        {
            "target_classes_missing_function_size": missing_sizes,
            "target_classes_missing_module_lea": module_errors,
            "target_classes_unresolved_parent": parent_errors,
        }
    )

    # External base classes referenced anywhere in target chains.
    external_records = set()
    for rec_name in class_records:
        for anc in chain_records(rec_name):
            if anc not in target_set:
                external_records.add(anc)
    external_records = sorted(external_records)

    def make_reflection(rec_name: str):
        m = meta[rec_name]
        r = records[rec_name]
        return {
            "registration_func_va": hex(m["func_va"]),
            "function_size_bytes": m["size"],
            "record_file_offset": hex(r["record_file_offset"]),
            "class_slot_va": hex(r["slot_va"]),
            "static_class_thunk_records": [t["record_name"] for t in m["thunks"]],
        }

    native_entries = []
    for rec_name in class_records:
        rt = runtime_name(rec_name)
        chain_rec = chain_records(rec_name)
        chain_rt = [runtime_name(x) for x in chain_rec]
        mod = meta[rec_name]["module"]
        p_rec = parent_record(rec_name)
        p_rt = runtime_name(p_rec) if p_rec else None
        p_mod = meta[p_rec]["module"] if p_rec else None
        cat, tags = classify_class(rt, chain_rt, chain_rec, mod)
        entry = {
            "name": rt,
            "record_name": rec_name,
            "kind": "actor_class" if rec_name.startswith("ABCS_") else "object_class",
            "module": mod,
            "category": cat,
            "tags": tags,
            "parent": p_rt,
            "parent_record_name": p_rec,
            "parent_module": p_mod,
            "parent_origin": module_origin(p_mod),
            "inheritance_chain": chain_rt,
            "reflection": make_reflection(rec_name),
        }
        scope = subsystem_scope(chain_rt)
        if scope:
            entry["subsystem_scope"] = scope
        native_entries.append(entry)

    by_name = {e["name"]: e for e in native_entries}

    # Direct native subclasses (across both modules).
    children_by_record = collections.defaultdict(list)
    for e in native_entries:
        if e["parent_record_name"]:
            children_by_record[e["parent_record_name"]].append(e["name"])
    for e in native_entries:
        e["native_subclasses"] = sorted(children_by_record.get(e["record_name"], []))
        e["related_blueprints"] = []
        e["related_data_assets"] = []

    # Blueprint probe processing.
    bp_doc, bp_sha = load_blueprint_probe(Path(args.blueprint_probe))
    bp_raw_entries = bp_doc["entries"]
    bp_by_generated = {e["generated_class"]: e for e in bp_raw_entries}
    bp_entries = []
    bp_unresolved_parent = []
    native_parent_category_map = {
        "Actor": "actor",
        "Pawn": "actor",
        "Character": "actor",
        "StaticMeshActor": "actor",
        "LevelScriptActor": "level_script_actor",
        "UserWidget": "ui_widget",
        "UINavComponent": "ui_widget",
        "UINavHorizontalComponent": "ui_widget",
        "UINavSectionButton": "ui_widget",
        "UINavSlider": "ui_widget",
        "CommonUserWidget": "ui_widget",
        "LevelSequenceDirector": "level_sequence",
        "CameraShakeBase": "camera_effect",
        "BlueprintFunctionLibrary": "function_library",
        "Interface": "interface",
        "BlueprintCameraDirectorEvaluator": "camera",
        "Object": "object_helper",
    }
    for raw in sorted(bp_raw_entries, key=lambda x: x["asset"]):
        gen = raw["generated_class"]
        kind = raw["kind"]
        cur_parent = raw["parent"]
        chain = [gen]
        seen = {gen}
        bp_chain = []
        nearest_native_rt = None
        nearest_native_rec = None
        parent_record_name = None
        parent_module = None
        parent_kind = "native_or_engine_class"
        # Walk through Blueprint-to-Blueprint parents until a native/engine class.
        guard = 0
        cur = raw
        while guard < 16:
            guard += 1
            par = cur["parent"]
            if par in bp_by_generated and par not in seen:
                chain.append(par)
                seen.add(par)
                bp_chain.append(par)
                cur = bp_by_generated[par]
                continue
            # Native/engine parent name expected in exe registration map.
            rec = runtime_to_record.get(par)
            if rec is None:
                bp_unresolved_parent.append({"generated_class": gen, "parent": par})
                chain.append(par)
                parent_kind = "unresolved"
                break
            parent_kind = "blueprint_generated_class" if bp_chain else "native_or_engine_class"
            nearest_native_rt = par
            nearest_native_rec = rec
            parent_record_name = rec
            parent_module = meta[rec]["module"]
            chain.append(par)
            for anc_rt in chain_runtime(rec)[1:]:
                if anc_rt not in chain:
                    chain.append(anc_rt)
            break

        if kind == "widget_blueprint":
            bp_cat = "ui_widget"
        elif nearest_native_rt in by_name:
            bp_cat = by_name[nearest_native_rt]["category"]
        else:
            bp_cat = native_parent_category_map.get(nearest_native_rt, "blueprint_class")

        asset = raw["asset"]
        if asset.startswith("Bacchus/"):
            owner_scope = "Bacchus"
        elif asset.startswith("_Fab/"):
            owner_scope = "Bacchus/_Fab_plugin_content"
        elif asset.startswith("Engine/"):
            owner_scope = "Engine"
        elif asset.startswith("Plugins/"):
            owner_scope = "Plugin"
        else:
            owner_scope = "Other"

        tags = {"blueprint", bp_cat}
        if nearest_native_rt in by_name:
            tags.update(by_name[nearest_native_rt]["tags"])
        if kind == "widget_blueprint":
            tags.add("ui")
        direct_is_blueprint = raw["parent"] in bp_by_generated
        direct_record_name = None if direct_is_blueprint else parent_record_name
        direct_module = None if direct_is_blueprint else parent_module
        nearest_module = meta[nearest_native_rec]["module"] if nearest_native_rec else None
        entry = {
            "asset": asset,
            "package": raw["package"],
            "generated_class": gen,
            "kind": kind,
            "owner_scope": owner_scope,
            "category": bp_cat,
            "tags": sorted(tags),
            "parent": raw["parent"],
            "parent_kind": parent_kind,
            "parent_record_name": direct_record_name,
            "parent_module": direct_module,
            "parent_origin": module_origin(direct_module),
            "nearest_native_class": nearest_native_rt,
            "nearest_native_record_name": nearest_native_rec,
            "nearest_native_module": nearest_module,
            "nearest_native_origin": module_origin(nearest_module),
            "inheritance_chain": chain,
            "blueprint_parent_chain": bp_chain,
            "function_count": raw["function_count"],
            "script_expressions": raw["script_expressions"],
            "export_count": raw["export_count"],
            "evidence": {
                "parent": raw["parent_evidence"],
                "functions": "CUE4Parse cooked exports (function count / script expression count)",
            },
        }
        bp_entries.append(entry)
        if nearest_native_rec and nearest_native_rec in records and nearest_native_rt:
            # Direct parent link only (not transitive Blueprint ancestors).
            if raw["parent"] == nearest_native_rt and nearest_native_rt in by_name:
                by_name[nearest_native_rt]["related_blueprints"].append(raw["package"])

    for e in native_entries:
        e["related_blueprints"] = sorted(set(e["related_blueprints"]))

    # Data assets from asset_probe index.
    asset_doc, asset_sha = load_asset_probe(Path(args.asset_probe))
    data_assets_index = asset_doc["asset_families"]["data_assets"]["index"]
    data_asset_unresolved = []
    linked_data_asset_total = 0
    linked_data_asset_bcs_entries = 0
    linked_data_asset_cbs_script_entries = 0
    unmatched_data_asset_classes = collections.Counter()
    for da in data_assets_index:
        cls_rt = da["class"]
        rec = runtime_to_record.get(cls_rt)
        if rec is None:
            data_asset_unresolved.append({"asset": da["file"], "class": cls_rt})
            # Cooked data assets whose class is not a reflected class in the exe
            # (for example plugin/BP data classes or other native modules).
            unmatched_data_asset_classes[cls_rt] += 1
            continue
        if rec in target_set:
            rt = runtime_name(rec)
            pkg = package_path_from_file(da["file"])
            by_name[rt]["related_data_assets"].append(pkg)
            linked_data_asset_total += 1
            if rec.startswith("UCBS_"):
                linked_data_asset_cbs_script_entries += 1
            else:
                linked_data_asset_bcs_entries += 1
        else:
            unmatched_data_asset_classes[cls_rt] += 1
    for e in native_entries:
        e["related_data_assets"] = sorted(set(e["related_data_assets"]))

    # Struct / enum records (no thunks/module LEA).
    struct_entries = []
    for rec_name in struct_records + enum_records:
        rt = rec_name  # structs/enums are not U/A-prefixed in reflection
        r = records[rec_name]
        m = meta[rec_name]
        struct_entries.append(
            {
                "name": rt,
                "record_name": rec_name,
                "kind": "user_struct" if rec_name.startswith("BCS_") else "user_enum",
                "module": None,
                "module_inferred": "/Script/Bacchus",
                "reflection": {
                    "registration_func_va": hex(m["func_va"]),
                    "function_size_bytes": m["size"],
                    "record_file_offset": hex(r["record_file_offset"]),
                    "class_slot_va": hex(r["slot_va"]),
                    "static_class_thunk_records": [],
                },
                "evidence_note": "no UClass static-class thunk or /Script package LEA in registration function; treated as non-UClass struct/enum reflection record",
            }
        )
    struct_entries.sort(key=lambda x: (x["kind"], x["name"]))

    # External base classes.
    targets_by_ancestor = collections.defaultdict(set)
    for rec_name in class_records:
        for anc in chain_records(rec_name):
            if anc not in target_set:
                targets_by_ancestor[anc].add(rec_name)
    external_entries = []
    for rec_name in external_records:
        rt = runtime_name(rec_name)
        p_rec = parent_record(rec_name)
        chain_rt = chain_runtime(rec_name)
        direct_children = sorted(
            runtime_name(t)
            for t in class_records
            if parent_record(t) == rec_name
        )
        external_entries.append(
            {
                "name": rt,
                "record_name": rec_name,
                "module": meta[rec_name]["module"],
                "origin": module_origin(meta[rec_name]["module"]),
                "parent": runtime_name(p_rec) if p_rec else None,
                "parent_record_name": p_rec,
                "inheritance_chain": chain_rt,
                "direct_bacchus_module_children": direct_children,
                "referenced_by_target_class_ancestor_count": len(targets_by_ancestor[rec_name]),
                "reflection": make_reflection(rec_name),
            }
        )
    external_entries.sort(key=lambda x: (x["module"] or "", x["name"]))

    # Expose shared lists on module-level class entries too (native_entries includes both modules).
    native_bacchus_entries = [e for e in native_entries if e["module"] == "/Script/Bacchus"]
    chobi_entries = [e for e in native_entries if e["module"] == "/Script/ChobiScript"]

    # Widgets / components views.
    widget_native = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "ui_widget")
    ui_nav_components = sorted(
        e["name"]
        for e in native_bacchus_entries
        if any(
            b in e["inheritance_chain"]
            for b in ("UINavComponent", "UINavHorizontalComponent", "UINavSectionButton", "UINavSlider")
        )
    )
    component_native = sorted(
        e["name"] for e in native_bacchus_entries if e["category"] == "component"
    )
    widget_bp_entries = [e for e in bp_entries if e["kind"] == "widget_blueprint"]

    # IoStore package census from existing packages.jsonl.
    packages, packages_sha = load_packages(Path(args.packages))
    bacchus_pkgs = [
        p for p in packages if str(p.get("package_path", "")).startswith("/Game/Bacchus/")
    ]
    prefix_counts = collections.Counter()
    for p in bacchus_pkgs:
        base = p["package_path"].rsplit("/", 1)[-1]
        for pref in ("BP_", "WB_", "GA_", "DA_", "CS_", "DT_"):
            if base.startswith(pref):
                prefix_counts[pref] += 1
                break
    map_packages = sorted(p["package_path"] for p in bacchus_pkgs if p["package_path"].startswith("/Game/Bacchus/Maps/"))

    # ------------------------------------------------------------------
    # Architecture summary (curated lists validated against extracted data)
    # ------------------------------------------------------------------
    def require_native(names):
        missing = [n for n in names if n not in by_name]
        if missing:
            raise AssertionError(f"architecture references unknown native classes: {missing}")
        return names

    def bp_packages_for_parent(parent_runtime):
        return sorted(
            e["package"]
            for e in bp_entries
            if e["parent"] == parent_runtime
        )

    gi_subsystems = sorted(
        e["name"] for e in native_bacchus_entries if e.get("subsystem_scope") == "game_instance"
    )
    world_subsystems = sorted(
        e["name"] for e in native_bacchus_entries if e.get("subsystem_scope") == "world"
    )
    tickable_world_subsystems = sorted(
        e["name"] for e in native_bacchus_entries if e.get("subsystem_scope") == "world_tickable"
    )
    engine_subsystems = sorted(
        e["name"] for e in native_bacchus_entries if e.get("subsystem_scope") == "engine"
    )
    developer_settings = sorted(
        e["name"] for e in native_bacchus_entries if e["category"] == "settings"
    )
    actor_classes_all = sorted(
        e["name"] for e in native_bacchus_entries if e["kind"] == "actor_class"
    )
    category_counts = collections.Counter(e["category"] for e in native_bacchus_entries)
    chobi_category_counts = collections.Counter(e["category"] for e in chobi_entries)
    bp_scope_counts = collections.Counter((e["owner_scope"], e["kind"]) for e in bp_entries)
    bp_parent_counts_bacchus = collections.Counter(
        e["parent"] for e in bp_entries if e["asset"].startswith("Bacchus/")
    )
    bp_parent_native_counts = {
        k: v
        for k, v in sorted(bp_parent_counts_bacchus.items())
        if k in by_name
    }

    commands = sorted(e["name"] for e in native_bacchus_entries if e["name"].startswith("BCS_ChobiCommand"))
    conditions = sorted(e["name"] for e in native_bacchus_entries if e["name"].startswith("BCS_ChobiCondition"))
    event_script_native = sorted(
        e["name"] for e in native_bacchus_entries if e["category"] == "event_script"
    )
    ability_native = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "ability")
    effect_native = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "effect")
    data_asset_classes = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "data_asset")
    function_libraries = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "function_library")
    interfaces = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "interface")
    async_actions = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "async_action")
    save_games = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "save_game")
    view_models = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "view_model")
    object_helpers = sorted(e["name"] for e in native_bacchus_entries if e["category"] == "object_helper")

    # Classes directly extending a non-Bacchus engine/plugin base (structural candidates for thin adapters).
    direct_external_parent = []
    for e in native_bacchus_entries:
        if e["parent_origin"] in ("engine", "plugin"):
            direct_external_parent.append(
                {
                    "name": e["name"],
                    "parent": e["parent"],
                    "parent_module": e["parent_module"],
                    "category": e["category"],
                }
            )
    direct_external_parent.sort(key=lambda x: x["name"])

    # Curated gameplay driver names.
    gameplay_drivers = require_native(
        [
            "BCS_GameModeBase",
            "BCS_PlayerController",
            "BCS_GameplayCamerasPlayerCameraManager",
            "BCS_MainGameDirector",
            "BCS_AudioDirector",
            "BCS_AudioDirector_MainGame",
            "BCS_SearchModeCharacter",
            "BCS_Drinker",
            "BCS_Drinker_Player",
            "BCS_Drinker_Bartender",
            "BCS_Board",
            "BCS_Drink",
            "BCS_DrinkPlacementHandler",
            "BCS_Glass",
            "BCS_GlassPlacementHandler",
            "BCS_SkillItem",
            "BCS_SkillItemPlacementHandler",
            "BCS_InteractObject",
            "BCS_InteractObjectReward",
            "BCS_InteractObject_Rabbit",
            "BCS_DrunkEffectPostProcess",
            "BCS_BootFlowSubsystem",
            "BCS_GamePhaseSubsystem",
            "BCS_MainGameSubsystem",
            "BCS_SearchModeSubsystem",
            "BCS_StatusCheckSubsystem",
            "BCS_GlobalAbilitySystem",
            "BCS_ActorSelectionSubsystem",
            "BCS_DialogueSubsystem",
            "BCS_LevelLookSubsystem",
            "BCS_PlayerProgressSubsystem",
            "BCS_SoulSubsystem",
            "BCS_AchievementSubsystem",
            "BCS_EventScriptSubsystem",
            "BCS_AudioSubsystem",
            "BCS_InputLockSubsystem",
            "BCS_AbilitySystemComponent",
            "BCS_GameplayAbility",
            "BCS_MainGameStateAbility",
            "BCS_SkillGameplayAbility",
            "BCS_FamSkillGameplayAbility",
            "BCS_GA_FamAnimDisplayTransform",
            "BCS_SkillEffect",
            "BCS_RewardEffect",
            "BCS_DrinkEffect",
            "BCS_DrinkResultEffect",
            "BCS_DrawCardEffect",
            "BCS_FamAnimationObject",
            "BCS_ChobiCommand",
            "BCS_ChobiCondition",
            "BCS_ChobiContext",
            "BCS_EventScriptCommand",
            "BCS_EventScriptCondition",
        ]
    )
    for n in gameplay_drivers:
        require_native([n])

    inheritance_examples = []
    for n in [
        "BCS_GameModeBase",
        "BCS_PlayerController",
        "BCS_GameplayCamerasPlayerCameraManager",
        "BCS_MainGameDirector",
        "BCS_SearchModeCharacter",
        "BCS_Drinker_Player",
        "BCS_MenuRootWidget",
        "BCS_GameMenuWidget",
        "BCS_AbilitySystemComponent",
        "BCS_FamSkillGameplayAbility",
        "BCS_ChobiCommand_Dialogue",
        "BCS_EventScriptSubsystem",
        "BCS_MainGameSubsystem",
        "BCS_AudioDirector_MainGame",
    ]:
        inheritance_examples.append({"class": n, "inheritance_chain": by_name[n]["inheritance_chain"]})
    for n in ["CBS_ScriptSubsystem", "CBS_Command_Dialogue"]:
        inheritance_examples.append({"class": n, "inheritance_chain": by_name[n]["inheritance_chain"]})

    # EventScript BP command asset names.
    bp_event_assets = sorted(
        e["package"]
        for e in bp_entries
        if e["asset"].startswith("Bacchus/EventScript/") and e["kind"] == "blueprint"
    )

    cmd_direct = len(by_name["BCS_ChobiCommand"]["native_subclasses"])
    cond_direct = len(by_name["BCS_ChobiCondition"]["native_subclasses"])
    cmds_minus_base = len(commands) - 1
    plumbing_examples = [
        {
            "name": "BCS_WorldSettings",
            "parent": "WorldSettings",
            "reason": "Direct subclass of AWorldSettings; world-level configuration hook.",
        },
        {
            "name": "BCS_GameplayCamerasPlayerCameraManager",
            "parent": "GameplayCamerasPlayerCameraManager",
            "reason": "Direct subclass of AGameplayCamerasPlayerCameraManager; camera-manager extension point.",
        },
        {
            "name": "BCS_GameUserSettings",
            "parent": "GameUserSettings",
            "reason": "Subclass of UGameUserSettings; persisted engine/user settings container.",
        },
        {
            "name": "BCS_DPICustomScalingRule",
            "parent": "DPICustomScalingRule",
            "reason": "Subclass of UDPICustomScalingRule; UMG DPI scaling policy hook.",
        },
        {
            "name": "BCS_TextureArrayFrameMap",
            "parent": "AssetUserData",
            "reason": "Subclass of UAssetUserData; name indicates texture-array frame metadata.",
        },
        {
            "name": "BCS_PaperZDAnimInstance",
            "parent": "PaperZDAnimInstance",
            "reason": "Subclass of UPaperZDAnimInstance; 2D animation instance adapter.",
        },
        {
            "name": "BCS_SubmixEffectVoiceReflectionsPreset",
            "parent": "SoundEffectSubmixPreset",
            "reason": "Subclass of USoundEffectSubmixPreset; audio submix effect preset.",
        },
        {
            "name": "BCS_InputModifier_LookSettings",
            "parent": "InputModifier",
            "reason": "Subclass of UInputModifier; Enhanced Input look-sensitivity modifier.",
        },
        {
            "name": "BCS_MVVMViewModelBase",
            "parent": "MVVMViewModelBase",
            "reason": "Project base adapting UMVVMViewModelBase for 5 concrete BCS_ViewModel_* subclasses.",
        },
        {
            "name": "BCS_MediaPlayerHandler",
            "parent": "Object",
            "reason": "Plain UObject (not an engine media type); name indicates a media-player bridge.",
        },
        {
            "name": "BCS_AchievementBackend",
            "parent": "Object",
            "reason": "Plain UObject abstraction with EOS, Steam, Null and Test backend subclasses.",
        },
    ]
    for ex in plumbing_examples:
        require_native([ex["name"]])
        if by_name[ex["name"]]["parent"] != ex["parent"]:
            raise AssertionError(
                f"plumbing example {ex['name']} parent mismatch: expected {ex['parent']} "
                f"got {by_name[ex['name']]['parent']}"
            )

    architecture = {
        "summary": (
            "The shipped build contains 533 native /Script/Bacchus UClass/actor classes, "
            "56 /Script/ChobiScript scripting-runtime classes, 275 cooked Blueprint generated classes "
            "(267 in /Game/Bacchus: 167 regular + 100 widgets), 103 BCS structs and 51 EBCS enums. "
            "Bacchus is a GameModeBase/PlayerController/Subsystem-driven UE5 project: gameplay rules and "
            "presentation are split across native C++ actors/subsystems/abilities/effects and Blueprint "
            "subclasses for game modes, controllers, map actors, skills, widgets and state abilities. "
            "Story/event flow is implemented as a data-driven ChobiScript VM: 126 CBS_ScriptAsset assets "
            f"drive {len(commands)} BCS_ChobiCommand* classes ({cmds_minus_base} classes besides the base: "
            f"{cmd_direct} direct subclasses of BCS_ChobiCommand plus {cmds_minus_base - cmd_direct} further "
            f"specializations/sibling branches directly under ChobiScript command bases) and {len(conditions)} "
            f"BCS_ChobiCondition* classes ({cond_direct} direct subclasses of BCS_ChobiCondition), all rooted in "
            "/Script/ChobiScript base classes."
        ),
        "framework": {
            "game_mode": {
                "native": "BCS_GameModeBase",
                "parent": "GameModeBase",
                "blueprints": bp_packages_for_parent("BCS_GameModeBase"),
            },
            "player_controller": {
                "native": "BCS_PlayerController",
                "parent": "PlayerController",
                "blueprints": bp_packages_for_parent("BCS_PlayerController"),
            },
            "camera_manager": {
                "native": "BCS_GameplayCamerasPlayerCameraManager",
                "parent": "GameplayCamerasPlayerCameraManager",
                "blueprints": bp_packages_for_parent("BCS_GameplayCamerasPlayerCameraManager"),
            },
            "world_settings": {"native": "BCS_WorldSettings", "parent": "WorldSettings"},
            "game_user_settings": {"native": "BCS_GameUserSettings", "parent": "GameUserSettings"},
            "game_instance_base_subclasses": [],
            "game_state_or_player_state_or_hud_native_subclasses": [],
            "note": (
                "No native BCS subclass of GameInstance, GameState, PlayerState or HUD is present among "
                "the 13,525 exe registration records. Session/phase state is carried by GameInstance/World "
                "subsystems, BCS_MainGameDirector and Blueprint state-ability classes."
            ),
        },
        "directors_pawns_and_world_actors": {
            "all_native_actor_classes": actor_classes_all,
            "directors_and_characters": require_native(
                [
                    "BCS_MainGameDirector",
                    "BCS_AudioDirector",
                    "BCS_AudioDirector_MainGame",
                    "BCS_SearchModeCharacter",
                    "BCS_Drinker",
                    "BCS_Drinker_Player",
                    "BCS_Drinker_Bartender",
                ]
            ),
            "board_drink_glass_skill_interact": require_native(
                [
                    "BCS_Board",
                    "BCS_Drink",
                    "BCS_DrinkPlacementHandler",
                    "BCS_Glass",
                    "BCS_GlassPlacementHandler",
                    "BCS_SkillItem",
                    "BCS_SkillItemPlacementHandler",
                    "BCS_InteractObject",
                    "BCS_InteractObjectReward",
                    "BCS_InteractObject_Rabbit",
                    "BCS_ApproachMessageActor",
                    "BCS_DrunkEffectPostProcess",
                    "BCS_LevelLookSpotLight",
                ]
            ),
            "blueprint_actor_subclasses_of_native_classes": {
                k: bp_packages_for_parent(k)
                for k in sorted(
                    {
                        e["parent"]
                        for e in bp_entries
                        if e["asset"].startswith("Bacchus/") and e["parent"] in by_name and by_name[e["parent"]]["kind"] == "actor_class"
                    }
                )
            },
        },
        "native_components": {
            "classes": component_native,
            "details": [
                {
                    "name": n,
                    "parent": by_name[n]["parent"],
                    "parent_module": by_name[n]["parent_module"],
                }
                for n in component_native
            ],
        },
        "subsystems": {
            "game_instance_subsystems": gi_subsystems,
            "world_subsystems": world_subsystems,
            "tickable_world_subsystems": tickable_world_subsystems,
            "engine_subsystems": engine_subsystems,
            "phase_hierarchy": {
                "base": {"name": "BCS_GamePhaseSubsystem", "chain": by_name["BCS_GamePhaseSubsystem"]["inheritance_chain"]},
                "derived": [
                    {"name": "BCS_MainGameSubsystem", "chain": by_name["BCS_MainGameSubsystem"]["inheritance_chain"]},
                    {"name": "BCS_SearchModeSubsystem", "chain": by_name["BCS_SearchModeSubsystem"]["inheritance_chain"]},
                ],
            },
            "settings_classes": developer_settings,
            "chobiscript_subsystem": {
                "name": "CBS_ScriptSubsystem",
                "module": "/Script/ChobiScript",
                "chain": by_name["CBS_ScriptSubsystem"]["inheritance_chain"],
            },
        },
        "state_save_and_progress": {
            "save_game_classes": save_games,
            "main_game_state_ability": {
                "native": "BCS_MainGameStateAbility",
                "chain": by_name["BCS_MainGameStateAbility"]["inheritance_chain"],
                "blueprints": bp_packages_for_parent("BCS_MainGameStateAbility"),
            },
            "runtime_state_and_progress_classes": require_native(
                [
                    "BCS_GamePhaseSubsystem",
                    "BCS_MainGameSubsystem",
                    "BCS_SearchModeSubsystem",
                    "BCS_StatusCheckSubsystem",
                    "BCS_MainGameDirector",
                    "BCS_PlayerProgressSubsystem",
                    "BCS_SoulSubsystem",
                    "BCS_AchievementSubsystem",
                    "BCS_AutoSaveToastSubsystem",
                    "BCS_UserSettingsSubsystem",
                    "BCS_SaveGame",
                    "BCS_SystemSaveGame",
                ]
            ),
        },
        "ui_and_widgets": {
            "native_widget_base_classes": widget_native,
            "menu_root_widget": {
                "name": "BCS_MenuRootWidget",
                "chain": by_name["BCS_MenuRootWidget"]["inheritance_chain"],
                "native_subclasses": by_name["BCS_MenuRootWidget"]["native_subclasses"],
                "blueprint_subclasses": bp_packages_for_parent("BCS_MenuRootWidget"),
            },
            "ui_navigation_component_classes": ui_nav_components,
            "view_models": view_models,
            "ui_utility_controls": require_native(
                ["BCS_FitTextBlock", "BCS_ButtonGuideGlyph", "BCS_DPICustomScalingRule"]
            ),
            "widget_blueprint_count": len(widget_bp_entries),
            "bacchus_widget_blueprint_count": sum(
                1 for e in widget_bp_entries if e["asset"].startswith("Bacchus/")
            ),
            "blueprint_parent_counts_bacchus": dict(sorted(bp_parent_counts_bacchus.items())),
        },
        "abilities_skills_and_effects": {
            "ability_system_core": require_native(
                [
                    "BCS_AbilitySystemComponent",
                    "BCS_AbilitySystemFunctionLibrary",
                    "BCS_AbilitySet",
                    "BCS_AbilityCost",
                    "BCS_AbilityTagRelationshipMapping",
                    "BCS_AbilitySourceInterface",
                ]
            ),
            "ability_tasks": sorted(
                e["name"]
                for e in native_bacchus_entries
                if "AbilityTask" in e["inheritance_chain"]
            ),
            "gameplay_abilities": sorted(
                e["name"]
                for e in native_bacchus_entries
                if "GameplayAbility" in e["inheritance_chain"]
            ),
            "skill_effects": sorted(
                e["name"]
                for e in native_bacchus_entries
                if "BCS_SkillEffect" in e["inheritance_chain"] or e["name"] == "BCS_SkillEffect"
            ),
            "reward_effects": sorted(
                e["name"]
                for e in native_bacchus_entries
                if "BCS_RewardEffect" in e["inheritance_chain"] or e["name"] == "BCS_RewardEffect"
            ),
            "other_instanced_effects": sorted(
                e["name"]
                for e in native_bacchus_entries
                if e["category"] == "effect"
                and not ("BCS_SkillEffect" in e["inheritance_chain"] or "BCS_RewardEffect" in e["inheritance_chain"])
            ),
            "blueprint_counts_by_native_parent": bp_parent_native_counts,
        },
        "scripting_and_event_system": {
            "chobiscript_module": {
                "module": "/Script/ChobiScript",
                "native_class_count": len(chobi_entries),
                "categories": dict(sorted(chobi_category_counts.items())),
                "core_classes": require_native(
                    [
                        "CBS_Command",
                        "CBS_Condition",
                        "CBS_ExecutionContext",
                        "CBS_ScriptAsset",
                        "CBS_ScriptInstance",
                        "CBS_ScriptLibrary",
                        "CBS_ScriptSubsystem",
                        "CBS_Settings",
                        "CBS_AsyncAction_RunScript",
                        "CBS_AssetSourceLibrary",
                    ]
                ),
                "test_classes": sorted(e["name"] for e in chobi_entries if "Test" in e["name"]),
            },
            "bacchus_scripting_classes": {
                "commands_named_BCS_ChobiCommand": len(commands),
                "direct_subclasses_of_BCS_ChobiCommand": cmd_direct,
                "conditions_named_BCS_ChobiCondition": len(conditions),
                "direct_subclasses_of_BCS_ChobiCondition": cond_direct,
                "event_script_category_count": len(event_script_native),
                "bases": {
                    "BCS_ChobiCommand": by_name["BCS_ChobiCommand"]["inheritance_chain"],
                    "BCS_ChobiCommand_Dialogue": by_name["BCS_ChobiCommand_Dialogue"]["inheritance_chain"],
                    "BCS_ChobiCondition": by_name["BCS_ChobiCondition"]["inheritance_chain"],
                    "BCS_ChobiContext": by_name["BCS_ChobiContext"]["inheritance_chain"],
                },
                "event_script_framework_classes": require_native(
                    [
                        "BCS_EventScriptSubsystem",
                        "BCS_EventScriptCommand",
                        "BCS_EventScriptCommand_Choice",
                        "BCS_EventScriptCommand_Condition",
                        "BCS_EventScriptCommand_Switch",
                        "BCS_EventScriptCommand_TextInput",
                        "BCS_EventScriptCondition",
                        "BCS_EventScriptDataAsset",
                    ]
                ),
                "blueprint_command_assets": bp_packages_for_parent("BCS_ChobiCommand"),
                "blueprint_event_script_assets": bp_event_assets,
            },
            "script_asset_counts": {
                "CBS_ScriptAsset_data_assets": asset_doc["asset_families"]["data_assets"]["by_class"].get(
                    "CBS_ScriptAsset", 0
                ),
                "event_script_packages": asset_doc["asset_families"]["event_scripts"]["packages"],
            },
        },
        "audio": {
            "classes": require_native(
                [
                    "BCS_AudioDirector",
                    "BCS_AudioDirector_MainGame",
                    "BCS_AudioSubsystem",
                    "BCS_AudioLibrary",
                    "BCS_ChobiSoundTable",
                    "BCS_ChobiSettings",
                    "BCS_DeveloperSettings_VoiceEffect",
                    "BCS_VoiceEffectSubsystem",
                    "BCS_SubmixEffectVoiceReflectionsPreset",
                    "BCS_ChobiCommand_PlayBGM",
                    "BCS_ChobiCommand_StopBGM",
                    "BCS_ChobiCommand_PlaySE",
                    "BCS_ChobiCommand_StopSE",
                    "BCS_ChobiCommand_SetBGMVolume",
                ]
            ),
            "blueprint_assets": bp_packages_for_parent("BCS_AudioDirector_MainGame"),
        },
        "input": {
            "classes": require_native(
                [
                    "BCS_InputConfig",
                    "BCS_InputModifier_LookSettings",
                    "BCS_InputLockSubsystem",
                    "BCS_ButtonGuideLibrary",
                    "BCS_DeveloperSettings_ButtonGuide",
                ]
            ),
        },
        "data_and_configuration": {
            "native_data_asset_classes": data_asset_classes,
            "native_function_libraries": function_libraries,
            "native_interfaces": interfaces,
            "native_async_actions": async_actions,
            "native_object_helpers": object_helpers,
            "cooked_data_assets_total": asset_doc["asset_families"]["data_assets"]["total"],
            "cooked_data_assets_by_class": asset_doc["asset_families"]["data_assets"]["by_class"],
            "cooked_data_assets_linked_to_bcs_classes": linked_data_asset_bcs_entries,
            "cooked_data_assets_linked_to_cbs_script_asset": linked_data_asset_cbs_script_entries,
            "cooked_data_assets_linked_to_target_classes_total": linked_data_asset_total,
            "cooked_data_assets_not_matching_target_classes": asset_doc["asset_families"]["data_assets"]["total"]
            - linked_data_asset_total,
            "cooked_data_assets_not_matching_target_classes_by_class": dict(
                sorted(unmatched_data_asset_classes.items())
            ),
        },
        "layering_vs_boilerplate": {
            "native_category_counts": dict(sorted(category_counts.items())),
            "gameplay_drivers": sorted(gameplay_drivers),
            "gameplay_driver_note": (
                "Selected native classes whose instances control runtime flow, player/world rules, "
                "abilities/effects or scripted event execution. Blueprint subclasses supply concrete "
                "content for many of these bases (see blueprint_counts_by_native_parent)."
            ),
            "direct_engine_or_plugin_parent_classes": direct_external_parent,
            "direct_engine_or_plugin_parent_count": len(direct_external_parent),
            "direct_engine_or_plugin_parent_note": (
                "Native BCS classes whose direct superclass is an engine/plugin class rather than another BCS class. "
                "This includes normal Unreal extension points (subsystems, widgets, data assets, ability tasks, settings) "
                "and is a structural fact, not a claim that their bodies are boilerplate or empty."
            ),
            "unreal_integration_and_plumbing_examples": plumbing_examples,
            "unreal_plumbing_note": (
                "These classes plug into Unreal framework extension points rather than owning tabletop rules. "
                "This is a structural/behavioral-role assessment from base classes and names; function bodies were "
                "not decompiled in b01. Concrete wrapper/adapter subclasses (e.g. BP_GameMode_Boot_C, BP_GameMode_MainGame_C) "
                "live in the Blueprint layer."
            ),
            "content_or_configuration_native_classes": sorted(
                e["name"] for e in native_bacchus_entries if "content_or_config" in e["tags"]
            ),
            "test_and_developer_tooling_classes": sorted(
                e["name"] for e in native_bacchus_entries if "developer_tooling" in e["tags"] or "test" in e["tags"]
            ),
            "chobiscript_generic_runtime_note": (
                "The 56 /Script/ChobiScript classes are a generic command/condition script VM; 28 of them "
                "are Test* classes. Bacchus-specific script commands/conditions live in /Script/Bacchus."
            ),
        },
        "inheritance_examples": inheritance_examples,
    }

    # Asset inventory summary.
    asset_inventory = {
        "iostore_packages": {
            "source": "analysis/iostore/packages.jsonl",
            "sha256": packages_sha,
            "packages_total": len(packages),
            "game_bacchus_packages": len(bacchus_pkgs),
            "game_bacchus_uasset": sum(1 for p in bacchus_pkgs if p.get("package_type") == "uasset"),
            "game_bacchus_umap": sum(1 for p in bacchus_pkgs if p.get("package_type") == "umap"),
            "bacchus_prefix_counts": dict(sorted(prefix_counts.items())),
            "bacchus_maps": map_packages,
        },
        "blueprint_probe": {
            "source": "analysis/gameplay/blueprint_probe.json",
            "sha256": bp_sha,
            "tool": bp_doc["tool"],
            "cue4parse_version": bp_doc["cue4parse_version"],
            "packages_scanned": bp_doc["packages_scanned"],
            "packages_ok": bp_doc["packages_ok"],
            "packages_failed": bp_doc["packages_failed"],
            "blueprint_classes_total": bp_doc["blueprint_classes"],
            "widget_classes_total": bp_doc["widget_classes"],
            "non_widget_classes_total": bp_doc["non_widget_classes"],
            "by_owner_scope_and_kind": {
                f"{scope}:{kind}": count
                for (scope, kind), count in sorted(bp_scope_counts.items())
            },
        },
        "asset_probe": {
            "source": "analysis/gameplay/asset_probe.json",
            "sha256": asset_sha,
            "schema": asset_doc["schema"],
            "tool": asset_doc["tool"],
            "cue4parse_version": asset_doc["cue4parse_version"],
            "packages": asset_doc["packages"],
            "path_groups": asset_doc["path_groups"],
            "data_assets_total": asset_doc["asset_families"]["data_assets"]["total"],
            "data_assets_by_class": asset_doc["asset_families"]["data_assets"]["by_class"],
            "event_scripts_packages": asset_doc["asset_families"]["event_scripts"]["packages"],
            "maps_count": asset_doc["asset_families"]["maps"]["count"],
            "blueprints_summary": {
                k: v
                for k, v in asset_doc["asset_families"]["blueprints"].items()
                if k != "sample_packages"
            },
        },
    }

    open_questions = [
        {
            "id": "blueprint_bytecode_semantics",
            "question": "What exact gameplay logic do the Blueprint functions implement (state transitions, skill formulas, UI flow)?",
            "status": "open",
            "evidence": "blueprint_probe records exported UFunction count and Kismet expression count per Blueprint (1314 functions across all 275 BP packages per asset_probe), but does not decompile bytecode.",
            "next_step": "Decompile selected Blueprint functions with CUE4Parse Kismet data and map calls onto native classes.",
        },
        {
            "id": "default_map_and_config_flow",
            "question": "Which GameMode/PlayerController/GameInstance/Map are actually selected by DefaultEngine.ini and the transition from Boot map to MainGame?",
            "status": "open",
            "evidence": "Both BP_GameMode_Boot_C and BP_GameMode_MainGame_C derive BCS_GameModeBase; both BP_PlayerController_Boot_C and BP_PlayerController_MainGame_C derive BCS_PlayerController; Boot.umap plus 20 Sandbox maps exist. Compressed .pak config contents were not decoded in this task.",
            "next_step": "Decode DefaultEngine.ini/DefaultGame.ini from the .pak or trace WorldSettings/GameMode references in Boot.umap.",
        },
        {
            "id": "game_state_ownership",
            "question": "Where is authoritative main-game state stored, given there are no native BCS GameState/PlayerState/HUD subclasses?",
            "status": "open",
            "evidence": "BCS_MainGameSubsystem (parent BCS_GamePhaseSubsystem), BCS_MainGameDirector (Pawn), BCS_MainGameStateAbility and 20 Blueprint subclasses, BCS_SaveGame/BCS_SystemSaveGame and BCS_StatusCheckSubsystem exist; no BCS_*GameState/PlayerState/HUD records exist in exe reflection.",
            "next_step": "Inspect property names and function calls of BCS_MainGameDirector/MainGameSubsystem and the MainGameState Blueprint abilities.",
        },
        {
            "id": "native_function_bodies",
            "question": "What do native BCS class methods do (beyond inheritance and registration data)?",
            "status": "open",
            "evidence": "b01 mines registration records, thunks and package LEAs from the shipping exe; native function bodies were not decompiled. Gameplay tag strings and helper names in exe .rdata provide hints only.",
            "next_step": "Disassemble/decompile selected registration function bodies or reconstruct behavior from class/subsystem interfaces and Blueprint callers.",
        },
        {
            "id": "struct_enum_module_evidence",
            "question": "Can the 154 BCS/EBCS struct/enum records be tied to /Script/Bacchus by direct package evidence?",
            "status": "open",
            "evidence": "Their registration functions contain neither static-class thunks nor a /Script/* package LEA, unlike the 589 UClass/actor records. Their module is inferred from BCS_/EBCS_ naming and co-location in the Bacchus reflection region.",
            "next_step": "Cross-reference struct usage in registered class metadata or UScriptStruct construction functions.",
        },
        {
            "id": "bp_zero_function_counts",
            "question": "Are Blueprints with function_count=0 pure layout/data assets or do they contain graph logic not exported as UFunction?",
            "status": "open",
            "evidence": "blueprint_probe reports 0 exported functions for some widgets/blueprints (e.g., WB_LanguageSelect_C, WB_Common_SkipButton_C); cooked Blueprint graphs without named function exports can still run event-based bytecode.",
            "next_step": "Inspect generated class UbergraphFunction / bytecode exports instead of only named UFunction exports.",
        },
    ]

    out = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "inputs": {
            "shipping_exe": {
                "path": str(exe_path),
                "size_bytes": len(exe_bytes),
                "sha256": exe_sha,
                "image_base": hex(pe.image_base),
            },
            "blueprint_probe": {
                "path": "analysis/gameplay/blueprint_probe.json",
                "sha256": bp_sha,
                "schema": bp_doc["schema"],
            },
            "asset_probe": {
                "path": "analysis/gameplay/asset_probe.json",
                "sha256": asset_sha,
                "schema": asset_doc["schema"],
            },
            "iostore_packages": {
                "path": "analysis/iostore/packages.jsonl",
                "sha256": packages_sha,
            },
        },
        "evidence_method": {
            "native_class_registration": (
                "Scan .rdata at 8-byte alignment for [func_va, name_va, class_slot_va, 0] where func_va lies in .text, "
                "name_va points to a null-terminated UTF-16 identifier in .rdata, and class_slot_va lies in the BSS tail "
                "of .data (raw_size..vsize). Found 13,525 unique records."
            ),
            "native_parent_and_module": (
                "Registration function bytes (length from .pdata RUNTIME_FUNCTION) are scanned for RIP-relative LEA "
                "targets. Targets beginning with 33 c9 e9 (xor ecx,ecx; jmp rel32) either point to another class's "
                "registration function (static-class thunk) or to a UTF-16 /Script/<Module> string. Static-class thunk "
                "records appear in base-to-derived order: [UObject, DirectParent] or [DirectParent] when parent is UObject; "
                "the last thunk record is the direct superclass. All 533 + 56 target classes resolved with zero unresolved parents."
            ),
            "native_struct_enum": (
                "BCS_*/EBCS_* registration records without thunks or package LEA are listed as non-UClass struct/enum reflection records."
            ),
            "blueprint_parent": (
                "Cooked BlueprintGeneratedClass / WidgetBlueprintGeneratedClass parent comes from CUE4Parse "
                "CDO.Class.Super in blueprint_probe.json (not name matching)."
            ),
            "related_assets": (
                "Exact links only: native classes receive Blueprint package paths whose cooked direct parent equals the "
                "native runtime class name, and data-asset package paths whose cooked top-level export class equals the "
                "native runtime class name."
            ),
        },
        "validation": {
            **validation,
            "runtime_name_collision_names": sorted(runtime_collisions),
            "blueprint_entries": len(bp_entries),
            "blueprint_parents_missing": len(bp_unresolved_parent),
            "blueprint_unresolved_parents": bp_unresolved_parent,
            "data_asset_class_resolution_failures": data_asset_unresolved,
            "all_bacchus_classes_module_is_bacchus": all(
                e["module"] == "/Script/Bacchus" for e in native_bacchus_entries
            ),
            "all_chobi_classes_module_is_chobiscript": all(
                e["module"] == "/Script/ChobiScript" for e in chobi_entries
            ),
            "all_bacchus_actor_classes_have_A_prefix": all(
                e["record_name"].startswith("ABCS_")
                for e in native_bacchus_entries
                if e["kind"] == "actor_class"
            ),
            "checks_passed": (
                len(records) == 13525
                and len(bacchus_records) == 533
                and len(chobi_records) == 56
                and len(struct_records) == 103
                and len(enum_records) == 51
                and len(parent_errors) == 0
                and len(module_errors) == 0
                and len(missing_sizes) == 0
                and len(runtime_collisions) == 0
                and len(bp_unresolved_parent) == 0
                and len(data_asset_unresolved) == 0
            ),
        },
        "module_summary": {
            "/Script/Bacchus": {
                "native_classes": len(native_bacchus_entries),
                "actor_classes": sum(1 for e in native_bacchus_entries if e["kind"] == "actor_class"),
                "object_classes": sum(1 for e in native_bacchus_entries if e["kind"] == "object_class"),
                "struct_records": len(struct_records),
                "enum_records": len(enum_records),
                "category_counts": dict(sorted(category_counts.items())),
            },
            "/Script/ChobiScript": {
                "native_classes": len(chobi_entries),
                "category_counts": dict(sorted(chobi_category_counts.items())),
            },
            "external_base_records_referenced": len(external_entries),
        },
        "native_classes": {
            "module": "/Script/Bacchus",
            "count": len(native_bacchus_entries),
            "description": (
                "Every native /Script/Bacchus UClass/actor class discovered in shipping exe reflection metadata, "
                "sorted by runtime class name. related_blueprints and related_data_assets are exact direct links."
            ),
            "classes": native_bacchus_entries,
        },
        "chobiscript_classes": {
            "module": "/Script/ChobiScript",
            "count": len(chobi_entries),
            "description": "Native classes of the ChobiScript scripting/event VM module, including bases inherited by Bacchus classes.",
            "classes": chobi_entries,
        },
        "external_base_classes": {
            "count": len(external_entries),
            "description": "Non-Bacchus/non-ChobiScript base classes (engine, built-in plugins, UINavigation plugin) referenced in target inheritance chains.",
            "classes": external_entries,
        },
        "native_structs_and_enums": {
            "struct_count": len(struct_records),
            "enum_count": len(enum_records),
            "total": len(struct_entries),
            "description": "BCS_*/EBCS_* reflection records without UClass static-class thunks; module inferred as /Script/Bacchus.",
            "types": struct_entries,
        },
        "blueprint_classes": {
            "count": len(bp_entries),
            "widget_blueprint_count": sum(1 for e in bp_entries if e["kind"] == "widget_blueprint"),
            "regular_blueprint_count": sum(1 for e in bp_entries if e["kind"] == "blueprint"),
            "bacchus_count": sum(1 for e in bp_entries if e["asset"].startswith("Bacchus/")),
            "parent_evidence": "CUE4Parse cooked CDO.Class.Super (blueprint_probe.json)",
            "description": (
                "Every cooked BlueprintGeneratedClass and WidgetBlueprintGeneratedClass in the mounted containers. "
                "parent is the observed direct superclass runtime name; inheritance_chain walks through Blueprint parents "
                "to native/engine ancestors."
            ),
            "entries": bp_entries,
        },
        "widgets": {
            "native_widget_base_count": len(widget_native),
            "native_widget_base_classes": widget_native,
            "ui_navigation_component_classes": ui_nav_components,
            "widget_blueprint_count": len(widget_bp_entries),
            "bacchus_widget_blueprint_count": sum(1 for e in widget_bp_entries if e["asset"].startswith("Bacchus/")),
            "widget_blueprints": [
                {
                    "asset": e["asset"],
                    "package": e["package"],
                    "generated_class": e["generated_class"],
                    "parent": e["parent"],
                    "parent_kind": e["parent_kind"],
                    "parent_record_name": e["parent_record_name"],
                    "parent_module": e["parent_module"],
                    "owner_scope": e["owner_scope"],
                    "inheritance_chain": e["inheritance_chain"],
                    "function_count": e["function_count"],
                }
                for e in widget_bp_entries
            ],
        },
        "components": {
            "native_component_count": len(component_native),
            "native_component_classes": [
                {
                    "name": n,
                    "parent": by_name[n]["parent"],
                    "parent_module": by_name[n]["parent_module"],
                    "inheritance_chain": by_name[n]["inheritance_chain"],
                    "reflection": by_name[n]["reflection"],
                }
                for n in component_native
            ],
            "native_ui_component_classes": [
                {
                    "name": n,
                    "parent": by_name[n]["parent"],
                    "parent_module": by_name[n]["parent_module"],
                    "inheritance_chain": by_name[n]["inheritance_chain"],
                }
                for n in ui_nav_components
            ],
            "note": "Native components are ActorComponent/SceneComponent-derived classes plus UINavigation UI component classes; Blueprint actor components are not separate BlueprintGeneratedClasses.",
        },
        "asset_inventory": asset_inventory,
        "architecture": architecture,
        "open_questions": open_questions,
        "limitations": [
            "Native class behavior/method bodies are not decompiled; maps cover reflection-derived class identity, module, inheritance, assets and structural role.",
            "Cooked struct/enum definitions (fields/layout) are not decoded here.",
            "Blueprint logic is summarized by exported function/script-expression counts only; parent links are observed CDO superclasses.",
            "related_assets contains only exact observed Blueprint-parent and data-asset-class links; textures, meshes, audio and levels are counted in asset_inventory but not linked to individual native classes.",
            "Original game files (executable, containers, assets) are never committed; only derived metadata and hashes are recorded.",
        ],
    }

    if not out["validation"]["checks_passed"]:
        raise SystemExit(
            "validation failed: " + json.dumps({k: v for k, v in out["validation"].items() if k not in ("pe_sections",)}, indent=2)
        )
    if len(bacchus_records) != 533 or len(chobi_records) != 56 or len(struct_records) != 103 or len(enum_records) != 51:
        raise SystemExit(
            f"unexpected counts: bacchus={len(bacchus_records)} chobi={len(chobi_records)} "
            f"structs={len(struct_records)} enums={len(enum_records)}"
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    out_path.write_text(text, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print(
        f"[extract_classes] native_bacchus={len(native_bacchus_entries)} "
        f"chobi={len(chobi_entries)} structs={len(struct_records)} enums={len(enum_records)} "
        f"blueprints={len(bp_entries)} widgets={len(widget_bp_entries)} "
        f"external_bases={len(external_entries)} -> {out_path} ({len(text.encode('utf-8'))} bytes, sha256={digest})"
    )
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", default=DEFAULT_EXE, help="shipping executable path")
    parser.add_argument("--blueprint-probe", default=str(REPO_ROOT / "analysis/gameplay/blueprint_probe.json"))
    parser.add_argument("--asset-probe", default=str(REPO_ROOT / "analysis/gameplay/asset_probe.json"))
    parser.add_argument("--packages", default=str(REPO_ROOT / "analysis/iostore/packages.jsonl"))
    parser.add_argument("--out", default=str(REPO_ROOT / "analysis/gameplay/classes.json"))
    return build_classes(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
