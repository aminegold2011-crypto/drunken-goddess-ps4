#!/usr/bin/env python3
"""p87 agent-11 independent static exe probe: level/round + reroll cost chain.

Independent of the earlier stdlib/p16 probes: this script loads the original
shipping executable with pefile and disassembles the recovered level, table
level and cost functions with capstone, then records the raw instruction
streams, static data, direct-call/tail-call/absolute-pointer cross references
and resolved argument sources in deterministic evidence JSON.

Targets (all VAs are image-base-relative RVAs + 0x140000000):
  * 0x144de6ab0 GetRoundCostBase        round override / level cost base
  * 0x144de6b00 GetRoundData            round row pointer (clamped)
  * 0x144e0aec0 ResolveGameLevelByIndex level resolve from GameManager
  * 0x144e0add0 GetCurrentFamTableLevel table level from round (+4)
  * 0x144e0b900 ResolveCurrentFamTableLevel table override from InternalLevel
  * 0x144df0f90 GetRerollBaseCost       round base + fallback 10
  * 0x144df0c30 GetRerollCost           epoch cache + reroll cost
  * 0x144df0df0 GetCurrentFamAlcoholMax round FamAlcoholMax * difficulty +0x48
  * 0x144df1400 GetFamRuleChangeCost    fam rule change cost
  * 0x144d1e9f0 GetCoinChangeFamRuleCost UFunction thunk calling 0x144df0c30
  * helpers: 0x144e0a880 GetCurrentGameLevel, 0x144e2da80 free-reroll
    accessor, 0x144480680 ShippingDemoFlag stub (always false)

The .text scan looks for E8 rel32 calls and E9 rel32 tail jumps landing on any
probed function, and every PE section is scanned for 8-byte absolute pointers
to those functions.  For GetRerollCost this resolves the single caller:
  E8 0x144d1ea66 inside 0x144d1e9f0 reads edx from [rsp+0x38], which is an
  int32 argument decoded from the script/FFrame by 0x1414d5550/0x1414d5580.

Usage:
  python tools/rev/p87_agent11_level_cost_probe.py --write
  python tools/rev/p87_agent11_level_cost_probe.py --check
  python tools/rev/p87_agent11_level_cost_probe.py --disasm

Requires pefile and capstone (pip install pefile==2024.8.26 capstone==5.0.7).
Exit codes: 0 pass, 1 check failed, 2 exe missing/pin mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import capstone
    import pefile
    from capstone import CS_ARCH_X86, CS_GRP_CALL, CS_GRP_JUMP, CS_MODE_64, Cs
    from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP
except Exception as exc:  # pragma: no cover - dependency probe
    print(
        "p87_agent11_level_cost_probe: requires pefile and capstone "
        f"(pip install pefile==2024.8.26 capstone==5.0.7): {exc}",
        file=sys.stderr,
    )
    raise SystemExit(2)

SCHEMA = "dgps4.p87.agent11_level_cost_disasm.v1"
TASK = "p87"
AGENT = "agent-11"
GENERATOR = "tools/rev/p87_agent11_level_cost_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = Path("analysis/gameplay/p87_agent11_level_cost_disasm.json")

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

DEFAULT_ROUND_VA = 0x14793B880
DEFAULT_ROUND_BYTES = bytes.fromhex("00000000000000000a00000000000000")
DEFAULT_ROUND_INTS = (0, 0, 10, 0)  # InternalLevel, FamTableLevel, FamAlcoholMax, Override

# (va, size, sha256, name, role)
FUNCTIONS: List[Dict[str, Any]] = [
    {
        "va": 0x144DE6AB0,
        "size": 67,
        "sha256": "3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857",
        "name": "GetRoundCostBase",
        "role": "round RerollCostBaseOverride (+0xc) > 0 else level RerollCostBase (+0x50); static default round on count==0",
    },
    {
        "va": 0x144DE6B00,
        "size": 55,
        "sha256": "6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215",
        "name": "GetRoundData",
        "role": "clamped 1-based round row pointer (stride 0x10); static default round on count==0",
    },
    {
        "va": 0x144E0A880,
        "size": 11,
        "sha256": "a4a4f023dba0bbb7d3bc24dcb4ecf809742a02e56d3dcc668df67d5413d53836",
        "name": "GetCurrentGameLevel",
        "role": "tail call ResolveGameLevelByIndex(ctx, [ctx+0x19c])",
    },
    {
        "va": 0x144E0ADD0,
        "size": 230,
        "sha256": "211df909bf558e4697bf6b793141be36d67495be720aa75f4c23e7af91a93fc8",
        "name": "GetCurrentFamTableLevel",
        "role": "round.FamTableLevel (+4) > 0 else current level index; end-game special case returns 4",
    },
    {
        "va": 0x144E0B900,
        "size": 169,
        "sha256": "ce40ba7f413fa4860cf6af0da9d6fbb952a0e956232ab1936aa292a6576263aa",
        "name": "ResolveCurrentFamTableLevel",
        "role": "round.InternalLevel (+0) >= 2 and > ctx[+0x1d8] -> 4 else GetCurrentFamTableLevel",
    },
    {
        "va": 0x144E0AEC0,
        "size": 187,
        "sha256": "3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384",
        "name": "ResolveGameLevelByIndex",
        "role": "1-based level index -> GameManager[+0x118] entry (stride 0x28) -> resolved/class-checked level object or null",
    },
    {
        "va": 0x144DF0F90,
        "size": 115,
        "sha256": "4665f70f7d46cf8574f2d65378e3085266149bdbabb3963235887bad2b21cf78",
        "name": "GetRerollBaseCost",
        "role": "GetRoundCostBase(current level, [progress+0x274]+1) or 10 without level; clamp >= 0",
    },
    {
        "va": 0x144DF0C30,
        "size": 244,
        "sha256": "fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940",
        "name": "GetRerollCost",
        "role": "reroll count delta from epoch cache + free rerolls, scaled by base and DrinkRerollCostMultiplier",
    },
    {
        "va": 0x144DF0DF0,
        "size": 219,
        "sha256": "0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360",
        "name": "GetCurrentFamAlcoholMax",
        "role": "round.FamAlcoholMax (+8) scaled by DifficultyModifiers.FamAlcoholMaxMultiplier (+0x48), fallback 12",
    },
    {
        "va": 0x144DF1400,
        "size": 578,
        "sha256": "9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687",
        "name": "GetFamRuleChangeCost",
        "role": "combo cached/lookup cost or (changeCount+1)*GetRoundCostBase(...,10), scaled by FamRuleChangeCostMultiplier (+0x38)",
    },
    {
        "va": 0x144D1E9F0,
        "size": 146,
        "sha256": "944831f2bddafd0a239d3777b143b04078fdaf931d1e4c13b463878e9beabc00",
        "name": "GetCoinChangeFamRuleCost",
        "role": "UFunction/FFrame thunk: reads one int32 argument and calls GetRerollCost(ctx, arg, &result)",
    },
    {
        "va": 0x144E2DA80,
        "size": 13,
        "sha256": "f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973",
        "name": "FreeRerollAccessor_0x144e2da80",
        "role": "returns int32 [rcx+0x2b4] + [rcx+0x24c] (free reroll count read by GetRerollCost via 0x144df1a10)",
    },
    {
        "va": 0x144480680,
        "size": 4,
        "sha256": "149b18cb33e877e776f05c98821e649edc2e0933a9af7c6a2a528d7bd3c760f2",
        "name": "ShippingDemoFlag",
        "role": "bytes 32 c0 c3 cc = xor al,al; ret; int3 -> always false (guards in table-level functions never taken)",
    },
]

FUNC_BY_VA = {entry["va"]: entry for entry in FUNCTIONS}
TARGET_VAS = tuple(sorted(FUNC_BY_VA))
MASK64 = (1 << 64) - 1


class ProbeError(RuntimeError):
    pass


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_va(pe: "pefile.PE", image_base: int, va: int, size: int) -> bytes:
    rva = va - image_base
    if rva < 0:
        raise ProbeError(f"VA 0x{va:x} below image base")
    data = pe.get_data(rva, size)
    if len(data) != size:
        raise ProbeError(f"VA 0x{va:x} (+{size}) not fully backed by raw data")
    return data


def try_read_va(pe: "pefile.PE", image_base: int, va: int, size: int) -> Optional[bytes]:
    try:
        return read_va(pe, image_base, va, size)
    except Exception:
        return None


def format_ins(ins: Any) -> str:
    return f"{ins.address:#x}: {ins.bytes.hex()} {ins.mnemonic} {ins.op_str}".rstrip()


def disassemble_function(
    pe: "pefile.PE", image_base: int, md: "Cs", va: int, size: int
) -> Tuple[bytes, List[Any]]:
    data = read_va(pe, image_base, va, size)
    insns = list(md.disasm(data, va))
    if not insns:
        raise ProbeError(f"capstone produced no instructions at 0x{va:x}")
    consumed = sum(ins.size for ins in insns)
    if consumed != size or insns[-1].address + insns[-1].size != va + size:
        raise ProbeError(
            f"disassembly at 0x{va:x} consumed {consumed}/{size} bytes "
            f"(last at 0x{insns[-1].address:x})"
        )
    return data, insns


def mem_disp(ins: Any) -> Optional[int]:
    for op in ins.operands:
        if op.type == X86_OP_MEM:
            return int(op.mem.disp)
    return None


def analyze_function(
    pe: "pefile.PE", image_base: int, md: "Cs", spec: Dict[str, Any]
) -> Dict[str, Any]:
    va = spec["va"]
    size = spec["size"]
    data, insns = disassemble_function(pe, image_base, md, va, size)
    digest = sha256_hex(data)
    if digest != spec["sha256"]:
        raise ProbeError(
            f"{spec['name']} 0x{va:x}: sha256 {digest} != pin {spec['sha256']}"
        )
    calls: List[str] = []
    jumps: List[str] = []
    rip_refs: List[Dict[str, Any]] = []
    mem_writes: List[Dict[str, Any]] = []
    mem_reads: List[Dict[str, Any]] = []
    for ins in insns:
        op0_is_mem = bool(ins.operands) and ins.operands[0].type == X86_OP_MEM
        mnemonic = ins.mnemonic
        if ins.group(CS_GRP_CALL) or ins.group(CS_GRP_JUMP):
            target = None
            if ins.operands and ins.operands[0].type == X86_OP_IMM:
                target = ins.operands[0].imm & MASK64
            if target is not None:
                (calls if ins.group(CS_GRP_CALL) else jumps).append(f"0x{target:x}")
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = (ins.address + ins.size + op.mem.disp) & MASK64
                entry: Dict[str, Any] = {
                    "at": f"0x{ins.address:x}",
                    "target": f"0x{target:x}",
                    "instruction": f"{ins.mnemonic} {ins.op_str}",
                }
                peek = try_read_va(pe, image_base, target, 16)
                if peek is not None:
                    entry["peek_hex"] = peek.hex()
                rip_refs.append(entry)
        for op in ins.operands:
            if op.type == X86_OP_MEM:
                disp = int(op.mem.disp)
                if abs(disp) <= 0x1000 and disp != 0:
                    rec = {
                        "at": f"0x{ins.address:x}",
                        "disp": f"0x{disp & 0xffffffff:x}",
                        "base": ins.reg_name(op.mem.base) if op.mem.base else "",
                    }
                    if ins.operands[0].type == X86_OP_MEM and ins.mnemonic not in ("cmp", "test"):
                        mem_writes.append(rec)
                    else:
                        mem_reads.append(rec)
        _ = op0_is_mem
        _ = mnemonic
    return {
        "name": spec["name"],
        "va": f"0x{va:x}",
        "end": f"0x{va + size:x}",
        "size": size,
        "sha256": digest,
        "prefix": data[:8].hex(),
        "role": spec["role"],
        "instruction_count": len(insns),
        "calls": calls,
        "jumps": jumps,
        "rip_refs": rip_refs,
        "mem_writes": mem_writes,
        "mem_reads": mem_reads,
        "disassembly": [format_ins(ins) for ins in insns],
        "_insns": insns,
    }


def scan_text_branches(
    pe: "pefile.PE", image_base: int, targets: Tuple[int, ...]
) -> Dict[int, Dict[str, List[int]]]:
    text_sec = None
    for sec in pe.sections:
        if sec.Name.rstrip(b"\x00") == b".text":
            text_sec = sec
            break
    if text_sec is None:
        raise ProbeError("no .text section")
    text = text_sec.get_data()
    text_va = image_base + text_sec.VirtualAddress
    target_set = set(targets)
    hits: Dict[int, Dict[str, List[int]]] = {
        t: {"e8": [], "e9": []} for t in targets
    }
    for op, key in ((0xE8, "e8"), (0xE9, "e9")):
        needle = bytes([op])
        pos = 0
        while True:
            i = text.find(needle, pos)
            if i < 0 or i + 5 > len(text):
                break
            rel = struct.unpack_from("<i", text, i + 1)[0]
            tgt = text_va + i + 5 + rel
            if tgt in target_set:
                hits[tgt][key].append(text_va + i)
            pos = i + 1
    for t in hits:
        for key in ("e8", "e9"):
            hits[t][key] = sorted(set(hits[t][key]))
    return hits


def scan_abs64(
    pe: "pefile.PE", image_base: int, targets: Tuple[int, ...]
) -> Dict[int, List[Dict[str, str]]]:
    out: Dict[int, List[Dict[str, str]]] = {t: [] for t in targets}
    for t in targets:
        pat = struct.pack("<Q", t)
        for sec in pe.sections:
            data = sec.get_data()
            if not data:
                continue
            sec_name = sec.Name.rstrip(b"\x00").decode("ascii", "replace")
            pos = 0
            while True:
                j = data.find(pat, pos)
                if j < 0:
                    break
                out[t].append(
                    {
                        "section": sec_name,
                        "va": f"0x{image_base + sec.VirtualAddress + j:x}",
                    }
                )
                pos = j + 1
    return out


def build_document(exe_path: Path) -> Dict[str, Any]:
    raw = exe_path.read_bytes()
    size = len(raw)
    digest = sha256_hex(raw)
    if size != EXE_SIZE or digest != EXE_SHA256:
        raise ProbeError(f"exe pin mismatch size={size} sha256={digest}")

    pe = pefile.PE(str(exe_path), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    if image_base != IMAGE_BASE:
        raise ProbeError(f"image base 0x{image_base:x} != 0x{IMAGE_BASE:x}")

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True

    branches = scan_text_branches(pe, image_base, TARGET_VAS)
    abs_refs = scan_abs64(pe, image_base, TARGET_VAS)

    functions: Dict[str, Any] = {}
    insns_by_va: Dict[int, List[Any]] = {}
    for spec in FUNCTIONS:
        entry = analyze_function(pe, image_base, md, spec)
        insns_by_va[spec["va"]] = entry.pop("_insns")
        branches_for = branches[spec["va"]]
        entry["direct_callers_e8"] = [f"0x{x:x}" for x in branches_for["e8"]]
        entry["tail_jumpers_e9"] = [f"0x{x:x}" for x in branches_for["e9"]]
        entry["abs64_refs"] = abs_refs[spec["va"]]
        functions[f"0x{spec['va']:x}"] = entry

    # --- static data -------------------------------------------------------
    default_round_bytes = read_va(pe, image_base, DEFAULT_ROUND_VA, 16)
    default_round_ints = list(struct.unpack("<4i", default_round_bytes))
    if default_round_bytes != DEFAULT_ROUND_BYTES:
        raise ProbeError(
            f"default round at 0x{DEFAULT_ROUND_VA:x} changed: {default_round_bytes.hex()}"
        )

    # 1.0f constant referenced by GetRerollCost fallback and alcohol-max fallback
    float_targets = set()
    for va in (0x144DF0C30, 0x144DF0DF0):
        for entry in functions[f"0x{va:x}"]["rip_refs"]:
            if "movss" in entry["instruction"]:
                float_targets.add(entry["target"])
    one_float_va = 0x146926338
    one_float_bytes = read_va(pe, image_base, one_float_va, 4)
    one_float_value = struct.unpack("<f", one_float_bytes)[0]
    if one_float_value != 1.0:
        raise ProbeError(f"float at 0x{one_float_va:x} is {one_float_value}, not 1.0")

    # --- GetRerollCost cache instructions ---------------------------------
    reroll_insns = insns_by_va[0x144DF0C30]
    reroll_writes_66c_670 = []
    reroll_reads_66c_670 = []
    for ins in reroll_insns:
        for idx, op in enumerate(ins.operands):
            if op.type == X86_OP_MEM and int(op.mem.disp) in (0x66C, 0x670):
                rec = {
                    "at": f"0x{ins.address:x}",
                    "disp": f"0x{int(op.mem.disp):x}",
                    "instruction": format_ins(ins),
                }
                if idx == 0 and ins.mnemonic not in ("cmp", "test"):
                    reroll_writes_66c_670.append(rec)
                else:
                    reroll_reads_66c_670.append(rec)

    # Verify jge skips the stores, jne lands on them.
    jge_ins = next(
        ins for ins in reroll_insns if ins.address == 0x144DF0C77 and ins.mnemonic == "jge"
    )
    jne_ins = next(
        ins for ins in reroll_insns if ins.address == 0x144DF0C6D and ins.mnemonic == "jne"
    )
    jge_target = jge_ins.operands[0].imm & MASK64
    jne_target = jne_ins.operands[0].imm & MASK64
    if jge_target != 0x144DF0C87 or jne_target != 0x144DF0C79:
        raise ProbeError("GetRerollCost cache branch layout changed")

    # --- caller trace for 0x144df0c30 ------------------------------------
    reroll_e8 = branches[0x144DF0C30]["e8"]
    reroll_e9 = branches[0x144DF0C30]["e9"]
    wrapper_va = 0x144D1E9F0
    wrapper = functions["0x144d1e9f0"]
    wrapper_disasm = wrapper["disassembly"]
    call_site = None
    for line in wrapper_disasm:
        if "call 0x144df0c30" in line:
            call_site = line.split(":", 1)[0]
    if call_site is None:
        raise ProbeError("call to 0x144df0c30 not found in wrapper disassembly")

    edx_trace = []
    for line in wrapper_disasm:
        addr = int(line.split(":", 1)[0], 16)
        if addr in (0x144D1EA09, 0x144D1EA25, 0x144D1EA2A, 0x144D1EA38, 0x144D1EA48, 0x144D1EA54, 0x144D1EA66, 0x144D1EA75):
            edx_trace.append(line)

    # --- semantic checks used for "checks" output -------------------------
    checks: List[Dict[str, Any]] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "status": "pass" if ok else "fail", "detail": detail})

    check(
        "exe_pin",
        size == EXE_SIZE and digest == EXE_SHA256,
        f"size={size} sha256={digest}",
    )
    check(
        "default_round_row",
        default_round_ints == list(DEFAULT_ROUND_INTS),
        f"0x{DEFAULT_ROUND_VA:x} bytes={default_round_bytes.hex()} int32={default_round_ints}",
    )
    check(
        "default_round_override_0xc_is_zero",
        default_round_ints[3] == 0,
        "static default round +0xc (RerollCostBaseOverride) = 0; fallback to level[+0x50]",
    )
    costbase = functions["0x144de6ab0"]
    check(
        "round_costbase_reads_override_and_level_base",
        "mov eax, dword ptr [rax + 0xc]" in costbase["disassembly"][-5]
        or any("mov eax, dword ptr [rax + 0xc]" in x for x in costbase["disassembly"]),
        "0x144de6ae7 mov eax,[rax+0xc]; 0x144de6aee mov eax,[r8+0x50]",
    )
    check(
        "round_costbase_clamp_sequence",
        any("0x144de6ac5" in x and "lea ecx, [r9 - 1]" in x for x in costbase["disassembly"])
        and any("0x144de6ace" in x and "cmovl r9d, edx" in x for x in costbase["disassembly"])
        and any("0x144de6ada" in x and "cmovg eax, ecx" in x for x in costbase["disassembly"]),
        "index = clamp(edx-1, 0, count-1) signed; stride 0x10",
    )
    rounddata = functions["0x144de6b00"]
    check(
        "round_data_returns_default_row_ptr_on_empty",
        any("lea rax, [rip + 0x2b54d6d]" in x for x in rounddata["disassembly"])
        and any("0x144de6b2e" in x and "shl rax, 4" in x for x in rounddata["disassembly"]),
        "empty count -> &0x14793b880; else &Rounds[clamp(edx-1,0,count-1)]",
    )
    check(
        "getrerollcost_single_direct_caller",
        reroll_e8 == [0x144D1EA66] and reroll_e9 == [],
        f"e8={[hex(x) for x in reroll_e8]} e9={[hex(x) for x in reroll_e9]} "
        f"abs64={abs_refs[0x144DF0C30]}",
    )
    check(
        "getrerollcost_no_abs64_refs",
        abs_refs[0x144DF0C30] == [],
        f"abs64_refs={abs_refs[0x144DF0C30]}",
    )
    check(
        "caller_e8_in_wrapper",
        reroll_e8 == [0x144D1EA66]
        and wrapper["va"] == f"0x{wrapper_va:x}"
        and any("0x144d1ea66" in x and "call 0x144df0c30" in x for x in wrapper_disasm),
        f"call site {call_site} inside 0x{wrapper_va:x} {wrapper['name']}",
    )
    check(
        "edx_loaded_from_fframe_int32_local",
        any("0x144d1ea09" in x and "dword ptr [rsp + 0x38]" in x for x in wrapper_disasm)
        and any("0x144d1ea54" in x and "edx, dword ptr [rsp + 0x38]" in x for x in wrapper_disasm)
        and any("0x144d1ea2a" in x and "call 0x1414d5550" in x for x in wrapper_disasm)
        and any("0x144d1ea48" in x and "call 0x1414d5580" in x for x in wrapper_disasm),
        "[rsp+0x38] zeroed; filled by 0x1414d5550/0x1414d5580; loaded into edx at 0x144d1ea54",
    )
    check(
        "reroll_cache_write_sites",
        [w["at"] for w in reroll_writes_66c_670] == ["0x144df0c79", "0x144df0c81"]
        and [r["at"] for r in reroll_reads_66c_670] == ["0x144df0c67", "0x144df0c6f"],
        "reads 0x144df0c67/0x144df0c6f; writes 0x144df0c79 (+0x66c), 0x144df0c81 (+0x670)",
    )
    check(
        "reroll_cache_conditional_skip",
        jge_target == 0x144DF0C87 and jne_target == 0x144DF0C79,
        "count>=cachedMax same epoch -> jge 0x144df0c87 skips both stores; "
        "epoch mismatch or count<cachedMax -> stores then delta=0",
    )
    base_cost = functions["0x144df0f90"]
    check(
        "reroll_base_fallback_and_clamp",
        any("call 0x144de6ab0" in x for x in base_cost["disassembly"])
        and any("0x144df0fe9" in x and "mov eax, 0xa" in x for x in base_cost["disassembly"])
        and any("0x144df0ff5" in x and "cmovs eax, esi" in x for x in base_cost["disassembly"]),
        "level null -> 10; base clamped >= 0; round arg = [progress+0x274]+1",
    )
    table_cur = functions["0x144e0add0"]
    table_res = functions["0x144e0b900"]
    check(
        "table_level_current_reads_fam_table_level_plus4",
        any("0x144e0ae92" in x and "mov eax, dword ptr [rax + 4]" in x for x in table_cur["disassembly"]),
        "GetCurrentFamTableLevel 0x144e0ae92 reads round+0x4 (FamTableLevel) and returns if > 0",
    )
    check(
        "table_level_resolve_reads_internal_level_plus0",
        any("0x144e0b96f" in x and "mov ecx, dword ptr [rax]" in x for x in table_res["disassembly"])
        and not any("0x144e0b96f" in x and "+ 4" in x for x in table_res["disassembly"]),
        "ResolveCurrentFamTableLevel 0x144e0b96f reads round+0x0 (InternalLevel), not +0x4",
    )
    check(
        "shipping_demo_flag_stub_false",
        read_va(pe, image_base, 0x144480680, 4) == bytes.fromhex("32c0c3cc"),
        "0x144480680 bytes 32 c0 c3 cc = xor al,al; ret; int3",
    )

    failures = [c for c in checks if c["status"] != "pass"]
    if failures:
        raise ProbeError(
            "failed checks: " + "; ".join(f"{c['id']}: {c['detail']}" for c in failures)
        )

    doc = {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generator": GENERATOR,
        "method": (
            "independent PE parse (pefile) + linear disassembly (capstone) of the "
            "shipping exe; no bytes are copied from game files except short "
            "instruction/data excerpts in this derived evidence JSON"
        ),
        "tool_versions": {
            "pefile": pefile.__version__,
            "capstone": capstone.__version__,
        },
        "source_of_truth": (
            "original Windows shipping build PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe "
            "(not committed); caller/call/jump scans cover .text and all PE sections"
        ),
        "exe": {
            "basename": exe_path.name,
            "size": size,
            "sha256": digest,
            "image_base": f"0x{image_base:x}",
        },
        "counts": {
            "functions": len(FUNCTIONS),
            "instructions": sum(
                functions[f"0x{spec['va']:x}"]["instruction_count"] for spec in FUNCTIONS
            ),
            "getrerollcost_e8_callers": len(reroll_e8),
            "getrerollcost_e9_tail_jumpers": len(reroll_e9),
            "getrerollcost_abs64_refs": len(abs_refs[0x144DF0C30]),
            "wrapper_abs64_refs": len(abs_refs[wrapper_va]),
            "checks": len(checks),
        },
        "static_data": {
            "default_round": {
                "va": f"0x{DEFAULT_ROUND_VA:x}",
                "bytes": default_round_bytes.hex(),
                "int32": default_round_ints,
                "fields": {
                    "InternalLevel_0x0": default_round_ints[0],
                    "FamTableLevel_0x4": default_round_ints[1],
                    "FamAlcoholMax_0x8": default_round_ints[2],
                    "RerollCostBaseOverride_0xc": default_round_ints[3],
                },
                "referenced_by": [
                    "GetRoundCostBase 0x144de6abc lea rax,[rip+0x2b54dbd]",
                    "GetRoundData 0x144de6b0c lea rax,[rip+0x2b54d6d]",
                ],
                "note": (
                    "0x2b54dbd from next-insn 0x144de6ac3 and 0x2b54d6d from next-insn "
                    "0x144de6b13 both resolve to 0x14793b880. +0xc is 0, so an empty "
                    "Rounds array makes GetRoundCostBase fall back to level+0x50 "
                    "RerollCostBase, while GetRoundData returns this row (FamAlcoholMax=10)."
                ),
            },
            "float32_1_0": {
                "va": f"0x{one_float_va:x}",
                "bytes": one_float_bytes.hex(),
                "value": one_float_value,
                "referenced_by": [
                    "GetRerollCost 0x144df0ca5 movss xmm6,[rip+0x1b3568b] (missing progress fallback)",
                    "GetCurrentFamAlcoholMax 0x144df0e79 movss xmm6,[rip+0x1b354b7] (invalid multiplier fallback)",
                ],
            },
        },
        "functions": functions,
        "caller_analysis": {
            "target": "0x144df0c30",
            "target_name": "GetRerollCost",
            "e8_callers": [f"0x{x:x}" for x in reroll_e8],
            "e9_tail_jumpers": [f"0x{x:x}" for x in reroll_e9],
            "abs64_refs": abs_refs[0x144DF0C30],
            "resolution": {
                "caller_function": "0x144d1e9f0",
                "caller_name": "GetCoinChangeFamRuleCost (wrapper_map label in analysis/gameplay/fam_runtime_recovered.json)",
                "call_site": f"0x{int(call_site, 16):x}",
                "edx_source": (
                    "int32 local [rsp+0x38], zero-initialized at 0x144d1ea09, filled by "
                    "0x1414d5550 (Code path, r8=&local) or 0x1414d5580 (alternate path, "
                    "rdx=&local), then loaded at 0x144d1ea54 into edx before the call at "
                    "0x144d1ea66. The wrapper takes (rcx=Context, rdx=FFrame-like arg2, "
                    "r8=out int32*) and writes eax to [r8] at 0x144d1ea75."
                ),
                "edx_is_epoch": False,
                "epoch_source": (
                    "not passed by caller: GetRerollCost reads current epoch from "
                    "[rdi+0x37c] at 0x144df0c58 and compares with cached epoch [rdi+0x66c] "
                    "at 0x144df0c67; cached max count is [rdi+0x670]."
                ),
                "conclusion": (
                    "GetRerollCost has exactly one direct E8 caller in .text "
                    "(0x144d1ea66 inside 0x144d1e9f0); there are no E9 tail jumpers and no "
                    "8-byte absolute function-pointer references in any PE section. edx is a "
                    "caller-supplied int32 count argument read from a script/FFrame thunk, "
                    "not an epoch; the wrapper itself is referenced by .rdata absolute "
                    "pointers at 0x1479159a8 and 0x147915a88 (next qword: 0x1478a5fc0 and "
                    "0x1478f7760)."
                ),
                "edx_trace": edx_trace,
            },
            "wrapper_data_refs": abs_refs[wrapper_va],
        },
        "findings": [
            {
                "id": "F1_default_round_and_costbase_fallback",
                "status": "confirmed",
                "detail": (
                    "GetRoundCostBase(level, edx): count=level[+0x38]; if count==0 it loads "
                    "the static default round 0x14793b880 and reads +0xc (RerollCostBaseOverride=0), "
                    "which is not >0, so it returns level.RerollCostBase at [+0x50]. If count>0 "
                    "it clamps index to [0,count-1] (signed), reads Rounds[index].+0xc, and "
                    "returns override if >0 else level[+0x50]. The 10 in the default row is at "
                    "+0x8 FamAlcoholMax, not +0xc; GetRoundData returns the default row pointer "
                    "so callers see FamAlcoholMax=10/FamTableLevel=0 when Rounds is empty."
                ),
            },
            {
                "id": "F2_index_clamp_and_stride",
                "status": "confirmed",
                "detail": (
                    "GetRoundCostBase 0x144de6ab0 and GetRoundData 0x144de6b00 both use "
                    "count=[level+0x38], data=[level+0x30], index=clamp(edx-1,0,count-1) "
                    "(0x144de6ade/0x144de6ade sequence; identical clamp at 0x144de6b14-0x144de6b2c), "
                    "stride 0x10 (shl rax,4) -> 4 int32 fields {InternalLevel+0, FamTableLevel+4, "
                    "FamAlcoholMax+8, RerollCostBaseOverride+0xc}."
                ),
            },
            {
                "id": "F3_level_and_round_resolution",
                "status": "confirmed",
                "detail": (
                    "ResolveGameLevelByIndex 0x144e0aec0 takes 1-based edx: rejects null "
                    "manager ([ctx+0x2d0]), index<1, index>[manager+0x120]; entry stride 0x28 "
                    "at [manager+0x118]; resolves soft object through 0x1414ae5b0 (and "
                    "0x1414d5a90 on miss), class/type-checks via 0x144d0c0f0, returns null on "
                    "failure. GetRerollBaseCost 0x144df0f90 and GetCurrentFamAlcoholMax "
                    "0x144df0df0 call 0x144df17e0(ctx) (subsystem/progress getter) then "
                    "0x144e0a880(progress) (level index [progress+0x19c]) and use round index "
                    "[progress+0x274]+1."
                ),
            },
            {
                "id": "F4_reroll_cost_chain",
                "status": "confirmed",
                "detail": (
                    "GetRerollBaseCost 0x144df0f90: level null -> 10 (0x144df0fe9), else "
                    "GetRoundCostBase(level,[progress+0x274]+1); negative result clamped to 0 "
                    "(0x144df0ff5 cmovs eax,esi). GetRerollCost 0x144df0c30: base via "
                    "0x144df0f90; count=max(edx,0); current epoch=[+0x37c]; cache epoch=[+0x66c], "
                    "cached max=[+0x670]; if epoch matches and count>=cachedMax -> delta=count-cachedMax "
                    "(no cache store); else cacheEpoch=currentEpoch, cachedMax=count, delta=0; "
                    "free=max(0, 0x144e2da80(0x144df1a10(ctx))) where 0x144e2da80 returns "
                    "[+0x2b4]+[+0x24c]; effective=max(delta-free,0); scaler(effective*base, "
                    "ctx[+0x39c] priceScale, difficulty[+0x34] DrinkRerollCostMultiplier, fallback 1.0f)."
                ),
            },
            {
                "id": "F5_reroll_caller_source",
                "status": "confirmed",
                "detail": (
                    "0x144df0c30 has one E8 caller: 0x144d1ea66 inside 0x144d1e9f0 "
                    "(GetCoinChangeFamRuleCost per wrapper_map). No E9 tail jumpers, no abs64 "
                    "references to 0x144df0c30. edx is [rsp+0x38], an int32 read from the "
                    "UFunction/FFrame via 0x1414d5550/0x1414d5580; epoch is not an argument "
                    "(read internally from this+0x37c). Wrapper is referenced by .rdata at "
                    "0x1479159a8 and 0x147915a88."
                ),
            },
            {
                "id": "F6_table_level_functions",
                "status": "confirmed",
                "detail": (
                    "Both 0x144e0add0 and 0x144e0b900 call 0x144480680 (bytes 32 c0 c3 cc -> "
                    "always false) and require manager [ctx+0x2d0] non-null, manager count "
                    "[+0x120] > 1, and current level index [ctx+0x19c] == manager count before "
                    "special handling. GetCurrentFamTableLevel 0x144e0add0 returns 4 when "
                    "[ctx+0x274]+1 == [ctx+0x1dc] and byte [ctx+0x1e0] != 0; otherwise resolves "
                    "the current level+round and returns round.FamTableLevel (+4) if >0 else "
                    "[ctx+0x19c]. ResolveCurrentFamTableLevel 0x144e0b900 returns 4 when "
                    "[ctx+0x274]+1 != [ctx+0x1dc] and resolve level+round succeeds with "
                    "round.InternalLevel (+0) >= 2 and > [ctx+0x1d8]; otherwise tail-jumps to "
                    "GetCurrentFamTableLevel 0x144e0add0."
                ),
            },
            {
                "id": "F7_fam_alcohol_max",
                "status": "confirmed",
                "detail": (
                    "GetCurrentFamAlcoholMax 0x144df0df0 returns 12 when the progress getter is "
                    "null or current level is null; otherwise round=GetRoundData(level, "
                    "[progress+0x274]+1), multiplier=0x144e0ab30(progress)[+0x48] (float), "
                    "replaced by 1.0f (0x146926338) when non-finite or negative; result = "
                    "max(1, floor/rounded(round.FamAlcoholMax * multiplier)) via "
                    "x2*max-0.5, cvtsd2si, sar 1 (0x144df0e89-0x144df0eac)."
                ),
            },
            {
                "id": "F8_rule_change_cost_base",
                "status": "confirmed",
                "detail": (
                    "GetFamRuleChangeCost 0x144df1400 uses GetRoundCostBase(level, "
                    "[progress+0x274]+1) as base with 10 fallback (0x144df15e4 mov ecx,0xa); "
                    "combo branch checks selected combo/partner and level[+0x158] != 0, cached "
                    "combo cost [+0x694] (0x144df14ad), else lookup 0x144df0940; non-combo "
                    "branch computes max(changeCount+1,0)*max(base,0) and scales by priceScale "
                    "[+0x39c] and difficulty[+0x38] FamRuleChangeCostMultiplier."
                ),
            },
        ],
        "discrepancies": [
            {
                "id": "D1_reroll_cache_max_writeback",
                "severity": "model_vs_native",
                "native_behavior": (
                    "GetRerollCost 0x144df0c30 writes +0x670 only on the reset path "
                    "(cache epoch mismatch or count < cachedMax): stores +0x66c=currentEpoch "
                    "and +0x670=count at 0x144df0c79/0x144df0c81. On the same-epoch "
                    "count>=cachedMax path, jge at 0x144df0c77 jumps to 0x144df0c87 and leaves "
                    "+0x66c/+0x670 unchanged; delta=count-cachedMax."
                ),
                "model_behavior": (
                    "tools/gameplay/fam_runtime_model.py reroll_cost() and the "
                    "fam_runtime_recovered.json semantics line say cachedMax=count on the "
                    "count>=cachedMax branch and the Python model returns new_max=count. "
                    "Returned cost/epoch for a single call are unaffected; the returned "
                    "new_cached_max differs from the native +0x670 state whenever delta>0."
                ),
                "impact": (
                    "p87_fam_level_conformance.json reroll_vectors keep expected_cost from the "
                    "model oracle (cost unaffected); expected_max/new-cached-max is a model "
                    "output, not a native store. Do not wire stateful reroll accounting from the "
                    "model's third return without owner review of native +0x670 write semantics."
                ),
            },
            {
                "id": "D2_resolve_table_level_reads_internal_level",
                "severity": "dossier_label",
                "native_behavior": (
                    "ResolveCurrentFamTableLevel 0x144e0b900 reads round.InternalLevel at +0x0 "
                    "with mov ecx,[rax] at 0x144e0b96f (bytes 8b08), compares >=2 and > "
                    "ctx[+0x1d8], returns 4 or delegates to 0x144e0add0."
                ),
                "dossier_behavior": (
                    "fam_runtime_recovered.json describes 0x144e0b900 as reading "
                    "round.FamTableLevel(+4)>=2."
                ),
                "impact": (
                    "Field label only: both functions' tests are recorded verbatim in this JSON; "
                    "runtime adapters should use InternalLevel (+0x0) for 0x144e0b900 and "
                    "FamTableLevel (+0x4) for 0x144e0add0."
                ),
            },
        ],
        "checks": checks,
    }
    return doc


def render_json(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=True, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exe",
        type=Path,
        default=Path(os.environ.get("DG_ORIGINAL_EXE", str(DEFAULT_EXE))),
        help="original shipping exe (never committed)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="output evidence JSON (relative to repo root unless absolute)",
    )
    parser.add_argument("--write", action="store_true", help="write JSON to --out")
    parser.add_argument(
        "--check", action="store_true", help="require existing --out to match byte-for-byte"
    )
    parser.add_argument("--disasm", action="store_true", help="print primary disassembly")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    out_path = args.out
    if not out_path.is_absolute():
        out_path = DEFAULT_REPO_ROOT / out_path

    if not args.exe.exists():
        print(f"p87_agent11_level_cost_probe: original exe not found: {args.exe}", file=sys.stderr)
        return 2

    try:
        doc = build_document(args.exe)
    except ProbeError as exc:
        print(f"p87_agent11_level_cost_probe: FAIL: {exc}", file=sys.stderr)
        return 1

    if args.disasm:
        for key in (
            "0x144de6ab0",
            "0x144de6b00",
            "0x144e0add0",
            "0x144e0b900",
            "0x144e0aec0",
            "0x144df0f90",
            "0x144df0c30",
            "0x144d1e9f0",
        ):
            fn = doc["functions"][key]
            print(f"==== {fn['name']} {fn['va']} size={fn['size']} sha256={fn['sha256']}")
            for line in fn["disassembly"]:
                print(line)
            print()

    rendered = render_json(doc).encode("utf-8")
    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(rendered)
    if args.check:
        if not out_path.is_file():
            print(f"p87_agent11_level_cost_probe: missing committed JSON: {out_path}", file=sys.stderr)
            return 1
        if out_path.read_bytes() != rendered:
            print("p87_agent11_level_cost_probe: committed JSON is stale", file=sys.stderr)
            return 1

    if not args.quiet:
        counts = doc["counts"]
        print(
            "p87_agent11_level_cost_probe: "
            + " ".join(f"{k}={v}" for k, v in counts.items())
            + f" sha256={sha256_hex(rendered)} bytes={len(rendered)}"
        )
        if args.check:
            print("CHECK OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
