#!/usr/bin/env python3
"""Independent original-exe probe for fix04 (P02C-01..09 recovered VM).

Task fix04 (helper agent-39). This script re-derives every P02C claim directly
from the original shipping executable with pefile + Capstone, without importing
the owner's verifier or any port source. It records:

  * exact pdata-backed function ranges (contiguous RUNTIME_FUNCTION chunks),
  * instruction-level markers at cited VAs (guards, orderings, strict compares),
  * float32 constants and IAT targets (rand / _finite) read from the image,
  * the CBS_Settings MaxNestedScriptDepth cooked value (engine.json, sourced
    from the original DefaultGame.ini extracted out of global.ucas), and
  * the 0x14448e030 misalignment finding (a non-function start that earlier
    comments mis-cited as CBSCallFunction execute).

Usage:
  python tools/gameplay/probe_fix04_agent39.py \
      [--exe PATH] [--engine-json PATH] [--classes-json PATH] [--out JSON]

Exit code 0 iff every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone
import pefile

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")

RAND_IAT_VA = 0x1468F2E28
FINITE_IAT_VA = 0x1468F2910
F32_ONE_VA = 0x146926338
F32_RAND_SCALE_VA = 0x146952CB4


def norm(text: str) -> str:
    return " ".join(text.split())


class Image:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        self.size = len(self.data)
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        # pdata -> sorted (begin, end) RUNTIME_FUNCTION rows.
        ed = self.pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
        raw = self.pe.get_data(ed.VirtualAddress, ed.Size)
        rows = []
        for off in range(0, len(raw) - 11, 12):
            begin, end, _unwind = struct.unpack_from("<III", raw, off)
            if begin:
                rows.append((begin + self.base, end + self.base))
        rows.sort()
        self.rows = rows
        self.by_start = {b: e for b, e in rows}
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True
        # Import names keyed by IAT slot VA.
        self.iat_names = {}
        try:
            self.pe.parse_data_directories(
                directories=[pefile.DIRECTORY_ENTRY[
                    "IMAGE_DIRECTORY_ENTRY_IMPORT"]])
            for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
                dll = entry.dll.decode("ascii", "replace")
                for imp in entry.imports:
                    name = (imp.name.decode("ascii", "replace")
                            if imp.name else f"ord{imp.ordinal}")
                    self.iat_names[imp.address] = f"{dll}!{name}"
        except Exception:
            pass

    def read(self, va: int, count: int) -> bytes:
        off = self.pe.get_offset_from_rva(va - self.base)
        return self.data[off:off + count]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def f32(self, va: int) -> float:
        return struct.unpack("<f", self.read(va, 4))[0]

    def f32_bits(self, va: int) -> str:
        return self.read(va, 4).hex()

    def cstr(self, va: int, limit: int = 96) -> str:
        raw = self.read(va, limit)
        return raw.split(b"\x00", 1)[0].decode("ascii", "replace")

    def wstr(self, va: int, limit: int = 160) -> str:
        raw = self.read(va, limit * 2)
        out = []
        for off in range(0, len(raw) - 1, 2):
            code = raw[off] | (raw[off + 1] << 8)
            if code == 0:
                break
            out.append(chr(code))
        return "".join(out)

    def function_end(self, start: int) -> int:
        """End of the contiguous RUNTIME_FUNCTION chunk chain starting at va."""
        if start not in self.by_start:
            raise KeyError(f"0x{start:x} is not a pdata function start")
        end = self.by_start[start]
        for _ in range(32):
            nxt = self.by_start.get(end)
            if nxt is None:
                break
            end = nxt
        return end

    def is_function_start(self, va: int) -> bool:
        return va in self.by_start

    def disasm(self, start: int, end: int | None = None):
        if end is None:
            end = self.function_end(start)
        return list(self.md.disasm(self.read(start, end - start), start))

    @staticmethod
    def rip_target(insn) -> int | None:
        for op in insn.operands:
            if (op.type == capstone.x86.X86_OP_MEM
                    and op.mem.base == capstone.x86.X86_REG_RIP):
                return insn.address + insn.size + op.mem.disp
        return None

    @staticmethod
    def at(insns, addr):
        for insn in insns:
            if insn.address == addr:
                return insn
        return None

    @staticmethod
    def is_insn(insn, mnemonic, op_str=None) -> bool:
        if insn is None or insn.mnemonic != mnemonic:
            return False
        if op_str is None:
            return True
        return norm(insn.op_str) == norm(op_str)

    def mark(self, insns, addr, mnemonic, op_str=None) -> bool:
        return self.is_insn(self.at(insns, addr), mnemonic, op_str)


def check_cond_array(img: Image):
    start = 0x1444AFBB0
    end = img.function_end(start)
    ins = img.disasm(start, end)
    slot_calls = [i.address for i in ins
                  if i.mnemonic == "call"
                  and norm(i.op_str).startswith("qword ptr [")
                  and norm(i.op_str).endswith(" + 0x2a0]")]
    jl = [i for i in ins if i.mnemonic == "jl"]
    back = [i for i in jl if norm(i.op_str) == "0x1444afc00"]
    loop_start = 0x1444AFC00
    loop_end = back[-1].address if back else None
    loop_branches = []
    if loop_end is not None:
        loop_branches = [
            f"0x{i.address:x}:{i.mnemonic} {norm(i.op_str)}"
            for i in ins
            if loop_start <= i.address <= loop_end and i.mnemonic.startswith("j")]
    cmovb = [i for i in ins if i.mnemonic == "cmovb"]
    empty_zero = img.mark(ins, 0x1444AFBBF, "xor", "al, al")
    count_cmp = img.mark(ins, 0x1444AFBB6, "cmp",
                         "dword ptr [rcx + 0x58], 0")
    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "slot84_calls": [f"0x{a:x}" for a in slot_calls],
        "slot84_call_count": len(slot_calls),
        "loop_backedge_jl": [f"0x{i.address:x}->{i.op_str}" for i in back],
        "loop_branches": loop_branches,
        "cmovb": [f"0x{i.address:x}:{i.mnemonic} {norm(i.op_str)}"
                  for i in cmovb],
        "empty_count_cmp": count_cmp,
        "empty_returns_zero": empty_zero,
        "evaluates_all_entries": (len(slot_calls) == 2
                                  and len(back) == 1
                                  and len(loop_branches) == 1
                                  and len(cmovb) == 1),
    }
    ok = (details["evaluates_all_entries"] and count_cmp and empty_zero
          and len(slot_calls) == 2)
    return ok, details


def check_switch_case_match(img: Image):
    start = 0x14448E290
    end = img.function_end(start)
    ins = img.disasm(start, end)
    by = {i.address: i for i in ins}
    init_out = img.mark(ins, 0x14448E2AA, "mov", "byte ptr [r8], 1")
    gen_capture = img.mark(ins, 0x14448E2BB, "mov",
                           "ebp, dword ptr [rdx + 0x114]")
    cond_wrap = img.mark(ins, 0x14448E2DB, "call", "0x144486ff0")
    guard_cmp = img.mark(ins, 0x14448E2E6, "cmp",
                         "dword ptr [rdi + 0x114], ebp")
    guard_jne = img.mark(ins, 0x14448E2EC, "jne", "0x14448e32f")
    state4 = img.mark(ins, 0x14448E2F8, "je", "0x14448e32f")
    state3 = img.mark(ins, 0x14448E2FD, "je", "0x14448e32f")
    abort_xor = img.mark(ins, 0x14448E32F, "xor", "al, al")
    clear_out = img.mark(ins, 0x14448E329, "mov",
                         "byte ptr [r14], 0")
    clear_jmp = img.mark(ins, 0x14448E32D, "jmp", "0x14448e30c")
    false_test = img.mark(ins, 0x14448E301, "je", "0x14448e329")
    empty_je = img.mark(ins, 0x14448E2C8, "je", "0x14448e30c")
    ret_one = img.mark(ins, 0x14448E30C, "mov", "al, 1")
    gen_check_count = sum(
        1 for i in ins if i.mnemonic == "cmp"
        and norm(i.op_str) == "dword ptr [rdi + 0x114], ebp")
    abort_jumps = [i.address for i in ins
                   if i.mnemonic in ("je", "jne")
                   and norm(i.op_str) == "0x14448e32f"]
    order = [0x14448E2AA, 0x14448E2C8, 0x14448E2DB, 0x14448E2E6,
             0x14448E32F]
    order_ok = all(a < b for a, b in zip(order, order[1:]))
    no_out_write_in_abort = not any(
        i.mnemonic == "mov" and "[r14]" in i.op_str
        for i in ins if i.address >= 0x14448E32F)
    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "out_initialized_to_1": init_out,
        "generation_captured_before_loop": gen_capture,
        "cond_wrap_before_guard": cond_wrap and order_ok,
        "single_guard_gen_cmp_count": gen_check_count,
        "guard_jumps_to_abort": [f"0x{a:x}" for a in abort_jumps],
        "guard_state_4_3": state4 and state3,
        "abort_returns_al0_out_untouched": (
            abort_xor and no_out_write_in_abort),
        "false_clears_out": false_test and clear_out and clear_jmp,
        "empty_returns_1_out_1": empty_je and ret_one,
        "empty_je": empty_je,
        "ret1": ret_one,
    }
    ok = all([
        init_out, gen_capture, cond_wrap, guard_cmp, guard_jne,
        state4, state3, abort_xor, clear_out, clear_jmp, false_test,
        empty_je, ret_one, gen_check_count == 1,
        len(abort_jumps) == 3, order_ok, no_out_write_in_abort,
    ])
    return ok, details


def check_if(img: Image):
    start = 0x14448E340
    end = img.function_end(start)
    ins = img.disasm(start, end)
    markers = {
        "empty_list_je_then_path": img.mark(
            ins, 0x14448E396, "je", "0x14448e3db"),
        "cond_wrap_call": img.mark(ins, 0x14448E3A3, "call", "0x144486ff0"),
        "guard_gen_cmp": img.mark(
            ins, 0x14448E3B0, "cmp", "dword ptr [rdi + 0x114], ebp"),
        "guard_state_4": img.mark(ins, 0x14448E3BF, "cmp", "cl, 4"),
        "guard_state_3": img.mark(ins, 0x14448E3C4, "cmp", "cl, 3"),
        "false_early_exit_xor_r15b": img.mark(
            ins, 0x14448E3D8, "xor", "r15b, r15b"),
        "frame_push_call": img.mark(ins, 0x14448E409, "call", "0x144486e60"),
    }
    then_ins = img.at(ins, 0x14448E3E6)
    else_ins = img.at(ins, 0x14448E3F7)
    then_target = img.rip_target(then_ins) if then_ins else None
    else_target = img.rip_target(else_ins) if else_ins else None
    details = dict(markers)
    details.update({
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "then_fname_va": f"0x{then_target:x}" if then_target else None,
        "then_fname": img.cstr(then_target) if then_target else None,
        "else_fname_va": f"0x{else_target:x}" if else_target else None,
        "else_fname": img.cstr(else_target) if else_target else None,
        "empty_goes_to_then": (then_target == 0x14755C360
                               and else_target == 0x14755C370),
    })
    ok = all(markers.values()) and details["empty_goes_to_then"]
    return ok, details


def check_switch(img: Image):
    start = 0x14448F070
    end = img.function_end(start)
    ins = img.disasm(start, end)
    markers = {
        "ctx_null_returns_0": img.mark(ins, 0x14448F094, "je", "0x14448f0e9"),
        "empty_returns_0": img.mark(ins, 0x14448F0AB, "je", "0x14448f0e9"),
        "match_call_case_match": img.mark(
            ins, 0x14448F0CC, "call", "0x14448e290"),
        "case_match_al0_returns_1": img.mark(
            ins, 0x14448F0D3, "je", "0x14448f1a0"),
        "out_flag_tested": img.mark(
            ins, 0x14448F0D9, "cmp", "byte ptr [rsp + 0x50], 0"),
        "matched_jumps_to_select": img.mark(
            ins, 0x14448F0DE, "jne", "0x14448f0fe"),
        "no_match_xor_al": img.mark(ins, 0x14448F0E9, "xor", "al, al"),
        "selected_case_fname": False,
        "frame_push_call": img.mark(ins, 0x14448F19B, "call", "0x144486e60"),
        "ret1_without_push": img.mark(ins, 0x14448F1A0, "mov", "al, 1"),
    }
    fname_ins = img.at(ins, 0x14448F17F)
    fname_target = img.rip_target(fname_ins) if fname_ins else None
    markers["selected_case_fname"] = (fname_target == 0x147560508)
    details = dict(markers)
    details.update({
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "selected_case_fname_va": (f"0x{fname_target:x}"
                                   if fname_target else None),
        "selected_case_fname": (img.cstr(fname_target)
                                if fname_target else None),
    })
    ok = all(markers.values())
    return ok, details


def check_wait(img: Image):
    start = 0x14448F1F0
    end = img.function_end(start)
    raw = img.read(start, end - start)
    expected_hex = "4883ec28f30f108980000000e80f75ffffb0014883c428c3"
    ins = img.disasm(start, end)
    exec_markers = {
        "exact_24_bytes": raw.hex() == expected_hex,
        "movss_seconds_0x80": img.mark(
            ins, 0x14448F1F4, "movss", "xmm1, dword ptr [rcx + 0x80]"),
        "calls_wait_helper": img.mark(
            ins, 0x14448F1FC, "call", "0x144486710"),
        "returns_al1": img.mark(ins, 0x14448F201, "mov", "al, 1"),
    }
    h_start = 0x144486710
    h_end = img.function_end(h_start)
    h_ins = img.disasm(h_start, h_end)
    callback_lea = img.at(h_ins, 0x1444867A5)
    callback_target = img.rip_target(callback_lea) if callback_lea else None
    vtable_lea = img.at(h_ins, 0x144486847)
    vtable_target = img.rip_target(vtable_lea) if vtable_lea else None
    ctor_cb_lea = img.at(h_ins, 0x144486890)
    ctor_cb_target = img.rip_target(ctor_cb_lea) if ctor_cb_lea else None
    helper_markers = {
        "cmd_init_call_0x4d0": img.mark(
            h_ins, 0x14448672A, "call", "0x144486310"),
        "wait_flag_cmd_4d": img.mark(
            h_ins, 0x144486733, "mov", "byte ptr [rbx + 0x4d], 1"),
        "abort_ctx_135_check": img.mark(
            h_ins, 0x144486744, "cmp", "byte ptr [rax + 0x135], 0"),
        "abort_forces_delay_zero": img.mark(
            h_ins, 0x14448674D, "xorps", "xmm6, xmm6"),
        "timer_manager_vtable_170": img.mark(
            h_ins, 0x14448675E, "call", "qword ptr [rax + 0x170]"),
        "timer_callback_0x144486980": callback_target == 0x144486980,
        "timer_manager_timer_call": img.mark(
            h_ins, 0x1444867EA, "call", "0x144485d00"),
        "timer_manager_zero_call": img.mark(
            h_ins, 0x1444867BC, "call", "0x144485fc0"),
        "fallback_alloc_size_0x28": img.mark(
            h_ins, 0x144486811, "mov", "ecx, 0x28"),
        "fallback_alloc_call_0x141166460": img.mark(
            h_ins, 0x144486827, "call", "0x141166460"),
        "fallback_vtable_0x14756c0a8": vtable_target == 0x14756C0A8,
        "fallback_callback_0x144486cf0": ctor_cb_target == 0x144486CF0,
        "fallback_schedule_0x141161720": img.mark(
            h_ins, 0x1444868AB, "call", "0x141161720"),
        "fallback_handle_cmd_58": img.mark(
            h_ins, 0x1444868B8, "lea", "r8, [rbx + 0x58]"),
    }
    details = {
        "execute": {
            "function": f"0x{start:x}-0x{end:x}",
            "size_bytes": end - start,
            "bytes_hex": raw.hex(),
            **exec_markers,
        },
        "wait_helper": {
            "function": f"0x{h_start:x}-0x{h_end:x}",
            "size_bytes": h_end - h_start,
            "timer_callback_va": (f"0x{callback_target:x}"
                                  if callback_target else None),
            "fallback_vtable_va": (f"0x{vtable_target:x}"
                                   if vtable_target else None),
            "fallback_callback_va": (f"0x{ctor_cb_target:x}"
                                     if ctor_cb_target else None),
            **helper_markers,
        },
    }
    vector = struct.unpack(
        "<f", struct.pack("<I", 0x38000100))[0]
    details["float32_evidence"] = {
        "rand_scale_bits": "0x38000100",
        "rand_scale_value": vector,
        "roll_at_32767_float32": struct.unpack(
            "<f", struct.pack("<f", 32767.0 * vector))[0],
    }
    ok = all(exec_markers.values()) and all(helper_markers.values())
    return ok, details


def check_jump(img: Image):
    start = 0x14448AA80
    end = img.function_end(start)
    ins = img.disasm(start, end)
    jr_markers = {
        "cmd_nonnull_test": img.mark(ins, 0x14448AA80, "test", "rdx, rdx"),
        "load_ctx_c8": img.mark(
            ins, 0x14448AA8F, "mov", "rax, qword ptr [rcx + 0xc8]"),
        "cmp_current_cmd": img.mark(ins, 0x14448AAA1, "cmp", "rax, rdx"),
        "cmd_eq_sets_al": img.mark(ins, 0x14448AAA4, "sete", "al"),
        "cmd_eq_test": img.mark(ins, 0x14448AAA7, "test", "al, al"),
        "cmd_eq_else_exit": img.mark(ins, 0x14448AAA9, "je", "0x14448aae8"),
        "gen_load_cmd_40": img.mark(
            ins, 0x14448AAAB, "mov", "eax, dword ptr [rdx + 0x40]"),
        "gen_cmp_ctx_114": img.mark(
            ins, 0x14448AAAE, "cmp", "dword ptr [rcx + 0x114], eax"),
        "gen_mismatch_exit": img.mark(
            ins, 0x14448AAB4, "jne", "0x14448aae8"),
        "state_byte_load": img.mark(
            ins, 0x14448AAB6, "movzx", "eax, byte ptr [rcx + 0x110]"),
        "state_3_exit": img.mark(ins, 0x14448AAB6 + 7, "cmp", "al, 3"),
        "state_3_je": img.mark(ins, 0x14448AABF, "je", "0x14448aae8"),
        "state_4_cmp": img.mark(ins, 0x14448AAC1, "cmp", "al, 4"),
        "state_4_je": img.mark(ins, 0x14448AAC3, "je", "0x14448aae8"),
        "seq_load_ctx_118": img.mark(
            ins, 0x14448AAC5, "mov", "eax, dword ptr [rcx + 0x118]"),
        "seq_cmp_cmd_44": img.mark(
            ins, 0x14448AACB, "cmp", "dword ptr [rdx + 0x44], eax"),
        "seq_mismatch_exit": img.mark(
            ins, 0x14448AACE, "jne", "0x14448aae8"),
        "store_ctx_b8": img.mark(
            ins, 0x14448AAE1, "mov", "qword ptr [rdi + 0xb8], rbx"),
    }
    # Fix state_3 cmp address from the actual instruction stream.
    cmp3 = img.at(ins, 0x14448AABD)
    jr_markers["state_3_cmp"] = img.is_insn(cmp3, "cmp", "al, 3")
    jr_markers.pop("state_3_exit", None)
    jstart = 0x14448E4D0
    jend = img.function_end(jstart)
    jins = img.disasm(jstart, jend)
    jump_exec = {
        "ctx_plus_30": img.mark(jins, 0x14448E4D9, "add", "rcx, 0x30"),
        "resolve_weak_ctx": img.mark(
            jins, 0x14448E4DD, "call", "0x141504aa0"),
        "call_jump_register": img.mark(
            jins, 0x14448E4ED, "call", "0x14448aa80"),
        "returns_false": img.mark(jins, 0x14448E4F2, "xor", "al, al"),
    }
    jh_start = 0x144488C50
    jh_end = img.function_end(jh_start)
    jh_ins = img.disasm(jh_start, jh_end)
    sub_ins = img.at(jh_ins, 0x144488E92)
    sub_target = img.rip_target(sub_ins) if sub_ins else None
    jh_markers = {
        "load_pending_ctx_b8": img.mark(
            jh_ins, 0x144488C73, "mov",
            "r15, qword ptr [rcx + 0xb8]"),
        "clear_pending_ctx_b8": img.mark(
            jh_ins, 0x144488C8D, "mov",
            "qword ptr [rcx + 0xb8], 0"),
        "gen_cmp_ctx_114": img.mark(
            jh_ins, 0x144488CA1, "cmp", "dword ptr [rcx + 0x114], edx"),
        "gen_mismatch_exit": img.mark(
            jh_ins, 0x144488CA7, "jne", "0x144489877"),
        "state_byte_load": img.mark(
            jh_ins, 0x144488CAD, "movzx", "eax, byte ptr [rcx + 0x110]"),
        "state_3_exit": img.mark(jh_ins, 0x144488CB6, "je", "0x144489877"),
        "state_4_exit": img.mark(jh_ins, 0x144488CBE, "je", "0x144489877"),
        "subcommands_fname_va": sub_target == 0x147560120,
        "subcommands_fname": (img.cstr(sub_target)
                              if sub_target else None),
    }
    misaligned_va = 0x14448E7A0
    random_start = 0x14448E6B0
    random_end = img.function_end(random_start)
    misaligned = {
        "va": f"0x{misaligned_va:x}",
        "is_function_start": img.is_function_start(misaligned_va),
        "inside_random_range": random_start <= misaligned_va < random_end,
        "random_range": f"0x{random_start:x}-0x{random_end:x}",
    }
    details = {
        "jump_register": {
            "function": f"0x{start:x}-0x{end:x}",
            "size_bytes": end - start,
            **jr_markers,
        },
        "jump_execute": {
            "function": f"0x{jstart:x}-0x{jend:x}",
            "size_bytes": jend - jstart,
            **jump_exec,
        },
        "jump_handler": {
            "function": f"0x{jh_start:x}-0x{jh_end:x}",
            "size_bytes": jh_end - jh_start,
            "subcommands_ref_insn_va": "0x144488e92",
            **jh_markers,
        },
        "misaligned_0x14448e7a0": misaligned,
    }
    ok = (all(jr_markers.values()) and all(jump_exec.values())
          and all(jh_markers.values()) and not misaligned["is_function_start"]
          and misaligned["inside_random_range"])
    return ok, details


def import_name_at(img: Image, insn) -> tuple[int | None, str | None]:
    target = img.rip_target(insn) if insn else None
    if target is None:
        return None, None
    return target, img.iat_names.get(target)


def check_random(img: Image):
    start = 0x14448E6B0
    end = img.function_end(start)
    ins = img.disasm(start, end)
    by = {i.address: i for i in ins}
    rand_call = by.get(0x14448E7E8)
    rand_va, rand_name = import_name_at(img, rand_call)
    finite_call_1 = by.get(0x14448E7D2)
    f1_va, f1_name = import_name_at(img, finite_call_1)
    finite_call_2 = by.get(0x14448E845)
    f2_va, f2_name = import_name_at(img, finite_call_2)
    mulss = by.get(0x14448E821)
    minss = by.get(0x14448E879)
    scale_va = img.rip_target(mulss) if mulss else None
    one_va = img.rip_target(minss) if minss else None
    scale_bits = img.f32_bits(scale_va) if scale_va else None
    scale = img.f32(scale_va) if scale_va else None
    one_bits = img.f32_bits(one_va) if one_va else None
    one = img.f32(one_va) if one_va else None
    fname_ins = by.get(0x14448E974)
    fname_va = img.rip_target(fname_ins) if fname_ins else None
    markers = {
        "weight_load_float32": img.mark(
            ins, 0x14448E778, "movss", "xmm6, dword ptr [rax + 0x80]"),
        "null_candidate_weight_zero": img.mark(
            ins, 0x14448E782, "movaps", "xmm6, xmm9"),
        "weight_store_float32": img.mark(
            ins, 0x14448E7C4, "movss", "dword ptr [rdx + rax*4], xmm6"),
        "rand_call_after_weight_build_before_sum": (
            img.mark(ins, 0x14448E7E8, "call",
                     "qword ptr [rip + 0x246463a]")
            and 0x14448E7E8 > 0x14448E7C4
            and 0x14448E7E8 < 0x14448E832),
        "rand_import": (rand_va == RAND_IAT_VA
                        and (rand_name or "").endswith("!rand")),
        "mask_0x7fff": img.mark(ins, 0x14448E7FC, "and", "eax, 0x7fff"),
        "cvtdq2ps": img.mark(ins, 0x14448E81D, "cvtdq2ps", "xmm10, xmm10"),
        "mulss_scale": (scale_va == F32_RAND_SCALE_VA
                        and scale_bits == "00010038"),
        "comiss_positive": img.mark(
            ins, 0x14448E839, "comiss", "xmm0, xmm9"),
        "sum_cvtps2pd": img.mark(
            ins, 0x14448E83F, "cvtps2pd", "xmm6, xmm0"),
        "finite_call_build": (f1_va == FINITE_IAT_VA
                              and (f1_name or "").endswith("!_finite")),
        "finite_call_sum": (f2_va == FINITE_IAT_VA
                            and (f2_name or "").endswith("!_finite")),
        "sum_addsd": img.mark(ins, 0x14448E84F, "addsd", "xmm8, xmm6"),
        "last_positive_tracked": img.mark(ins, 0x14448E854, "mov", "r14d, ebx"),
        "total_le_zero_fail": img.mark(
            ins, 0x14448E866, "jbe", "0x14448e99e"),
        "no_positive_fail": img.mark(
            ins, 0x14448E870, "je", "0x14448e99e"),
        "minss_1": one_va == F32_ONE_VA and one_bits == "0000803f",
        "maxss_0": img.mark(ins, 0x14448E882, "maxss", "xmm10, xmm9"),
        "clamp_cvtss2sd": img.mark(
            ins, 0x14448E887, "cvtss2sd", "xmm10, xmm10"),
        "threshold_mulsd": img.mark(
            ins, 0x14448E88C, "mulsd", "xmm10, xmm8"),
        "pick_cumulative": img.mark(ins, 0x14448E8AF, "addsd", "xmm7, xmm6"),
        "pick_strict_ja": img.mark(ins, 0x14448E8B8, "ja", "0x14448e8c7"),
        "fallback_last_positive": img.mark(
            ins, 0x14448E8C4, "mov", "ebx, r14d"),
        "selected_candidate_fname": (
            fname_va == 0x14755F980
            and img.cstr(fname_va) == "SelectedCandidate"),
        "frame_push_call": img.mark(
            ins, 0x14448E990, "call", "0x144486e60"),
        "success_bl1": img.mark(ins, 0x14448E99A, "mov", "bl, 1"),
        "fail_xor_bl": img.mark(ins, 0x14448E9A3, "xor", "bl, bl"),
    }
    roll_32767_f32 = (struct.unpack(
        "<f", struct.pack("<f", 32767.0 * scale))[0] if scale else None)
    roll_32767_double = 32767.0 * scale if scale else None
    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "rand_iat_va": f"0x{rand_va:x}" if rand_va else None,
        "rand_import_name": rand_name,
        "finite_import_name": f2_name,
        "scale_va": f"0x{scale_va:x}" if scale_va else None,
        "scale_bits": scale_bits,
        "scale_float32": scale,
        "one_va": f"0x{one_va:x}" if one_va else None,
        "one_bits": one_bits,
        "one_float32": one,
        "roll_at_32767_float32": roll_32767_f32,
        "roll_at_32767_double": roll_32767_double,
        "roll_float32_rounds_to_one": roll_32767_f32 == 1.0,
        "selected_candidate_fname_va": (f"0x{fname_va:x}"
                                        if fname_va else None),
        "selected_candidate_fname": (img.cstr(fname_va)
                                     if fname_va else None),
        "markers": markers,
    }
    ok = (all(markers.values()) and roll_32767_f32 == 1.0
          and roll_32767_double != 1.0)
    return ok, details


def check_condition_random(img: Image):
    start = 0x14448F6A0
    end = img.function_end(start)
    ins = img.disasm(start, end)
    by = {i.address: i for i in ins}
    rand_call = by.get(0x14448F6A9)
    rand_va, rand_name = import_name_at(img, rand_call)
    minss = by.get(0x14448F6B7)
    mulss = by.get(0x14448F6CF)
    one_va = img.rip_target(minss) if minss else None
    scale_va = img.rip_target(mulss) if mulss else None
    scale = img.f32(scale_va) if scale_va else None
    markers = {
        "rand_call": (rand_va == RAND_IAT_VA
                      and (rand_name or "").endswith("!rand")),
        "prob_load_0x38": img.mark(
            ins, 0x14448F6AF, "movss", "xmm1, dword ptr [rbx + 0x38]"),
        "zero_xmm0": img.mark(ins, 0x14448F6B4, "xorps", "xmm0, xmm0"),
        "minss_1": one_va == F32_ONE_VA,
        "mask_0x7fff": img.mark(ins, 0x14448F6BF, "and", "eax, 0x7fff"),
        "maxss_0": img.mark(ins, 0x14448F6C8, "maxss", "xmm1, xmm0"),
        "cvtdq2ps": img.mark(ins, 0x14448F6CC, "cvtdq2ps", "xmm2, xmm2"),
        "mulss_scale": scale_va == F32_RAND_SCALE_VA,
        "comiss_prob_roll": img.mark(
            ins, 0x14448F6D7, "comiss", "xmm1, xmm2"),
        "seta_strict": img.mark(ins, 0x14448F6DA, "seta", "al"),
    }

    def roll(r: int) -> float | None:
        if scale is None:
            return None
        v = (r & 0x7FFF) * scale
        v = min(v, 1.0)
        v = max(v, 0.0)
        return struct.unpack("<f", struct.pack("<f", v))[0]

    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "rand_iat_va": f"0x{rand_va:x}" if rand_va else None,
        "rand_import_name": rand_name,
        "one_va": f"0x{one_va:x}" if one_va else None,
        "scale_va": f"0x{scale_va:x}" if scale_va else None,
        "scale_bits": img.f32_bits(scale_va) if scale_va else None,
        "roll_32767": roll(32767),
        "roll_16384": roll(16384),
        "prob_1_0_at_32767_gt_roll": bool(1.0 > (roll(32767) or 2.0)),
        "prob_0_5_at_16384_gt_roll": bool(0.5 > (roll(16384) or 2.0)),
        "markers": markers,
    }
    ok = (all(markers.values())
          and details["roll_32767"] == 1.0
          and (details["roll_16384"] or 0.0) > 0.5
          and details["prob_1_0_at_32767_gt_roll"] is False
          and details["prob_0_5_at_16384_gt_roll"] is False)
    return ok, details


def check_run_script(img: Image):
    start = 0x14448EB60
    end = img.function_end(start)
    ins = img.disasm(start, end)
    by = {i.address: i for i in ins}
    str_at = {}
    for addr in (0x14448EC05, 0x14448ED21, 0x14448ED4F, 0x14448ED96):
        target = img.rip_target(by[addr]) if addr in by else None
        str_at[addr] = (target, img.wstr(target) if target else None)
    markers = {
        "compiled_check_call": img.mark(
            ins, 0x14448EBF1, "call", "0x144487d30"),
        "compiled_test": img.mark(ins, 0x14448EBF6, "test", "al, al"),
        "compiled_jne_continue": img.mark(
            ins, 0x14448EBF8, "jne", "0x14448ec2f"),
        "not_compiled_string": (
            str_at[0x14448EC05][0] == 0x14756C360
            and str_at[0x14448EC05][1] == "the target script is not compiled: %s"),
        "self_running_string": (
            str_at[0x14448ED21][0] == 0x14756C3B0
            and str_at[0x14448ED21][1]
            == "the target script is already running further up the call chain"),
        "origin_self_string": (
            str_at[0x14448ED4F][0] == 0x14756C430
            and str_at[0x14448ED4F][1]
            == "the target script is the one that started this run"),
        "zero_r12": img.mark(ins, 0x14448EB76, "xor", "r12d, r12d"),
        "settings_getter_call": img.mark(
            ins, 0x14448ED63, "call", "0x14447a580"),
        "cdo_lazy_init_check": img.mark(
            ins, 0x14448ED6B, "cmp", "qword ptr [rax + 0x118], r12"),
        "cdo_getter_call": img.mark(
            ins, 0x14448ED77, "call", "0x1413ee610"),
        "load_cdo_0x118": img.mark(
            ins, 0x14448ED7C, "mov", "rax, qword ptr [rdi + 0x118]"),
        "load_depth_cdo_a8": img.mark(
            ins, 0x14448ED83, "mov", "r8d, dword ptr [rax + 0xa8]"),
        "negative_test": img.mark(ins, 0x14448ED8A, "test", "r8d, r8d"),
        "negative_clamp_cmovs": img.mark(
            ins, 0x14448ED8D, "cmovs", "r8d, r12d"),
        "depth_cmp": img.mark(ins, 0x14448ED91, "cmp", "esi, r8d"),
        "depth_allow_jl": img.mark(
            ins, 0x14448ED94, "jl", "0x14448edbb"),
        "depth_string": (
            str_at[0x14448ED96][0] == 0x14756C4A0
            and str_at[0x14448ED96][1]
            == "the nested script depth limit of %d was reached"),
        "frame_push_call": img.mark(
            ins, 0x14448EF4D, "call", "0x144486e60"),
    }
    # Show that there is no "disabled guard" (>= 0 conditional) around the
    # depth check in the original code.
    # Only the lazy-CDO-null jne at 0x14448ed72 precedes the depth clamp;
    # there is no `limit >= 0` disabled-guard branch between the cdo+0xa8
    # load and the depth compare.
    between = [i for i in ins if 0x14448ED83 <= i.address < 0x14448ED91]
    disabled_guard_present = any(
        i.mnemonic.startswith("j") for i in between)
    # The depth compare must be directly `test r8d,r8d; cmovs r8d,r12d;
    # cmp esi,r8d; jl allow` with no intervening branch.
    depth_seq = [
        norm(f"{i.mnemonic} {i.op_str}")
        for i in ins if 0x14448ED8A <= i.address <= 0x14448ED94
    ]
    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "strings": {f"0x{k:x}": {"va": f"0x{v[0]:x}" if v[0] else None,
                                "text": v[1]}
                    for k, v in str_at.items()},
        "depth_block_no_disabled_guard": not disabled_guard_present,
        "depth_sequence": depth_seq,
        "depth_sequence_ok": depth_seq == [
            "test r8d, r8d", "cmovs r8d, r12d", "cmp esi, r8d",
            "jl 0x14448edbb"],
        "markers": markers,
    }
    ok = (all(markers.values()) and not disabled_guard_present
          and details["depth_sequence_ok"])
    return ok, details


def check_call_function(img: Image):
    start = 0x14448DA90
    end = img.function_end(start)
    ins = img.disasm(start, end)
    pe_calls = [i.address for i in ins
                if i.mnemonic == "call"
                and norm(i.op_str) == "qword ptr [rax + 0x250]"]
    destroy_calls = [i.address for i in ins
                     if i.mnemonic == "call"
                     and norm(i.op_str) == "qword ptr [rax + 0x138]"]
    markers = {
        "resolve_active_ctx_call": img.mark(
            ins, 0x14448DB8B, "call", "0x144486a90"),
        "arg_convert_call": img.mark(
            ins, 0x14448DE91, "call", "0x14448d3f0"),
        "process_event_call_1": 0x14448DD45 in pe_calls,
        "process_event_call_2": 0x14448DEB2 in pe_calls,
        "param_destroy_call": 0x14448DF06 in destroy_calls,
        "returns_al0": img.mark(ins, 0x14448DF42, "xor", "al, al"),
    }
    mis_va = 0x14448E030
    containing = None
    for begin, finish in img.rows:
        if begin <= mis_va < finish:
            containing = (begin, finish)
            break
    aligned = False
    cover_insn = None
    if containing:
        for i in img.disasm(containing[0], containing[1]):
            if i.address <= mis_va < i.address + i.size:
                aligned = i.address == mis_va
                cover_insn = (f"0x{i.address:x}: {i.mnemonic} {norm(i.op_str)}")
                break
    details = {
        "function": f"0x{start:x}-0x{end:x}",
        "size_bytes": end - start,
        "process_event_call_vAs": [f"0x{a:x}" for a in pe_calls],
        "param_destroy_call_vAs": [f"0x{a:x}" for a in destroy_calls],
        "markers": markers,
        "cited_0x14448e030": {
            "is_function_start": img.is_function_start(mis_va),
            "containing_function": (
                f"0x{containing[0]:x}-0x{containing[1]:x}"
                if containing else None),
            "containing_function_name": "not CallFunction",
            "is_instruction_start_from_function": aligned,
            "covering_instruction": cover_insn,
            "is_inside_call_function_range": start <= mis_va < end,
        },
    }
    ok = (all(markers.values()) and len(pe_calls) == 2
          and len(destroy_calls) == 1
          and not details["cited_0x14448e030"]["is_function_start"]
          and not aligned
          and not details["cited_0x14448e030"]["is_inside_call_function_range"])
    return ok, details


def check_engine_metadata(engine_path: Path, classes_path: Path):
    details = {"engine_json": str(engine_path)}
    ok = True
    try:
        engine = json.loads(engine_path.read_text(encoding="utf-8"))
        value = (engine.get("configs", {})
                 .get("default_game_ini", {})
                 .get("chobi_script_settings", {})
                 .get("MaxNestedScriptDepth"))
        file_meta = (engine.get("configs", {})
                     .get("files", {})
                     .get("PUKEY_GODDESS_SHOT_TRICK/Config/DefaultGame.ini"))
        ucas = engine.get("source_files", {}).get("global_ucas")
        details.update({
            "default_game_ini_value": value,
            "value_is_8": str(value) == "8",
            "default_game_ini_file_meta": file_meta,
            "global_ucas_meta": ucas,
            "generated_by": engine.get("generated_by"),
        })
        ok = ok and str(value) == "8" and isinstance(file_meta, dict)
    except Exception as exc:  # pragma: no cover - diagnostic path
        details["engine_error"] = repr(exc)
        ok = False
    try:
        classes = json.loads(classes_path.read_text(encoding="utf-8"))
        found = []
        for entry in (classes.get("chobiscript_classes", {})
                      .get("classes", [])):
            refl = entry.get("reflection") or {}
            if str(refl.get("registration_func_va", "")).lower() == "0x14447a580":
                found.append({
                    "name": entry.get("name"),
                    "record_name": entry.get("record_name"),
                    "kind": entry.get("kind"),
                })
        details["classes_va_0x14447a580"] = found
        ok = ok and any(f.get("name") == "CBS_Settings" for f in found)
    except Exception as exc:  # pragma: no cover
        details["classes_error"] = repr(exc)
        ok = False
    details["ok"] = ok
    return ok, details


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--engine-json",
                    default=str(ROOT / "analysis" / "metadata" / "engine.json"))
    ap.add_argument("--classes-json",
                    default=str(ROOT / "analysis" / "gameplay" / "classes.json"))
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    img = Image(Path(args.exe))
    exe_ok = (img.size == EXPECTED_EXE_SIZE
              and img.sha256 == EXPECTED_EXE_SHA256)
    checks = {}
    for name, fn in [
        ("P02C-01-cond_array", check_cond_array),
        ("P02C-02-switch_case_match", check_switch_case_match),
        ("P02C-03-if", check_if),
        ("P02C-04-switch", check_switch),
        ("P02C-05-wait", check_wait),
        ("P02C-06-jump", check_jump),
        ("P02C-07-random", check_random),
        ("P02C-07b-condition-random", check_condition_random),
        ("P02C-08-runscript", check_run_script),
        ("P02C-09-callfunction", check_call_function),
    ]:
        ok, details = fn(img)
        checks[name] = {"ok": bool(ok), "details": details}
    ok, details = check_engine_metadata(Path(args.engine_json),
                                        Path(args.classes_json))
    checks["P02C-CONFIG-cbs-settings"] = {"ok": bool(ok),
                                          "details": details}
    passed = sum(1 for c in checks.values() if c["ok"])
    failed = len(checks) - passed
    report = {
        "schema": "dgps4.fix04_agent39_probe/1",
        "tool": "tools/gameplay/probe_fix04_agent39.py",
        "exe": {
            "path": str(img.path),
            "size": img.size,
            "sha256": img.sha256,
            "expected_size": EXPECTED_EXE_SIZE,
            "expected_sha256": EXPECTED_EXE_SHA256,
            "matches_expected": exe_ok,
        },
        "checks": checks,
        "summary": {
            "checks": len(checks),
            "pass": passed,
            "fail": failed,
            "verdict": "PASS" if (exe_ok and failed == 0) else "FAIL",
        },
    }
    text = json.dumps(report, indent=2, sort_keys=False) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    for name, entry in checks.items():
        print(f"{'PASS' if entry['ok'] else 'FAIL'} {name}")
    print(f"SUMMARY pass={passed} fail={failed} "
          f"verdict={'PASS' if (exe_ok and failed == 0) else 'FAIL'} "
          f"exe_sha256={img.sha256}")
    return 0 if (exe_ok and failed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
