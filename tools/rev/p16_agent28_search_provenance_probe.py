#!/usr/bin/env python3
"""Static native-exe provenance probe for p16 agent-28 (search U02).

Verifies two recovered search facts directly against the original shipping
executable (never committed, read from C:\\dgps4-cache\\original):

1. DrawSearchAssignments `param3` provenance (r8b -> BuildSearchAssignments):
   fresh-result assignment builds pass `bIsWon` through the chain
     ByWin  0x144e16190 -> dl=1 -> 0x144e175b0 -> 0x144e2e4e0 -> 0x144e2a3f0 -> 0x144e2c080
     ByLose 0x144e15ce0 -> dl=0 -> 0x144e175b0 -> 0x144e2e4e0 -> 0x144e2a3f0 -> 0x144e2c080
   BuildSearchAssignments calls CRT rand() once via IAT 0x1468f2e28 and writes
   the same 32-bit result to both dwords of the seed_pair at [rsp+0x90]/[rsp+0x94]
   before forwarding param3 to DrawSearchAssignments 0x144e2c080.

2. C09 FixedSeed branch source: in the process-seeding function 0x1444679b0 the
   fixed branch at 0x144468869 passes r15d to srand (0x144468878) and to the
   global store 0x1411a40c0.  A must-zero CFG dataflow analysis over the
   reachable function body proves r15d == 0 at 0x144468870/0x144468873/0x144468878
   on every path from function entry, i.e. fixed mode seeds srand(0) and stores
   0 at 0x14880857c.  The default branch reads QueryPerformanceCounter twice
   (0x144468851/0x14446885e): low32(QPC1) -> srand, low32(QPC2) -> 0x1411a40c0.

The probe checks copied-from-disassembly byte anchors, rel32 call targets, IAT
import resolutions, UTF-16 command-line flag strings and the CFG must-zero
result.  It is deterministic: --emit writes the committed evidence JSON and
--expect-json compares byte-for-byte.  Never commit the original exe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p16.agent28.search_provenance.v1"
GENERATOR = "tools/rev/p16_agent28_search_provenance_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (id, va, expected_hex, note) -- expected bytes copied from recovered disassembly.
BYTE_CHECKS = [
    # --- U02 param3 caller chain -------------------------------------------
    ("build_entry", 0x144E2A3F0, "488bc45741544883ec78488958104c8b", "BuildSearchAssignments 0x144e2a3f0 entry"),
    ("build_param3_save", 0x144E2A405, "410fb6d8", "movzx ebx, r8b saves param3"),
    ("build_rand_callsite", 0x144E2A418, "ff150a8aac01", "call qword ptr [rip+0x1ac8a0a] -> IAT 0x1468f2e28 rand"),
    ("build_seed_lea", 0x144E2A41E, "4c8d8c2490000000", "lea r9, [rsp+0x90] seed_pair"),
    ("build_forward_param3", 0x144E2A426, "440fb6c3", "movzx r8d, bl restores param3"),
    ("build_seed_lo", 0x144E2A42D, "89842490000000", "mov dword [rsp+0x90], eax (seed_pair[0])"),
    ("build_seed_hi", 0x144E2A437, "89842494000000", "mov dword [rsp+0x94], eax (seed_pair[1])"),
    ("build_call_draw", 0x144E2A43E, "e83d1c0000", "call 0x144e2c080 DrawSearchAssignments"),
    ("draw_entry", 0x144E2C080, "4055535657415441564157488dac2470", "DrawSearchAssignments 0x144e2c080 entry"),
    ("finish_entry", 0x144E2E4E0, "488bc48850104881ec98000000488958", "0x144e2e4e0(this, dl) entry"),
    ("finish_save_dl", 0x144E2E4E3, "885010", "mov byte [rax+0x10], dl = home [rsp+0xa8] after sub"),
    ("finish_movzx_edi", 0x144E2E50D, "0fb6fa", "movzx edi, dl"),
    ("finish_reload_dl", 0x144E2E6D8, "0fb6bc24a8000000", "movzx edi, byte [rsp+0xa8]"),
    ("finish_forward_param3", 0x144E2E756, "440fb6c7", "movzx r8d, dil"),
    ("finish_call_build", 0x144E2E762, "e889bcffff", "call 0x144e2a3f0 BuildSearchAssignments"),
    ("onresult_entry", 0x144E175B0, "48895c240848896c2410488974241848", "0x144e175b0(this, dl=bIsWon, r8) entry"),
    ("onresult_movzx_esi", 0x144E175CA, "0fb6f2", "movzx esi, dl saves bIsWon"),
    ("onresult_guard_resumed", 0x144E17695, "4438b3f0010000", "cmp byte [rbx+0x1f0], r14b (resumed flag)"),
    ("onresult_movzx_edx", 0x144E176C8, "400fb6d6", "movzx edx, sil forwards bIsWon"),
    ("onresult_call_finish", 0x144E176CF, "e80c6e0100", "call 0x144e2e4e0"),
    ("onresult_resumed_call_insn", 0x144E176C1, "e8fae00100", "resumed branch call 0x144e357c0 (never BuildSearchAssignments)"),
    ("lose_xor_edx", 0x144E15FCB, "33d2", "ByLose path xor edx, edx -> bIsWon=0"),
    ("lose_call_onresult", 0x144E15FD0, "e8db150000", "call 0x144e175b0"),
    ("win_mov_dl_one", 0x144E164AC, "b201", "ByWin path mov dl, 1 -> bIsWon=1"),
    ("win_call_onresult", 0x144E164B1, "e8fa100000", "call 0x144e175b0"),
    ("bp_finish_arg_cmp", 0x144D228C6, "837c243800", "cmp dword [rsp+0x38], 0 (popped bool arg)"),
    ("bp_finish_setne_dl", 0x144D228CF, "0f95c2", "setne dl"),
    ("bp_finish_call", 0x144D228D2, "e809bc1000", "call 0x144e2e4e0"),
    ("resume_xor_r8", 0x144E1E2E8, "4533c0", "ResumeFromSave xor r8d, r8d (param3=0)"),
    ("resume_call_start", 0x144E1E302, "e8e91d0000", "call 0x144e200f0 Start"),
    ("bp_start_setne_r8", 0x144D2A606, "410f95c0", "setne r8b (popped bool arg2)"),
    ("bp_start_call", 0x144D2A60A, "e8e15a0f00", "call 0x144e200f0 Start"),
    # --- C09 FixedSeed branch ------------------------------------------------
    ("c09_entry", 0x1444679B0, "4055535741544155488dac24c0fdffff", "process seeding function 0x1444679b0 entry"),
    ("c09_lea_deterministic", 0x144468759, "488d15f0b40e03", "lea rdx, [0x147553c50] 'Deterministic'"),
    ("c09_call_flag_parser_1", 0x144468760, "e85bb1e6fc", "call 0x1412d38c0 wide flag parser"),
    ("c09_lea_usefixed", 0x144468774, "488d15f5b40e03", "lea rdx, [0x147553c70] 'UseFixedTimeStep'"),
    ("c09_call_flag_parser_2", 0x14446877B, "e840b1e6fc", "call 0x1412d38c0"),
    ("c09_lea_fixedseed", 0x144468837, "488d155ab40e03", "lea rdx, [0x147553c98] 'FixedSeed'"),
    ("c09_call_flag_parser_3", 0x14446883E, "e87db0e6fc", "call 0x1412d38c0"),
    ("c09_dead_flag_store_zero", 0x14446874A, "c60568b93a0400", "mov byte [0x1488140b9], 0 (dead cached flag)"),
    ("c09_test_deterministic_branch", 0x144468821, "4084ff7543", "test dil, dil; jne 0x144468869 fixed branch"),
    ("c09_cmp_cache_flag", 0x144468826, "40383d8cb83a04", "cmp byte [0x1488140b9], dil (dil=0 if reached; dead)"),
    ("c09_jne_fixed_1", 0x14446882D, "753a", "jne 0x144468869 fixed branch"),
    ("c09_test_fixedseed_parse", 0x144468843, "84c0", "test al, al (FixedSeed parse result)"),
    ("c09_jne_fixed_2", 0x144468845, "7522", "jne 0x144468869 fixed branch"),
    ("c09_set_fixed_flag", 0x144468869, "c60548b83a0401", "mov byte [0x1488140b8], 1"),
    ("c09_mov_ebx_r15", 0x144468870, "418bdf", "mov ebx, r15d"),
    ("c09_mov_edi_r15", 0x144468873, "418bff", "mov edi, r15d"),
    ("c09_mov_ecx_ebx", 0x144468876, "8bcb", "mov ecx, ebx (srand arg)"),
    ("c09_srand_call", 0x144468878, "ff15c2a54802", "call qword ptr [rip+0x248a5c2] -> IAT 0x1468f2e40 srand"),
    ("c09_mov_ecx_edi", 0x14446887E, "8bcf", "mov ecx, edi (global store arg)"),
    ("c09_global_store_call", 0x144468880, "e83bb8d3fc", "call 0x1411a40c0"),
    ("c09_global_store_impl", 0x1411A40C0, "890db6446607c3cc", "mov dword [rip+0x76644b6] (0x14880857c), ecx; ret"),
    ("c09_jmp_to_srand_path", 0x144468867, "eb0d", "jmp 0x144468876 skips fixed branch after QPC reads"),
    ("c09_qpc1_load_ebx", 0x144468857, "8b5d88", "mov ebx, [rbp-0x78] (low32 QPC1)"),
    ("c09_qpc2_load_edi", 0x144468864, "8b7d88", "mov edi, [rbp-0x78] (low32 QPC2)"),
]

# (id, call_va, expected_target_va, note)
REL32_CHECKS = [
    ("build_calls_draw", 0x144E2A43E, 0x144E2C080, "BuildSearchAssignments -> DrawSearchAssignments"),
    ("finish_calls_build", 0x144E2E762, 0x144E2A3F0, "0x144e2e4e0 -> BuildSearchAssignments"),
    ("onresult_calls_finish", 0x144E176CF, 0x144E2E4E0, "0x144e175b0 -> 0x144e2e4e0"),
    ("lose_calls_onresult", 0x144E15FD0, 0x144E175B0, "ByLose -> 0x144e175b0"),
    ("win_calls_onresult", 0x144E164B1, 0x144E175B0, "ByWin -> 0x144e175b0"),
    ("onresult_resumed_restore", 0x144E176C1, 0x144E357C0, "resumed path -> restore helper"),
    ("bp_finish_calls_finish", 0x144D228D2, 0x144E2E4E0, "Blueprint finish thunk -> 0x144e2e4e0"),
    ("resume_calls_start", 0x144E1E302, 0x144E200F0, "ResumeFromSave -> Start"),
    ("bp_start_calls_start", 0x144D2A60A, 0x144E200F0, "Blueprint Start thunk -> Start"),
    ("c09_parse_deterministic", 0x144468760, 0x1412D38C0, "flag parser call 1"),
    ("c09_parse_usefixed", 0x14446877B, 0x1412D38C0, "flag parser call 2"),
    ("c09_parse_fixedseed", 0x14446883E, 0x1412D38C0, "flag parser call 3"),
    ("c09_global_store", 0x144468880, 0x1411A40C0, "store global 0x14880857c"),
]

# (id, insn_va, expected_target_va, note)
RIP_TARGET_CHECKS = [
    ("c09_global_store_target", 0x1411A40C0, 0x14880857C, "mov dword [rip+disp32], ecx target = 0x14880857c (float stream seed)"),
]

# (id, call_va, expected_slot_va, expected_symbol, note)
IMPORT_CHECKS = [
    ("build_rand_import", 0x144E2A418, 0x1468F2E28, "api-ms-win-crt-utility-l1-1-0.dll!rand", "BuildSearchAssignments rand() IAT slot"),
    ("c09_srand_import", 0x144468878, 0x1468F2E40, "api-ms-win-crt-utility-l1-1-0.dll!srand", "fixed/QPC srand IAT slot"),
    ("c09_qpc1_import", 0x144468851, 0x1468F1B40, "KERNEL32.dll!QueryPerformanceCounter", "first QPC read"),
    ("c09_qpc2_import", 0x14446885E, 0x1468F1B40, "KERNEL32.dll!QueryPerformanceCounter", "second QPC read"),
]

# (id, va, expected_text, note)
STRING_CHECKS = [
    ("c09_string_deterministic", 0x147553C50, "Deterministic", "wide command-line flag Deterministic"),
    ("c09_string_usefixedtimestep", 0x147553C70, "UseFixedTimeStep", "wide command-line flag UseFixedTimeStep"),
    ("c09_string_fixedseed", 0x147553C98, "FixedSeed", "wide command-line flag FixedSeed"),
]

# (id, target_va, register, expected_zero, note)
MUST_ZERO_CHECKS = [
    ("c09_r15_zero_at_fixed_branch", 0x144468870, "r15d", True, "mov ebx, r15d after fixed branch"),
    ("c09_r15_zero_at_mov_edi", 0x144468873, "r15d", True, "mov edi, r15d after fixed branch"),
    ("c09_r15_zero_at_srand", 0x144468878, "r15d", True, "srand arg ecx = ebx = r15d"),
]

CFG_START = 0x1444679B0
CFG_END = 0x14446B000


class PEImage:
    """Minimal PE32+ reader (sections + import thunks) with no pefile dependency."""

    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE (missing MZ)")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = pe_off + 4
        nsec = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ optional header, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        if self.image_base != IMAGE_BASE:
            raise ValueError(f"unexpected image base {self.image_base:#x}")
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            base = sec_off + i * 40
            name = raw[base : base + 8].rstrip(b"\0").decode("ascii", errors="replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", raw, base + 8)
            self.sections.append((name, vaddr, vsize, rptr, rsize))
        self.imports = self._parse_imports(raw, opt)

    def rva_to_off(self, rva: int) -> int | None:
        for _name, vaddr, vsize, rptr, rsize in self.sections:
            span = max(vsize, rsize)
            if vaddr <= rva < vaddr + span:
                off = rva - vaddr
                if off < rsize:
                    return rptr + off
                return None
        return None

    def read_va(self, va: int, size: int) -> bytes:
        rva = va - self.image_base
        for _name, vaddr, vsize, rptr, rsize in self.sections:
            span = max(vsize, rsize)
            if vaddr <= rva < vaddr + span:
                off = rva - vaddr
                if off + size <= rsize:
                    return self.raw[rptr + off : rptr + off + size]
                if off + size <= span:
                    tail = self.raw[rptr + off : rptr + max(0, rsize - off)]
                    return tail + b"\0" * (size - len(tail))
        raise ValueError(f"VA {va:#x} (+{size}) outside mapped sections")

    def _read_cstr(self, rva: int) -> str:
        off = self.rva_to_off(rva)
        if off is None:
            return ""
        end = self.raw.find(b"\0", off)
        if end < 0:
            end = len(self.raw)
        return self.raw[off:end].decode("latin1", errors="replace")

    def _parse_imports(self, raw: bytes, opt: int) -> dict[int, str]:
        imports: dict[int, str] = {}
        try:
            imp_rva, _imp_size = struct.unpack_from("<II", raw, opt + 112 + 8)
        except struct.error:
            return imports
        off = self.rva_to_off(imp_rva)
        if off is None:
            return imports
        while True:
            desc = raw[off : off + 20]
            if len(desc) < 20:
                break
            orig_thunk, stamp, fwd, name_rva, first_thunk = struct.unpack("<IIIII", desc)
            if orig_thunk == 0 and stamp == 0 and fwd == 0 and name_rva == 0 and first_thunk == 0:
                break
            dll = self._read_cstr(name_rva)
            thunk_rva = orig_thunk or first_thunk
            idx = 0
            while True:
                toff = self.rva_to_off(thunk_rva + idx * 8)
                if toff is None or toff + 8 > len(raw):
                    break
                val = struct.unpack_from("<Q", raw, toff)[0]
                if val == 0:
                    break
                if val & (1 << 63):
                    sym = f"ordinal_{val & 0xFFFF}"
                else:
                    name_off = self.rva_to_off(val)
                    if name_off is None:
                        sym = "?"
                    else:
                        end = raw.find(b"\0", name_off + 2)
                        sym = raw[name_off + 2 : end].decode("latin1", errors="replace") if end >= 0 else "?"
                imports[self.image_base + first_thunk + idx * 8] = f"{dll}!{sym}"
                idx += 1
            off += 20
        return imports


def _writes_r15(ins) -> str | None:
    ops = [o.strip() for o in ins.op_str.split(",")] if ins.op_str else []
    if not ops:
        return None
    dst = ops[0]
    if dst not in ("r15", "r15d", "r15b"):
        return None
    if ins.mnemonic == "xor" and len(ops) == 2 and ops[1] == dst:
        return "zero"
    if ins.mnemonic == "mov" and len(ops) == 2 and ops[1] in ("0", "0x0"):
        return "zero"
    return "set"


def analyze_r15_must_zero(pe: PEImage) -> dict:
    """CFG must-zero dataflow for r15d over the reachable body of 0x1444679b0."""
    try:
        import capstone  # type: ignore
    except ImportError as exc:  # pragma: no cover - environment-dependent
        raise RuntimeError("capstone is required for the CFG must-zero check") from exc

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    data = pe.read_va(CFG_START, CFG_END - CFG_START)
    insns = {}
    succ = {}
    work = [CFG_START]
    while work:
        a = work.pop()
        while CFG_START <= a < CFG_END and a not in insns:
            chunk = data[a - CFG_START : a - CFG_START + 16]
            got = list(md.disasm(chunk, a, count=1))
            if not got:
                break
            ins = got[0]
            insns[a] = ins
            mn = ins.mnemonic
            nxt = a + ins.size
            if mn.startswith("ret"):
                nxts: list[int] = []
            elif mn == "jmp":
                nxts = []
                if ins.op_str.startswith("0x"):
                    try:
                        nxts = [int(ins.op_str, 16)]
                    except ValueError:
                        nxts = []
            elif mn.startswith("j") or mn in ("loop", "loope", "loopne"):
                try:
                    target = int(ins.op_str.split(",")[0], 16)
                    nxts = [target, nxt]
                except ValueError:
                    nxts = [nxt]
            else:
                nxts = [nxt]
            succ[a] = nxts
            for target in nxts[1:]:
                if CFG_START <= target < CFG_END and target not in insns:
                    work.append(target)
            if not nxts:
                break
            first = nxts[0]
            if first < CFG_START or first >= CFG_END:
                break
            a = first

    nodes = set(insns)
    preds: dict[int, list[int]] = {n: [] for n in nodes}
    for a, outs in succ.items():
        for b in outs:
            if b in preds:
                preds[b].append(a)

    in_zero = {n: True for n in nodes}
    in_zero[CFG_START] = False
    for _ in range(200):
        outs_zero = {}
        for n in nodes:
            eff = _writes_r15(insns[n])
            outs_zero[n] = True if eff == "zero" else (False if eff == "set" else in_zero[n])
        new_zero = {}
        for n in nodes:
            if n == CFG_START:
                new_zero[n] = False
            else:
                ps = preds[n]
                new_zero[n] = all(outs_zero[p] for p in ps) if ps else False
        if new_zero == in_zero:
            break
        in_zero = new_zero

    writes = []
    for a in sorted(nodes):
        eff = _writes_r15(insns[a])
        if eff:
            writes.append(
                {
                    "va": hex(a),
                    "mnemonic": insns[a].mnemonic,
                    "op_str": insns[a].op_str,
                    "effect": eff,
                }
            )
    return {
        "function_start": hex(CFG_START),
        "scan_end": hex(CFG_END),
        "reachable_instructions": len(nodes),
        "max_reachable_va": hex(max(nodes)),
        "r15_writes": writes,
        "in_r15_zero": {hex(n): bool(in_zero[n]) for n in sorted(nodes)},
    }


def build_report(pe: PEImage, raw: bytes, disasm: bool = False) -> dict:
    checks = []

    exe_sha = hashlib.sha256(raw).hexdigest()
    exe_ok = len(raw) == EXE_SIZE and exe_sha == EXE_SHA256
    checks.append(
        {
            "id": "exe_identity",
            "kind": "exe",
            "va": "0x0",
            "expected": f"{EXE_SIZE}:{EXE_SHA256}",
            "actual": f"{len(raw)}:{exe_sha}",
            "ok": exe_ok,
            "note": "original shipping exe size + sha256",
        }
    )

    for cid, va, expected_hex, note in BYTE_CHECKS:
        actual = pe.read_va(va, len(expected_hex) // 2).hex()
        checks.append(
            {
                "id": cid,
                "kind": "bytes",
                "va": hex(va),
                "expected": expected_hex,
                "actual": actual,
                "ok": actual == expected_hex,
                "note": note,
            }
        )

    for cid, call_va, target_va, note in REL32_CHECKS:
        raw5 = pe.read_va(call_va, 5)
        opcode = raw5[0]
        disp = struct.unpack_from("<i", raw5, 1)[0]
        actual_target = call_va + 5 + disp
        ok = opcode == 0xE8 and actual_target == target_va
        checks.append(
            {
                "id": cid,
                "kind": "rel32",
                "va": hex(call_va),
                "expected": hex(target_va),
                "actual": hex(actual_target),
                "expected_opcode": "e8",
                "actual_opcode": f"{opcode:02x}",
                "ok": ok,
                "note": note,
            }
        )

    for cid, insn_va, expected_target, note in RIP_TARGET_CHECKS:
        raw_insn = pe.read_va(insn_va, 6)
        disp32 = struct.unpack_from("<i", raw_insn, 2)[0]
        actual_target = insn_va + 6 + disp32
        ok = raw_insn[:2] == bytes((0x89, 0x0D)) and actual_target == expected_target
        checks.append(
            {
                "id": cid,
                "kind": "rip_target",
                "va": hex(insn_va),
                "expected": hex(expected_target),
                "actual": hex(actual_target),
                "ok": ok,
                "note": note,
            }
        )

    for cid, call_va, slot_va, symbol, note in IMPORT_CHECKS:
        raw6 = pe.read_va(call_va, 6)
        is_ff15 = raw6[:2] == b"\xff\x15"
        disp = struct.unpack_from("<i", raw6, 2)[0]
        actual_slot = call_va + 6 + disp
        actual_symbol = pe.imports.get(actual_slot, "")
        ok = is_ff15 and actual_slot == slot_va and actual_symbol == symbol
        checks.append(
            {
                "id": cid,
                "kind": "import",
                "va": hex(call_va),
                "expected_slot": hex(slot_va),
                "actual_slot": hex(actual_slot),
                "expected": symbol,
                "actual": actual_symbol,
                "ok": ok,
                "note": note,
            }
        )

    for cid, va, expected_text, note in STRING_CHECKS:
        raw_txt = pe.read_va(va, len(expected_text) * 2)
        actual = raw_txt.decode("utf-16le", errors="replace").split("\0")[0]
        checks.append(
            {
                "id": cid,
                "kind": "string",
                "va": hex(va),
                "expected": expected_text,
                "actual": actual,
                "ok": actual == expected_text,
                "note": note,
            }
        )

    cfg = analyze_r15_must_zero(pe)
    for cid, va, reg, expected_zero, note in MUST_ZERO_CHECKS:
        actual_zero = cfg["in_r15_zero"].get(hex(va))
        checks.append(
            {
                "id": cid,
                "kind": "must_zero",
                "va": hex(va),
                "register": reg,
                "expected": expected_zero,
                "actual": actual_zero,
                "ok": actual_zero is expected_zero,
                "note": note,
            }
        )

    # Keep the committed evidence compact: the full per-instruction must-zero map
    # is hashed (sha256 over "va=0/1" sorted lines) and only the probed targets
    # plus the reachable r15 writes are stored verbatim.
    zero_lines = [f"{n}={'1' if cfg['in_r15_zero'][n] else '0'}" for n in sorted(cfg["in_r15_zero"])]
    cfg_evidence = {
        "function_start": cfg["function_start"],
        "scan_end": cfg["scan_end"],
        "reachable_instructions": cfg["reachable_instructions"],
        "max_reachable_va": cfg["max_reachable_va"],
        "r15_writes": cfg["r15_writes"],
        "must_zero_at_targets": {hex(va): cfg["in_r15_zero"].get(hex(va)) for _cid, va, _r, _e, _n in MUST_ZERO_CHECKS},
        "zero_nodes": sum(1 for n in cfg["in_r15_zero"] if cfg["in_r15_zero"][n]),
        "total_nodes": len(cfg["in_r15_zero"]),
        "in_r15_zero_sha256": hashlib.sha256(("\n".join(zero_lines) + "\n").encode("ascii")).hexdigest(),
    }

    failed = [c["id"] for c in checks if not c["ok"]]
    passed = len(checks) - len(failed)
    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {
            "size": len(raw),
            "sha256": exe_sha,
            "image_base": hex(pe.image_base),
            "label": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        },
        "checks": checks,
        "chains": {
            "param3_provenance": {
                "result": "DrawSearchAssignments param3 (r8b) equals bIsWon for fresh-result assignment builds: Win -> 1, Lose -> 0.",
                "steps": [
                    "ByWin 0x144e16190 sets dl=1 at 0x144e164ac and calls 0x144e175b0 at 0x144e164b1.",
                    "ByLose 0x144e15ce0 sets edx=0 (xor edx, edx) at 0x144e15fcb and calls 0x144e175b0 at 0x144e15fd0.",
                    "0x144e175b0 saves dl as bIsWon in esi at 0x144e175ca; when sm+0x1f0 == 0 at 0x144e17695 it reloads edx=esi at 0x144e176c8 and calls 0x144e2e4e0 at 0x144e176cf.",
                    "0x144e2e4e0 stores dl at [rsp+0xa8] via [rax+0x10] at 0x144e2e4e3, reloads edi at 0x144e2e6d8, sets r8b=dil at 0x144e2e756 and calls BuildSearchAssignments 0x144e2a3f0 at 0x144e2e762.",
                    "BuildSearchAssignments 0x144e2a3f0 saves r8b to bl at 0x144e2a405, calls CRT rand() through IAT 0x1468f2e28 at 0x144e2a418, writes the same eax to [rsp+0x90] and [rsp+0x94] (seed_pair {r,r}) at 0x144e2a42d/0x144e2a437, sets r8d=bl at 0x144e2a426 and calls DrawSearchAssignments 0x144e2c080 at 0x144e2a43e.",
                    "Blueprint finish thunk 0x144d22860 sets dl=(popped bool != 0) at 0x144d228cf and calls 0x144e2e4e0 at 0x144d228d2; Start 0x144e200f0 is called by ResumeFromSave with r8d=0 (0x144e1e2e8/0x144e1e302) and by Blueprint thunk 0x144d2a550 with r8b=(popped bool arg2) (0x144d2a606/0x144d2a60a).",
                    "When sm+0x1f0 != 0 (resumed search) 0x144e175b0 takes the alternate branch calling 0x144e357c0(save+0x280) at 0x144e176c1 and does not rebuild assignments.",
                ],
            },
            "c09_fixed_seed": {
                "result": "C09 fixed branch passes r15d=0 to srand and the global store: srand(0) + dword [0x14880857c]=0; default branch seeds from low32(QPC1) and stores low32(QPC2).",
                "steps": [
                    "Wide flag parser 0x1412d38c0 (checks '-'/'/' prefixes) is called with UTF-16 flags 'Deterministic' (0x147553c50), 'UseFixedTimeStep' (0x147553c70) and 'FixedSeed' (0x147553c98) at 0x144468760/0x14446877b/0x14446883e.",
                    "Fixed branch 0x144468869 is entered when the Deterministic parse result is true (0x144468821 jne), or FixedSeed parse returns true (0x144468843/0x144468845 jne). The intermediate cmp byte [0x1488140b9], dil at 0x144468826 is dead: 0x1488140b9 is stored 0 at 0x14446874a and dil is 0 when reached. The branch sets byte [0x1488140b8]=1 at 0x144468869.",
                    "Fixed branch 0x144468870 mov ebx, r15d; 0x144468873 mov edi, r15d; 0x144468876 mov ecx, ebx; 0x144468878 call srand (IAT 0x1468f2e40); 0x14446887e mov ecx, edi; 0x144468880 call 0x1411a40c0 (mov dword [0x14880857c], ecx; ret at 0x1411a40c0).",
                    "Must-zero CFG dataflow over the reachable body of 0x1444679b0 (0x1444679b0..0x14446b000, 2684 reachable instructions) proves r15d == 0 at 0x144468760, 0x144468821, 0x144468869, 0x144468870, 0x144468873 and 0x144468878 on every path from entry; the reachable r15 writes before the fixed branch are 0x144467df4 movzx r15d,al, 0x144467dfc xor r15b,r14b, 0x14446813f xor r15d,r15d, 0x144468642/0x144468645 loop updates and 0x14446869a xor r15d,r15d (later writes after 0x144468e72 are post-srand).",
                    "Default branch reads QueryPerformanceCounter twice (IAT 0x1468f1b40 at 0x144468851 and 0x14446885e): low32 QPC1 -> ebx -> srand arg; low32 QPC2 -> edi -> 0x1411a40c0 global store; 0x144468867 jmp 0x144468876 skips the fixed branch.",
                ],
            },
        },
        "cfg": cfg_evidence,
        "result": {"pass": not failed, "checks_total": len(checks), "checks_passed": passed, "failed": failed},
    }
    if disasm:
        try:
            import capstone  # type: ignore

            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            doc["disasm"] = {}
            for cid, va, expected_hex, _note in BYTE_CHECKS:
                raw_b = pe.read_va(va, len(expected_hex) // 2)
                doc["disasm"][cid] = [
                    f"{i.address:#x}: {i.mnemonic} {i.op_str}".strip()
                    for i in md.disasm(raw_b, va)
                ]
        except ImportError:
            doc["disasm"] = {}
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--emit", metavar="PATH", help="write deterministic probe JSON")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH", help="compare generated JSON with saved file")
    ap.add_argument("--quiet", action="store_true", help="suppress success summary")
    ap.add_argument("--disasm", action="store_true", help="include optional capstone disassembly info")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    path = Path(args.exe)
    if not path.is_file():
        print(f"[MISSING] original exe not found: {path}", file=sys.stderr)
        return 2
    raw = path.read_bytes()
    pe = PEImage(raw)
    doc = build_report(pe, raw, disasm=args.disasm)
    text = dumps(doc)
    if args.emit:
        Path(args.emit).parent.mkdir(parents=True, exist_ok=True)
        Path(args.emit).write_text(text, encoding="utf-8", newline="\n")
    if args.expect_json:
        saved = Path(args.expect_json).read_text(encoding="utf-8")
        if saved != text:
            print(f"[FAIL] generated probe JSON differs from {args.expect_json}", file=sys.stderr)
            return 1
        print(f"[PASS] generated probe JSON matches {args.expect_json}")
    if args.json:
        print(text, end="")
    elif not args.quiet or doc["result"]["failed"]:
        r = doc["result"]
        print(f"exe size={doc['exe']['size']} sha256={doc['exe']['sha256']} image_base={doc['exe']['image_base']}")
        print(f"checks {r['checks_passed']}/{r['checks_total']} passed; failed={len(r['failed'])}")
        for cid in r["failed"][:20]:
            print(f"  FAIL {cid}")
    if args.check and not doc["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
