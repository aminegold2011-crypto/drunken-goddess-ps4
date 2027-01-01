#!/usr/bin/env python3
"""fix12 helper (agent-49): independent decoded script-command spec + original-exe VA cross-check.

Slice: board fix12 item (b) - original-exe/cooked evidence for the result/session
scripts and their command schemas/args, independent of the existing decoder and
of tools/gameplay/* catalogs.

Inputs (read directly, no imports from the repo):
  * analysis/gameplay/event_scripts_decoded.json  (decoded UE exports for 126
    CS_* scripts; this tool reads the six fix12 result/session scripts directly
    and resolves the decoded object references itself by package_index-1 with a
    name cross-check).
  * the original shipping executable (never committed):
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
      151,393,064 B
      sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
      image base 0x140000000
    Default path: C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\...exe
    (override with --exe or DG_ORIGINAL_EXE; --skip-exe skips exe checks).

What it emits (deterministic JSON, no timestamps):
  source   - scripts JSON sha256/size/counts
  exe      - own PE header/section/.pdata parse, pinned sha256, function-anchor
             table (VA -> .pdata RUNTIME_FUNCTION begin/size + sha256 of first 32
             bytes), command/condition class UTF-16 name presence in the exe
             (native classes present, Blueprint BP_* classes absent), and ASCII
             helper-string presence. Anchor VAs are the recovered handler VAs
             cited by p07/p09 evidence (docs/gameplay/scoring_recovered.md,
             docs/gameplay/eventscript_vm_recovered.md, docs/gameplay/state_machine.md
             section 6.8); this tool independently verifies they are real
             function entries in the original exe's exception directory.
  scripts  - per script (CS_Battle_Draw, CS_Battle_Win, CS_Battle_Lose,
             CS_Battle_GameOver, CS_EVENT_010_00, CS_EVENT_020_00):
               * top_level: execution-ordered command tree with If/Switch/
                 Case/Random/Weight bodies and conditions resolved recursively,
                 Jump target labels resolved, RunScript targets resolved against
                 the decoded asset inventory, parameters normalized (FText ->
                 table/key, instanced asset/tag structs -> path/tag).
               * exec_order: flat top-level (exec_index, export_index, name,
                 class, top_level_order) and a check that root Commands order ==
                 execution_order_export_indices == top_level_order.
               * result_flow: ordered F1-F8 result/flow effects (AddCoinBattleWin,
                 HideCoinUI, HideOverkillBonus, ShowOverkillBonus, ShowLevelUp,
                 StartSearchMode, RestartMainGame, AchieveEnding, ShowEnding,
                 HideEnding, Wait, WaitNext) with exec index, nested path and
                 explicit serialized params. BP_ChobiCommand_AddCoinBattleWin_C /
                 HideCoinUI_C carry recovered Kismet bytecode annotations
                 (PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin;
                 OutCoinUI guarded by Array_IsNotEmpty) - annotations are labelled
                 as recovered Blueprint bytecode, not decoded from this JSON.
               * dialogues, run_scripts, conditionals (compact control-flow view).
               * unreferenced_exports: exports not reached from root Commands
                 (must be empty; proves the tree covers every export).
  checks   - script_checks + exe_checks: required-fact assertions pinned to the
             original decoded facts (F1-F8) and the exe anchors; any failure
             exits non-zero. Also emits canonical sha256 of the JSON.

Exit codes: 0 pass, 1 check/evidence mismatch, 2 usage/harness input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_SCRIPTS_JSON_SHA256 = None  # recorded in evidence; --check pins it
TARGET_SCRIPTS = [
    "CS_Battle_Draw",
    "CS_Battle_Win",
    "CS_Battle_Lose",
    "CS_Battle_GameOver",
    "CS_EVENT_010_00",
    "CS_EVENT_020_00",
]
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# Recovered-exe handler anchors (VA, expected .pdata first-fragment size,
# sha256 of first 32 bytes at VA).  Sizes/hashes pinned to the exe sha256 above.
# Handler VAs come from the recovered p07/p09/p38 dossiers; this tool re-verifies
# their structural validity in the PE image independently.
EXE_ANCHORS = [
    ("BCS_ChobiCommand_StartSearchMode.Execute", 0x144D74B00, 71, "1b6c4e2584fff12c794d6bfd3ba9ccef8eb5e7c8a08a708d164c4999c4796232"),
    ("BCS_ChobiCommand_StartSearchMode..ctor", 0x144D74AD0, 42, "f1e46ff3ff148690ec42e7b0cf8914ae2c358490144103d1a16600347524ddf7"),
    ("BCS_ChobiCommand_RestartMainGame.Execute", 0x144D735C0, 56, "67c8141d36b75e31f92dca9266b91d5e4867f29af0ba35e33f360df57b13ed8e"),
    ("BCS_ChobiCommand_AchieveEnding.Execute", 0x144D72190, 542, "470dfcd08d3572ec4ed0426d1c7d3b5bc997754e64c7a223401388473e45a436"),
    ("BCS_ChobiCommand_ShowEnding.Execute", 0x144D86610, 813, "25b5b2dd94e2747636df3ff00e4f1ebcf3cbff6b05cf70323d8e1705fc5f0d34"),
    ("BCS_ChobiCommand_HideEnding.Execute", 0x144D7F010, 475, "c54e75f58c85a928f3591796132d663d0a93b3c1bd71216e6da22132fc7d48d7"),
    ("BCS_ChobiCommand_HideOverkillBonus.Execute", 0x144D8A200, 136, "0a3a5129bc0b72ee27010f5e0632ebecac8adaf826aa5fefb14645f3cd0094e8"),
    ("BCS_ChobiCommand_ShowOverkillBonus.Execute", 0x144D8A290, 566, "13c71d15e4f3612ea80a25c7e27b7c179b8a4be401a591a16748abce62102157"),
    ("BCS_ChobiCommand_ShowLevelUp.Execute", 0x144D890B0, 550, "1dc02cb7e43867c5e9374e0ddc7b5b419336c825c05632113104e7a2211baa51"),
    ("BCS_ChobiCommand_WaitNext.Execute", 0x144D75640, 267, "f22f9d21d8b7f74700578d0f9f4435a6fc00013052760dc3e1e61621266e583a"),
    ("CBS_Command_Wait.Execute", 0x14448F1F0, 24, "f09976d5010a8e4bc511aa4f79a4057e2668b4593fdfcf04cc0622478350063e"),
    ("CBS_Command_RunScript.Execute", 0x14448EB60, 114, "5a3e82f3585aab13caac37d1255b6a3cdf704f6bdead28e83cf22ad1f981ef5f"),
    ("CBS_Command_Switch.Execute", 0x14448F070, 311, "3ecd02ed176a78361d06171da7cb694ad5b0bca3514e6cf39aadff71d7b040c1"),
    ("CBS_Command_If.Execute", 0x14448E340, 236, "0065478c3b3882b1b3b96b75f2daf3e45419e2fc77efac337bb4dd72b5cd49b8"),
    ("BCS_ChobiCondition_RemainLife.Evaluate", 0x144D92780, 49, "088e2a38bba443bcce87f5ebff748cd0479a3e1a228af5ac3cb61234cbb96db7"),
    ("BCS_ChobiCondition_RemainLife..ctor", 0x144D92740, 55, "2788d749cc5007dc8dca033fb99484144a02d2a9887c8c8d2a13472db0e0b013"),
    ("BP_slot84_base_thunk", 0x144486700, 16, "4d3f4816cc6b78e085eec7f838a20bac98aa8937acdca772f7ff64a8723b2098"),
    ("BP_execute_helper", 0x1444807A0, 91, "bcbf9f0acbeb4fb1b543cf4ee95eed14f5682ab7362f65274e74ac9833082e83"),
    ("UObject_ProcessEvent", 0x1414CF160, 1056, "73871d89cdd596fcbadc1f57ae756c3bab4a6dc18ef548b7d994e06181186548"),
    ("BCS_MainGameSubsystem.CalcVictoryCoinReward", 0x144DED2B0, 308, "72db38bdecefa08e53ca562995ad00220fc36fc7edfc617aa7097e7974031398"),
    ("BCS_MainGameSubsystem.GetRetryOpenLevelOptions", 0x144E65A70, 374, "18c5253ddb74df6143660bb70ffaed4671f745920a9a91f94e0295fb22636aa3"),
    ("BCS_MainGameSubsystem.RestartMainGame", 0x144DF5ED0, 35, "88cc8a91333b45069e10070cf15c538a04ee76ef1683a13ccb7fad57e3bd0b4c"),
    ("BCS_SearchModeSubsystem.Start", 0x144E200F0, 535, "09b2e9e13178f1584e619ee4e7a45de36921ba85e6237993a9aa0e3082b57677"),
]

# ASCII strings recovered in the shipping exe (helper/symbol strings used by the
# result flow evidence); expected to be present at least once.
EXE_ASCII_STRINGS = [
    "CalcVictoryCoinReward",
    "GetRetryOpenLevelOptions",
    "AddCoin",
    "MarkFamWon",
]

# Blueprint command classes used by the six scripts.  These are BPGC assets, not
# native exe classes: the exe must NOT contain their names (p09 bp_resolution).
BP_CLASSES = [
    "BP_ChobiCommand_AddCoinBattleWin_C",
    "BP_ChobiCommand_HideCoinUI_C",
]

# Recovered Kismet bytecode semantics for the two Blueprint command classes,
# cited from docs/gameplay/scoring_recovered.md + eventscript_vm_recovered.json
# bp_resolution (p09).  Attached as annotations only.
BP_BYTECODE_ANNOTATIONS = {
    "BP_ChobiCommand_AddCoinBattleWin_C": {
        "effect": "AddCoinBattleWin",
        "bytecode_effect": "PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin(reward)",
        "bytecode_source": "recovered Blueprint Kismet bytecode (p09 bp_resolution; docs/gameplay/scoring_recovered.md U14)",
    },
    "BP_ChobiCommand_HideCoinUI_C": {
        "effect": "HideCoinUI",
        "bytecode_effect": "GetAllWidgetsOfClass(WB_MainGame_C) -> Array_IsNotEmpty guard -> OutCoinUI()",
        "bytecode_source": "recovered Blueprint Kismet bytecode (p09 bp_resolution; docs/gameplay/scoring_recovered.md U14)",
    },
}

EFFECT_BY_CLASS = {
    "BP_ChobiCommand_AddCoinBattleWin_C": "AddCoinBattleWin",
    "BP_ChobiCommand_HideCoinUI_C": "HideCoinUI",
    "BCS_ChobiCommand_HideOverkillBonus": "HideOverkillBonus",
    "BCS_ChobiCommand_ShowOverkillBonus": "ShowOverkillBonus",
    "BCS_ChobiCommand_ShowLevelUp": "ShowLevelUp",
    "BCS_ChobiCommand_StartSearchMode": "StartSearchMode",
    "BCS_ChobiCommand_RestartMainGame": "RestartMainGame",
    "BCS_ChobiCommand_AchieveEnding": "AchieveEnding",
    "BCS_ChobiCommand_ShowEnding": "ShowEnding",
    "BCS_ChobiCommand_HideEnding": "HideEnding",
    "CBS_Command_Wait": "Wait",
    "BCS_ChobiCommand_WaitNext": "WaitNext",
}

DIALOGUE_CLASSES = {
    "BCS_ChobiCommand_Dialogue",
    "BCS_ChobiCommand_VoiceSyncDialogue",
    "BCS_ChobiCommand_DialogueNoVoice",
}

# Script-local model: nested export indices are resolved from decoded object
# refs {package_index, name}.  package_index-1 equals the export index in the
# decoded arrays; every resolution is name-checked and falls back to a unique
# name lookup before recording an error.
STRUCTURAL_PROPS = {
    "CBS_Command_If": {"Conditions", "ThenCommands", "ElseCommands"},
    "CBS_Command_Switch": {"Cases"},
    "CBS_Command_Case": {"Conditions", "Commands"},
    "CBS_Command_Random": {"Candidates"},
    "CBS_Command_Weight": {"Commands"},
    "CBS_Command_RunScript": {"Script"},
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r6(value):
    """Round floats to 6 decimals for comparison/display in checks only."""
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: r6(v) for k, v in value.items()}
    if isinstance(value, list):
        return [r6(v) for v in value]
    return value


def normalize_value(v):
    """Compact decoded property values without losing fix12-relevant data."""
    if isinstance(v, dict):
        if "history_type" in v and "key" in v:
            return {"text_table": v.get("table_id"), "text_key": v["key"]}
        if set(v.keys()) == {"instanced_struct"}:
            props = v["instanced_struct"].get("properties", {})
            if set(props.keys()) == {"Path"}:
                return {"path": props["Path"]}
            if (
                set(props.keys()) == {"Tag"}
                and isinstance(props["Tag"], dict)
                and set(props["Tag"].keys()) == {"TagName"}
            ):
                return {"tag": props["Tag"]["TagName"]}
            return {"instanced_struct": normalize_value(props)}
        return {k: normalize_value(x) for k, x in v.items()}
    if isinstance(v, list):
        return [normalize_value(x) for x in v]
    return v


# ---------------------------------------------------------------------------
# PE / exe cross-check (pure standard library)
# ---------------------------------------------------------------------------

class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.size = len(self.data)
        self.sha256 = sha256_bytes(self.data)
        data = self.data
        if data[:2] != b"MZ":
            raise ValueError(f"{path}: not an MZ executable")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError(f"{path}: missing PE signature")
        coff = pe + 4
        self.machine = struct.unpack_from("<H", data, coff)[0]
        self.sections_count = struct.unpack_from("<H", data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"{path}: expected PE32+ magic 0x20b, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        self.size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
        self.num_data_dirs = struct.unpack_from("<I", data, opt + 108)[0]
        self.data_dir = opt + 112
        self.sections = []
        so = opt + opt_size
        for _ in range(self.sections_count):
            name = data[so:so + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, vrva, rawsize, rawptr = struct.unpack_from("<IIII", data, so + 8)
            self.sections.append({
                "name": name,
                "virtual_size": hex(vsize),
                "virtual_address": hex(vrva),
                "raw_size": hex(rawsize),
                "raw_ptr": hex(rawptr),
                "_vrva": vrva,
                "_vsize": vsize,
                "_rawsize": rawsize,
                "_rawptr": rawptr,
            })
            so += 40
        exc_rva, exc_size = struct.unpack_from("<II", data, self.data_dir + 3 * 8)
        self.exception_dir = {"rva": hex(exc_rva), "size": exc_size}
        self.pdata = {}
        exc_off = self.rva_to_off(exc_rva)
        if exc_off is None:
            raise ValueError("exception directory (.pdata) not mapped")
        for i in range(exc_size // 12):
            b, e, u = struct.unpack_from("<III", data, exc_off + i * 12)
            if e >= b:
                self.pdata[b] = {"size": e - b, "unwind_rva": hex(u)}

    def rva_to_off(self, rva: int):
        for s in self.sections:
            if s["_vrva"] <= rva < s["_vrva"] + max(s["_vsize"], s["_rawsize"]):
                delta = rva - s["_vrva"]
                if delta < s["_rawsize"]:
                    return s["_rawptr"] + delta
        return None

    def section_of_rva(self, rva: int):
        for s in self.sections:
            if s["_vrva"] <= rva < s["_vrva"] + max(s["_vsize"], s["_rawsize"]):
                return s["name"]
        return None

    def read_va(self, va: int, size: int) -> bytes:
        off = self.rva_to_off(va - self.image_base)
        if off is None:
            raise ValueError(f"VA {va:#x} not mapped in any section")
        return self.data[off:off + size]

    def public_sections(self):
        return [
            {k: v for k, v in s.items() if not k.startswith("_")}
            for s in self.sections
        ]


def exe_cross_check(exe_path: Path | None, skip_exe: bool, class_names: list[str]) -> dict:
    base = {
        "status": "SKIPPED" if skip_exe else "CHECKED",
        "expected_sha256": EXPECTED_EXE_SHA256,
        "expected_size": EXPECTED_EXE_SIZE,
        "expected_image_base": hex(EXPECTED_IMAGE_BASE),
    }
    if skip_exe:
        base["note"] = "exe cross-check skipped (--skip-exe); script spec still verified"
        return base
    if exe_path is None or not exe_path.exists():
        raise FileNotFoundError(
            f"original exe not found at {exe_path}; run `python bin/ps4-fetch.py ensure` "
            "or pass --exe PATH (or --skip-exe to skip exe checks)"
        )
    img = PEImage(exe_path)
    info = {
        "status": "CHECKED",
        "path_basename": exe_path.name,
        "expected_sha256": EXPECTED_EXE_SHA256,
        "sha256": img.sha256,
        "sha256_match": img.sha256 == EXPECTED_EXE_SHA256,
        "size": img.size,
        "size_match": img.size == EXPECTED_EXE_SIZE,
        "pe_machine": hex(img.machine),
        "image_base": hex(img.image_base),
        "image_base_match": img.image_base == EXPECTED_IMAGE_BASE,
        "size_of_image": hex(img.size_of_image),
        "exception_dir": img.exception_dir,
        "pdata_function_count": len(img.pdata),
        "sections": img.public_sections(),
        "anchors": [],
        "anchor_failures": [],
        "name_presence": [],
        "bp_classes_absent_in_exe": [],
        "ascii_strings": [],
    }
    for name, va, exp_size, exp_hash in EXE_ANCHORS:
        rva = va - img.image_base
        entry = img.pdata.get(rva)
        off = img.rva_to_off(rva)
        actual_bytes = img.data[off:off + 32] if off is not None else b""
        actual_sha = sha256_bytes(actual_bytes)
        rec = {
            "name": name,
            "va": hex(va),
            "rva": hex(rva),
            "in_pdata": entry is not None,
            "pdata_size": entry["size"] if entry else None,
            "expected_pdata_size": exp_size,
            "file_offset": hex(off) if off is not None else None,
            "section": img.section_of_rva(rva),
            "first_bytes_hex": actual_bytes[:16].hex(),
            "bytes32_sha256": actual_sha,
            "expected_bytes32_sha256": exp_hash,
        }
        rec["ok"] = (
            entry is not None
            and entry["size"] == exp_size
            and actual_sha == exp_hash
            and rec["section"] == ".text"
        )
        info["anchors"].append(rec)
        if not rec["ok"]:
            info["anchor_failures"].append(name)
    # class-name presence in exe (UTF-16LE names; native BCS_/CBS_ present, BP_ absent)
    for cls in class_names:
        utf16 = img.data.count(cls.encode("utf-16le"))
        ascii_n = img.data.count(cls.encode("ascii"))
        expected_present = cls not in BP_CLASSES
        rec = {
            "class": cls,
            "utf16_count": utf16,
            "ascii_count": ascii_n,
            "expected_present": expected_present,
            "ok": (utf16 > 0) == expected_present,
        }
        info["name_presence"].append(rec)
        if cls in BP_CLASSES and utf16 == 0 and ascii_n == 0:
            info["bp_classes_absent_in_exe"].append(cls)
    for s in EXE_ASCII_STRINGS:
        hits = []
        start = 0
        needle = s.encode("ascii")
        while True:
            i = img.data.find(needle, start)
            if i < 0:
                break
            hits.append(i)
            start = i + 1
        info["ascii_strings"].append({
            "string": s,
            "count": len(hits),
            "first_file_offsets": [hex(x) for x in hits[:3]],
            "ok": len(hits) > 0,
        })
    return info


# ---------------------------------------------------------------------------
# script parsing / command tree
# ---------------------------------------------------------------------------

class ScriptContext:
    def __init__(self, asset: dict, assets_by_name: dict):
        self.asset = asset
        self.assets_by_name = assets_by_name
        self.by_index = {e["export_index"]: e for e in asset["exports"]}
        self.resolution_errors = []

    def resolve(self, ref, where: str):
        if not isinstance(ref, dict):
            self.resolution_errors.append(f"{where}: non-dict ref {ref!r}")
            return None
        name = ref.get("name")
        pi = ref.get("package_index")
        idx = pi - 1 if isinstance(pi, int) else None
        e = self.by_index.get(idx) if idx is not None else None
        if e is not None and e.get("name") == name:
            return e
        cands = [x for x in self.asset["exports"] if x.get("name") == name]
        if len(cands) == 1:
            if e is not None:
                self.resolution_errors.append(
                    f"{where}: package_index {pi} -> export {idx} name {e.get('name')!r} "
                    f"!= ref {name!r}; unique-name fallback used"
                )
            return cands[0]
        self.resolution_errors.append(
            f"{where}: cannot resolve ref package_index={pi} name={name!r} "
            f"(idx match={e.get('name') if e else None!r}, name candidates={len(cands)})"
        )
        return None


def raw_props(exp: dict) -> dict:
    return {p["name"]: p["value"] for p in (exp.get("properties") or [])}


def compact_props(exp: dict, skip=frozenset()):
    out = {}
    for name, value in raw_props(exp).items():
        if name in skip:
            continue
        out[name] = normalize_value(value)
    return out


def kind_for_class(cls: str) -> str:
    return {
        "CBS_Command_Comment": "comment",
        "CBS_Command_If": "if",
        "CBS_Command_Switch": "switch",
        "CBS_Command_Case": "case",
        "CBS_Command_Random": "random",
        "CBS_Command_Weight": "weight",
        "CBS_Command_Jump": "jump",
        "CBS_Command_Label": "label",
        "CBS_Command_RunScript": "run_script",
    }.get(cls, "command")


def build_condition(ctx: ScriptContext, ref: dict, where: str):
    e = ctx.resolve(ref, where)
    if e is None:
        return None
    cls = e.get("class_name")
    return {
        "export_index": e["export_index"],
        "name": e.get("name"),
        "class": cls,
        "params": {
            k: normalize_value(v)
            for k, v in raw_props(e).items()
            if k not in STRUCTURAL_PROPS.get(cls, set())
        },
    }


def build_node(ctx: ScriptContext, e: dict, exec_index, top_level_order, path: str, depth: int = 0):
    if depth > 24:
        ctx.resolution_errors.append(f"{path}: nesting depth exceeded")
        return None
    cls = e.get("class_name")
    kind = kind_for_class(cls)
    raw = raw_props(e)
    node = {
        "path": path,
        "export_index": e["export_index"],
        "name": e.get("name"),
        "class": cls,
        "outer_export_index": e.get("outer_export_index"),
        "top_level_order": top_level_order,
        "exec_index": exec_index,
        "kind": kind,
    }
    skip = STRUCTURAL_PROPS.get(cls, set())
    if kind == "if":
        node["conditions"] = [
            c for c in (
                build_condition(ctx, ref, f"{path}.conditions[{i}]")
                for i, ref in enumerate(raw.get("Conditions") or [])
            ) if c is not None
        ]
        node["then"] = []
        for i, ref in enumerate(raw.get("ThenCommands") or []):
            ce = ctx.resolve(ref, f"{path}.then[{i}]")
            if ce is None:
                continue
            child = build_node(ctx, ce, exec_index, None, f"{path}.then[{i}]", depth + 1)
            if child is not None:
                node["then"].append(child)
        node["else"] = []
        for i, ref in enumerate(raw.get("ElseCommands") or []):
            ce = ctx.resolve(ref, f"{path}.else[{i}]")
            if ce is None:
                continue
            child = build_node(ctx, ce, exec_index, None, f"{path}.else[{i}]", depth + 1)
            if child is not None:
                node["else"].append(child)
        node["params"] = {}
        return node
    if kind == "switch":
        node["cases"] = []
        for i, ref in enumerate(raw.get("Cases") or []):
            ce = ctx.resolve(ref, f"{path}.cases[{i}]")
            if ce is None:
                continue
            craw = raw_props(ce)
            case = {
                "export_index": ce["export_index"],
                "name": ce.get("name"),
                "class": ce.get("class_name"),
                "conditions": [
                    c for c in (
                        build_condition(ctx, cref, f"{path}.cases[{i}].conditions[{j}]")
                        for j, cref in enumerate(craw.get("Conditions") or [])
                    ) if c is not None
                ],
                "commands": [],
            }
            for j, cref in enumerate(craw.get("Commands") or []):
                child_e = ctx.resolve(cref, f"{path}.cases[{i}].commands[{j}]")
                if child_e is None:
                    continue
                child = build_node(
                    ctx, child_e, exec_index, None,
                    f"{path}.cases[{i}].commands[{j}]", depth + 1,
                )
                if child is not None:
                    case["commands"].append(child)
            node["cases"].append(case)
        node["params"] = {}
        return node
    if kind == "random":
        node["candidates"] = []
        for i, ref in enumerate(raw.get("Candidates") or []):
            ce = ctx.resolve(ref, f"{path}.candidates[{i}]")
            if ce is None:
                continue
            craw = raw_props(ce)
            cand = {
                "export_index": ce["export_index"],
                "name": ce.get("name"),
                "class": ce.get("class_name"),
                "params": {
                    k: normalize_value(v)
                    for k, v in craw.items()
                    if k not in STRUCTURAL_PROPS.get(ce.get("class_name"), set())
                },
                "commands": [],
            }
            for j, cref in enumerate(craw.get("Commands") or []):
                child_e = ctx.resolve(cref, f"{path}.candidates[{i}].commands[{j}]")
                if child_e is None:
                    continue
                child = build_node(
                    ctx, child_e, exec_index, None,
                    f"{path}.candidates[{i}].commands[{j}]", depth + 1,
                )
                if child is not None:
                    cand["commands"].append(child)
            node["candidates"].append(cand)
        node["params"] = {}
        return node
    if kind == "run_script":
        script_val = normalize_value(raw.get("Script"))
        target_path = script_val.get("path") if isinstance(script_val, dict) else None
        target_name = None
        if isinstance(target_path, str):
            base = target_path.rsplit("/", 1)[-1]
            target_name = base.split(".", 1)[0]
        target_asset = ctx.assets_by_name.get(target_name) if target_name else None
        node["target_asset_path"] = target_path
        node["target_asset_name"] = target_name
        node["target_in_decoded_assets"] = target_asset is not None
        if target_asset is not None:
            node["target_decoded_asset_path"] = target_asset.get("asset_path")
        node["params"] = {}
        return node
    if kind == "jump":
        target_path = raw.get("TargetPath") or []
        target_index = None
        if (
            isinstance(target_path, list) and len(target_path) == 1
            and isinstance(target_path[0], dict)
            and target_path[0].get("Section") == "None"
            and isinstance(target_path[0].get("Index"), int)
        ):
            target_index = target_path[0]["Index"]
        node["target_exec_index"] = target_index
        node["params"] = {k: normalize_value(v) for k, v in raw.items() if k not in skip}
        return node
    node["params"] = {k: normalize_value(v) for k, v in raw.items() if k not in skip}
    return node


def iter_nodes(nodes):
    for n in nodes:
        yield n
        nk = n.get("kind")
        if nk == "if":
            yield from iter_nodes(n.get("then") or [])
            yield from iter_nodes(n.get("else") or [])
        elif nk == "switch":
            for c in n.get("cases") or []:
                yield from iter_nodes(c.get("commands") or [])
        elif nk == "random":
            for c in n.get("candidates") or []:
                yield from iter_nodes(c.get("commands") or [])


def resolve_jumps(nodes, top_by_exec):
    for n in iter_nodes(nodes):
        if n.get("kind") == "jump" and n.get("target_exec_index") is not None:
            t = top_by_exec.get(n["target_exec_index"])
            if t is not None and t.get("kind") == "label":
                n["target_export_index"] = t["export_index"]
                n["target_label_name"] = (t.get("params") or {}).get("Name")
            else:
                n["target_export_index"] = None
                n["target_label_name"] = None


def collect_reachable(nodes, acc):
    for n in nodes:
        acc.add(n["export_index"])
        for c in n.get("conditions") or []:
            acc.add(c["export_index"])
        for c in n.get("then") or []:
            collect_reachable([c], acc)
        for c in n.get("else") or []:
            collect_reachable([c], acc)
        for case in n.get("cases") or []:
            acc.add(case["export_index"])
            for c in case.get("conditions") or []:
                acc.add(c["export_index"])
            collect_reachable(case.get("commands") or [], acc)
        for cand in n.get("candidates") or []:
            acc.add(cand["export_index"])
            collect_reachable(cand.get("commands") or [], acc)


def build_script_spec(ctx: ScriptContext, assets_by_name: dict) -> dict:
    asset = ctx.asset
    root = ctx.by_index.get(asset["root_export_index"])
    errors_before = len(ctx.resolution_errors)
    if root is None:
        ctx.resolution_errors.append(f"root export {asset['root_export_index']} missing")
        return {}
    root_props = raw_props(root)
    top_refs = root_props.get("Commands") or []
    top_nodes = []
    exec_entries = []
    root_indices = []
    for i, ref in enumerate(top_refs):
        e = ctx.resolve(ref, f"root.Commands[{i}]")
        if e is None:
            continue
        root_indices.append(e["export_index"])
        node = build_node(ctx, e, i, i, f"exec[{i}]")
        if node is None:
            continue
        top_nodes.append(node)
        exec_entries.append({
            "exec_index": i,
            "export_index": e["export_index"],
            "name": e.get("name"),
            "class": e.get("class_name"),
            "outer_export_index": e.get("outer_export_index"),
            "top_level_order": e.get("top_level_order"),
        })
    top_by_exec = {n["exec_index"]: n for n in top_nodes}
    resolve_jumps(top_nodes, top_by_exec)

    decoded_indices = list(asset.get("execution_order_export_indices") or [])
    decoded_names = list(asset.get("execution_order_names") or [])
    exec_order_matches = (
        [e["export_index"] for e in exec_entries] == decoded_indices
        and [e["name"] for e in exec_entries] == decoded_names
        and [n["top_level_order"] for n in top_nodes] == list(range(len(top_nodes)))
        and root_indices == decoded_indices
    )
    if not exec_order_matches:
        ctx.resolution_errors.append(
            "root Commands order != execution_order_export_indices == top_level_order"
        )

    reachable = {asset["root_export_index"]}
    collect_reachable(top_nodes, reachable)
    unreferenced = []
    for e in asset["exports"]:
        if e["export_index"] not in reachable:
            unreferenced.append({
                "export_index": e["export_index"],
                "name": e.get("name"),
                "class": e.get("class_name"),
                "outer_export_index": e.get("outer_export_index"),
            })

    flat = list(iter_nodes(top_nodes))
    result_flow = []
    dialogues = []
    run_scripts = []
    conditionals = []
    for n in flat:
        cls = n.get("class")
        if cls in EFFECT_BY_CLASS:
            eff = {
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "class": cls,
                "effect": EFFECT_BY_CLASS[cls],
                "params": n.get("params") or {},
            }
            if cls in BP_BYTECODE_ANNOTATIONS:
                ann = BP_BYTECODE_ANNOTATIONS[cls]
                eff["bytecode_effect"] = ann["bytecode_effect"]
                eff["bytecode_source"] = ann["bytecode_source"]
            result_flow.append(eff)
        if cls in DIALOGUE_CLASSES:
            params = n.get("params") or {}
            text = params.get("Text") if isinstance(params.get("Text"), dict) else None
            dialogues.append({
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "class": cls,
                "text_table": text.get("text_table") if text else None,
                "text_key": text.get("text_key") if text else None,
                "auto": params.get("Auto"),
            })
        if cls == "CBS_Command_RunScript":
            run_scripts.append({
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "target_asset_path": n.get("target_asset_path"),
                "target_asset_name": n.get("target_asset_name"),
                "target_in_decoded_assets": n.get("target_in_decoded_assets"),
            })
        if n.get("kind") == "if":
            conditionals.append({
                "kind": "if",
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "conditions": [
                    {"class": c["class"], "export_index": c["export_index"], "params": c["params"]}
                    for c in n.get("conditions") or []
                ],
                "then": [
                    {"name": c.get("name"), "class": c.get("class"), "export_index": c["export_index"]}
                    for c in n.get("then") or []
                ],
                "else": [
                    {"name": c.get("name"), "class": c.get("class"), "export_index": c["export_index"]}
                    for c in n.get("else") or []
                ],
            })
        if n.get("kind") == "switch":
            conditionals.append({
                "kind": "switch",
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "cases": [
                    {
                        "name": c.get("name"),
                        "export_index": c["export_index"],
                        "conditions": [
                            {"class": cc["class"], "export_index": cc["export_index"], "params": cc["params"]}
                            for cc in c.get("conditions") or []
                        ],
                        "commands": [
                            {"name": cc.get("name"), "class": cc.get("class"), "export_index": cc["export_index"]}
                            for cc in c.get("commands") or []
                        ],
                    }
                    for c in n.get("cases") or []
                ],
            })
        if n.get("kind") == "random":
            conditionals.append({
                "kind": "random",
                "path": n["path"],
                "exec_index": n["exec_index"],
                "export_index": n["export_index"],
                "name": n.get("name"),
                "candidates": [
                    {
                        "name": c.get("name"),
                        "export_index": c["export_index"],
                        "params": c.get("params") or {},
                        "commands": [
                            {"name": cc.get("name"), "class": cc.get("class"), "export_index": cc["export_index"]}
                            for cc in c.get("commands") or []
                        ],
                    }
                    for c in n.get("candidates") or []
                ],
            })

    fp = root_props.get("Fingerprint") or {}
    spec = {
        "asset_path": asset.get("asset_path"),
        "asset_name": asset.get("asset_path", "").split("/")[-1],
        "category": asset.get("event_script_category"),
        "root_export_index": asset.get("root_export_index"),
        "root_class": root.get("class_name"),
        "fingerprint": {
            "SourceHash": fp.get("SourceHash"),
            "CompilerVersion": fp.get("CompilerVersion"),
            "SchemaFingerprint": fp.get("SchemaFingerprint"),
            "SettingsFingerprint": fp.get("SettingsFingerprint"),
            "TextNamespaceGuid": fp.get("TextNamespaceGuid"),
        },
        "text_namespace_guid": root_props.get("TextNamespaceGuid"),
        "exports_total": len(asset.get("exports") or []),
        "exec_count": len(top_nodes),
        "exec_order_matches_root_commands": exec_order_matches,
        "resolution_errors": ctx.resolution_errors[errors_before:],
        "exec_order": exec_entries,
        "top_level": top_nodes,
        "unreferenced_exports": unreferenced,
        "result_flow": result_flow,
        "dialogues": dialogues,
        "run_scripts": run_scripts,
        "conditionals": conditionals,
    }
    return spec


# ---------------------------------------------------------------------------
# required-fact checks (F1-F8 script facts + exe anchors)
# ---------------------------------------------------------------------------

def build_checks(spec: dict) -> tuple[list, list]:
    scripts = spec["scripts"]
    checks = []

    def add(cid, desc, expected, actual, ok=None):
        if ok is None:
            ok = r6(expected) == r6(actual)
        checks.append({
            "id": cid,
            "description": desc,
            "expected": r6(expected),
            "actual": r6(actual),
            "ok": bool(ok),
        })

    def node(script, exec_index):
        for n in scripts[script]["top_level"]:
            if n["exec_index"] == exec_index:
                return n
        return None

    def rf(script, effect=None):
        out = scripts[script]["result_flow"]
        if effect is None:
            return out
        return [e for e in out if e["effect"] == effect]

    def rf_execs(script, effect):
        return [e["exec_index"] for e in rf(script, effect)]

    def params(entry):
        return entry.get("params") if isinstance(entry, dict) else None

    # --- source + structural integrity
    add("scripts.asset_count", "decoded scripts inventory has 126 assets",
        126, spec["source"]["event_scripts_decoded"]["counts"].get("assets"))
    add("scripts.decode_errors", "decoded scripts inventory reports 0 errors",
        0, spec["source"]["event_scripts_decoded"]["counts"].get("errors"))
    expected_exec_counts = {
        "CS_Battle_Draw": 48,
        "CS_Battle_Win": 103,
        "CS_Battle_Lose": 19,
        "CS_Battle_GameOver": 19,
        "CS_EVENT_010_00": 57,
        "CS_EVENT_020_00": 63,
    }
    for s, n in expected_exec_counts.items():
        add(f"exec_count.{s}", f"{s} top-level exec count == {n}", n, scripts[s]["exec_count"])
        add(f"exec_order_matches_root.{s}", f"{s} exec order == root Commands == execution_order_export_indices",
            True, scripts[s]["exec_order_matches_root_commands"])
        add(f"no_resolution_errors.{s}", f"{s} all nested refs resolved by package_index-1 + name",
            [], scripts[s]["resolution_errors"])
        add(f"no_unreferenced_exports.{s}", f"{s} every export reachable from root Commands",
            [], scripts[s]["unreferenced_exports"])

    # --- CS_Battle_Draw (F1)
    add("draw.addcoin_exec", "CS_Battle_Draw exec 26 is BP_ChobiCommand_AddCoinBattleWin_C",
        [("AddCoinBattleWin", 26)], [(e["effect"], e["exec_index"]) for e in rf("CS_Battle_Draw", "AddCoinBattleWin")])
    add("draw.hidecoin_exec", "CS_Battle_Draw exec 30 is BP_ChobiCommand_HideCoinUI_C",
        [("HideCoinUI", 30)], [(e["effect"], e["exec_index"]) for e in rf("CS_Battle_Draw", "HideCoinUI")])
    add("draw.restart_exec", "CS_Battle_Draw exec 45 is BCS_ChobiCommand_RestartMainGame",
        [("RestartMainGame", 45)], [(e["effect"], e["exec_index"]) for e in rf("CS_Battle_Draw", "RestartMainGame")])
    add("draw.bp_no_serialized_props", "CS_Battle_Draw BP AddCoinBattleWin/HideCoinUI exports carry no serialized properties",
        [{}, {}], [params(e) for e in rf("CS_Battle_Draw", "AddCoinBattleWin") + rf("CS_Battle_Draw", "HideCoinUI")])
    add("draw.win_overkill_tilt_after_restart_absent", "CS_Battle_Draw runs no ShowOverkillBonus/ShowLevelUp/StartSearchMode",
        [], [e["effect"] for e in rf("CS_Battle_Draw") if e["effect"] in ("ShowOverkillBonus", "ShowLevelUp", "StartSearchMode")])

    # --- CS_Battle_Win (F2)
    add("win.addcoin_exec", "CS_Battle_Win exec 26 is AddCoinBattleWin",
        [26], rf_execs("CS_Battle_Win", "AddCoinBattleWin"))
    add("win.hidecoin_exec", "CS_Battle_Win exec 53 is HideCoinUI",
        [53], rf_execs("CS_Battle_Win", "HideCoinUI"))
    add("win.hideoverkill_exec", "CS_Battle_Win exec 54 is HideOverkillBonus",
        [54], rf_execs("CS_Battle_Win", "HideOverkillBonus"))
    add("win.showlevelup_exec", "CS_Battle_Win exec 60 is ShowLevelUp",
        [60], rf_execs("CS_Battle_Win", "ShowLevelUp"))
    add("win.startsearchmode_execs", "CS_Battle_Win StartSearchMode at exec 66/79/92",
        [66, 79, 92], rf_execs("CS_Battle_Win", "StartSearchMode"))
    add("win.startsearchmode_win_omitted",
        "CS_Battle_Win StartSearchMode instances omit Win in serialized data (ctor default, see StartSearchMode..ctor anchor)",
        [{}, {}, {}], [params(e) for e in rf("CS_Battle_Win", "StartSearchMode")])
    win_if9 = node("CS_Battle_Win", 25)
    add("win.if9_condition", "CS_Battle_Win exec 25 If_9 condition is BCS_ChobiCondition_FamOverkill",
        ["BCS_ChobiCondition_FamOverkill"],
        [c["class"] for c in (win_if9 or {}).get("conditions") or []])
    add("win.if9_then_classes", "CS_Battle_Win If_9 then = [TiltBoard, ShowOverkillBonus]",
        ["BCS_ChobiCommand_TiltBoard", "BCS_ChobiCommand_ShowOverkillBonus"],
        [c["class"] for c in (win_if9 or {}).get("then") or []])
    win_if9_then = (win_if9 or {}).get("then") or []
    add("win.if9_overkill_text", "CS_Battle_Win ShowOverkillBonus Text key SYS_05BTN_ING_070",
        ["SYS_05BTN_ING_070"],
        [
            (c.get("params", {}).get("Text") or {}).get("text_key")
            for c in win_if9_then if c["class"] == "BCS_ChobiCommand_ShowOverkillBonus"
        ])

    # --- CS_Battle_Lose (F4)
    lose_ssm = rf("CS_Battle_Lose", "StartSearchMode")
    add("lose.startsearchmode_exec_win_false",
        "CS_Battle_Lose exec 18 StartSearchMode carries explicit Win=false (script args RemainLife only drive switch)",
        [{"exec": 18, "params": {"Win": False}}],
        [{"exec": e["exec_index"], "params": e["params"]} for e in lose_ssm])
    add("lose.no_coin_or_restart_effects",
        "CS_Battle_Lose has no AddCoinBattleWin/HideCoinUI/HideOverkillBonus/ShowLevelUp/RestartMainGame command",
        [], [e["effect"] for e in rf("CS_Battle_Lose") if e["effect"] in (
            "AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus", "ShowLevelUp", "RestartMainGame")])
    lose_cond = scripts["CS_Battle_Lose"]["conditionals"]
    switch_entries = [c for c in lose_cond if c["kind"] == "switch"]
    add("lose.switch_count", "CS_Battle_Lose has one top-level Switch (exec 10)", 1, len(switch_entries))
    sw = switch_entries[0] if switch_entries else {"cases": []}
    add("lose.switch_exec", "CS_Battle_Lose Switch at exec 10", 10, sw.get("exec_index"))
    add("lose.switch_case_conditions",
        "CS_Battle_Lose RemainLife switch cases: case0 Value omitted, case1 Value=2, case2 Value=3",
        [
            [{"class": "BCS_ChobiCondition_RemainLife", "params": {}}],
            [{"class": "BCS_ChobiCondition_RemainLife", "params": {"Value": 2}}],
            [{"class": "BCS_ChobiCondition_RemainLife", "params": {"Value": 3}}],
        ],
        [[{"class": c["class"], "params": c["params"]} for c in case["conditions"]] for case in sw.get("cases", [])])
    add("lose.dialogue_keys_by_path",
        "CS_Battle_Lose dialogue keys: LP-case EVE_021_*/EVE_022_*/EVE_023_* + top-level exec[14] dynamic dialogue",
        [
            ("exec[10].cases[0].commands[0]", "EVE_021_000"),
            ("exec[10].cases[0].commands[4]", "EVE_021_010"),
            ("exec[10].cases[1].commands[0]", "EVE_022_000"),
            ("exec[10].cases[1].commands[4]", "EVE_022_010"),
            ("exec[10].cases[2].commands[0]", "EVE_023_000"),
            ("exec[10].cases[2].commands[4]", "EVE_023_010"),
            ("exec[10].cases[2].commands[5]", "EVE_023_020"),
            ("exec[14]", None),
        ],
        [(d["path"], d["text_key"]) for d in scripts["CS_Battle_Lose"]["dialogues"]])

    # --- CS_Battle_GameOver (F5/F7)
    go_ach = rf("CS_Battle_GameOver", "AchieveEnding")
    add("gameover.achieve_ending", "CS_Battle_GameOver exec 5 AchieveEnding EndingID=1",
        [{"exec": 5, "EndingID": 1}],
        [{"exec": e["exec_index"], "EndingID": e["params"].get("EndingID")} for e in go_ach])
    go_show = rf("CS_Battle_GameOver", "ShowEnding")
    add("gameover.show_ending",
        "CS_Battle_GameOver exec 7 ShowEnding: T_ENDING_000, END_HEADING_BAD, END_000_VOICE, END_000, FadeSeconds~0.3",
        [{
            "exec": 7,
            "image": "/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000.T_ENDING_000",
            "heading": "END_HEADING_BAD",
            "voice": "END_000_VOICE",
            "name": "END_000",
            "fade": 0.3,
        }],
        [{
            "exec": e["exec_index"],
            "image": (e["params"].get("Image") or {}).get("path"),
            "heading": (e["params"].get("Heading") or {}).get("text_key"),
            "voice": (e["params"].get("Voice") or {}).get("text_key"),
            "name": (e["params"].get("Name") or {}).get("text_key"),
            "fade": round(e["params"].get("FadeSeconds", -1), 6),
        } for e in go_show])
    go_hide = rf("CS_Battle_GameOver", "HideEnding")
    add("gameover.hide_ending",
        "CS_Battle_GameOver exec 18 HideEnding FadeSeconds~0.3 KeepBackSeconds~0.2",
        [{"exec": 18, "fade": 0.3, "keep": 0.2}],
        [{"exec": e["exec_index"], "fade": round(e["params"].get("FadeSeconds", -1), 6),
          "keep": round(e["params"].get("KeepBackSeconds", -1), 6)} for e in go_hide])
    go_fi = node("CS_Battle_GameOver", 8)
    add("gameover.fadein", "CS_Battle_GameOver exec 8 FadeIn Duration=0.5",
        {"exec": 8, "class": "BCS_ChobiCommand_FadeIn", "Duration": 0.5},
        {"exec": go_fi["exec_index"], "class": go_fi["class"], "Duration": r6(go_fi["params"].get("Duration"))} if go_fi else None)
    go_bgm = node("CS_Battle_GameOver", 11)
    add("gameover.setbgmvolume", "CS_Battle_GameOver exec 11 SetBGMVolume Volume~0.3 Duration~0.3",
        {"exec": 11, "Volume": 0.3, "Duration": 0.3},
        {"exec": go_bgm["exec_index"], "Volume": r6(go_bgm["params"].get("Volume")),
         "Duration": r6(go_bgm["params"].get("Duration"))} if go_bgm else None)
    add("gameover.wait_execs", "CS_Battle_GameOver Wait Seconds=2.0 at exec 13",
        [{"exec": 13, "Seconds": 2.0}],
        [{"exec": e["exec_index"], "Seconds": r6(e["params"].get("Seconds"))} for e in rf("CS_Battle_GameOver", "Wait")])
    add("gameover.waitnext_execs", "CS_Battle_GameOver WaitNext at exec 15",
        [15], rf_execs("CS_Battle_GameOver", "WaitNext"))
    add("gameover.no_coin_effects", "CS_Battle_GameOver has no coin/restart/startsearch commands",
        [], [e["effect"] for e in rf("CS_Battle_GameOver") if e["effect"] in (
            "AddCoinBattleWin", "HideCoinUI", "RestartMainGame", "StartSearchMode", "ShowLevelUp")])
    go_dial = [(d["path"], d["text_key"]) for d in scripts["CS_Battle_GameOver"]["dialogues"]]
    add("gameover.no_dialogue_text_keys", "CS_Battle_GameOver decoded dialogues carry no text keys",
        [], [k for _, k in go_dial if k is not None])

    # --- CS_EVENT_010_00 (F2/F8)
    add("event010.addcoin_exec", "CS_EVENT_010_00 exec 8 is AddCoinBattleWin",
        [8], rf_execs("CS_EVENT_010_00", "AddCoinBattleWin"))
    add("event010.hidecoin_execs", "CS_EVENT_010_00 HideCoinUI at exec 20 and 41",
        [20, 41], rf_execs("CS_EVENT_010_00", "HideCoinUI"))
    add("event010.hideoverkill_exec", "CS_EVENT_010_00 exec 21 HideOverkillBonus",
        [21], rf_execs("CS_EVENT_010_00", "HideOverkillBonus"))
    add("event010.showlevelup_exec", "CS_EVENT_010_00 exec 44 ShowLevelUp",
        [44], rf_execs("CS_EVENT_010_00", "ShowLevelUp"))
    add("event010.startsearchmode_exec", "CS_EVENT_010_00 exec 46 StartSearchMode (Win omitted)",
        [{"exec": 46, "params": {}}],
        [{"exec": e["exec_index"], "params": e["params"]} for e in rf("CS_EVENT_010_00", "StartSearchMode")])
    e010_if = node("CS_EVENT_010_00", 7)
    add("event010.if_condition",
        "CS_EVENT_010_00 exec 7 If condition FamOverkill; then=[TiltBoard, ShowOverkillBonus]",
        {"cond": ["BCS_ChobiCondition_FamOverkill"],
         "then": ["BCS_ChobiCommand_TiltBoard", "BCS_ChobiCommand_ShowOverkillBonus"]},
        {"cond": [c["class"] for c in (e010_if or {}).get("conditions") or []],
         "then": [c["class"] for c in (e010_if or {}).get("then") or []]} if e010_if else None)
    add("event010.overkill_text", "CS_EVENT_010_00 ShowOverkillBonus Text key SYS_05BTN_ING_070",
        ["SYS_05BTN_ING_070"],
        [
            (c.get("params", {}).get("Text") or {}).get("text_key")
            for c in (e010_if or {}).get("then") or [] if c["class"] == "BCS_ChobiCommand_ShowOverkillBonus"
        ])

    # --- CS_EVENT_020_00 (F3 async CS_EVENT_020_00)
    e020_facts = [
        (11, "BCS_ChobiCommand_HideBoard", {}),
        (12, "BCS_ChobiCommand_CameraShake", {"Duration": 3.0}),
        (13, "CBS_Command_Wait", {"Seconds": 2.0}),
        (17, "BCS_ChobiCommand_PlayFamAnim", {"Wait": False}),
        (24, "BCS_ChobiCommand_FadeOut", {"Duration": 0.1}),
        (28, "BCS_ChobiCommand_StartComic", {}),
        (29, "CBS_Command_Wait", {"Seconds": 0.1}),
        (32, "BCS_ChobiCommand_PlayBGM", {"bKeepAfterScriptEnd": True}),
        (34, "CBS_Command_Wait", {"Seconds": 0.5}),
        (58, "BCS_ChobiCommand_WaitNext", {}),
        (60, "BCS_ChobiCommand_EnableDrunkEffect", {}),
    ]
    for exec_idx, exp_cls, exp_params in e020_facts:
        n = node("CS_EVENT_020_00", exec_idx)
        actual = None
        if n:
            actual = {"exec": exec_idx, "class": n["class"]}
            for k, v in exp_params.items():
                actual[k] = r6(n["params"].get(k))
        exp = {"exec": exec_idx, "class": exp_cls}
        exp.update(exp_params)
        add(f"event020.node.{exec_idx}", f"CS_EVENT_020_00 exec {exec_idx} = {exp_cls} {exp_params}", exp, actual)
    n17 = node("CS_EVENT_020_00", 17)
    add("event020.playfamanim_tag", "CS_EVENT_020_00 exec 17 PlayFamAnim tag Bacchus.Anim.Fam.MainGame.Win.A",
        "Bacchus.Anim.Fam.MainGame.Win.A",
        ((n17 or {}).get("params", {}).get("Anim") or {}).get("tag") if n17 else None)
    n32 = node("CS_EVENT_020_00", 32)
    add("event020.playbgm_path", "CS_EVENT_020_00 exec 32 PlayBGM Sound path ends .../bgm200.bgm200",
        "/Game/Bacchus/Audio/BGM/bgm200.bgm200",
        ((n32 or {}).get("params", {}).get("Sound") or {}).get("path") if n32 else None)
    n20 = node("CS_EVENT_020_00", 20)
    add("event020.camerashake_rig", "CS_EVENT_020_00 exec 20 CameraShake Rig .../CR_CameraShake_OnlyAxisY",
        "/Game/Bacchus/Gameplay/Camera/CameraShake/CR_CameraShake_OnlyAxisY.CR_CameraShake_OnlyAxisY",
        ((n20 or {}).get("params", {}).get("Rig") or {}).get("path") if n20 else None)
    e020_comic = []
    for exec_idx, exp_img in ((42, "T_EVENT_020_010"), (49, "T_EVENT_020_020"), (56, "T_EVENT_020_025")):
        n = node("CS_EVENT_020_00", exec_idx)
        e020_comic.append({
            "exec": exec_idx,
            "class": (n or {}).get("class"),
            "image_suffix": (((n or {}).get("params", {}).get("Image") or {}).get("path") or "").rsplit("/", 1)[-1],
            "FullMode": (n or {}).get("params", {}).get("FullMode"),
        })
    add("event020.changecomicimage",
        "CS_EVENT_020_00 ChangeComicImage at exec 42/49/56 = T_EVENT_020_010/020/025 FullMode=true",
        [
            {"exec": 42, "class": "BCS_ChobiCommand_ChangeComicImage", "image_suffix": "T_EVENT_020_010.T_EVENT_020_010", "FullMode": True},
            {"exec": 49, "class": "BCS_ChobiCommand_ChangeComicImage", "image_suffix": "T_EVENT_020_020.T_EVENT_020_020", "FullMode": True},
            {"exec": 56, "class": "BCS_ChobiCommand_ChangeComicImage", "image_suffix": "T_EVENT_020_025.T_EVENT_020_025", "FullMode": True},
        ], e020_comic)
    add("event020.dialogue_keys",
        "CS_EVENT_020_00 7 dialogue keys EVE_END01_000..060 at exec 37/44/45/46/51/52/53",
        [
            (37, "EVE_END01_000"), (44, "EVE_END01_010"), (45, "EVE_END01_020"),
            (46, "EVE_END01_030"), (51, "EVE_END01_040"), (52, "EVE_END01_050"),
            (53, "EVE_END01_060"),
        ],
        [(d["exec_index"], d["text_key"]) for d in scripts["CS_EVENT_020_00"]["dialogues"]])
    add("event020.run_scripts",
        "CS_EVENT_020_00 RunScript order: exec 36 CS_EVENT_020_Vomit, 41/43/48/50/55/57 CS_Comic_*, 62 CS_Comic_Exit; all targets decoded",
        [
            (36, "CS_EVENT_020_Vomit"),
            (41, "CS_Comic_ImageOut"),
            (43, "CS_Comic_ImageIn"),
            (48, "CS_Comic_ImageOut"),
            (50, "CS_Comic_ImageIn"),
            (55, "CS_Comic_ImageOut"),
            (57, "CS_Comic_ImageIn"),
            (62, "CS_Comic_Exit"),
        ],
        [(r["exec_index"], r["target_asset_name"]) for r in scripts["CS_EVENT_020_00"]["run_scripts"]])
    add("event020.run_scripts_resolved",
        "all CS_EVENT_020_00 RunScript targets exist in decoded script inventory",
        [True] * 8, [r["target_in_decoded_assets"] for r in scripts["CS_EVENT_020_00"]["run_scripts"]])
    add("event020.waitnext_execs", "CS_EVENT_020_00 WaitNext at exec 58", [58], rf_execs("CS_EVENT_020_00", "WaitNext"))

    # --- exe checks
    exe = spec["exe"]
    exe_checks = []
    if exe.get("status") == "SKIPPED":
        exe_checks.append({
            "id": "exe.skipped",
            "description": "exe cross-check skipped via --skip-exe (not verified on this run)",
            "expected": "CHECKED",
            "actual": "SKIPPED",
            "ok": None,
            "skipped": True,
        })
    else:
        def xadd(cid, desc, expected, actual, ok=None):
            exe_checks.append({
                "id": cid, "description": desc, "expected": expected, "actual": actual,
                "ok": bool(ok if ok is not None else (expected == actual)),
            })
        xadd("exe.sha256", "original exe sha256 matches pinned shipping build",
             EXPECTED_EXE_SHA256, exe.get("sha256"))
        xadd("exe.size", "original exe size matches 151,393,064 B",
             EXPECTED_EXE_SIZE, exe.get("size"))
        xadd("exe.image_base", "PE image base 0x140000000", hex(EXPECTED_IMAGE_BASE), exe.get("image_base"))
        failed = [a["name"] for a in exe["anchors"] if not a["ok"]]
        xadd("exe.anchors", f"all {len(exe['anchors'])} recovered-exe VA anchors are .pdata functions with pinned first-32-byte sha256",
             [], failed)
        bad_names = [n["class"] for n in exe["name_presence"] if not n["ok"]]
        xadd("exe.class_names", "native command/condition class names present in exe UTF-16 (BP_* absent)",
             [], bad_names)
        xadd("exe.bp_absent", "BP_ChobiCommand_AddCoinBattleWin_C / BP_ChobiCommand_HideCoinUI_C absent from exe (BPGC assets, not native)",
             BP_CLASSES, exe.get("bp_classes_absent_in_exe"))
        bad_strings = [s["string"] for s in exe["ascii_strings"] if not s["ok"]]
        xadd("exe.ascii_strings", "ASCII helper strings CalcVictoryCoinReward/GetRetryOpenLevelOptions/AddCoin/MarkFamWon present",
             [], bad_strings)
    return checks, exe_checks


# ---------------------------------------------------------------------------
# top-level build
# ---------------------------------------------------------------------------

def build_spec(repo: Path, scripts_json: Path, exe_path: Path | None, skip_exe: bool) -> dict:
    if not scripts_json.exists():
        raise FileNotFoundError(f"scripts JSON not found: {scripts_json}")
    raw = scripts_json.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    assets_by_name = {a["asset_path"].split("/")[-1]: a for a in doc["assets"]}
    missing = [s for s in TARGET_SCRIPTS if s not in assets_by_name]
    if missing:
        raise ValueError(f"target scripts missing from {scripts_json}: {missing}")
    scripts = {}
    all_classes = set()
    for name in TARGET_SCRIPTS:
        asset = assets_by_name[name]
        for e in asset["exports"]:
            all_classes.add(e["class_name"])
        ctx = ScriptContext(asset, assets_by_name)
        scripts[name] = build_script_spec(ctx, assets_by_name)
    exe = exe_cross_check(exe_path, skip_exe, sorted(all_classes))
    spec = {
        "schema": "dgps4.fix12.script_command_spec/1",
        "generator": "tools/parity/fix12_script_command_spec.py",
        "target_scripts": TARGET_SCRIPTS,
        "source": {
            "event_scripts_decoded": {
                "path": "analysis/gameplay/event_scripts_decoded.json",
                "sha256": sha256_bytes(raw),
                "bytes": len(raw),
                "counts": doc.get("counts"),
            }
        },
        "value_normalization": {
            "ftext": "history_type/key objects -> {text_table, text_key}",
            "instanced_struct": "Path -> {path}; Tag.TagName -> {tag}",
            "note": "absent properties are omitted in decoded data (no CDO default fill); summaries record only serialized values",
        },
        "exe": exe,
        "scripts": scripts,
    }
    checks, exe_checks = build_checks(spec)
    spec["checks"] = {"script_checks": checks, "exe_checks": exe_checks}
    canon = json.dumps(spec, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    spec["spec_canonical_sha256"] = sha256_bytes(canon)
    return spec


def load_evidence(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def diff_paths(ref, gen, path="$", out=None, limit=25):
    if out is None:
        out = []
    if len(out) >= limit:
        return out
    if type(ref) is not type(gen):
        out.append({"path": path, "ref": repr(ref)[:160], "generated": repr(gen)[:160]})
        return out
    if isinstance(ref, dict):
        for k in sorted(set(ref) | set(gen)):
            if k not in ref:
                out.append({"path": f"{path}.{k}", "ref": "<missing>", "generated": repr(gen[k])[:160]})
            elif k not in gen:
                out.append({"path": f"{path}.{k}", "ref": repr(ref[k])[:160], "generated": "<missing>"})
            else:
                diff_paths(ref[k], gen[k], f"{path}.{k}", out, limit)
            if len(out) >= limit:
                break
    elif isinstance(ref, list):
        if len(ref) != len(gen):
            out.append({"path": f"{path}.length", "ref": len(ref), "generated": len(gen)})
        for i in range(min(len(ref), len(gen))):
            diff_paths(ref[i], gen[i], f"{path}[{i}]", out, limit)
            if len(out) >= limit:
                break
    else:
        if ref != gen:
            out.append({"path": path, "ref": repr(ref)[:160], "generated": repr(gen)[:160]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository root (default: cwd)")
    ap.add_argument("--scripts-json", default="", help="event_scripts_decoded.json path")
    ap.add_argument("--exe", default="", help="original shipping exe path (default: env DG_ORIGINAL_EXE or cache path)")
    ap.add_argument("--skip-exe", action="store_true", help="skip exe cross-check (script spec only)")
    ap.add_argument("--json-out", default="", help="write deterministic spec JSON to this path")
    ap.add_argument("--check", default="", help="compare generated spec against a reference JSON")
    ap.add_argument("--quiet", action="store_true", help="only print failures and final status")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    scripts_json = Path(args.scripts_json) if args.scripts_json else repo / "analysis" / "gameplay" / "event_scripts_decoded.json"
    if args.skip_exe:
        exe_path = None
    else:
        exe_arg = args.exe or os.environ.get("DG_ORIGINAL_EXE", "") or DEFAULT_EXE
        exe_path = Path(exe_arg)
    try:
        spec = build_spec(repo, scripts_json, exe_path, args.skip_exe)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    script_checks = spec["checks"]["script_checks"]
    exe_checks = spec["checks"]["exe_checks"]
    failed_script = [c for c in script_checks if not c["ok"]]
    failed_exe = [c for c in exe_checks if c["ok"] is False]
    skipped_exe = [c for c in exe_checks if c.get("skipped")]

    if not args.quiet:
        print(f"scripts_json sha256={spec['source']['event_scripts_decoded']['sha256']} bytes={spec['source']['event_scripts_decoded']['bytes']}")
        for name in TARGET_SCRIPTS:
            s = spec["scripts"][name]
            effects = ",".join(f"{e['effect']}@{e['exec_index']}" for e in s["result_flow"])
            print(f"{name}: exec={s['exec_count']} exports={s['exports_total']} "
                  f"result_flow=[{effects}]")
        if spec["exe"].get("status") == "CHECKED":
            exe = spec["exe"]
            print(f"exe sha256={exe['sha256']} match={exe['sha256_match']} anchors_ok="
                  f"{sum(1 for a in exe['anchors'] if a['ok'])}/{len(exe['anchors'])} "
                  f"classes_ok={sum(1 for n in exe['name_presence'] if n['ok'])}/{len(exe['name_presence'])}")
        else:
            print("exe: SKIPPED")
        print(f"script_checks={sum(1 for c in script_checks if c['ok'])}/{len(script_checks)} "
              f"exe_checks={sum(1 for c in exe_checks if c['ok'])}/{len([c for c in exe_checks if not c.get('skipped')])}"
              f" spec_canonical_sha256={spec['spec_canonical_sha256']}")

    for c in failed_script + failed_exe:
        print(f"FAIL {c['id']}: {c['description']}")
        print(f"     expected={json.dumps(c['expected'], ensure_ascii=False)[:400]}")
        print(f"     actual  ={json.dumps(c['actual'], ensure_ascii=False)[:400]}")

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(spec, indent=1, ensure_ascii=False) + "\n"
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"wrote {out_path} bytes={out_path.stat().st_size} sha256={sha256_file(out_path)}")

    rc = 0 if not (failed_script or failed_exe) else 1

    if args.check:
        ref_path = Path(args.check)
        if not ref_path.exists():
            print(f"ERROR: reference JSON not found: {ref_path}", file=sys.stderr)
            return 2
        ref = load_evidence(ref_path)
        gen = json.loads(json.dumps(spec))
        if args.skip_exe:
            for obj in (ref, gen):
                obj.pop("exe", None)
                obj.pop("checks", None)
                obj.pop("spec_canonical_sha256", None)
        diffs = diff_paths(ref, gen)
        if diffs:
            rc = 1
            print(f"CHECK FAIL: generated spec differs from {ref_path} ({len(diffs)} shown):")
            for d in diffs:
                print(f"  {d['path']}: ref={d['ref']} generated={d['generated']}")
        else:
            scope = "source+scripts" if args.skip_exe else "full spec (exe+scripts+checks)"
            print(f"CHECK PASS: generated spec matches {ref_path} ({scope})")
    if rc == 0:
        note = " (exe checks skipped)" if skipped_exe else ""
        print(f"PASS: {len(script_checks)} script checks, "
              f"{len([c for c in exe_checks if not c.get('skipped')])} exe checks{note}")
    else:
        print("FAIL: fix12 script command spec checks failed")
    return rc


if __name__ == "__main__":
    sys.exit(main())
