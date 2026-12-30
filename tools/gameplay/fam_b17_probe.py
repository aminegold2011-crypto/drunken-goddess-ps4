#!/usr/bin/env python3
"""Reproducible evidence probe for task b17 (Fam open-question closure).

Re-checks every b17 resolution against the committed analyses and the
shipping executable using only the Python standard library:

  * native BCS_ChobiCondition_FamTrickCutIn / FamTableLevel constructors,
    evaluators, comparison helpers and ECBS_CompareOp jump tables (raw PE
    bytes + section RVA mapping, no disassembler required);
  * CS_EVENT_060_00 absence across the IoStore package catalogue, pak entry
    table and all decoded EventScript assets, with the one dangling RunScript
    reference in CS_Serach_ConfirmFinishSearch;
  * CS_Battle_FamRule_CutIn serialized condition properties vs the resolved
    native defaults;
  * FRichCurveKey data for all six curve assets (curves.json vs manifest);
  * movie / flipbook / audio binding audit, including the
    T_FAM_STANDBY_A_TYPEB_01 -> T_FAM_STANDBY_A_TYPEB.mp4 mapping;
  * chooser evaluator self-test (143 curated vectors).

Usage (from the repo root):
    python tools/gameplay/fam_b17_probe.py
    python tools/gameplay/fam_b17_probe.py --json-out analysis/gameplay/fam_b17_probe.json
    python tools/gameplay/fam_b17_probe.py --exe PATH/TO/Shipping.exe

The probe is deterministic and writes relative repo paths and fixed keys; it
exits non-zero if any check fails.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(os.environ.get(
    "DG_ORIGINAL_EXE",
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
))
SCHEMA = "dgps4.fam-b17-probe.v1"
GENERATOR = "tools/gameplay/fam_b17_probe.py"
IMAGE_BASE_DEFAULT = 0x140000000

CHECKS: list[dict] = []


def check(check_id: str, actual, expected=None, detail: str | None = None) -> bool:
    if expected is None:
        ok = bool(actual)
    else:
        ok = actual == expected
    CHECKS.append({
        "id": check_id,
        "ok": bool(ok),
        "expected": expected,
        "actual": actual,
        "detail": detail,
    })
    return ok


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info(repo: Path, rel: str, extra: dict | None = None) -> dict:
    p = repo / rel
    b = p.read_bytes()
    out = {"path": rel, "bytes": len(b), "sha256": sha256_hex(b)}
    if extra:
        out.update(extra)
    return out


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def u64(data: bytes, off: int) -> int:
    return struct.unpack_from("<Q", data, off)[0]


def i32(data: bytes, off: int) -> int:
    return struct.unpack_from("<i", data, off)[0]


def hx(va: int) -> str:
    return f"0x{va:x}"


def rva_call_target(va: int, code: bytes, pos: int) -> int:
    if code[pos] != 0xE8:
        raise ValueError(f"expected E8 at {hx(va + pos)}")
    return va + pos + 5 + i32(code, pos + 1)


def rva_jmp_target(va: int, code: bytes, pos: int) -> int:
    if code[pos] != 0xE9:
        raise ValueError(f"expected E9 at {hx(va + pos)}")
    return va + pos + 5 + i32(code, pos + 1)


def lea_target(va: int, code: bytes, pos: int) -> int:
    if code[pos:pos + 3] != b"\x48\x8d\x05":
        raise ValueError(f"expected 48 8d 05 at {hx(va + pos)}")
    return va + pos + 7 + i32(code, pos + 3)


def scan_rel_targets(va: int, code: bytes, opcode: int) -> list[int]:
    out = []
    for i in range(len(code) - 4):
        if code[i] == opcode:
            out.append(va + i + 5 + i32(code, i + 1))
    return sorted(set(out))


def parse_pe(data: bytes) -> dict:
    if data[:2] != b"MZ":
        raise ValueError("not a PE file (missing MZ)")
    pe_off = u32(data, 0x3C)
    if data[pe_off:pe_off + 4] != b"PE\x00\x00":
        raise ValueError("not a PE file (missing PE signature)")
    machine = u16(data, pe_off + 4)
    section_count = u16(data, pe_off + 6)
    opt_size = u16(data, pe_off + 20)
    opt_off = pe_off + 24
    magic = u16(data, opt_off)
    if magic != 0x20B:
        raise ValueError(f"unsupported optional header magic {magic:#x} (expected PE32+ 0x20b)")
    image_base = u64(data, opt_off + 24)
    sections = []
    sec_off = opt_off + opt_size
    for i in range(section_count):
        o = sec_off + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("ascii", "replace")
        vsize = u32(data, o + 8)
        vaddr = u32(data, o + 12)
        rsize = u32(data, o + 16)
        rawptr = u32(data, o + 20)
        sections.append({
            "name": name,
            "virtual_size": vsize,
            "virtual_address": vaddr,
            "raw_size": rsize,
            "raw_pointer": rawptr,
        })
    return {
        "pe_offset": pe_off,
        "machine": f"0x{machine:04x}",
        "optional_magic": f"0x{magic:04x}",
        "image_base": image_base,
        "section_count": section_count,
        "sections": sections,
    }


def va_to_off(pe: dict, va: int) -> int:
    rva = va - pe["image_base"]
    for s in pe["sections"]:
        span = max(s["virtual_size"], s["raw_size"])
        if s["virtual_address"] <= rva < s["virtual_address"] + span:
            return s["raw_pointer"] + (rva - s["virtual_address"])
    raise KeyError(f"VA {hx(va)} is outside PE sections")


def read_code(data: bytes, pe: dict, va: int, length: int) -> bytes:
    off = va_to_off(pe, va)
    return data[off:off + length]


def analyze_comparator(data: bytes, pe: dict, va: int, table_rva: int, width: str) -> dict:
    """Decode the six-entry ECBS_CompareOp jump table and setcc targets."""
    base = pe["image_base"]
    code = read_code(data, pe, va, 0x50)
    table_off = va_to_off(pe, base + table_rva)
    names = {0x94: "sete", 0x95: "setne", 0x9C: "setl", 0x9E: "setle", 0x9F: "setg", 0x9D: "setge"}
    cases = []
    for op in range(6):
        rel = struct.unpack_from("<i", data, table_off + op * 4)[0]
        target = base + rel
        tcode = read_code(data, pe, target, 16)
        prefix = b"\x49\x3b\xd0" if width == "i64" else b"\x41\x3b\xd0"
        setcc = None
        mn = None
        if tcode.startswith(prefix) and len(tcode) >= 7:
            if tcode[3:6] == b"\x0f\x94\xc0":
                setcc = 0x94
            elif tcode[3:6] in (b"\x0f\x95\xc0", b"\x0f\x9c\xc0", b"\x0f\x9e\xc0", b"\x0f\x9f\xc0", b"\x0f\x9d\xc0"):
                setcc = tcode[4]
            if setcc is not None:
                mn = names[setcc]
        cases.append({
            "op_value": op,
            "target_va": hx(target),
            "target_bytes": tcode[:7].hex(),
            "setcc": mn,
            "operands": "rdx OP r8 (64-bit)" if width == "i64" else "edx OP r8d (32-bit)",
        })
    # Out-of-range (>5) must fall through to xor al,al; ret.
    oor = b"\x32\xc0\xc3"
    out_of_range_returns_false = oor in code
    return {
        "va": hx(va),
        "jump_table_va": hx(base + table_rva),
        "arg_register": "ecx=Op, rdx=lhs, r8=rhs",
        "cases": cases,
        "out_of_range_returns_false": out_of_range_returns_false,
        "code_bytes": code[:0x49].hex(),
    }


def analyze_native_conditions(data: bytes, pe: dict) -> tuple[dict, dict]:
    """Validate constructors/evaluators by raw opcode patterns and immediates."""
    # --- CBS_Condition constructor (base of BCS_ChobiCondition) ---
    cbs_va = 0x14447E970
    cbs = read_code(data, pe, cbs_va, 0x2C)
    cbs_vt = lea_target(cbs_va, cbs, 14)
    cbs_call = rva_call_target(cbs_va, cbs, 9)
    cbs_out = {
        "symbol": "CBS_Condition constructor (base class)",
        "va": hx(cbs_va),
        "length": len(cbs),
        "code_hex": cbs.hex(),
        "base_ctor_call": hx(cbs_call),
        "vtable_va": hx(cbs_vt),
        "field_writes": {
            "bNegate_0x28": {"pattern": "c6 43 28 00", "value": 0, "offset": 0x28},
            "ActiveInstance_0x2c": {"pattern": "33 c0 48 89 43 2c", "value": 0, "offset": 0x2C},
        },
        "decoded_defaults": {
            "bNegate": False,
            "ActiveInstance": "null (weak object pointer 0)",
        },
    }
    check("native.cbs_condition_ctor.base_call", cbs_call, 0x1414E9BF0)
    check("native.cbs_condition_ctor.vtable", cbs_vt, 0x147565030)
    check("native.cbs_condition_ctor.bNegate_zero", cbs[21:25].hex(), "c6432800")
    check("native.cbs_condition_ctor.active_instance_zero", cbs[28:34].hex(), "33c04889432c")

    # --- BCS_ChobiCondition constructor (direct base of both Fam conditions) ---
    bcs_va = 0x144CE1EF0
    bcs = read_code(data, pe, bcs_va, 0x21)
    bcs_call = rva_call_target(bcs_va, bcs, 9)
    bcs_vt = lea_target(bcs_va, bcs, 14)
    bcs_out = {
        "symbol": "BCS_ChobiCondition constructor",
        "va": hx(bcs_va),
        "length": len(bcs),
        "code_hex": bcs.hex(),
        "base_ctor_call": hx(bcs_call),
        "vtable_va": hx(bcs_vt),
    }
    check("native.bcs_condition_ctor.calls_cbs_condition", bcs_call, cbs_va)
    check("native.bcs_condition_ctor.vtable", bcs_vt, 0x147894038)

    # --- BCS_ChobiCondition_FamTableLevel constructor ---
    ftl_va = 0x144D916E0
    ftl = read_code(data, pe, ftl_va, 0x37)
    ftl_out = {
        "symbol": "BCS_ChobiCondition_FamTableLevel constructor",
        "va": hx(ftl_va),
        "length": len(ftl),
        "code_hex": ftl.hex(),
        "base_setup_call_1": hx(rva_call_target(ftl_va, ftl, 9)),
        "base_ctor_call": hx(rva_call_target(ftl_va, ftl, 20)),
        "base_setup_call_1_va": hx(rva_call_target(ftl_va, ftl, 9)),
        "vtable_va": hx(lea_target(ftl_va, ftl, 25)),
        "field_writes": {
            "Op_0x38_byte": {"pattern": "c6 43 38 00", "value": 0},
            "Value_0x3c_dword": {"pattern": "c7 43 3c 01 00 00 00", "value": 1},
        },
        "decoded_defaults": {
            "Op": {"raw_byte": 0, "enum": "ECBS_CompareOp::Equal"},
            "Value": {"raw_int32": 1, "schema_kind": "IntProperty"},
        },
    }
    check("native.fam_table_level_ctor.base_setup", rva_call_target(ftl_va, ftl, 9), 0x1414F2300)
    check("native.fam_table_level_ctor.base_ctor", rva_call_target(ftl_va, ftl, 20), bcs_va)
    check("native.fam_table_level_ctor.vtable", lea_target(ftl_va, ftl, 25), 0x1478987D0)
    check("native.fam_table_level_ctor.op_default_zero", ftl[32:36].hex(), "c6433800")
    check("native.fam_table_level_ctor.value_default_one", ftl[42:49].hex(), "c7433c01000000")

    # --- BCS_ChobiCondition_FamTrickCutIn constructor ---
    ftc_va = 0x144D91800
    ftc = read_code(data, pe, ftc_va, 0x32)
    ftc_out = {
        "symbol": "BCS_ChobiCondition_FamTrickCutIn constructor",
        "va": hx(ftc_va),
        "length": len(ftc),
        "code_hex": ftc.hex(),
        "base_setup_call_1": hx(rva_call_target(ftc_va, ftc, 9)),
        "base_ctor_call": hx(rva_call_target(ftc_va, ftc, 20)),
        "vtable_va": hx(lea_target(ftc_va, ftc, 25)),
        "field_writes": {
            "Op_0x38_byte_and_Value_0x39_byte": {
                "pattern": "66 c7 43 38 00 00",
                "bytes": [0, 0],
            },
        },
        "decoded_defaults": {
            "Op": {"raw_byte": 0, "enum": "ECBS_CompareOp::Equal"},
            "Value": {"raw_byte": 0, "enum": "EBCS_FamTrickCutIn::None"},
            "bNegate": {"raw_byte": 0, "value": False, "source": "CBS_Condition ctor"},
        },
    }
    check("native.fam_trick_cutin_ctor.base_setup", rva_call_target(ftc_va, ftc, 9), 0x1414F2300)
    check("native.fam_trick_cutin_ctor.base_ctor", rva_call_target(ftc_va, ftc, 20), bcs_va)
    check("native.fam_trick_cutin_ctor.vtable", lea_target(ftc_va, ftc, 25), 0x147898AC8)
    check("native.fam_trick_cutin_ctor.op_and_value_default_zero", ftc[32:38].hex(), "66c743380000")

    # --- FamTableLevel evaluator ---
    ftl_eval_va = 0x144D91720
    ftl_eval = read_code(data, pe, ftl_eval_va, 0xD0)
    ftl_calls = [t for t in scan_rel_targets(ftl_eval_va, ftl_eval[:0xD0], 0xE8)
                 if t in (0x144CFBA40, 0x142F072E0, 0x144E0B900, 0x14141A2A0)]
    ftl_jmps = [t for t in scan_rel_targets(ftl_eval_va, ftl_eval[:0xD0], 0xE9)
                if t in (0x14448D300,)]
    ftl_eval_out = {
        "symbol": "BCS_ChobiCondition_FamTableLevel evaluator/predicate",
        "va": hx(ftl_eval_va),
        "bytes_checked": 0xD0,
        "vtable_slot_call_0x170": "ff9070010000" in ftl_eval.hex(),
        "reads_subsystem_field_0x228": "488bb828020000" in ftl_eval.hex(),
        "calls": [hx(t) for t in ftl_calls],
        "tail_jumps_to": [hx(t) for t in ftl_jmps],
        "loads_op_byte_0x38": "0fb64e38" in ftl_eval.hex(),
        "loads_value_dword_0x3c": "448b463c" in ftl_eval.hex(),
        "decoded": "edx = computed current table level (return of 0x144e0b900); ecx = byte [this+0x38] Op; "
                   "r8d = dword [this+0x3c] Value; tail-jumps to 0x14448d300 (compare edx OP r8d).",
    }
    check("native.fam_table_level_eval.vtable_slot", "ff9070010000" in ftl_eval.hex(), True)
    check("native.fam_table_level_eval.reads_0x228", "488bb828020000" in ftl_eval.hex(), True)
    check("native.fam_table_level_eval.calls_level_getter", 0x144E0B900 in ftl_calls, True)
    check("native.fam_table_level_eval.loads_op_byte", "0fb64e38" in ftl_eval.hex(), True)
    check("native.fam_table_level_eval.loads_value_dword", "448b463c" in ftl_eval.hex(), True)
    check("native.fam_table_level_eval.jumps_to_comparator", ftl_jmps, [0x14448D300])

    # --- FamTrickCutIn evaluator ---
    ftc_eval_va = 0x144D91840
    ftc_eval = read_code(data, pe, ftc_eval_va, 0x7C)
    ftc_calls_all = scan_rel_targets(ftc_eval_va, ftc_eval[:0x7A], 0xE8)
    ftc_calls = [t for t in ftc_calls_all if t in
                 (0x144D56780, 0x144D56CA0, 0x144DF0ED0, 0x144DCE340, 0x1411C4430)]
    ftc_jmps = [t for t in scan_rel_targets(ftc_eval_va, ftc_eval[:0x7A], 0xE9)
                if t == 0x144D61630]
    ftc_eval_out = {
        "symbol": "BCS_ChobiCondition_FamTrickCutIn evaluator/predicate",
        "va": hx(ftc_eval_va),
        "bytes_checked": 0x7A,
        "calls": [hx(t) for t in ftc_calls],
        "tail_jumps_to": [hx(t) for t in ftc_jmps],
        "loads_value_byte_0x39": ftc_eval.hex().count("440fb64339"),
        "loads_op_byte_0x38": ftc_eval.hex().count("0fb64b38"),
        "decoded": "edi = helper 0x144dce340 result (computed EBCS_FamTrickCutIn byte 0..9); "
                   "ecx = byte [this+0x38] Op; edx = edi (or 0 on unavailable path); "
                   "r8b = byte [this+0x39] Value; tail-jumps to 0x144d61630 (compare rdx OP r8).",
    }
    check("native.fam_trick_cutin_eval.calls_helper_0x144dce340", 0x144DCE340 in ftc_calls, True)
    check("native.fam_trick_cutin_eval.calls_0x144df0ed0", 0x144DF0ED0 in ftc_calls, True)
    check("native.fam_trick_cutin_eval.loads_op_byte_twice", ftc_eval_out["loads_op_byte_0x38"] >= 2, True)
    check("native.fam_trick_cutin_eval.loads_value_byte_twice", ftc_eval_out["loads_value_byte_0x39"] >= 2, True)
    check("native.fam_trick_cutin_eval.jumps_to_comparator", ftc_jmps, [0x144D61630])

    # --- Helper 0x144dce340: combines up to two selected category bytes into EBCS_FamTrickCutIn ---
    comb_va = 0x144DCE340
    comb = read_code(data, pe, comb_va, 0x110)
    comb_out = {
        "symbol": "EBCS_FamTrickCutIn pair combiner (called by FamTrickCutIn evaluator)",
        "va": hx(comb_va),
        "length": 0x110,
        "reads_item_category_byte_0x154": "0fb68054010000" in comb.hex(),
        "max_two_items_compare_2": "4883f902" in comb.hex(),
        "constant_returns_b0": {
            "1": "b001" in comb.hex(),
            "2": "b002" in comb.hex(),
            "3": "b003" in comb.hex(),
            "4": "b004" in comb.hex(),
            "5": "b005" in comb.hex(),
            "6": "b006" in comb.hex(),
            "9": "b009" in comb.hex(),
        },
        "returns_7_or_8_via_add_al_7": "0f95c00407" in comb.hex(),
        "mapping_note": "0..9 result values match EBCS_FamTrickCutIn enum (None, Bottle, Rule, Card, "
                        "BottleBottle, BottleRule, BottleCard, RuleRule, RuleCard, CardCard); the helper "
                        "reads up to two item bytes at +0x154 and sorts them into min/max pairs.",
    }
    check("native.trick_pair_combiner.reads_0x154", "0fb68054010000" in comb.hex(), True)
    check("native.trick_pair_combiner.limits_to_two", "4883f902" in comb.hex(), True)
    check("native.trick_pair_combiner.all_constant_return_values",
          all(bytes.fromhex(k) in comb for k in ["b001", "b002", "b003", "b004", "b005", "b006", "b009"]), True)
    check("native.trick_pair_combiner.returns_7_8", "0f95c00407" in comb.hex(), True)

    # --- Comparators ---
    cmp64 = analyze_comparator(data, pe, 0x144D61630, 0x4D6167C, "i64")
    cmp32 = analyze_comparator(data, pe, 0x14448D300, 0x448D34C, "i32")
    expected_cc = ["sete", "setne", "setl", "setle", "setg", "setge"]
    for tag, cmp in (("cmp64", cmp64), ("cmp32", cmp32)):
        check(f"native.{tag}.cases", [c["setcc"] for c in cmp["cases"]], expected_cc)
        check(f"native.{tag}.out_of_range_false", cmp["out_of_range_returns_false"], True)

    native = {
        "schema": "dgps4.fam-native-conditions.v1",
        "pe": {
            "image_base": hx(pe["image_base"]),
            "machine": pe["machine"],
            "optional_magic": pe["optional_magic"],
            "section_count": pe["section_count"],
            "sections": [s["name"] for s in pe["sections"]],
        },
        "constructors": {
            "CBS_Condition": cbs_out,
            "BCS_ChobiCondition": bcs_out,
            "BCS_ChobiCondition_FamTableLevel": ftl_out,
            "BCS_ChobiCondition_FamTrickCutIn": ftc_out,
        },
        "evaluators": {
            "BCS_ChobiCondition_FamTableLevel": ftl_eval_out,
            "BCS_ChobiCondition_FamTrickCutIn": ftc_eval_out,
        },
        "trick_pair_combiner": comb_out,
        "comparators": {"compare_i64": cmp64, "compare_i32": cmp32},
        "compare_op_enum": [
            {"value": 0, "name": "Equal", "helper": "sete"},
            {"value": 1, "name": "NotEqual", "helper": "setne"},
            {"value": 2, "name": "Less", "helper": "setl"},
            {"value": 3, "name": "LessOrEqual", "helper": "setle"},
            {"value": 4, "name": "Greater", "helper": "setg"},
            {"value": 5, "name": "GreaterOrEqual", "helper": "setge"},
        ],
        "resolved_condition_semantics": {
            "FamTrickCutIn_entry_if": {
                "serialized_properties": {},
                "default_op": "ECBS_CompareOp::Equal (byte +0x38 = 0)",
                "default_value": "EBCS_FamTrickCutIn::None (byte +0x39 = 0)",
                "default_bNegate": False,
                "predicate": "computed EBCS_FamTrickCutIn == None (0)",
                "then": "PlayFullscreenMovie T_FAM_RULE_CUTIN (chroma_key=true, wait=false)",
                "else": "Switch on computed EBCS_FamTrickCutIn (Bottle/Rule/Card SE + combo default) "
                        "then PlayFamTrickCutIn DA_FamTrickCutIn",
                "evidence_level": "confirmed by native ctor defaults + evaluator/comparator disassembly",
            },
            "FamTableLevel_trailing_if": {
                "serialized_properties": {"Value": 4},
                "default_op": "ECBS_CompareOp::Equal (byte +0x38 = 0); ctor also defaults Value dword +0x3c = 1",
                "predicate": "computed current table level == 4",
                "then": "PlayFamAnim DA_FamAnim_Idle_C_06_Loop (wait=false)",
                "else": "none",
                "evidence_level": "confirmed by native ctor defaults + evaluator/comparator disassembly",
            },
            "FamTableLevel_combo_if": {
                "serialized_properties": {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4},
                "predicate": "computed current table level >= 4",
                "then": "PlaySE FemmeTrick_Combo2",
                "else": "PlaySE FemmeTrick_Combo1",
                "evidence_level": "explicit serialized Op; enum value 5 maps to setge in comparator",
            },
        },
    }
    return native, {"cbs": cbs_out, "bcs": bcs_out, "ftl": ftl_out, "ftc": ftc_out}


def probe_cs_event_060_00(repo: Path, manifest: dict) -> dict:
    pkg_path = repo / "analysis" / "iostore" / "packages.jsonl"
    package_rows = []
    package_types = Counter()
    for line in pkg_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        package_rows.append(r)
        package_types[r.get("package_type")] += 1
    packages_060_00 = sorted(r["package_path"] for r in package_rows if "CS_EVENT_060_00" in r.get("package_path", ""))
    packages_060_01 = sorted(r["package_path"] for r in package_rows if "CS_EVENT_060_01" in r.get("package_path", ""))

    pak_path = repo / "analysis" / "pak" / "pak_entries.tsv"
    pak_lines = pak_path.read_text(encoding="utf-8").splitlines()
    pak_rows = [ln.split("\t") for ln in pak_lines[1:] if ln.strip()]
    pak_060_00 = [r[0] for r in pak_rows if "CS_EVENT_060_00" in r[0]]
    pak_060_01 = [r[0] for r in pak_rows if "CS_EVENT_060_01" in r[0]]

    decoded = load_json(repo / "analysis" / "gameplay" / "event_scripts_decoded.json")
    asset_paths = [a["asset_path"] for a in decoded["assets"]]
    asset_060_00 = sorted(p for p in asset_paths if p.endswith("CS_EVENT_060_00"))
    asset_060_01 = sorted(p for p in asset_paths if p.endswith("CS_EVENT_060_01"))
    raw_refs = []
    for a in decoded["assets"]:
        blob = json.dumps(a)
        if "CS_EVENT_060_00" not in blob:
            continue
        refs = []
        for e in a["exports"]:
            props = json.dumps(e.get("properties") or {})
            if "CS_EVENT_060_00" not in props:
                continue
            paths = []
            for p in e.get("properties") or []:
                v = p.get("value")
                if isinstance(v, dict):
                    inst = (v.get("instanced_struct") or {}).get("properties") or {}
                    if isinstance(inst.get("Path"), str) and "CS_EVENT_060_00" in inst["Path"]:
                        paths.append(inst["Path"])
            refs.append({
                "export_index": e.get("export_index"),
                "export_name": e.get("name"),
                "class": e.get("class_name"),
                "outer_export_index": e.get("outer_export_index"),
                "script_path": paths[0] if paths else None,
            })
        raw_refs.append({"asset_path": a["asset_path"], "source_file": a.get("source_file"), "references": refs})
    refs_060_01 = []
    for a in decoded["assets"]:
        for e in a["exports"]:
            props = json.dumps(e.get("properties") or {})
            if "CS_EVENT_060_01" in props and a["asset_path"] != "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01":
                paths = []
                for p in e.get("properties") or []:
                    v = p.get("value")
                    if isinstance(v, dict):
                        inst = (v.get("instanced_struct") or {}).get("properties") or {}
                        if isinstance(inst.get("Path"), str) and "CS_EVENT_060_01" in inst["Path"]:
                            paths.append(inst["Path"])
                refs_060_01.append({
                    "referencing_asset": a["asset_path"],
                    "export_index": e.get("export_index"),
                    "export_name": e.get("name"),
                    "class": e.get("class_name"),
                    "script_path": paths[0] if paths else None,
                })

    unresolved = manifest["scripts"]["summary"]["run_script_targets_unresolved"]
    check("cs_event_060_00.iostore_package_absent", len(packages_060_00), 0)
    check("cs_event_060_00.pak_entry_absent", len(pak_060_00), 0)
    check("cs_event_060_00.decoded_asset_absent", len(asset_060_00), 0)
    check("cs_event_060_01.iostore_package_present", packages_060_01,
          ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"])
    check("cs_event_060_01.decoded_asset_present", asset_060_01,
          ["/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_01"])
    check("cs_event_060_00.only_dangling_reference_asset",
          [r["asset_path"] for r in raw_refs],
          ["/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch"])
    check("cs_event_060_00.dangling_runscript_export",
          [(r["export_index"], r["class"], r["script_path"]) for r in raw_refs[0]["references"]]
          if raw_refs else [],
          [(44, "CBS_Command_RunScript",
            "/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00.CS_EVENT_060_00")])
    check("cs_event_060_00.manifest_unresolved_targets", unresolved, ["CS_EVENT_060_00"])
    return {
        "iostore": {
            "path": "analysis/iostore/packages.jsonl",
            "record_count": len(package_rows),
            "package_types": dict(sorted(package_types.items())),
            "matches_cs_event_060_00": packages_060_00,
            "matches_cs_event_060_01": packages_060_01,
        },
        "pak": {
            "path": "analysis/pak/pak_entries.tsv",
            "data_row_count": len(pak_rows),
            "matches_cs_event_060_00": pak_060_00,
            "matches_cs_event_060_01": pak_060_01,
        },
        "decoded_scripts": {
            "path": "analysis/gameplay/event_scripts_decoded.json",
            "asset_count": len(asset_paths),
            "matches_cs_event_060_00": asset_060_00,
            "matches_cs_event_060_01": asset_060_01,
            "assets_referencing_cs_event_060_00": raw_refs,
            "assets_referencing_cs_event_060_01": refs_060_01,
        },
        "manifest_run_script_targets_unresolved": unresolved,
        "resolution": "absent_dead_reference: no cooked package/pak entry exists; only reachable from "
                      "CS_Serach_ConfirmFinishSearch case 0 RunScript export 44 (DemoBuild+HasKey case); "
                      "CS_EVENT_060_01 exists and is referenced by CS_EVENT_070_00 export 43.",
    }


def probe_cutin_conditions(manifest: dict) -> dict:
    cutin = manifest["scripts"]["cutin_script"]
    tree = cutin["tree"]
    sem = manifest["scripts"]["cutin_semantics"]
    entry_if = next(n for n in tree["commands"] if n.get("kind") == "if")
    trailing_if = next(n for n in tree["commands"]
                       if n.get("kind") == "if" and n is not entry_if)
    entry_conds = [{"class": c.get("class"), "properties": c.get("properties")} for c in entry_if["conditions"]]
    trailing_conds = [{"class": c.get("class"), "properties": c.get("properties")}
                      for c in trailing_if["conditions"]]
    switch = next(n for n in entry_if.get("else", []) if n.get("kind") == "switch")
    case_entries = []
    for case in switch["cases"]:
        conds = [{"class": c.get("class"), "properties": c.get("properties")}
                 for c in case.get("conditions", [])]
        nested = []
        for n in case.get("commands", []):
            if n.get("kind") == "if":
                nested.append([{"class": c.get("class"), "properties": c.get("properties")}
                               for c in n.get("conditions", [])])
        case_entries.append({"case_export": case.get("export_name"), "conditions": conds,
                             "nested_if_conditions": nested})
    check("cutin.entry_if_class", entry_conds,
          [{"class": "BCS_ChobiCondition_FamTrickCutIn", "properties": {}}])
    check("cutin.entry_then_movie",
          [(x.get("kind"), (x.get("movie") or {}).get("name"))
           for x in entry_if.get("then", [])],
          [("play_fullscreen_movie", "T_FAM_RULE_CUTIN")])
    check("cutin.entry_else_switch_before_trick",
          [x.get("kind") for x in entry_if.get("else", [])],
          ["switch", "play_fam_trick_cutin"])
    check("cutin.switch_case_conditions", [
        (c["conditions"][0]["properties"].get("Value") if c["conditions"] else None) for c in case_entries
    ], ["EBCS_FamTrickCutIn::Bottle", "EBCS_FamTrickCutIn::Rule", "EBCS_FamTrickCutIn::Card", None])
    combo_conds = next(c["nested_if_conditions"][0] for c in case_entries if c["nested_if_conditions"])
    check("cutin.combo_explicit_condition", combo_conds,
          [{"class": "BCS_ChobiCondition_FamTableLevel",
            "properties": {"Op": "ECBS_CompareOp::GreaterOrEqual", "Value": 4}}])
    check("cutin.trailing_condition_serialized", trailing_conds,
          [{"class": "BCS_ChobiCondition_FamTableLevel", "properties": {"Value": 4}}])
    check("cutin.trailing_then_anim",
          [(x.get("kind"), x.get("anim_da")) for x in trailing_if.get("then", [])],
          [("play_fam_anim", "DA_FamAnim_Idle_C_06_Loop")])
    return {
        "entry_if": {
            "class": entry_conds[0]["class"],
            "serialized_properties": entry_conds[0]["properties"],
            "then": [{"kind": x.get("kind"), "movie": (x.get("movie") or {}).get("name")}
                     for x in entry_if.get("then", [])],
            "else": [x.get("kind") for x in entry_if.get("else", [])],
            "resolved_default_op": "Equal (0)",
            "resolved_default_value": "None (0)",
            "resolved_predicate": "computed_trick == None",
        },
        "switch_cases": case_entries,
        "combo_if": combo_conds,
        "trailing_if": {
            "class": trailing_conds[0]["class"],
            "serialized_properties": trailing_conds[0]["properties"],
            "resolved_default_op": "Equal (0)",
            "serialized_value": 4,
            "resolved_predicate": "current_table_level == 4",
            "then": [{"kind": x.get("kind"), "anim_da": x.get("anim_da")}
                     for x in trailing_if.get("then", [])],
        },
        "serialized_note": "Only properties present in the cooked script tree are shown; missing Op/Value "
                           "properties inherit the native constructor CDO defaults verified in native_conditions.",
    }


def probe_curves(repo: Path, manifest: dict) -> dict:
    curves_path = repo / "analysis" / "gameplay" / "extracted" / "data" / "curves.json"
    curves_doc = load_json(curves_path)
    expected_keys = {
        "CurveVector_FamAnim_DrinkStrong": [(0.0, -10.0, "RCIM_Linear")],
        "CurveVector_FamAnim_Idle_C_01": [(0.0, 200.0, "RCIM_Linear"), (20.0, -200.0, "RCIM_Linear")],
        "CurveVector_CameraOffset_Drink": [
            (1.9, 4.825925e-09, "RCIM_Cubic"),
            (2.7, 1.0, "RCIM_Cubic"),
            (2.75, -2.5708122e-08, "RCIM_Cubic"),
        ],
        "CurveFloat_WaitSelectedGlass_EmissivePlane": [
            (0.0, 1.0, "RCIM_Linear"), (0.1, 0.0, "RCIM_Linear"), (0.5, 1.0, "RCIM_Linear"),
        ],
        "CurveFloat_GlassMoveToCenter": [
            (0.0, 0.0, "RCIM_Cubic"), (0.3, 1.0, "RCIM_Cubic"),
        ],
        "CurveFloat_WinItemDrop": [
            (0.0, 0.0, "RCIM_Cubic"), (0.3, 1.0, "RCIM_Cubic"),
        ],
    }
    check("curves.asset_count", curves_doc.get("assetCount"), 6)
    check("curves.assets_len", len(curves_doc.get("assets", [])), 6)
    by_name = {a["name"]: a for a in curves_doc["assets"]}
    m_curves = manifest["playback"]["curve_vectors"]
    summary = {}
    for name in sorted(expected_keys):
        a = by_name[name]
        prop_name = "FloatCurves" if "FloatCurves" in a["properties"] else "FloatCurve"
        keys = a["properties"][prop_name]["Keys"]
        got = [(k["Time"], k["Value"], k["InterpMode"]) for k in keys]
        check(f"curves.{name}.keys", got, expected_keys[name])
        m = m_curves.get(name) or {}
        check(f"curves.{name}.manifest_present", bool(m), True)
        check(f"curves.{name}.manifest_package_path", m.get("package_path"), a["asset"])
        check(f"curves.{name}.manifest_curve_property", m.get("curve_property"), prop_name)
        check(f"curves.{name}.manifest_keys", m.get("keys"), keys)
        summary[name] = {
            "package_path": a["asset"],
            "class": a["className"],
            "curve_property": prop_name,
            "key_count": len(keys),
            "keys": keys,
        }
    check("curves.manifest_key_set", sorted(m_curves.keys()), sorted(expected_keys))
    return {
        "source": file_info(repo, "analysis/gameplay/extracted/data/curves.json",
                            {"category": curves_doc.get("category"),
                             "asset_count": curves_doc.get("assetCount")}),
        "curves": summary,
        "b11_requested": ["CurveVector_FamAnim_DrinkStrong", "CurveVector_FamAnim_Idle_C_01",
                          "CurveVector_CameraOffset_Drink"],
        "note": "All FRichCurveKey fields (InterpMode, TangentMode, TangentWeightMode, Time, Value, "
                "ArriveTangent, ArriveTangentWeight, LeaveTangent, LeaveTangentWeight) are recorded in "
                "analysis/gameplay/extracted/data/curves.json and mirrored in playback.curve_vectors.",
    }


def probe_bindings(repo: Path, manifest: dict) -> dict:
    movies = manifest["movies"]
    anims = manifest["animations"]["animations"]
    flipbooks = manifest["flipbooks"]["flipbooks"]
    audio = manifest["audio"]
    video_manifest = load_json(repo / "analysis" / "video" / "extracted_manifest.json")

    # --- movies / media sources ---
    media_sources = movies["media_sources"]
    movie_rows = movies["movies"]
    matched = [m for m in movie_rows if m.get("manifest_match")]
    media_groups = defaultdict(list)
    for a in anims:
        med = a.get("media")
        if med:
            media_groups[med["source_name"]].append(a["name"])
    shared = {k: sorted(v) for k, v in sorted(media_groups.items()) if len(v) > 1}
    unreferenced = movies["summary"]["unreferenced_media_sources"]
    typeb = next(m for m in movie_rows if m.get("media_source") == "T_FAM_STANDBY_A_TYPEB_01")
    v_typeb = next(v for v in video_manifest["videos"] if v.get("filename") == "T_FAM_STANDBY_A_TYPEB.mp4")
    typeb_out = {
        "media_source_asset": typeb["media_source"],
        "media_source_package": typeb["media_source_package"],
        "file_path": typeb["file_path"],
        "mp4_filename": typeb["filename"],
        "mp4_stem": typeb["mp4_stem"],
        "expected_file_path_from_pak": typeb["expected_file_path_from_pak"],
        "virtual_path_matches_pak": typeb["virtual_path_matches_pak"],
        "filename_stem_matches_source_name": typeb["filename_stem_matches_source_name"],
        "bytes": typeb["bytes"],
        "sha256": typeb["sha256"],
        "duration_seconds": typeb["duration_seconds"],
        "video": {
            "width": typeb["video"]["width"], "height": typeb["video"]["height"],
            "profile_level": typeb["video"]["profile_level"],
            "avg_frame_rate": typeb["video"]["avg_frame_rate"],
            "nb_frames": typeb["video"]["nb_frames"],
        },
        "referenced_by_das": typeb["referenced_by_das"],
        "ucas_reference": typeb["ucas_reference"],
        "video_manifest_entry": {
            "filename": v_typeb["filename"],
            "pak_path": v_typeb["pak_path"],
            "bytes": v_typeb["bytes"],
            "sha256": v_typeb["sha256"],
            "ue_package_guess": v_typeb.get("ue_package_guess"),
        },
        "mismatch_record": next(m for m in movies["summary"]["mismatches"]
                                if m.get("media_source") == "T_FAM_STANDBY_A_TYPEB_01"),
        "resolution": "The FileMediaSource asset is named T_FAM_STANDBY_A_TYPEB_01 while its "
                      "FilePath points at ./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4; the pak entry, "
                      "extracted video manifest and UCAS media_source_ref all use T_FAM_STANDBY_A_TYPEB.mp4 "
                      "(bytes/sha256 match), so the source resolves to DA_FamAnim_Idle_B_00.",
    }
    check("bindings.media_sources", len(media_sources), 54)
    check("bindings.movies", len(movie_rows), 54)
    check("bindings.movies_matched", len(matched), 54)
    check("bindings.media_shared_da_count", sum(len(v) for v in media_groups.values()), 62)
    check("bindings.media_unique_sources", len(media_groups), 53)
    check("bindings.media_unreferenced_by_da", unreferenced, ["T_FAM_RULE_CUTIN"])
    cutin_movie = next(m for m in movie_rows if m.get("media_source") == "T_FAM_RULE_CUTIN")
    check("bindings.cutin_movie_script_reference",
          [(r.get("script"), r.get("export_index")) for r in cutin_movie.get("script_references", [])],
          [("CS_Battle_FamRule_CutIn", 2)])
    check("bindings.typeb_source", typeb["media_source"], "T_FAM_STANDBY_A_TYPEB_01")
    check("bindings.typeb_filename", typeb["filename"], "T_FAM_STANDBY_A_TYPEB.mp4")
    check("bindings.typeb_file_path", typeb["file_path"], "./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4")
    check("bindings.typeb_virtual_path_matches", typeb["virtual_path_matches_pak"], True)
    check("bindings.typeb_stem_mismatch", typeb["filename_stem_matches_source_name"], False)
    check("bindings.typeb_das", typeb["referenced_by_das"], ["DA_FamAnim_Idle_B_00"])
    check("bindings.typeb_sha_matches_video_manifest", typeb["sha256"], v_typeb["sha256"])
    check("bindings.typeb_ucas_ref_path", (typeb.get("ucas_reference") or {}).get("media_source_ref"),
          "./Bacchus/Movie/Fam/T_FAM_STANDBY_A_TYPEB.mp4")

    # --- flipbooks / b11 Idle_C_06_Loop correction ---
    fb_names = {fb["name"] for fb in flipbooks}
    fb_refs = {}
    for a in anims:
        if a.get("backend") == "flipbook":
            fb = a["flipbook"]
            fb_refs[a["name"]] = [fb.get("front"), fb.get("back")]
    referenced_fb = {n for pair in fb_refs.values() for n in pair}
    unused_fb = sorted(fb_names - referenced_fb)
    c06loop = next(a for a in anims if a["name"] == "DA_FamAnim_Idle_C_06_Loop")
    c02 = next(a for a in anims if a["name"] == "DA_FamAnim_Idle_C_02")
    check("bindings.flipbook_total", len(flipbooks), 30)
    check("bindings.flipbook_by_area", manifest["flipbooks"]["summary"]["by_area"],
          {"character": 15, "event_010": 6, "trick": 9})
    check("bindings.flipbook_das", len(fb_refs), 10)
    check("bindings.flipbook_unique_refs", len(referenced_fb), 20)
    check("bindings.flipbook_all_refs_resolve", sorted(referenced_fb - fb_names), [])
    check("bindings.idle_c_06_loop_backend", c06loop["backend"], "media")
    check("bindings.idle_c_06_loop_media_source", c06loop["media"]["source_name"],
          "T_FAM_STANDBY_A_TYPEC_06")
    check("bindings.idle_c_06_loop_loop", c06loop["media_player_options"]["loop"], "Enabled")
    check("bindings.idle_c_06_loop_media_frames", c06loop["media"]["video"]["nb_frames"], 19)
    check("bindings.idle_c_06_loop_duration", c06loop["media"]["duration_seconds"], 0.791667)
    check("bindings.idle_c_02_backend", c02["backend"], "flipbook")
    check("bindings.idle_c_02_flipbook", [c02["flipbook"]["front"], c02["flipbook"]["back"]],
          ["PF_FAM_STANDBY_A_TYPEC_02_FRONT", "PF_FAM_STANDBY_A_TYPEC_02_BACK"])
    check("bindings.idle_c_02_frames", [c02["flipbook"]["front_frames"], c02["flipbook"]["back_frames"]],
          [6, 6])
    check("bindings.idle_c_02_duration", c02["flipbook"]["front_duration_seconds"], 0.4)

    # --- audio ---
    waves = audio["waves"]
    se = [w for w in waves if w["folder"] == "SE"]
    voice = [w for w in waves if w["folder"] == "Voice"]
    se_names = {w["name"] for w in se}
    voice_names = {w["name"] for w in voice}
    playse_names = set(manifest["scripts"]["se_usage_by_name"].keys())
    se_in_playse = sorted(se_names & playse_names)
    se_not_in_playse = sorted(se_names - playse_names)
    voice_in_playse = sorted(voice_names & playse_names)
    check("bindings.audio_total", len(waves), 52)
    check("bindings.audio_folders", [len(se), len(voice)], [15, 37])
    check("bindings.audio_se_refs", se_in_playse, audio["summary"]["se_referenced_by_scripts"])
    check("bindings.audio_se_unreferenced", se_not_in_playse, ["CheersReaction", "DrinkingReaction"])
    check("bindings.audio_voice_direct_playse", voice_in_playse, [])
    audio_out = {
        "total": len(waves),
        "se_count": len(se),
        "voice_count": len(voice),
        "se_referenced_by_playse": se_in_playse,
        "se_not_referenced_by_playse": se_not_in_playse,
        "voice_directly_referenced_by_playse": voice_in_playse,
        "playse_names_total_in_scripts": len(playse_names),
        "note": "PlaySE command names outside the 15 Fam SE waves refer to other (non-Fam-inventory) "
                "sound assets and are not part of this 52-wave metadata set; 13/15 Fam SE waves are "
                "referenced directly by PlaySE; 2 SE waves (CheersReaction, DrinkingReaction) and all "
                "37 Voice waves have no direct PlaySE command.",
    }
    return {
        "movies": {
            "media_source_count": len(media_sources),
            "movie_count": len(movie_rows),
            "matched_count": len(matched),
            "da_referenced_media_source_count": len(media_groups),
            "unreferenced_by_da": unreferenced,
            "shared_media_source_groups": shared,
            "typeb_mapping": typeb_out,
        },
        "flipbooks": {
            "total": len(flipbooks),
            "by_area": manifest["flipbooks"]["summary"]["by_area"],
            "flipbook_backed_das": fb_refs,
            "referenced_flipbooks": len(referenced_fb),
            "unused_flipbooks": unused_fb,
            "all_references_resolve": not (referenced_fb - fb_names),
            "idle_c_06_loop": {
                "backend": c06loop["backend"],
                "media_source": c06loop["media"]["source_name"],
                "mp4_filename": c06loop["media"]["mp4_filename"],
                "frames": c06loop["media"]["video"]["nb_frames"],
                "fps": c06loop["media"]["video"]["avg_frame_rate"],
                "duration_seconds": c06loop["media"]["duration_seconds"],
                "loop_raw": c06loop["media_player_options"]["loop"],
                "flipbook": c06loop["flipbook"],
            },
            "idle_c_02": {
                "backend": c02["backend"],
                "front": c02["flipbook"]["front"],
                "back": c02["flipbook"]["back"],
                "front_frames": c02["flipbook"]["front_frames"],
                "back_frames": c02["flipbook"]["back_frames"],
                "front_duration_seconds": c02["flipbook"]["front_duration_seconds"],
                "loop": c02["flipbook"]["loop"],
                "keep_loaded": c02["flipbook"]["keep_loaded"],
            },
        },
        "audio": audio_out,
    }


def probe_chooser(repo: Path, manifest: dict) -> dict:
    evaluator_path = repo / "tools" / "gameplay" / "fam_chooser_eval.py"
    spec = importlib.util.spec_from_file_location("fam_chooser_eval", evaluator_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    summary = mod.run_self_test(manifest)
    compact = {k: v for k, v in summary.items() if k not in ("results", "failures")}
    tables = manifest["choosers"]["tables"]
    v3 = tables["CT_MovieSource_Fam_V3"]
    demo = tables["CT_MovieSource_Fam_V3_Demo"]
    samples = []
    for label, table_name, tags, lvl, alc, flag in [
        ("v3_drink_strong_l5_false_36", "CT_MovieSource_Fam_V3", ["Bacchus.Anim.Fam.MainGame.Drink.Strong"], 5, 36, False),
        ("v3_idle_smile", "CT_MovieSource_Fam_V3", ["Bacchus.Anim.Fam.MainGame.Idle.Smile"], 5, 999, True),
        ("v3_unknown_idle_tag_fallback", "CT_MovieSource_Fam_V3", ["Bacchus.Anim.Fam.MainGame.Idle.Unknown"], 5, 0, False),
        ("demo_final_cheers_fallback", "CT_MovieSource_Fam_V3_Demo", ["Bacchus.Anim.Fam.MainGame.FinalCheers"], 1, 0, False),
    ]:
        res = mod.evaluate(tables[table_name], tags, lvl, alc, flag)
        samples.append({
            "label": label,
            "table": table_name,
            "query": {"tags": tags, "level": lvl, "alcohol": alc, "multiple_of_ten": flag},
            "result": res["result"],
            "path": mod._row_path(res),
            "fallback_used": res["fallback_used"],
            "fallback_reason": res.get("fallback_reason"),
            "outputs": res.get("outputs"),
        })
    check("chooser.eval_self_test_cases", compact["cases"], 143)
    check("chooser.eval_self_test_failed", compact["failed"], 0)
    check("chooser.eval_exact_only_mismatches", compact["exact_only_invariance"]["mismatches"], [])
    check("chooser.eval_by_table_v3", compact["by_table"]["CT_MovieSource_Fam_V3"], {"cases": 124, "passed": 124})
    check("chooser.eval_by_table_demo", compact["by_table"]["CT_MovieSource_Fam_V3_Demo"], {"cases": 19, "passed": 19})
    check("chooser.v3_root_rows", v3["root"]["result_count"], 17)
    check("chooser.demo_root_rows", demo["root"]["result_count"], 14)
    check("chooser.v3_idle_rows", v3["subtables"]["Idle"]["result_count"], 33)
    check("chooser.demo_idle_rows", demo["subtables"]["Idle"]["result_count"], 21)
    check("chooser.samples", [
        (s["result"], s["path"], s["fallback_used"]) for s in samples
    ], [
        ("DA_FamAnim_Drink_Strong_B_00", [7, 7], False),
        ("DA_FamAnim_STANDBY_A_TYPEA_02", [3, 18], False),
        ("DA_FamAnim_Idle_A_00", [], True),
        ("DA_FamAnim_Idle_A_00", [], True),
    ])
    return {
        "evaluator": "tools/gameplay/fam_chooser_eval.py",
        "evaluator_bytes": evaluator_path.stat().st_size,
        "evaluator_sha256": sha256_hex(evaluator_path.read_bytes()),
        "self_test": compact,
        "table_shapes": {
            "CT_MovieSource_Fam_V3": {
                "root_rows": v3["root"]["result_count"],
                "subtable_rows": {k: v["result_count"] for k, v in v3["subtables"].items()},
                "root_columns": [c["name"] for c in v3["root"]["columns"]],
                "idle_columns": [c["name"] for c in v3["subtables"]["Idle"]["columns"]],
            },
            "CT_MovieSource_Fam_V3_Demo": {
                "root_rows": demo["root"]["result_count"],
                "subtable_rows": {k: v["result_count"] for k, v in demo["subtables"].items()},
            },
        },
        "semantics": {
            "row_order": "serialized row order, first row whose filter columns all match wins",
            "root_fallback": "DA_FamAnim_Idle_A_00 when no root row matches or a subtable has no matching row",
            "root_tag_column": "All / InputInRowValue / match_exact=false (hierarchical containment)",
            "idle_tag_column": "Any / RowValueInInput / match_exact=true",
            "numeric_columns": "inclusive [min,max] with no_min/no_max flags; bWrapInput=false in data",
            "bool_column": "MatchAny / MatchFalse / MatchTrue",
            "phase_output": "OutputFloatColumn CurrentPhase writes selected row value; fallback 0.0",
        },
        "samples": samples,
    }


def build_probe(repo: Path, exe: Path) -> dict:
    manifest_path = repo / "analysis" / "gameplay" / "fam_animations.json"
    manifest = load_json(manifest_path)
    inputs = {
        "fam_animations_manifest": file_info(repo, "analysis/gameplay/fam_animations.json"),
        "fam_runtime_manifest": file_info(repo, "analysis/gameplay/fam_runtime_manifest.json")
        if (repo / "analysis/gameplay/fam_runtime_manifest.json").is_file() else None,
        "curves": file_info(repo, "analysis/gameplay/extracted/data/curves.json"),
        "event_scripts_decoded": file_info(repo, "analysis/gameplay/event_scripts_decoded.json"),
        "event_command_schema": file_info(repo, "analysis/gameplay/event_command_schema.json"),
        "classes": file_info(repo, "analysis/gameplay/classes.json"),
        "iostore_packages": file_info(repo, "analysis/iostore/packages.jsonl",
                                      {"record_count": sum(1 for ln in (repo / "analysis/iostore/packages.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip())}),
        "pak_entries": file_info(repo, "analysis/pak/pak_entries.tsv",
                                 {"data_row_count": len((repo / "analysis/pak/pak_entries.tsv").read_text(encoding="utf-8").splitlines()) - 1}),
        "video_manifest": file_info(repo, "analysis/video/extracted_manifest.json"),
    }
    exe_bytes = exe.read_bytes()
    pe = parse_pe(exe_bytes)
    native, _ = analyze_native_conditions(exe_bytes, pe)
    native["exe"] = {
        "bytes": len(exe_bytes),
        "sha256": sha256_hex(exe_bytes),
        "role": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (original Windows build; never committed)",
    }
    check("manifest.schema", manifest.get("schema"), "dgps4.fam-animations.v1")
    check("manifest.generator_version", manifest.get("generator_version"), "1.1.0")
    check("manifest.validation_ok", manifest["validation"]["all_ok"], True)

    cs060 = probe_cs_event_060_00(repo, manifest)
    cutin = probe_cutin_conditions(manifest)
    curves = probe_curves(repo, manifest)
    bindings = probe_bindings(repo, manifest)
    chooser = probe_chooser(repo, manifest)

    # Schema enums/properties corroboration.
    schema = load_json(repo / "analysis" / "gameplay" / "event_command_schema.json")
    cmpop = {e["name"]: e["value"] for e in schema["enums"]["ECBS_CompareOp"]["entries"]}
    trick_enum = {e["name"]: e["value"] for e in schema["enums"]["EBCS_FamTrickCutIn"]["entries"]}
    check("schema.ECBS_CompareOp", cmpop,
          {"Equal": 0, "NotEqual": 1, "Less": 2, "LessOrEqual": 3, "Greater": 4, "GreaterOrEqual": 5, "ECBS_MAX": 6})
    check("schema.EBCS_FamTrickCutIn", trick_enum,
          {"None": 0, "Bottle": 1, "Rule": 2, "Card": 3, "BottleBottle": 4, "BottleRule": 5,
           "BottleCard": 6, "RuleRule": 7, "RuleCard": 8, "CardCard": 9, "EBCS_MAX": 10})
    ftl_cls = schema["classes"]["BCS_ChobiCondition_FamTableLevel"]
    ftc_cls = schema["classes"]["BCS_ChobiCondition_FamTrickCutIn"]
    check("schema.FamTableLevel_properties",
          [(p["name"], p["type"]["kind"], p["type"].get("enum")) for p in ftl_cls["properties"]],
          [("Op", "EnumProperty", "ECBS_CompareOp"), ("Value", "IntProperty", None),
           ("bNegate", "BoolProperty", None), ("ActiveInstance", "WeakObjectProperty", None)])
    check("schema.FamTrickCutIn_properties",
          [(p["name"], p["type"]["kind"], p["type"].get("enum")) for p in ftc_cls["properties"]],
          [("Op", "EnumProperty", "ECBS_CompareOp"), ("Value", "EnumProperty", "EBCS_FamTrickCutIn"),
           ("bNegate", "BoolProperty", None), ("ActiveInstance", "WeakObjectProperty", None)])
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "inputs": inputs,
        "native_conditions": native,
        "schema_conditions": {
            "ECBS_CompareOp": cmpop,
            "EBCS_FamTrickCutIn": trick_enum,
            "BCS_ChobiCondition_FamTableLevel_properties": ftl_cls["properties"],
            "BCS_ChobiCondition_FamTrickCutIn_properties": ftc_cls["properties"],
        },
        "cs_event_060_00": cs060,
        "cutin_conditions": cutin,
        "curves": curves,
        "bindings": bindings,
        "chooser": chooser,
        "b11_corrections": {
            "report_claim": "reports/tasks/b11.md line 39 listed DA_FamAnim_Idle_C_06_Loop as a flipbook",
            "actual": "DA_FamAnim_Idle_C_06_Loop is media-backed by T_FAM_STANDBY_A_TYPEC_06 "
                      "(19 frames, 0.791667 s at 24 fps, MediaPlayerOptions.loop=Enabled)",
            "actual_flipbook": "DA_FamAnim_Idle_C_02 is the flipbook DA: front/back "
                               "PF_FAM_STANDBY_A_TYPEC_02_FRONT/BACK, 6+6 frames, 0.4 s, loop=True, keep_loaded=True",
        },
        "checks": CHECKS,
          "summary": {
            "checks_total": len(CHECKS),
            "checks_passed": sum(1 for c in CHECKS if c["ok"]),
            "checks_failed": sum(1 for c in CHECKS if not c["ok"]),
            "all_ok": all(c["ok"] for c in CHECKS),
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, default=REPO_ROOT)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE,
                    help="original Shipping executable (default: cache path or $DG_ORIGINAL_EXE)")
    ap.add_argument("--json-out", type=Path, default=None, help="write full probe JSON")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    if not args.exe.is_file():
        print(f"error: original executable not found: {args.exe} (pass --exe)", file=sys.stderr)
        return 2
    probe = build_probe(repo, args.exe.resolve())
    text = json.dumps(probe, ensure_ascii=True, indent=2) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(text, encoding="utf-8", newline="\n")
    summary = probe["summary"]
    print(f"checks={summary['checks_passed']}/{summary['checks_total']} failed={summary['checks_failed']}")
    print(f"native_conditions=4 constructors, 2 evaluators, 2 comparators; "
          f"compare_op={summary['checks_passed']} checks total")
    print(f"curves={len(probe['curves']['curves'])} chooser={probe['chooser']['self_test']['passed']}/"
          f"{probe['chooser']['self_test']['cases']} bindings=movies:{probe['bindings']['movies']['matched_count']} "
          f"flipbooks:{probe['bindings']['flipbooks']['total']} audio:{probe['bindings']['audio']['total']}")
    if args.json_out:
        print(f"wrote {args.json_out} bytes={len(text.encode('utf-8'))} sha256={sha256_hex(text.encode('utf-8'))}")
    failures = [c for c in probe["checks"] if not c["ok"]]
    for c in failures[:20]:
        print(f"FAIL {c['id']}: expected={c['expected']!r} actual={c['actual']!r}", file=sys.stderr)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
