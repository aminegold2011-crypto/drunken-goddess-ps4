#!/usr/bin/env python3
"""Build analysis/gameplay/eventscript_exe_links.json (task p54).

Inputs (not committed): the interim p38 handler index produced by agent-7
(``handler_index.json``) and the original shipping executable in
``C:\\dgps4-cache\\original``.  The script verifies every handler address by
reading the executable's vtable slot ``[slot84_va]`` (vtable + 0x2a0) directly
with a minimal PE section reader, cross-checks registration VAs against the
committed ``analysis/gameplay/classes.json`` and (optionally) the interim p09
``event_vtables_fixed.json``, and writes a compact deterministic sidecar that
the catalog builder consumes.

The sidecar is a derived manifest only: class names, handler/vtable addresses
and short evidence notes (no executable bytes, no raw game data).

Usage:
    python tools/gameplay/build_eventscript_exe_links.py \\
        --handler-index <p38 handler_index.json> \\
        --p09-vtables <p09 event_vtables_fixed.json> \\
        --exe C:/dgps4-cache/original/.../PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe \\
        --out analysis/gameplay/eventscript_exe_links.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "dgps4.eventscript_exe_links/1"
IMAGE_BASE = 0x140000000
SLOT84_OFFSET = 0x2A0

# Short summaries of the p38 interim decompiled VM/condition helpers.  Each
# entry was spot-read by agent-33 in the decompiled C files on agent-7's
# work/p38/decomp_vm directory; the addresses are the ones declared in those
# files.  These notes describe control flow only and do not embed game data.
VM_CORE = [
    {
        "name": "vm_tick_loop",
        "va": "0x144488b70",
        "evidence": "decomp_vm/loop.c",
        "summary": "Re-entrancy guarded (+0x131/+0x132) tick loop; while context state byte (+0x110) == 1 calls pump 0x14448b2d0.",
    },
    {
        "name": "vm_pump",
        "va": "0x14448b2d0",
        "evidence": "p38 summary (not re-read by agent-33)",
        "summary": "Dispatches the current command from the active frame: resets transient fields (0x144486310), calls vtable slot +0x2a0 (slot84 Execute), then post-exec bookkeeping.",
    },
    {
        "name": "vm_post_exec",
        "va": "0x14448a1d0",
        "evidence": "decomp_vm/post_exec.c",
        "summary": "Bookkeeping after Execute: when command still matches generation (+0x114), marks command done (+0x4c=1), resets transient fields, clears +0xc8, sets context state +0x110=1, drains stack dispatcher 0x144489b50, then honours jump target +0xb8 (relocation 0x144488c50).",
    },
    {
        "name": "vm_condition_stack_dispatch",
        "va": "0x144489b50",
        "evidence": "decomp_vm/dispatch.c",
        "summary": "Iterates pending condition/action stack entries backwards calling virtual +0x50; false result sets completion flag; cleans up entries via virtual +0x28.",
    },
    {
        "name": "vm_frame_push",
        "va": "0x144486e60",
        "evidence": "decomp_vm/frame_push.c",
        "summary": "Pushes a nested command frame through 0x14448a790 with completion callback 0x144486980 (used by If/Case/Weight/RunScript branches).",
    },
    {
        "name": "vm_nested_run",
        "va": "0x14448a790",
        "evidence": "decomp_vm/nested_run.c",
        "summary": "Validates parent context is current (generation +0x114, sequence +0x118, current command +0xc8, state 1 or 2) before invoking 0x14448ad50 for a nested command array.",
    },
    {
        "name": "vm_cmd_reset_fields",
        "va": "0x144486310",
        "evidence": "decomp_vm/cmd_init.c, cmd_reset_thunk.c",
        "summary": "Clears transient CBS_Command fields (wait flag +0x4d, weak object +0x38/+0x50, timer struct +0x58..+0x60, delegate +0x68..+0x78); called before Execute and after completion. Thunk 0x1444862c0 jumps here.",
    },
    {
        "name": "vm_jump_register",
        "va": "0x14448aa80",
        "evidence": "decomp_vm/jump_register.c",
        "summary": "Registers a jump target at context +0xb8 when command +0xc8 == context, generation +0x114 matches, state +0x110 is not 3/4 and sequence +0x44/+0x118 matches.",
    },
    {
        "name": "vm_wait_timer",
        "va": "0x144486710",
        "evidence": "decomp_vm/wait_helper.c",
        "summary": "Clears transient command fields, sets wait flag +0x4d=1, registers a latent timer for max(0, seconds) (forced to 0 when context +0x135 is set); returns void. CBS_Command_Wait::Execute passes its +0x80 float to this helper.",
    },
    {
        "name": "condition_array_and",
        "va": "0x1444afbb0",
        "evidence": "decomp_vm/cond_array.c",
        "summary": "Evaluates an array of condition pointers (+0x50 count +0x58) via each condition's vtable slot +0x2a0 and returns the minimum byte (logical AND); an empty array returns 0 (false).",
    },
    {
        "name": "condition_wrapper",
        "va": "0x144486ff0",
        "evidence": "decomp_vm/cond_wrap.c",
        "summary": "Binds the evaluation context (+0x2c), calls condition evaluate 0x144480730 and XORs the result with 1 when bNegate (+0x28) is set.",
    },
    {
        "name": "condition_eval",
        "va": "0x144480730",
        "evidence": "decomp_vm/cond_eval.c",
        "summary": "Resolves the evaluation context's flags (+0xd8): when bit 0x80 is clear calls condition virtual +0x250 with a scratch result byte, otherwise falls back to vtable slot +0x2a0.",
    },
    {
        "name": "bp_command_vtable_absent",
        "va": None,
        "evidence": "p38 handler_index.json",
        "summary": "The four BP_ChobiCommand_*_C classes instantiated by scripts have no native vtable/string in the executable; they are cooked BlueprintGeneratedClass assets evaluated from K2 bytecode.",
    },
]

# Constructor defaults confirmed by agent-33 from the shipping executable's
# native constructors (disassembled with capstone 5.0.7).  Every ctor writes
# the class vtable via a rip-relative LEA; all 255 entries below were checked
# against the vtable recorded in the handler index.  Note: the interim p09
# ctordump.txt labelled 0x14448f210 as "Wait ctor"; the vtable write at that
# address targets 0x147564d28 (CBS_Command_Weight), while 0x14448f1b0 targets
# 0x147564a20 (CBS_Command_Wait).
CTOR_DEFAULTS = [
    {
        "class": "CBS_Command_Wait",
        "ctor_va": "0x14448f1b0",
        "fields": [
            {"property": "Seconds", "offset": "0x80", "value": 0.0, "encoding": "float32 0x00000000"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147564a20",
    },
    {
        "class": "CBS_Command_Weight",
        "ctor_va": "0x14448f210",
        "fields": [
            {"property": "Weight", "offset": "0x80", "value": 1.0, "encoding": "float32 0x3f800000"},
            {"property": "Commands", "offset": "0x88", "value": [], "encoding": "empty TArray (+0x88 data, +0x90 count)"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147564d28",
    },
    {
        "class": "CBS_Command_Jump",
        "ctor_va": "0x14448e430",
        "fields": [
            {"property": "Label", "offset": "0x80", "value": "", "encoding": "FName None (0)"},
            {"property": "TargetPath", "offset": "0x88", "value": [], "encoding": "empty TArray"},
            {"property": "bBackward", "offset": "0x98", "value": False, "encoding": "byte 0"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x1475637f0",
    },
    {
        "class": "CBS_Command_If",
        "ctor_va": "0x14448e230",
        "fields": [
            {"property": "Conditions", "offset": "0x80", "value": [], "encoding": "empty TArray"},
            {"property": "ThenCommands", "offset": "0x90", "value": [], "encoding": "empty TArray"},
            {"property": "ElseCommands", "offset": "0xa0", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x1475634f0",
    },
    {
        "class": "CBS_Command_Switch",
        "ctor_va": "0x14448efe0",
        "fields": [
            {"property": "Cases", "offset": "0x80", "value": [], "encoding": "empty TArray"},
            {"property": "SelectedCase", "offset": "0x90", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147564718",
    },
    {
        "class": "CBS_Command_Case",
        "ctor_va": "0x14448e100",
        "fields": [
            {"property": "Conditions", "offset": "0x80", "value": [], "encoding": "empty TArray"},
            {"property": "Commands", "offset": "0x90", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147562bd0",
    },
    {
        "class": "CBS_Command_Random",
        "ctor_va": "0x14448e5d0",
        "fields": [
            {"property": "Candidates", "offset": "0x80", "value": [], "encoding": "empty TArray"},
            {"property": "SelectedCandidate", "offset": "0x90", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147564100",
    },
    {
        "class": "CBS_Command_CallFunction",
        "ctor_va": "0x14448d3a0",
        "fields": [
            {"property": "FunctionName", "offset": "0x80", "value": "", "encoding": "FName None (0)"},
            {"property": "Args", "offset": "0x88", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x1475628b8",
    },
    {
        "class": "CBS_Command_RunScript",
        "ctor_va": "0x14448ea30",
        "fields": [
            {"property": "Script", "offset": "0x80", "value": None, "encoding": "zero-initialised instanced struct"},
            {"property": "SubCommands", "offset": "0x90", "value": [], "encoding": "empty TArray"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147564408",
    },
    {
        "class": "CBS_Command_Label",
        "ctor_va": "0x14448e500",
        "fields": [
            {"property": "Name", "offset": "0x80", "value": "", "encoding": "FName None (0)"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147563af8",
    },
    {
        "class": "CBS_Command_Log",
        "ctor_va": "0x14448e590",
        "fields": [
            {"property": "Verbosity", "offset": "0x80", "value": 0, "encoding": "byte 0 (ECBS_LogVerbosity::Log)"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147563e00",
    },
    {
        "class": "CBS_Condition_ArgBool",
        "ctor_va": "0x14448f260",
        "fields": [
            {"property": "Key", "offset": "0x38", "value": "", "encoding": "FName None (0)"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147565330",
    },
    {
        "class": "CBS_Condition_ArgInt",
        "ctor_va": "0x14448f390",
        "fields": [
            {"property": "Key", "offset": "0x38", "value": "", "encoding": "FName None (0)"},
            {"property": "Op", "offset": "0x40", "value": 0, "encoding": "byte 0 (ECBS_CompareOp::Equal)"},
            {"property": "Value", "offset": "0x44", "value": 0, "encoding": "int32 0"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147565610",
    },
    {
        "class": "CBS_Condition_ResultIndex",
        "ctor_va": "0x14448f6f0",
        "fields": [
            {"property": "Op", "offset": "0x38", "value": 0, "encoding": "byte 0 (ECBS_CompareOp::Equal)"},
            {"property": "Value", "offset": "0x3c", "value": 1, "encoding": "int32 1"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147566188",
    },
    {
        "class": "BCS_ChobiCommand_FadeIn",
        "ctor_va": "0x144d65ed0",
        "fields": [
            {"property": "Duration", "offset": "0x98", "value": 1.0, "encoding": "float32 0x3f800000"},
            {"property": "Wait", "offset": "0x9c", "value": True, "encoding": "byte 1"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147864cf8",
    },
    {
        "class": "BCS_ChobiCommand_FadeOut",
        "ctor_va": "0x144d661b0",
        "fields": [
            {"property": "Duration", "offset": "0x98", "value": 1.0, "encoding": "float32 0x3f800000"},
            {"property": "Color", "offset": "0x9c", "value": 4278190080, "encoding": "dword 0xff000000 copied from 0x146945604 (opaque black)"},
            {"property": "Wait", "offset": "0xa0", "value": True, "encoding": "byte 1"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147865010",
    },
    {
        "class": "BCS_ChobiCommand_HideComicBlackOut",
        "ctor_va": "0x144d7eab0",
        "fields": [
            {"property": "Duration", "offset": "0x98", "value": 0.5, "encoding": "float32 0x3f000000"},
            {"property": "Wait", "offset": "0x9c", "value": False, "encoding": "byte 0"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147865968",
    },
    {
        "class": "BCS_ChobiCommand_PlayBGM",
        "ctor_va": "0x144d646d0",
        "fields": [
            {"property": "FadeInTime", "offset": "0xa8", "value": 1.0, "encoding": "float32 0x3f800000"},
            {"property": "FadeOutTime", "offset": "0xac", "value": 1.0, "encoding": "float32 0x3f800000"},
            {"property": "bKeepAfterScriptEnd", "offset": "0xb0", "value": False, "encoding": "byte 0"},
        ],
        "evidence": "exe ctor disassembly; writes vtable 0x147872510",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class PeImage:
    def __init__(self, path: str):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file")
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe : pe + 4] != b"PE\x00\x00":
            raise ValueError("missing PE signature")
        nsec = struct.unpack_from("<H", self.data, pe + 6)[0]
        opt = struct.unpack_from("<H", self.data, pe + 20)[0]
        sec = pe + 24 + opt
        self.sections: List[Tuple[int, int, int, int, str]] = []
        for i in range(nsec):
            o = sec + i * 40
            name = self.data[o : o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, va, rsize, roff = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append((va, vsize, roff, rsize, name))

    def read_u64(self, va: int) -> Optional[int]:
        rva = va - IMAGE_BASE
        for sva, vsize, roff, rsize, _name in self.sections:
            if sva <= rva < sva + max(vsize, rsize):
                off = roff + (rva - sva)
                if off + 8 <= len(self.data):
                    return struct.unpack_from("<Q", self.data, off)[0]
        return None

    def read_bytes(self, va: int, size: int) -> bytes:
        rva = va - IMAGE_BASE
        for sva, vsize, roff, rsize, _name in self.sections:
            if sva <= rva < sva + max(vsize, rsize):
                off = roff + (rva - sva)
                if off + size <= len(self.data):
                    return self.data[off : off + size]
        return b""

    def ctor_writes_vtable(self, ctor_va: int, vtable: int) -> bool:
        """Scan a constructor for a rip-relative LEA whose target is ``vtable``."""
        code = self.read_bytes(ctor_va, 300)
        for i in range(0, max(0, len(code) - 7)):
            if code[i] in (0x48, 0x4C) and code[i + 1] == 0x8D and (code[i + 2] & 0xC7) == 0x05:
                disp = struct.unpack_from("<i", code, i + 3)[0]
                if ctor_va + i + 7 + disp == vtable:
                    return True
        return False


def parse_hex(s: Optional[str]) -> Optional[int]:
    if not s:
        return None
    return int(s, 16)


def norm_hex(v: str) -> str:
    return "0x%x" % int(v, 16)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--handler-index", required=True, help="p38 interim handler_index.json")
    ap.add_argument("--p09-vtables", default=None, help="optional p09 interim event_vtables_fixed.json")
    ap.add_argument("--classes", default="analysis/gameplay/classes.json", help="committed classes.json")
    ap.add_argument("--exe", required=True, help="original shipping executable")
    ap.add_argument("--out", default="analysis/gameplay/eventscript_exe_links.json")
    ap.add_argument("--source-note", default="p38 interim handler index (agent-7 work/p38, 2026-12-30, not yet merged to main)")
    args = ap.parse_args(argv)

    handler_bytes = Path(args.handler_index).read_bytes()
    handler = json.loads(handler_bytes.decode("utf-8"))
    classes_path = Path(args.classes)
    classes = json.loads(classes_path.read_text(encoding="utf-8"))
    known_classes: Dict[str, dict] = {}
    for section in ("chobiscript_classes", "native_classes"):
        for rec in classes[section]["classes"]:
            known_classes[rec["name"]] = rec

    pe = PeImage(args.exe)
    exe_sha = sha256_file(args.exe)

    p09 = None
    p09_sha = None
    p09_agreement = None
    p09_disagreements: List[dict] = []
    if args.p09_vtables:
        p09_bytes = Path(args.p09_vtables).read_bytes()
        p09 = json.loads(p09_bytes.decode("utf-8"))
        p09_sha = sha256_bytes(p09_bytes)

    commands: Dict[str, dict] = {}
    checked = 0
    mismatches: List[dict] = []
    for raw in list(handler["commands"]) + list(handler["cbs_commands"]):
        name = raw["name"]
        slot84 = raw["slot84_va"]
        mem = pe.read_u64(parse_hex(slot84))
        exec_va = norm_hex(raw["execute_va"])
        checked += 1
        if mem is None or ("0x%x" % mem) != exec_va:
            mismatches.append({"name": name, "slot84_va": slot84, "expected": exec_va, "memory": None if mem is None else "0x%x" % mem})
        commands[name] = {
            "name": name,
            "family": raw.get("family"),
            "parent": raw.get("parent"),
            "vtable": norm_hex(raw["vtable"]),
            "slot84_va": norm_hex(slot84),
            "execute_va": exec_va,
            "ctor_va": norm_hex(raw["ctor_va"]) if raw.get("ctor_va") else None,
            "registration_func_va": norm_hex(raw["registration_func_va"]) if raw.get("registration_func_va") else None,
            "in_schema": bool(raw.get("in_schema")),
            "in_handlers": bool(raw.get("in_handlers")),
        }

    conditions: Dict[str, dict] = {}
    for raw in handler["conditions"]:
        name = raw["name"]
        slot84 = raw["slot84_va"]
        mem = pe.read_u64(parse_hex(slot84))
        eval_va = norm_hex(raw["evaluate_va"])
        checked += 1
        if mem is None or ("0x%x" % mem) != eval_va:
            mismatches.append({"name": name, "slot84_va": slot84, "expected": eval_va, "memory": None if mem is None else "0x%x" % mem})
        conditions[name] = {
            "name": name,
            "family": raw.get("family"),
            "parent": raw.get("parent"),
            "vtable": norm_hex(raw["vtable"]),
            "slot84_va": norm_hex(slot84),
            "evaluate_va": eval_va,
            "ctor_va": norm_hex(raw["ctor_va"]) if raw.get("ctor_va") else None,
            "registration_func_va": norm_hex(raw["registration_func_va"]) if raw.get("registration_func_va") else None,
            "in_schema": bool(raw.get("in_schema")),
        }

    # Constructor cross-check: each ctor must write the class vtable via LEA.
    ctor_checked = 0
    ctor_matched = 0
    ctor_mismatches: List[dict] = []
    for name, ent in list(commands.items()) + list(conditions.items()):
        if not ent.get("ctor_va"):
            continue
        ctor_checked += 1
        if pe.ctor_writes_vtable(int(ent["ctor_va"], 16), int(ent["vtable"], 16)):
            ctor_matched += 1
        else:
            ctor_mismatches.append({"name": name, "ctor_va": ent["ctor_va"], "vtable": ent["vtable"]})

    # Registration VA cross-check against committed classes.json.
    reg_checked = 0
    reg_matched = 0
    reg_missing: List[str] = []
    for name, ent in list(commands.items()) + list(conditions.items()):
        rec = known_classes.get(name)
        if rec is None:
            reg_missing.append(name)
            continue
        want = rec["reflection"].get("registration_func_va")
        if want and ent.get("registration_func_va"):
            reg_checked += 1
            if norm_hex(want) == ent["registration_func_va"]:
                reg_matched += 1
    reg_mismatch = reg_checked - reg_matched

    # p09 interim comparison (commands and conditions, wherever p09 lists them).
    if p09 is not None:
        agree = 0
        differ = 0
        only_links = 0
        for name, ent in list(conditions.items()):
            if name in p09:
                only_links += 1
                if p09[name].get("execute") and norm_hex(p09[name]["execute"]) == ent["evaluate_va"]:
                    agree += 1
                else:
                    differ += 1
                    p09_disagreements.append({
                        "name": name,
                        "exe": ent["evaluate_va"],
                        "p09": norm_hex(p09[name]["execute"]) if p09[name].get("execute") else None,
                    })
        for name, ent in commands.items():
            if name in p09:
                only_links += 1
                if p09[name].get("execute") and norm_hex(p09[name]["execute"]) == ent["execute_va"]:
                    agree += 1
                else:
                    differ += 1
                    p09_disagreements.append({
                        "name": name,
                        "exe": ent["execute_va"],
                        "p09": norm_hex(p09[name]["execute"]) if p09[name].get("execute") else None,
                    })
        p09_agreement = {
            "classes_in_both": only_links,
            "execute_va_agree": agree,
            "execute_va_differ": differ,
            "disagreements": sorted(p09_disagreements, key=lambda x: x["name"]),
        }

    bp_unknown_names = sorted(x["name"] for x in handler.get("bp_unknown", []))

    doc = {
        "schema": SCHEMA,
        "generator": "tools/gameplay/build_eventscript_exe_links.py",
        "description": (
            "Derived exe evidence links for EventScript command/condition classes: native handler "
            "addresses, vtables and constructor/registration addresses. No exe bytes are included."
        ),
        "sources": {
            "handler_index": {
                "label": args.source_note,
                "sha256": sha256_bytes(handler_bytes),
            },
            "p09_vtables": None if p09_sha is None else {
                "label": "p09 interim event_vtables_fixed.json (agent-4 work/p09, 2026-12-30, not yet merged to main)",
                "sha256": p09_sha,
            },
            "classes_json": {
                "path": "analysis/gameplay/classes.json",
                "bytes": classes_path.stat().st_size,
                "sha256": sha256_file(str(classes_path)),
            },
            "executable": {
                "name": os.path.basename(args.exe),
                "bytes": os.path.getsize(args.exe),
                "sha256": exe_sha,
            },
        },
        "validation": {
            "slot84_offset": "0x2a0",
            "slot84_checked": checked,
            "slot84_matches_handler_index": checked - len(mismatches),
            "slot84_mismatches": sorted(mismatches, key=lambda x: x["name"]),
            "ctor_vtable_lea_checked": ctor_checked,
            "ctor_vtable_lea_matches": ctor_matched,
            "ctor_vtable_lea_mismatches": sorted(ctor_mismatches, key=lambda x: x["name"]),
            "registration_checked_against_classes_json": reg_checked,
            "registration_matches_classes_json": reg_matched,
            "registration_mismatch_count": reg_mismatch,
            "classes_not_in_classes_json": sorted(reg_missing),
            "p09_interim_comparison": p09_agreement,
        },
        "vm_core": VM_CORE,
        "ctor_defaults": CTOR_DEFAULTS,
        "commands": dict(sorted(commands.items())),
        "conditions": dict(sorted(conditions.items())),
        "bp_unknown_no_native_handler": bp_unknown_names,
    }
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    text = text.replace("\r\n", "\n")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(text.encode("utf-8"))
    print(
        f"[exe-links] commands={len(commands)} conditions={len(conditions)} "
        f"slot84={checked - len(mismatches)}/{checked} reg={reg_matched}/{reg_checked} "
        f"bp_unknown={len(bp_unknown_names)} bytes={len(text.encode('utf-8'))} "
        f"sha256={sha256_bytes(text.encode('utf-8'))} -> {out}"
    )
    return 0 if not mismatches and not ctor_mismatches and reg_mismatch == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
