#!/usr/bin/env python3
"""fix06 agent-17 original-exe probe for p07 scoring U11/U13/U16.

Verifies the pinned shipping executable (sha256 9c657b78..., 151,393,064 B)
without printing game bytes wholesale:

* U13 BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration 0x144de95d0:
  static instruction sequence, 1.0f rip-constant at 0x146926338, and Unicorn
  execution of the real x86 getter on a synthetic rule object compared
  bit-exactly with tools/gameplay/p07_scoring_model.py.
* U13 WB_MainGame_Board_Score.ExecuteUbergraph (UMG lift L637-L1588):
  guard order, double-divide associativity and L1588 fallback 1.0.
* U11 MainGameRule ctor 0x144de7ff0 stores at +0xd8..+0xf8, interval/range
  defaults and the cooked property declaration order (asset_probe.json).
* U16 ShowGrowthScreen 0x144d86f30 / ShowGrowthScreenLeftOnly slot93 override
  0x144d872c0 / setters 0x144e65f50, 0x144e65f60 / vtables.

Usage:
    python tools/gameplay/fix06_agent17_scoring_exe_probe.py \
        --out reports/evidence/fix06/agent17/scoring_exe_probe.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "gameplay"))

import p07_scoring_model as model  # noqa: E402

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_SIZE = 151393064
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

GETTER_VA = 0x144DE95D0
GETTER_ONE_CONST_VA = 0x146926338
CTOR_VA = 0x144DE7FF0
SHOW_GROWTH_VA = 0x144D86F30
LEFT_ONLY_SLOT93_VA = 0x144D872C0
SET_LEVELUP_VA = 0x144E65F50
SET_RETRY_VA = 0x144E65F60
BASE_SLOT93_VA = 0x144479830
DEFAULT_FTEXT_GETTER_VA = 0x1411FFE80
BASE_VTABLE_SLOT84_ADDR = 0x14788A528
BASE_VTABLE_SLOT93_ADDR = 0x14788A570
LEFT_VTABLE_SLOT84_ADDR = 0x14788A868
LEFT_VTABLE_SLOT93_ADDR = 0x14788A8B0
BASE_CLASS_NAME_VA = 0x14788A580
LEFT_CLASS_NAME_VA = 0x14788A8C0


class PEImage:
    """Minimal VA reader over a parsed PE image (file-backed or zero-filled)."""

    def __init__(self, path: Path):
        import pefile

        self.path = path
        self.raw = path.read_bytes()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        self.size = len(self.raw)
        self.pe = pefile.PE(data=self.raw, fast_load=True)
        self.image_base = int(self.pe.OPTIONAL_HEADER.ImageBase)
        self.size_of_image = int(self.pe.OPTIONAL_HEADER.SizeOfImage)
        self.sections = []
        for section in self.pe.sections:
            name = section.Name.rstrip(b"\0").decode("latin1")
            va = self.image_base + int(section.VirtualAddress)
            vsize = int(section.Misc_VirtualSize)
            rawsize = int(section.SizeOfRawData)
            rawptr = int(section.PointerToRawData)
            self.sections.append((name, va, vsize, rawsize, rawptr))

    def va_to_rva(self, va: int) -> int:
        return va - self.image_base

    def read(self, va: int, length: int) -> bytes:
        out = bytearray()
        cur = va
        end = va + length
        while cur < end:
            section = None
            for cand in self.sections:
                _name, sva, vsize, rawsize, _rawptr = cand
                if sva <= cur < sva + max(vsize, rawsize):
                    section = cand
                    break
            if section is None:
                raise ValueError(f"VA {cur:#x} is not inside any section")
            _name, sva, vsize, rawsize, rawptr = section
            delta = cur - sva
            if delta >= rawsize:
                out.append(0)
                cur += 1
                continue
            take = min(end - cur, rawsize - delta)
            off = rawptr + delta
            out += self.raw[off : off + take]
            cur += take
        return bytes(out)

    def read_u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def read_f32(self, va: int) -> float:
        return struct.unpack("<f", self.read(va, 4))[0]

    def read_u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def read_utf16z(self, va: int, max_bytes: int = 256) -> str:
        data = self.read(va, max_bytes)
        chars = []
        for i in range(0, len(data) - 1, 2):
            code = data[i] | (data[i + 1] << 8)
            if code == 0:
                break
            chars.append(chr(code))
        return "".join(chars)


def disasm(pe: PEImage, va: int, length: int, stop_int3: bool = True) -> List[Any]:
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    out = []
    for ins in md.disasm(pe.read(va, length), va):
        out.append(ins)
        if stop_int3 and ins.mnemonic == "int3":
            break
    return out


def fmt_ins(ins: Any) -> Dict[str, Any]:
    return {
        "va": f"0x{ins.address:x}",
        "bytes": ins.bytes.hex(),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


class GetterUnicorn:
    """Executes the real x86 GetAlcoholUpdateEffectDuration in Unicorn."""

    CODE_BASE = 0x144DE9000
    CONST_BASE = 0x146926000
    STACK_BASE = 0x10000000
    STACK_SIZE = 0x10000
    SENTINEL = 0x10010000
    OBJ_BASE = 0x20000000

    def __init__(self, pe: PEImage):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64

        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        self.uc.mem_map(self.CODE_BASE, 0x2000)
        self.uc.mem_map(self.CONST_BASE, 0x1000)
        self.uc.mem_map(self.STACK_BASE, self.STACK_SIZE)
        self.uc.mem_map(self.SENTINEL & ~0xFFF, 0x1000)
        self.uc.mem_map(self.OBJ_BASE, 0x1000)
        self.uc.mem_write(
            self.CODE_BASE, pe.read(self.CODE_BASE, 0x2000)
        )
        self.uc.mem_write(
            self.CONST_BASE, pe.read(self.CONST_BASE, 0x1000)
        )
        self.uc.mem_write(self.SENTINEL, b"\xc3\x90\x90\x90")

    def run(
        self,
        count: int,
        interval_min: float,
        interval_max: float,
        min_count: int,
        max_count: int,
    ) -> Tuple[float, int]:
        from unicorn.x86_const import (
            UC_X86_REG_EDX,
            UC_X86_REG_RCX,
            UC_X86_REG_RSP,
            UC_X86_REG_XMM0,
        )

        obj = self.OBJ_BASE
        self.uc.mem_write(obj + 0x1B8, struct.pack("<f", interval_min))
        self.uc.mem_write(obj + 0x1BC, struct.pack("<f", interval_max))
        self.uc.mem_write(obj + 0x1FC, struct.pack("<i", min_count))
        self.uc.mem_write(obj + 0x200, struct.pack("<i", max_count))
        rsp = self.STACK_BASE + 0x8000
        self.uc.mem_write(rsp, struct.pack("<Q", self.SENTINEL))
        self.uc.reg_write(UC_X86_REG_RSP, rsp)
        self.uc.reg_write(UC_X86_REG_RCX, obj)
        self.uc.reg_write(UC_X86_REG_EDX, count & 0xFFFFFFFF)
        self.uc.emu_start(GETTER_VA, self.SENTINEL)
        xmm0 = self.uc.reg_read(UC_X86_REG_XMM0)
        bits = xmm0 & 0xFFFFFFFF
        value = struct.unpack("<f", struct.pack("<I", bits))[0]
        return value, bits


def f32_bits(value: float) -> int:
    return struct.unpack("<I", struct.pack("<f", model.f32(value)))[0]


def probe_u13_getter(pe: PEImage) -> Dict[str, Any]:
    insns = disasm(pe, GETTER_VA, 0x60, stop_int3=True)
    recorded = [fmt_ins(i) for i in insns if i.address <= 0x144DE9621]
    expected = [
        (0x144DE95D0, "mov", "r8d, dword ptr [rcx + 0x1fc]"),
        (0x144DE95D7, "sub", "edx, r8d"),
        (0x144DE95DA, "mov", "eax, dword ptr [rcx + 0x200]"),
        (0x144DE95E0, "movss", "xmm3, dword ptr [rcx + 0x1b8]"),
        (0x144DE95E8, "sub", "eax, r8d"),
        (0x144DE95EB, "movss", "xmm2, dword ptr [rcx + 0x1bc]"),
        (0x144DE95F3, "movd", "xmm0, edx"),
        (0x144DE95F7, "subss", "xmm2, xmm3"),
        (0x144DE95FB, "cvtdq2ps", "xmm0, xmm0"),
        (0x144DE95FE, "movd", "xmm1, eax"),
        (0x144DE9602, "cvtdq2ps", "xmm1, xmm1"),
        (0x144DE9605, "divss", "xmm0, xmm1"),
        (0x144DE9609, "xorps", "xmm1, xmm1"),
        (0x144DE960C, "minss", "xmm0, dword ptr [rip + 0x1b3cd24]"),
        (0x144DE9614, "maxss", "xmm0, xmm1"),
        (0x144DE9618, "mulss", "xmm0, xmm2"),
        (0x144DE961C, "addss", "xmm0, xmm3"),
        (0x144DE9620, "ret", ""),
    ]
    mismatches = []
    for idx, (va, mnemonic, op_str) in enumerate(expected):
        if idx >= len(insns):
            mismatches.append(f"missing instruction {va:#x}")
            continue
        ins = insns[idx]
        if (ins.address, ins.mnemonic, ins.op_str) != (va, mnemonic, op_str):
            mismatches.append(
                f"{va:#x}: got {ins.address:#x} {ins.mnemonic} {ins.op_str}"
            )

    minss = insns[13]
    next_rip = minss.address + minss.size
    disp = struct.unpack("<i", minss.bytes[-4:])[0]
    const_va = next_rip + disp
    const_bits = pe.read_u32(GETTER_ONE_CONST_VA)
    const_value = struct.unpack("<f", struct.pack("<I", const_bits))[0]
    if const_va != GETTER_ONE_CONST_VA or const_bits != 0x3F800000:
        mismatches.append(
            f"minss constant mismatch: target={const_va:#x} bits={const_bits:#x}"
        )

    cases = [
        ("default_len_neg5", -5, 0.5, 1.0, 1, 5),
        ("default_len_neg100", -100, 0.5, 1.0, 1, 5),
        ("default_len_0", 0, 0.5, 1.0, 1, 5),
        ("default_len_1", 1, 0.5, 1.0, 1, 5),
        ("default_len_2", 2, 0.5, 1.0, 1, 5),
        ("default_len_3", 3, 0.5, 1.0, 1, 5),
        ("default_len_4", 4, 0.5, 1.0, 1, 5),
        ("default_len_5", 5, 0.5, 1.0, 1, 5),
        ("default_len_6", 6, 0.5, 1.0, 1, 5),
        ("default_len_7", 7, 0.5, 1.0, 1, 5),
        ("default_len_100", 100, 0.5, 1.0, 1, 5),
        ("default_len_int32_min", -2147483648, 0.5, 1.0, 1, 5),
        ("default_len_int32_max", 2147483647, 0.5, 1.0, 1, 5),
        ("custom_interval_range_7", 7, 0.2, 0.6, 3, 11),
        ("non_dyadic_f32_order", 3, 0.1, 0.7, 1, 5),
        ("negative_range", 7, 0.5, 1.0, 10, 5),
        ("zero_range_nan_high", 5, 0.5, 1.0, 5, 5),
        ("zero_range_posinf_high", 9, 0.5, 1.0, 5, 5),
        ("zero_range_neginf_low", 2, 0.5, 1.0, 5, 5),
        ("zero_range_zero_count_0_0", 5, 0.5, 1.0, 5, 5),
        ("int32_wrap_range", 0, 0.5, 1.0, -2147483648, 2147483647),
        ("nan_interval_min", 3, float("nan"), 1.0, 1, 5),
        ("nan_interval_max", 3, 0.5, float("nan"), 1, 5),
        ("inf_interval_span", 3, float("-inf"), float("inf"), 1, 5),
        ("count_below_min_zero_range", 1, 0.5, 1.0, 3, 3),
        ("count_above_max_zero_range", 9, 0.5, 1.0, 3, 3),
    ]
    emu = GetterUnicorn(pe)
    results = []
    compared = 0
    for label, count, lo, hi, min_c, max_c in cases:
        emu_value, emu_bits = emu.run(count, lo, hi, min_c, max_c)
        model_value = model.alcohol_update_effect_duration(count, lo, hi, min_c, max_c)
        model_bits = f32_bits(model_value)
        if math.isnan(emu_value) or math.isnan(model_value):
            match = math.isnan(emu_value) and math.isnan(model_value)
        else:
            match = emu_bits == model_bits
        compared += 1
        if not match:
            mismatches.append(
                f"emulator/model mismatch {label}: emu={emu_value!r} "
                f"(0x{emu_bits:08x}) model={model_value!r} (0x{model_bits:08x})"
            )
        results.append(
            {
                "label": label,
                "count": count,
                "interval_min": repr(lo) if not math.isfinite(lo) else lo,
                "interval_max": repr(hi) if not math.isfinite(hi) else hi,
                "min_count": min_c,
                "max_count": max_c,
                "emu_f32": repr(emu_value) if not math.isfinite(emu_value) else emu_value,
                "emu_bits": f"0x{emu_bits:08x}",
                "model_f32": repr(model_value) if not math.isfinite(model_value) else model_value,
                "model_bits": f"0x{model_bits:08x}",
                "match": match,
            }
        )

    return {
        "function": "BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration",
        "va": f"0x{GETTER_VA:x}",
        "instructions": recorded,
        "expected_instruction_count": len(expected),
        "one_constant_va": f"0x{const_va:x}",
        "one_constant_bits": f"0x{const_bits:08x}",
        "one_constant_value": const_value,
        "unicorn_compared": compared,
        "unicorn_all_match": all(r["match"] for r in results),
        "unicorn_cases": results,
        "mismatches": mismatches,
        "pass": not mismatches,
    }


def probe_u13_umg() -> Dict[str, Any]:
    lift_path = REPO_ROOT / "analysis" / "ui" / "umg_bytecode_lift.json"
    lift_raw = lift_path.read_bytes()
    lift_sha = hashlib.sha256(lift_raw).hexdigest()
    lift = json.loads(lift_raw.decode("utf-8"))
    pkg = lift["packages"]["WB_MainGame_Board_Score"]
    fn = next(
        f for f in pkg["functions"]
        if f["name"] == "ExecuteUbergraph_WB_MainGame_Board_Score"
    )
    code = fn["pseudocode"]
    labels: Dict[str, int] = {}
    statements: List[Tuple[int, str, str]] = []
    current_label = ""
    for raw_line in code:
        line = raw_line.strip()
        if line.startswith("L") and line.endswith(":"):
            current_label = line[:-1]
            labels[current_label] = len(statements)
            continue
        statements.append((len(statements), current_label, line))

    def find_stmt(fragment: str, start: int = 0) -> int:
        for idx, _label, stmt in statements[start:]:
            if fragment in stmt:
                return idx
        return -1

    checks = []
    mismatches = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            mismatches.append(f"{name}: {detail}")

    i_length = find_stmt("CountUp Length = CallFunc_Abs_Int_ReturnValue")
    i_endtime = find_stmt("Change->WidgetAnimation.GetEndTime()")
    i_gt_end = find_stmt(
        "Greater_DoubleDouble(CallFunc_Greater_DoubleDouble_A_ImplicitCast, 0)"
    )
    i_gt_len = find_stmt("Greater_IntInt(CountUp Length, 0)")
    i_dur_call = find_stmt(
        "BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration(CountUp Length)"
    )
    i_gt_dur = find_stmt(
        "Greater_DoubleDouble(CallFunc_Greater_DoubleDouble_A_ImplicitCast_1, 0)"
    )
    i_and = find_stmt(
        "BooleanAND(CallFunc_Greater_IntInt_ReturnValue_2, "
        "CallFunc_Greater_DoubleDouble_ReturnValue_1)"
    )
    i_and2 = find_stmt(
        "BooleanAND(CallFunc_BooleanAND_ReturnValue, "
        "CallFunc_Greater_DoubleDouble_ReturnValue)"
    )
    i_guard_branch = find_stmt("if (!CallFunc_BooleanAND_ReturnValue_1) goto L1588")
    i_conv_len = find_stmt(
        "Conv_IntToDouble(CountUp Length)", max(0, i_guard_branch)
    )
    i_endtime2 = find_stmt("Change->WidgetAnimation.GetEndTime()", i_conv_len)
    i_dur2 = find_stmt(
        "BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration(CountUp Length)",
        i_endtime2,
    )
    i_div1 = find_stmt(
        "Divide_DoubleDouble(CallFunc_Divide_DoubleDouble_A_ImplicitCast, "
        "CallFunc_Conv_IntToDouble_ReturnValue)",
        i_dur2,
    )
    i_div2 = find_stmt(
        "Divide_DoubleDouble(CallFunc_Divide_DoubleDouble_ReturnValue, "
        "CallFunc_Divide_DoubleDouble_B_ImplicitCast)",
        max(0, i_div1),
    )
    i_div3 = find_stmt(
        "Divide_DoubleDouble(1, CallFunc_Divide_DoubleDouble_ReturnValue_1)",
        max(0, i_div2),
    )
    i_store = find_stmt(
        "CountUp PlayRate = CallFunc_Divide_DoubleDouble_ReturnValue_2",
        max(0, i_div3),
    )
    i_label1588 = labels.get("L1588", -1)
    i_fallback = -1
    if i_label1588 >= 0:
        for stmt in statements:
            if stmt[0] >= i_label1588 and stmt[2] == "CountUp PlayRate = 1":
                i_fallback = stmt[0]
                break

    ordered = [
        ("length_abs", i_length),
        ("endtime_get", i_endtime),
        ("gt_endtime", i_gt_end),
        ("gt_length", i_gt_len),
        ("duration_call", i_dur_call),
        ("gt_duration", i_gt_dur),
        ("and_len_dur", i_and),
        ("and_end", i_and2),
        ("guard_branch_L1588", i_guard_branch),
        ("conv_len_double", i_conv_len),
        ("endtime_get_2", i_endtime2),
        ("duration_call_2", i_dur2),
        ("div_dur_over_len", i_div1),
        ("div_over_end", i_div2),
        ("div_one_over", i_div3),
        ("store_play_rate", i_store),
        ("label_L1588", i_label1588),
    ]
    last = -1
    for name, idx in ordered:
        check(f"{name}_present", idx >= 0, f"statement={idx}")
        if idx >= 0:
            check(f"{name}_ordered", idx > last, f"{idx} > {last}")
            last = max(last, idx)
    check("fallback_one_present", i_fallback >= 0, f"statement={i_fallback}")
    if i_fallback >= 0 and i_label1588 >= 0:
        check(
            "fallback_one_at_L1588",
            i_fallback >= i_label1588 and i_fallback > i_store,
            f"fallback={i_fallback} >= L1588={i_label1588}, > store={i_store}",
        )

    def stmt_text(idx: int) -> str:
        if 0 <= idx < len(statements):
            return f"{statements[idx][1]}: {statements[idx][2]}"
        return ""

    selected = {
        str(i): stmt_text(i)
        for i in (
            i_length, i_endtime, i_gt_end, i_gt_len, i_dur_call, i_gt_dur,
            i_and, i_and2, i_guard_branch, i_conv_len, i_endtime2, i_dur2,
            i_div1, i_div2, i_div3, i_store, i_fallback,
        )
    }
    selected["L1588"] = f"L1588: {stmt_text(i_fallback)}" if i_fallback >= 0 else ""
    return {
        "umg_lift_path": "analysis/ui/umg_bytecode_lift.json",
        "umg_lift_sha256": lift_sha,
        "package": pkg["package"],
        "function": fn["name"],
        "statement_count": len(statements),
        "checks": checks,
        "selected_statements": selected,
        "formula": "1.0/((double(duration)/double(count_up_length))/double(end_time))",
        "guard": "double(end_time)>0 && count_up_length>0 && double(duration)>0",
        "fallback_L1588": 1.0,
        "mismatches": mismatches,
        "pass": not mismatches,
    }


def probe_u11_ctor(pe: PEImage) -> Dict[str, Any]:
    insns = disasm(pe, CTOR_VA, 0x400, stop_int3=False)
    mismatches = []
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            mismatches.append(f"{name}: {detail}")

    by_va = {ins.address: ins for ins in insns}
    r14_const = next(
        (i for i in insns if i.address == 0x144DE810B
         and i.mnemonic == "mov" and i.op_str == "r14d, 5"),
        None,
    )
    ebx_const = next(
        (i for i in insns if i.mnemonic == "mov" and i.op_str == "ebx, 1"
         and i.address < 0x144DE82AB),
        None,
    )
    check("r14d_equals_5", r14_const is not None,
          "0x144de810b mov r14d, 5" if r14_const else "not found")
    check("ebx_equals_1", ebx_const is not None,
          f"0x{ebx_const.address:x} mov ebx, 1" if ebx_const else "not found")

    expected_dword_stores = [
        (0xD8, 0x144DE811A, "0x64", 100),
        (0xDC, 0x144DE8124, "0x64", 100),
        (0xE0, 0x144DE812E, "0x12c", 300),
        (0xE4, 0x144DE8138, "0x3e7", 999),
        (0xE8, 0x144DE8142, "0x14", 20),
        (0xEC, 0x144DE814C, "0xa", 10),
        (0xF0, 0x144DE8156, "r14d", 5),
        (0xF4, 0x144DE815D, "0xa", 10),
        (0xF8, 0x144DE8167, "0x63", 99),
        (0x1B8, 0x144DE822C, "0x3f000000", 0.5),
        (0x1BC, 0x144DE8236, "0x3f800000", 1.0),
        (0x200, 0x144DE8278, "r14d", 5),
        (0x1FC, 0x144DE82AB, "ebx", 1),
    ]
    stores = []
    for off, va, src, value in expected_dword_stores:
        ins = by_va.get(va)
        if ins is None:
            check(f"store_{off:#x}", False, f"missing instruction at {va:#x}")
            continue
        expected_op = f"dword ptr [rdi + {off:#x}], {src}"
        ok = ins.mnemonic == "mov" and ins.op_str == expected_op
        check(
            f"store_{off:#x}",
            ok,
            f"0x{va:x} {ins.mnemonic} {ins.op_str} (value {value})",
        )
        stores.append({**fmt_ins(ins), "offset": f"0x{off:x}", "value": value})

    # Verify the address order of +0xd8..+0xf8 stores is strictly ascending.
    vas = [s["va"] for s in stores if int(s["offset"], 16) <= 0xF8]
    check(
        "d8_f8_store_order",
        vas == sorted(vas) and len(vas) == 9,
        " -> ".join(vas),
    )

    probe_path = REPO_ROOT / "analysis" / "gameplay" / "asset_probe.json"
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    keydefs = probe["mappings"]["key_struct_definitions"]
    rule_def = keydefs["BCS_MainGameRuleDataAsset"]
    props = {p["index"]: p for p in rule_def["properties"]}
    expected_props = {
        8: "TrickCancelButtonZOrder",
        9: "InitialCoins",
        10: "ChallengeInitialCoins",
        11: "MaxCoins",
        12: "HandDiscardCoinPerCard",
        13: "OverkillAlcoholMargin",
        14: "OverkillCoinPerAlcohol",
        15: "InitialAlcoholMax",
        16: "MaxAlcoholMax",
        18: "InitialCurrentSkillItemCount",
        19: "GameLevelDatas",
        23: "MaxPlayerLevelOverride",
        30: "AlcoholUpdateEffectDuration",
        34: "AlcoholUpdateEffectChangeAmountRange",
    }
    prop_records = {}
    for idx, name in expected_props.items():
        p = props.get(idx, {})
        ok = p.get("name") == name
        check(f"property_{idx}_{name}", ok, f"{p.get('name')} ({p.get('type')})")
        prop_records[str(idx)] = {
            "name": p.get("name"),
            "type": p.get("type"),
        }
    check(
        "declared_property_count",
        rule_def.get("declared_property_count") == 51,
        f"declared={rule_def.get('declared_property_count')} "
        f"own={rule_def.get('own_property_count')}",
    )

    return {
        "function": "BCS_MainGameRuleDataAsset ctor",
        "va": f"0x{CTOR_VA:x}",
        "stores": stores,
        "checks": checks,
        "property_table_source": "analysis/gameplay/asset_probe.json",
        "property_table_sha256": hashlib.sha256(probe_path.read_bytes()).hexdigest(),
        "properties": prop_records,
        "offsets": {
            "TrickCancelButtonZOrder": [0xD8, 100],
            "InitialCoins": [0xDC, 100],
            "ChallengeInitialCoins": [0xE0, 300],
            "MaxCoins": [0xE4, 999],
            "HandDiscardCoinPerCard": [0xE8, 20],
            "OverkillAlcoholMargin": [0xEC, 10],
            "OverkillCoinPerAlcohol": [0xF0, 5],
            "InitialAlcoholMax_ctor": [0xF4, 10],
            "InitialAlcoholMax_shipped": [0xF4, 14],
            "MaxAlcoholMax": [0xF8, 99],
            "AlcoholUpdateEffectDuration": [0x1B8, [0.5, 1.0]],
            "AlcoholUpdateEffectChangeAmountRange": [0x1FC, [1, 5]],
        },
        "mismatches": mismatches,
        "pass": not mismatches,
    }


def probe_u16_growth(pe: PEImage) -> Dict[str, Any]:
    mismatches = []
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            mismatches.append(f"{name}: {detail}")

    show = disasm(pe, SHOW_GROWTH_VA, 0x390, stop_int3=False)
    show_by_va = {i.address: i for i in show}
    key_sites = [
        (0x144D870EB, "xor", "edx, edx"),
        (0x144D870F7, "call", "0x144e65f50"),
        (0x144D87106, "call", "0x144e65f60"),
        (0x144D87114, "call", "qword ptr [rax + 0x2e8]"),
    ]
    sites = []
    for va, mnem, op in key_sites:
        ins = show_by_va.get(va)
        ok = ins is not None and ins.mnemonic == mnem and ins.op_str == op
        check(
            f"showgrowth_{va:x}",
            ok,
            (f"0x{ins.address:x} {ins.mnemonic} {ins.op_str}" if ins else "missing"),
        )
        if ins:
            sites.append(fmt_ins(ins))

    left = disasm(pe, LEFT_ONLY_SLOT93_VA, 0x30, stop_int3=True)
    left_ops = [(i.address, i.mnemonic, i.op_str) for i in left]
    left_expected = [
        (0x144D872C0, "push", "rbx"),
        (0x144D872C2, "sub", "rsp, 0x20"),
        (0x144D872C6, "mov", "rbx, rdx"),
        (0x144D872C9, "call", "0x1411ffe80"),
        (0x144D872CE, "mov", "rdx, rax"),
        (0x144D872D1, "mov", "rcx, rbx"),
        (0x144D872D4, "call", "0x144e65f60"),
        (0x144D872D9, "mov", "byte ptr [rbx + 0x340], 1"),
        (0x144D872E0, "add", "rsp, 0x20"),
        (0x144D872E4, "pop", "rbx"),
        (0x144D872E5, "ret", ""),
    ]
    for idx, (va, mnem, op) in enumerate(left_expected):
        ok = idx < len(left_ops) and left_ops[idx] == (va, mnem, op)
        detail = (
            f"0x{left_ops[idx][0]:x} {left_ops[idx][1]} {left_ops[idx][2]}"
            if idx < len(left_ops)
            else "missing"
        )
        check(f"leftonly_{idx}_{va:x}", ok, detail)

    set_lvl = disasm(pe, SET_LEVELUP_VA, 0x10, stop_int3=False)
    check(
        "set_levelup_byte_0x328",
        bool(set_lvl)
        and set_lvl[0].address == SET_LEVELUP_VA
        and set_lvl[0].mnemonic == "mov"
        and set_lvl[0].op_str == "byte ptr [rcx + 0x328], dl",
        f"0x{set_lvl[0].address:x} {set_lvl[0].mnemonic} {set_lvl[0].op_str}",
    )

    set_retry = disasm(pe, SET_RETRY_VA, 0x70, stop_int3=True)
    retry_text = "\n".join(f"{i.mnemonic} {i.op_str}" for i in set_retry)
    check(
        "set_retry_stores_0x330",
        "mov qword ptr [rbx + 0x330], rcx" in retry_text,
        "FText ptr at +0x330",
    )
    check(
        "set_retry_stores_0x338",
        "mov dword ptr [rbx + 0x338], eax" in retry_text,
        "FText flags at +0x338",
    )

    base84 = pe.read_u64(BASE_VTABLE_SLOT84_ADDR)
    base93 = pe.read_u64(BASE_VTABLE_SLOT93_ADDR)
    left84 = pe.read_u64(LEFT_VTABLE_SLOT84_ADDR)
    left93 = pe.read_u64(LEFT_VTABLE_SLOT93_ADDR)
    check(
        "base_vtable_slot84_execute",
        base84 == SHOW_GROWTH_VA,
        f"0x{BASE_VTABLE_SLOT84_ADDR:x} -> 0x{base84:x}",
    )
    check(
        "base_vtable_slot93_noop",
        base93 == BASE_SLOT93_VA,
        f"0x{BASE_VTABLE_SLOT93_ADDR:x} -> 0x{base93:x}",
    )
    check(
        "left_vtable_slot84_execute",
        left84 == SHOW_GROWTH_VA,
        f"0x{LEFT_VTABLE_SLOT84_ADDR:x} -> 0x{left84:x}",
    )
    check(
        "left_vtable_slot93_override",
        left93 == LEFT_ONLY_SLOT93_VA,
        f"0x{LEFT_VTABLE_SLOT93_ADDR:x} -> 0x{left93:x}",
    )

    base_name = pe.read_utf16z(BASE_CLASS_NAME_VA)
    left_name = pe.read_utf16z(LEFT_CLASS_NAME_VA)
    check(
        "base_class_name",
        base_name == "BCS_ChobiCommand_ShowGrowthScreen",
        base_name,
    )
    check(
        "left_class_name",
        left_name == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
        left_name,
    )

    noop = disasm(pe, BASE_SLOT93_VA, 0x8, stop_int3=False)
    check(
        "base_slot93_ret0",
        bool(noop) and noop[0].mnemonic == "ret" and noop[0].op_str == "0",
        f"{noop[0].mnemonic} {noop[0].op_str}" if noop else "missing",
    )

    empty_getter = disasm(pe, DEFAULT_FTEXT_GETTER_VA, 0x40, stop_int3=False)
    lea_ins = next(
        (i for i in empty_getter
         if i.address == 0x1411FFEA7 and i.mnemonic == "lea"
         and i.op_str.startswith("rax, [rip + ")),
        None,
    )
    empty_ret_va = None
    if lea_ins is not None:
        empty_ret_va = (
            lea_ins.address
            + lea_ins.size
            + struct.unpack("<i", lea_ins.bytes[-4:])[0]
        )
    check(
        "empty_ftext_static_return",
        empty_ret_va == 0x1488121D0,
        f"0x{empty_ret_va:x}" if empty_ret_va is not None else "missing lea",
    )

    return {
        "show_growth_screen": {
            "va": f"0x{SHOW_GROWTH_VA:x}",
            "key_sites": sites,
            "semantics": "SetLevelUpOnly(0); RetryText (+0x98 arg) -> +0x330; "
                         "calls vtable slot93 [rax+0x2e8].",
        },
        "show_growth_screen_left_only_slot93": {
            "va": f"0x{LEFT_ONLY_SLOT93_VA:x}",
            "instructions": [fmt_ins(i) for i in left],
            "semantics": "Copies default empty FText (0x1411ffe80 returns "
                         "0x1488121d0) to RetryText +0x330 via 0x144e65f60, "
                         "then byte[+0x340]=1.",
        },
        "setters": {
            "SetLevelUpOnly_va": f"0x{SET_LEVELUP_VA:x}",
            "SetLevelUpOnly": "byte[rcx+0x328] = dl",
            "SetRetryText_va": f"0x{SET_RETRY_VA:x}",
            "SetRetryText": "FText +0x330/+0x338 refcount-aware assignment",
        },
        "vtables": {
            "base_slot84_addr": f"0x{BASE_VTABLE_SLOT84_ADDR:x}",
            "base_slot84": f"0x{base84:x}",
            "base_slot93_addr": f"0x{BASE_VTABLE_SLOT93_ADDR:x}",
            "base_slot93": f"0x{base93:x}",
            "left_slot84_addr": f"0x{LEFT_VTABLE_SLOT84_ADDR:x}",
            "left_slot84": f"0x{left84:x}",
            "left_slot93_addr": f"0x{LEFT_VTABLE_SLOT93_ADDR:x}",
            "left_slot93": f"0x{left93:x}",
            "base_class_name": base_name,
            "left_class_name": left_name,
        },
        "empty_ftext_getter": {
            "va": f"0x{DEFAULT_FTEXT_GETTER_VA:x}",
            "returns_static": f"0x{empty_ret_va:x}" if empty_ret_va else "",
        },
        "checks": checks,
        "mismatches": mismatches,
        "pass": not mismatches,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", default=str(DEFAULT_EXE))
    parser.add_argument(
        "--out",
        default=str(
            REPO_ROOT / "reports" / "evidence" / "fix06" / "agent17"
            / "scoring_exe_probe.json"
        ),
    )
    args = parser.parse_args(argv)
    exe_path = Path(args.exe)
    if not exe_path.exists():
        print(f"ERROR: original exe missing: {exe_path}", file=sys.stderr)
        return 2
    pe = PEImage(exe_path)
    if pe.sha256 != EXPECTED_EXE_SHA256 or pe.size != EXPECTED_EXE_SIZE:
        print(
            f"ERROR: exe pin mismatch sha={pe.sha256} size={pe.size}",
            file=sys.stderr,
        )
        return 2

    u13_getter = probe_u13_getter(pe)
    u13_umg = probe_u13_umg()
    u11 = probe_u11_ctor(pe)
    u16 = probe_u16_growth(pe)
    sections = {
        "u13_getter": u13_getter,
        "u13_umg": u13_umg,
        "u11_ctor": u11,
        "u16_growth": u16,
    }
    all_pass = all(section["pass"] for section in sections.values())
    evidence = {
        "schema": "dgps4.fix06.agent17.scoring_exe_probe.v1",
        "task": "fix06",
        "agent": "agent-17",
        "exe": {
            "path": str(exe_path),
            "sha256": pe.sha256,
            "size": pe.size,
            "image_base": f"0x{pe.image_base:x}",
        },
        "all_pass": all_pass,
        "sections": sections,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out_path}")
    for name, section in sections.items():
        status = "PASS" if section["pass"] else "FAIL"
        extra = ""
        if name == "u13_getter":
            extra = (
                f" unicorn_compared={section['unicorn_compared']}"
                f" all_match={section['unicorn_all_match']}"
            )
        if name == "u13_umg":
            extra = f" checks={len(section['checks'])}"
        if name == "u11_ctor":
            extra = f" checks={len(section['checks'])}"
        if name == "u16_growth":
            extra = f" checks={len(section['checks'])}"
        print(f"{name}: {status}{extra}")
        for mismatch in section.get("mismatches", []):
            print(f"  MISMATCH: {mismatch}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
