#!/usr/bin/env python3
"""fix12 helper (agent-37): independent decoded growth-widget command audit (P03-C).

Slice: original/cooked evidence + C++ model conformance for the three decoded
growth-widget commands wired by agent-37 on the fix12 helper branch
(ShowGrowthScreen / ShowGrowthScreenLeftOnly / ShowLevelUp) and the
ResolveRetryButtonText precedence used by the fresh WB_GameOver_C widget.

Inputs (read directly, no imports from the repo or from tools/gameplay):
  * analysis/gameplay/story_bundle.json - decoded event-script bundle; this
    tool reads every asset/export whose class_name is one of the three growth
    command classes and checks the decoded property matrix.
  * the original shipping executable (never committed):
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
      151,393,064 B
      sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
      image base 0x140000000
    Default path: C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\...
    Override with --exe or DG_ORIGINAL_EXE; --skip-exe skips exe checks.
  * the C++ implementation files in this repo (source token checks) and,
    optionally, the built host test binary --harness <dg_fix12_agent37_...exe>
    whose stdout must end in "Summary: 4/4 tests passed, 0 failed checks".

What it emits (deterministic JSON, no timestamps):
  bundle   - story_bundle.json sha256/size + per-command decoded exports
             (script, export_index, top_level_order, properties) and counts.
             Pinned facts:
               ShowGrowthScreen x8 exports in 8 scripts, every export carries
               RetryText = FText StringTableEntry DA_LocalizeTextData_UI /
               SYS_05BTN_END_020;
               ShowGrowthScreenLeftOnly x2 exports in 2 scripts, no properties,
               command_classes super_type = BCS_ChobiCommand_ShowGrowthScreen;
               ShowLevelUp x3 exports in 3 scripts, no properties.
  exe      - own PE header/section/.pdata parse, pinned sha256/size, function
             anchors (VA -> .pdata RUNTIME_FUNCTION size + sha256 of the first
             32 bytes) for the growth command Execute bodies, the LeftOnly
             configuration virtual slot 0x144d872c0, ResolveRetryButtonText
             0x144e65ec0, SetRetryText 0x144e65f60, CreateWidget 0x143dc77f0,
             the class lookup helper 0x144d61f60 and the OnGrowthFinished
             callback 0x144d89400, plus direct raw-instruction checks of the
             call sites and field offsets:
               ShowGrowthScreen 0x144d86f30:
                 0x144d870eb xor edx,edx -> call 0x144e65f50 (leaf
                 "mov byte [rcx+0x328],dl; ret") -> IsLevelUpOnly = 0;
                 0x144d870fc lea rdx,[rbx+0x98] -> call 0x144e65f60
                 (SetRetryText, stores FText ptr +0x330/flags +0x338);
                 0x144d87114 call [rax+0x2e8] (virtual fresh-widget hook);
               ShowGrowthScreenLeftOnly slot 0x144d872c0:
                 call 0x1411ffe80 (FText::GetEmpty) -> call 0x144e65f60
                 (empty override) -> mov byte [rbx+0x340],1 (hide retry);
               ShowLevelUp 0x144d890b0:
                 0x144d89288 mov dl,1 -> call 0x144e65f50
                 (IsLevelUpOnly = 1); 0x144d892a3 lea r9 -> 0x144d89400
                 (OnGrowthFinished delegate bind via 0x144485b40);
               ResolveRetryButtonText 0x144e65ec0:
                 cmp byte [rcx+0x340],0 -> FText::GetEmpty 0x1411ffe80;
                 lea rdi,[rcx+0x330] -> FText::IsEmpty 0x141205d30 ->
                 cmovne rdi,rsi (r8 default) => hide > non-empty override >
                 default. Only call site 0x144d27570.
  cpp      - source token checks in growth_widget_state.h / main_game_session.cpp
             / event_router.cpp / condition_providers.hpp / runtime_engine.{h,cpp}
             and optional harness run result.
  checks   - list of {name, ok, detail}; any failure exits non-zero.

Exit codes: 0 pass, 1 check/evidence mismatch, 2 usage/harness input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
EXPECTED_IMAGE_BASE = 0x140000000
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_OUT = "reports/evidence/fix12/agent-37/growth_widget_audit.json"
REPO_ROOT = Path(__file__).resolve().parents[2]

# (label, VA, expected .pdata function size or None for a leaf without unwind
#  info, sha256 of the first 32 bytes at VA or None for leaf).
EXE_ANCHORS = [
    ("BCS_ChobiCommand_ShowGrowthScreen.Execute", 0x144D86F30, 853,
     "a813bc0100e38831bf02af1fdfceb31c559293b2282da780d9a60a60ab9539ef"),
    ("BCS_ChobiCommand_ShowGrowthScreenLeftOnly.virtual_0x2e8", 0x144D872C0, 38,
     "4dd3395bb844a107e21939c904f85e57c583a38c99186e5242e1ac609b9e1c49"),
    ("BCS_ChobiCommand_ShowLevelUp.Execute", 0x144D890B0, 550,
     "1dc02cb7e43867c5e9374e0ddc7b5b419336c825c05632113104e7a2211baa51"),
    ("ResolveRetryButtonText", 0x144E65EC0, 134,
     "77f0e98d5c9f4ddc160e5a386e96a678b2c2e57ca3af60acb5f8b6dd530f3c1f"),
    ("SetRetryText", 0x144E65F60, 103,
     "ea656a1c942989b5c20184f8a08c59c4b64fa7bf766b0a2393f0a94051c51fd1"),
    ("SetLevelUpOnly.leaf", 0x144E65F50, None, None),
    ("OnGrowthFinished", 0x144D89400, 160,
     "c5363923dadbf7dbc75b8bffbc058db61794e91b84a40304e884725c38eb85da"),
    ("CreateWidget", 0x143DC77F0, 425,
     "caa64d054ca0609392e6d701d3be3e038e26b50268c253081dca8122dc1c2a90"),
    ("WidgetClassLookup", 0x144D61F60, 126,
     "d6e3464081f304b03488569032a64384596e5fad9dce67984c94c28331e88775"),
]

# Raw instruction/call-site expectations: (label, VA, expected bytes hex).
INSTRUCTION_CHECKS = [
    ("ShowGrowthScreen.SetLevelUpOnly.arg0", 0x144D870EB, "33d2"),
    ("ShowGrowthScreen.SetLevelUpOnly.load_rcx", 0x144D870F4, "488bcf"),
    ("ShowGrowthScreen.call_SetLevelUpOnly", 0x144D870F7, "e854ee0d00"),
    ("ShowGrowthScreen.lea_retry_text", 0x144D870FC, "488d9398000000"),
    ("ShowGrowthScreen.call_SetRetryText", 0x144D87106, "e855ee0d00"),
    ("ShowGrowthScreen.call_virtual_0x2e8", 0x144D87114, "ff90e8020000"),
    ("LeftOnly.call_GetEmpty", 0x144D872C9, "e8b28b47fc"),
    ("LeftOnly.call_SetRetryText", 0x144D872D4, "e887ec0d00"),
    ("LeftOnly.mov_hide_1", 0x144D872D9, "c6834003000001"),
    ("ShowLevelUp.mov_dl_1", 0x144D89288, "b201"),
    ("ShowLevelUp.store_widget", 0x144D8928A, "4889b3a0000000"),
    ("ShowLevelUp.call_SetLevelUpOnly", 0x144D89294, "e8b7cc0d00"),
    ("ShowLevelUp.lea_delegate", 0x144D89299, "488d8e50030000"),
    ("ShowLevelUp.lea_OnGrowthFinished", 0x144D892A3, "4c8d0d56010000"),
    ("ShowLevelUp.call_bind_delegate", 0x144D892B2, "e889c86fff"),
    ("Resolve.cmp_hide_0x340", 0x144E65ECF, "80b94003000000"),
    ("Resolve.call_FText_GetEmpty", 0x144E65EDE, "e89d9f39fc"),
    ("Resolve.lea_override_0x330", 0x144E65F00, "488db930030000"),
    ("Resolve.call_FText_IsEmpty", 0x144E65F0A, "e821fe39fc"),
    ("Resolve.cmovne_rdi_rsi", 0x144E65F18, "480f45fe"),
    ("SetLevelUpOnly.body", 0x144E65F50, "889128030000c3"),
    ("SetRetryText.store_override_0x330", 0x144E65F84, "48898b30030000"),
]

# Relative call targets decoded from the e8 rel32 bytes at each call site:
# (label, call-site VA, expected target VA).
CALL_TARGET_CHECKS = [
    ("ShowGrowthScreen.call_SetLevelUpOnly", 0x144D870F7, 0x144E65F50),
    ("ShowGrowthScreen.call_SetRetryText", 0x144D87106, 0x144E65F60),
    ("LeftOnly.call_GetEmpty", 0x144D872C9, 0x1411FFE80),
    ("LeftOnly.call_SetRetryText", 0x144D872D4, 0x144E65F60),
    ("ShowLevelUp.call_SetLevelUpOnly", 0x144D89294, 0x144E65F50),
    ("ShowLevelUp.call_bind_delegate", 0x144D892B2, 0x144485B40),
    ("Resolve.call_FText_GetEmpty", 0x144E65EDE, 0x1411FFE80),
    ("Resolve.call_FText_IsEmpty", 0x144E65F0A, 0x141205D30),
]
# RIP-relative lea targets: (label, lea VA, expected target VA).
LEA_TARGET_CHECKS = [
    ("ShowLevelUp.lea_OnGrowthFinished", 0x144D892A3, 0x144D89400),
]
# Virtual slot +0x2e8 call at 0x144d87114: the LeftOnly class overrides the
# slot at 0x144d872c0 (not called directly; class vtable entry).
# ShowGrowthScreen call sites for ResolveRetryButtonText (only one xref).
RESOLVE_CALLER_VA = 0x144D27570
RESOLVE_CALLER_BYTES = "e84be91300"  # call 0x144e65ec0

# ASCII strings in the shipping exe (exact occurrence counts).
EXE_ASCII_STRINGS = [
    ("OnGrowthFinished", 2),
    ("ResolveRetryButtonText", 1),
]

# Decoded script matrix pins.
SHOW_GROWTH_SCREEN_SCRIPTS = 8
SHOW_GROWTH_SCREEN_LEFT_ONLY_SCRIPTS = 2
SHOW_LEVEL_UP_SCRIPTS = 3
RETRY_TEXT_KEY = "SYS_05BTN_END_020"
RETRY_TEXT_TABLE = "DA_LocalizeTextData_UI"
DEFAULT_RETRY_KEY = "SYS_05BTN_TTL_000"

CPP_TOKEN_CHECKS = [
    ("src/gameplay/growth_widget_state.h", [
        'kGrowthRetryTextDefaultKey = "SYS_05BTN_TTL_000"',
        "enum class GrowthWidgetCommand",
        "ShowGrowthScreen",
        "ShowGrowthScreenLeftOnly",
        "ShowLevelUp",
        "void apply_show_growth_screen(",
        "void apply_show_growth_screen_left_only()",
        "void apply_show_level_up()",
        "resolve_retry_button_text(",
    ]),
    ("src/gameplay/main_game_session.h", [
        '#include "gameplay/growth_widget_state.h"',
        "GrowthWidgetState growth_widget;",
    ]),
    ("src/gameplay/main_game_session.cpp", [
        'event.kind == "show_growth_screen"',
        'event.kind == "show_growth_screen_left_only"',
        'event.kind == "show_level_up"',
        'payload_text_key(event, "retry_text_key", "retry_text")',
        "growth_widget.apply_show_growth_screen(",
        "growth_widget.apply_show_growth_screen_left_only()",
        "growth_widget.apply_show_level_up()",
    ]),
    ("src/event_runtime/include/dg/event_runtime/condition_providers.hpp", [
        '#include "gameplay/growth_widget_state.h"',
        "gameplay::GrowthWidgetState growth_widget;",
    ]),
    ("src/event_runtime/src/event_router.cpp", [
        'event.kind == "show_growth_screen"',
        'event.kind == "show_growth_screen_left_only"',
        'event.kind == "show_level_up"',
        'payload_text_key(payload, "retry_text_key", "retry_text")',
        "state_.presentation.growth_widget.apply_show_growth_screen(",
        "state_.presentation.growth_widget.apply_show_growth_screen_left_only()",
        "state_.presentation.growth_widget.apply_show_level_up()",
    ]),
    ("src/ps4_app/runtime_engine.cpp", [
        "status.gameplay_growth_widget_commands = growth.total_commands();",
        "status.gameplay_growth_widget_is_level_up_only =",
        "growth.resolve_retry_text_key();",
    ]),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PeImage:
    """Minimal PE32+ image reader (sections, .pdata, raw VA mapping)."""

    def __init__(self, data: bytes):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("not an MZ image")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        machine, nsec = struct.unpack_from("<HH", data, pe_off + 4)
        opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ (0x20b), got {magic:#x}")
        self.machine = machine
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        sec_off = opt + opt_size
        self.sections = []
        for i in range(nsec):
            o = sec_off + i * 40
            name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize, va, rsize, roff = struct.unpack_from("<IIII", data, o + 8)
            self.sections.append({
                "name": name,
                "virtual_size": vsize,
                "virtual_address": va,
                "raw_size": rsize,
                "raw_offset": roff,
            })

    def va_to_offset(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["virtual_address"] <= rva < s["virtual_address"] + max(
                    s["virtual_size"], s["raw_size"]):
                off = s["raw_offset"] + (rva - s["virtual_address"])
                if off < len(self.data):
                    return off
        return None

    def read_va(self, va: int, size: int):
        off = self.va_to_offset(va)
        if off is None or off + size > len(self.data):
            return None
        return self.data[off:off + size]

    def pdata_functions(self):
        out = {}
        for s in self.sections:
            if s["name"] == ".pdata":
                count = s["virtual_size"] // 12
                for i in range(count):
                    begin, end, _unwind = struct.unpack_from(
                        "<III", self.data, s["raw_offset"] + i * 12)
                    out[self.image_base + begin] = self.image_base + end
                break
        return out


def audit_bundle(bundle_path: Path):
    raw = bundle_path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    classes = doc.get("command_classes", {})
    assets = doc.get("assets", [])

    result = {
        "path": str(bundle_path.name),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "counts": {},
        "command_classes": {},
        "show_growth_screen": [],
        "show_growth_screen_left_only": [],
        "show_level_up": [],
    }
    checks = []

    def add(command, script, export):
        props = {}
        for p in export.get("properties", []):
            value = p.get("value")
            if isinstance(value, dict) and "key" in value:
                props[p["name"]] = {
                    "type": p.get("type"),
                    "key": value.get("key"),
                    "history_type": value.get("history_type"),
                    "table_id": value.get("table_id"),
                }
            else:
                props[p["name"]] = {"type": p.get("type"), "value": value}
        result[command].append({
            "script": script,
            "export_index": export.get("export_index"),
            "name": export.get("name"),
            "class_name": export.get("class_name"),
            "top_level_order": export.get("top_level_order"),
            "properties": props,
        })

    for asset in assets:
        script = asset.get("basename") or asset.get("script_id") or ""
        for export in asset.get("exports", []):
            cname = export.get("class_name")
            if cname == "BCS_ChobiCommand_ShowGrowthScreen":
                add("show_growth_screen", script, export)
            elif cname == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly":
                add("show_growth_screen_left_only", script, export)
            elif cname == "BCS_ChobiCommand_ShowLevelUp":
                add("show_level_up", script, export)

    for key in ("show_growth_screen", "show_growth_screen_left_only",
                "show_level_up"):
        rows = sorted(result[key], key=lambda r: (r["script"], r["export_index"]))
        result[key] = rows
        result["counts"][key] = len(rows)
        result["counts"][key + "_scripts"] = len({r["script"] for r in rows})

    for cname in ("BCS_ChobiCommand_ShowGrowthScreen",
                  "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
                  "BCS_ChobiCommand_ShowLevelUp"):
        info = classes.get(cname, {})
        result["command_classes"][cname] = {
            "super_type": info.get("super_type"),
            "export_count": info.get("export_count"),
            "script_count": info.get("script_count"),
            "observed_properties": info.get("observed_properties"),
            "schema_properties": [
                p.get("name") for p in info.get("schema_properties", [])],
        }

    checks.append({
        "name": "bundle.show_growth_screen.count",
        "ok": (result["counts"]["show_growth_screen"] == SHOW_GROWTH_SCREEN_SCRIPTS
               and result["counts"]["show_growth_screen_scripts"]
               == SHOW_GROWTH_SCREEN_SCRIPTS),
        "detail": f"{result['counts']['show_growth_screen']} exports in "
                  f"{result['counts']['show_growth_screen_scripts']} scripts",
    })
    bad = []
    for row in result["show_growth_screen"]:
        rt = row["properties"].get("RetryText")
        if not rt or rt.get("key") != RETRY_TEXT_KEY or \
                rt.get("table_id") != RETRY_TEXT_TABLE or \
                rt.get("history_type") != "StringTableEntry":
            bad.append(f"{row['script']}#{row['export_index']}: {rt}")
    checks.append({
        "name": "bundle.show_growth_screen.retry_text_override",
        "ok": not bad and bool(result["show_growth_screen"]),
        "detail": f"all {len(result['show_growth_screen'])} exports carry "
                  f"RetryText {RETRY_TEXT_TABLE}/{RETRY_TEXT_KEY}"
                  if not bad else "; ".join(bad),
    })
    checks.append({
        "name": "bundle.show_growth_screen_left_only.count_and_props",
        "ok": (result["counts"]["show_growth_screen_left_only"]
               == SHOW_GROWTH_SCREEN_LEFT_ONLY_SCRIPTS
               and result["counts"]["show_growth_screen_left_only_scripts"]
               == SHOW_GROWTH_SCREEN_LEFT_ONLY_SCRIPTS
               and all(not r["properties"]
                       for r in result["show_growth_screen_left_only"])),
        "detail": f"{result['counts']['show_growth_screen_left_only']} exports "
                  f"in {result['counts']['show_growth_screen_left_only_scripts']} "
                  "scripts, 0 properties",
    })
    checks.append({
        "name": "bundle.show_level_up.count_and_props",
        "ok": (result["counts"]["show_level_up"] == SHOW_LEVEL_UP_SCRIPTS
               and result["counts"]["show_level_up_scripts"]
               == SHOW_LEVEL_UP_SCRIPTS
               and all(not r["properties"] for r in result["show_level_up"])),
        "detail": f"{result['counts']['show_level_up']} exports in "
                  f"{result['counts']['show_level_up_scripts']} scripts, "
                  "0 properties",
    })
    lonly_cls = result["command_classes"]["BCS_ChobiCommand_ShowGrowthScreenLeftOnly"]
    checks.append({
        "name": "bundle.left_only.inherits_show_growth_screen",
        "ok": lonly_cls["super_type"] == "BCS_ChobiCommand_ShowGrowthScreen",
        "detail": f"super_type={lonly_cls['super_type']}",
    })
    checks.append({
        "name": "bundle.command_classes.export_counts",
        "ok": (classes.get("BCS_ChobiCommand_ShowGrowthScreen", {}).get("export_count")
               == SHOW_GROWTH_SCREEN_SCRIPTS
               and classes.get("BCS_ChobiCommand_ShowGrowthScreenLeftOnly", {}).get("export_count")
               == SHOW_GROWTH_SCREEN_LEFT_ONLY_SCRIPTS
               and classes.get("BCS_ChobiCommand_ShowLevelUp", {}).get("export_count")
               == SHOW_LEVEL_UP_SCRIPTS),
        "detail": "command_classes export_count matches decoded export scan",
    })
    return result, checks


def audit_exe(exe_path: Path):
    raw = exe_path.read_bytes()
    result = {
        "path": exe_path.name,
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "image_base": None,
        "anchors": [],
        "instructions": [],
        "ascii_strings": [],
    }
    checks = []
    checks.append({
        "name": "exe.size",
        "ok": len(raw) == EXPECTED_EXE_SIZE,
        "detail": f"{len(raw)} bytes",
    })
    checks.append({
        "name": "exe.sha256",
        "ok": result["sha256"] == EXPECTED_EXE_SHA256,
        "detail": result["sha256"],
    })
    if not checks[0]["ok"] or not checks[1]["ok"]:
        # Still record structure if it parses, but do not trust anchors.
        try:
            pe = PeImage(raw)
            result["image_base"] = pe.image_base
        except Exception as exc:  # pragma: no cover - defensive
            result["pe_error"] = str(exc)
        return result, checks
    pe = PeImage(raw)
    result["image_base"] = pe.image_base
    result["sections"] = pe.sections
    funcs = pe.pdata_functions()
    checks.append({
        "name": "exe.image_base",
        "ok": pe.image_base == EXPECTED_IMAGE_BASE,
        "detail": f"{pe.image_base:#x}",
    })
    checks.append({
        "name": "exe.pdata.count",
        "ok": len(funcs) > 100000,
        "detail": f"{len(funcs)} RUNTIME_FUNCTION entries",
    })
    for label, va, size, sha32 in EXE_ANCHORS:
        matched = [b for b in funcs if b <= va < funcs[b]]
        entry = {
            "label": label,
            "va": f"{va:#x}",
            "pdata_begin": f"{matched[0]:#x}" if matched else None,
            "pdata_size": (matched[0] - va) if matched else None,
            "sha256_first32": None,
        }
        if size is not None:
            entry["pdata_size"] = size
            entry["pdata_begin"] = f"{va:#x}"
            data32 = pe.read_va(va, 32)
            entry["sha256_first32"] = sha256_bytes(data32) if data32 else None
            ok_size = bool(matched) and matched[0] == va and (funcs[matched[0]] - va) == size
            ok_sha = entry["sha256_first32"] == sha32
            entry["ok"] = ok_size and ok_sha
            checks.append({
                "name": f"exe.anchor.{label}",
                "ok": entry["ok"],
                "detail": f"va={va:#x} pdata_size={entry['pdata_size']} "
                          f"(expected {size}) sha256_first32="
                          f"{entry['sha256_first32']}",
            })
        else:
            # leaf without unwind data: checked through INSTRUCTION_CHECKS only
            entry["ok"] = not matched
            checks.append({
                "name": f"exe.anchor.{label}",
                "ok": entry["ok"],
                "detail": "leaf without .pdata entry (checked by byte body)",
            })
        result["anchors"].append(entry)

    for label, va, expected_hex in INSTRUCTION_CHECKS:
        actual = pe.read_va(va, len(expected_hex) // 2)
        actual_hex = actual.hex() if actual else None
        ok = actual_hex == expected_hex
        result["instructions"].append({
            "label": label,
            "va": f"{va:#x}",
            "expected": expected_hex,
            "actual": actual_hex,
            "ok": ok,
        })
        checks.append({
            "name": f"exe.insn.{label}",
            "ok": ok,
            "detail": f"va={va:#x} expected={expected_hex} actual={actual_hex}",
        })

    for label, va, expected_target in CALL_TARGET_CHECKS:
        raw5 = pe.read_va(va, 5)
        actual_target = None
        if raw5 is not None and raw5[0] == 0xE8:
            rel = struct.unpack_from("<i", raw5, 1)[0]
            actual_target = va + 5 + rel
        ok = actual_target == expected_target
        result.setdefault("call_targets", []).append({
            "label": label,
            "va": f"{va:#x}",
            "expected_target": f"{expected_target:#x}",
            "actual_target": f"{actual_target:#x}" if actual_target is not None else None,
            "ok": ok,
        })
        checks.append({
            "name": f"exe.call_target.{label}",
            "ok": ok,
            "detail": f"va={va:#x} target="
                      f"{actual_target and hex(actual_target)} expected={expected_target:#x}",
        })
    for label, va, expected_target in LEA_TARGET_CHECKS:
        raw7 = pe.read_va(va, 7)
        actual_target = None
        if raw7 is not None and raw7[:3] == b"\x4c\x8d\x0d":
            rel = struct.unpack_from("<i", raw7, 3)[0]
            actual_target = va + 7 + rel
        ok = actual_target == expected_target
        result.setdefault("lea_targets", []).append({
            "label": label,
            "va": f"{va:#x}",
            "expected_target": f"{expected_target:#x}",
            "actual_target": f"{actual_target:#x}" if actual_target is not None else None,
            "ok": ok,
        })
        checks.append({
            "name": f"exe.lea_target.{label}",
            "ok": ok,
            "detail": f"va={va:#x} target="
                      f"{actual_target and hex(actual_target)} expected={expected_target:#x}",
        })

    # ResolveRetryButtonText single call site: scan .text for e8 rel32 -> VA.
    text = next(s for s in pe.sections if s["name"] == ".text")
    text_bytes = raw[text["raw_offset"]:text["raw_offset"] + text["raw_size"]]
    target = 0x144E65EC0
    callers = []
    for i in range(len(text_bytes) - 5):
        if text_bytes[i] == 0xE8:
            rel = struct.unpack_from("<i", text_bytes, i + 1)[0]
            va = pe.image_base + text["virtual_address"] + i
            if va + 5 + rel == target:
                callers.append(va)
    call_ok = pe.read_va(RESOLVE_CALLER_VA, 5).hex() == RESOLVE_CALLER_BYTES
    result["resolve_retry_button_text_callers"] = [f"{c:#x}" for c in callers]
    checks.append({
        "name": "exe.resolve_retry_button_text.single_caller",
        "ok": callers == [RESOLVE_CALLER_VA] and call_ok,
        "detail": f"callers={[hex(c) for c in callers]} call_bytes="
                  f"{pe.read_va(RESOLVE_CALLER_VA, 5).hex()}",
    })

    for needle, expected_count in EXE_ASCII_STRINGS:
        count = raw.count(needle.encode("ascii"))
        result["ascii_strings"].append({
            "needle": needle,
            "count": count,
            "expected_count": expected_count,
        })
        checks.append({
            "name": f"exe.ascii.{needle}",
            "ok": count == expected_count,
            "detail": f"count={count} expected={expected_count}",
        })
    return result, checks


def audit_cpp(repo_root: Path, harness: str | None, harness_args):
    result = {"files": {}, "harness": None}
    checks = []
    for rel, tokens in CPP_TOKEN_CHECKS:
        path = repo_root / rel
        if not path.is_file():
            checks.append({
                "name": f"cpp.{rel}.exists",
                "ok": False,
                "detail": "missing file",
            })
            continue
        text = path.read_text(encoding="utf-8")
        missing = [t for t in tokens if t not in text]
        result["files"][rel] = {
            "bytes": path.stat().st_size,
            "sha256": sha256_bytes(path.read_bytes()),
            "tokens_checked": len(tokens),
            "missing_tokens": missing,
        }
        checks.append({
            "name": f"cpp.{rel}.tokens",
            "ok": not missing,
            "detail": f"{len(tokens)} tokens checked, {len(missing)} missing"
                      + (f": {missing}" if missing else ""),
        })
    if harness:
        hpath = Path(harness)
        if not hpath.is_file():
            raise FileNotFoundError(f"harness not found: {hpath}")
        proc = subprocess.run(
            [str(hpath)] + list(harness_args),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=600,
        )
        lines = proc.stdout.splitlines()
        summary = next((l for l in lines if l.startswith("Summary:")), None)
        result["harness"] = {
            "path": hpath.name,
            "exit_code": proc.returncode,
            "summary": summary,
            "output": lines,
        }
        ok = (proc.returncode == 0 and summary is not None
              and "4/4 tests passed, 0 failed checks" in summary)
        checks.append({
            "name": "cpp.harness.growth_widget_tests",
            "ok": ok,
            "detail": f"exit={proc.returncode} summary={summary}",
        })
    else:
        result["harness"] = {"skipped": True}
    return result, checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=str(REPO_ROOT),
                    help="repository root (default: resolved from tool path)")
    ap.add_argument("--bundle", default=None,
                    help="story_bundle.json path (default: <repo>/analysis/gameplay/story_bundle.json)")
    ap.add_argument("--exe", default=os.environ.get("DG_ORIGINAL_EXE", DEFAULT_EXE),
                    help="original shipping exe path (never committed)")
    ap.add_argument("--skip-exe", action="store_true",
                    help="skip original-exe checks")
    ap.add_argument("--harness", default=None,
                    help="built dg_fix12_agent37_growth_widget_tests.exe to run")
    ap.add_argument("--harness-arg", action="append", default=[],
                    help="extra argument passed to --harness")
    ap.add_argument("--out", default=None,
                    help=f"JSON output path (default: <repo>/{DEFAULT_OUT})")
    ap.add_argument("--stdout-only", action="store_true",
                    help="do not write the JSON file")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    bundle_path = Path(args.bundle) if args.bundle else (
        repo_root / "analysis" / "gameplay" / "story_bundle.json")
    out_path = Path(args.out) if args.out else repo_root / DEFAULT_OUT
    try:
        bundle, bundle_checks = audit_bundle(bundle_path)
        exe_result, exe_checks = ({}, [])
        if not args.skip_exe:
            exe_path = Path(args.exe)
            if not exe_path.is_file():
                print(f"error: original exe not found: {exe_path}", file=sys.stderr)
                return 2
            exe_result, exe_checks = audit_exe(exe_path)
        cpp_result, cpp_checks = audit_cpp(
            repo_root, args.harness, args.harness_arg)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    checks = bundle_checks + exe_checks + cpp_checks
    report = {
        "tool": "fix12_agent37_growth_widget_audit",
        "schema": "dgps4.fix12_agent37_growth_widget_audit/1",
        "bundle": bundle,
        "exe": exe_result if not args.skip_exe else {"skipped": True},
        "cpp": cpp_result,
        "checks": checks,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": sum(1 for c in checks if not c["ok"]),
            "failed_names": [c["name"] for c in checks if not c["ok"]],
        },
    }
    if not args.stdout_only:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, indent=2, sort_keys=False) + "\n",
            encoding="utf-8", newline="\n")
    for c in checks:
        print(f"{'PASS' if c['ok'] else 'FAIL'} {c['name']}: {c['detail']}")
    s = report["summary"]
    print(f"summary: {s['passed']}/{s['total']} checks passed, "
          f"{s['failed']} failed")
    if not args.stdout_only:
        print(f"out: {out_path}")
    return 0 if s["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
