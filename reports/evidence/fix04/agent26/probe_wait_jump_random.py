#!/usr/bin/env python3
"""Independent original-exe probe for fix04 helper subtask (agent-26).

Covers the Wait / Jump / Random rows of par02 P02-C:
  * P02C-05 CBS_Command_Wait 0x14448f1f0 -> wait_helper 0x144486710
    (+ async callback 0x144486980, 0x144486cf0 fallback closure)
  * P02C-06 CBS_Command_Jump 0x14448e4d0 -> jump_register 0x14448aa80
    (+ jump_handler 0x144488c50 entry and 0x14448e7a0 misattribution check)
  * P02C-07 CBS_Command_Random 0x14448e6b0, CBS_Condition_Random 0x14448f6a0
    and its ctor 0x14448f660

It recomputes every fact from the original shipping executable using
pefile+capstone and runs an independent float32 emulation of the recovered
Random / Condition_Random semantics (including rand() consumption ordering).

Evidence only: nothing is written into the candidate tree and no game bytes
are stored.  Usage:
  python probe_wait_jump_random.py --json probe_result.json
Exit 0 = every check passed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str) -> None:
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f32_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bits_f32(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits))[0]


# ---- Independent semantics recovered from the disassembly ------------------
# Scale constant loaded by mulss from 0x146952cb4 (bits 0x38000100).
SCALE_F32 = bits_f32(0x38000100)  # 3.0518509447574615e-05f
# Old port model (double precision with the same decimal constant).
OLD_DOUBLE_SCALE = 3.0518509447574615e-05


def native_roll(raw: int) -> float:
    """0x14448e6b0/0x14448f6a0: cvtdq2ps -> mulss -> minss 1.0f -> maxss 0.0f."""
    r = f32(f32(float(int(raw) & 0x7FFF)) * SCALE_F32)
    r = f32(min(r, 1.0))
    return f32(max(r, 0.0))


def old_double_roll(raw: int) -> float:
    return max(0.0, min(1.0, float(int(raw) & 0x7FFF) * OLD_DOUBLE_SCALE))


def native_condition_random(prob: float, raw: int) -> bool:
    """0x14448f6a0: minss(+0x38,1.0f), maxss(_,0), comiss prob,roll; seta."""
    p = f32(prob)
    if not (p < 1.0):  # MINSS keeps the second operand (1.0f) on NaN
        p = 1.0
    if not (p > 0.0):  # MAXSS xmm1, xmm0(0.0f)
        p = 0.0
    return f32(p) > native_roll(raw)


def native_random(weights: list[float], rand_seq: list[int]) -> dict:
    """0x14448e6b0.  weights are float32 values; rand_seq is consumed in order.

    Original instruction order:
      0x14448e770..0x14448e7e6  cache weights (+1 ignored _finite call)
      0x14448e7e8               call rand()  [ALWAYS, before validation]
      0x14448e7fc..0x14448e821  (eax & 0x7fff) -> cvtdq2ps -> mulss
      0x14448e82a               count <= 0 -> fail
      0x14448e832..0x14448e85f  positive+finite sum (addsd xmm8) + last index
      0x14448e861..0x14448e870  total <= 0 or last == -1 -> fail
      0x14448e879..0x14448e88c  minss/maxss -> cvtss2sd -> threshold = roll*total
      0x14448e891..0x14448e8c4  first cumulative > threshold else last positive
    """
    seq = list(rand_seq)
    if not seq:
        raise ValueError("rand sequence exhausted")
    raw = int(seq.pop(0))  # consumed even when weights are empty / all <= 0
    roll = native_roll(raw)
    total = 0.0
    last_positive = -1
    for i, w in enumerate(weights):
        if not (w > 0.0) or not math.isfinite(w):
            continue
        total += float(w)
        last_positive = i
    if not (total > 0.0) or last_positive < 0:
        return {"pick": None, "roll": roll, "rand_left": seq}
    threshold = roll * total
    cumulative = 0.0
    pick = None
    for i, w in enumerate(weights):
        if not (w > 0.0) or not math.isfinite(w):
            continue
        cumulative += float(w)
        if cumulative > threshold:
            pick = i
            break
    if pick is None:
        pick = last_positive
    return {"pick": pick, "roll": roll, "rand_left": seq}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--json", default=None, help="write machine-readable result")
    args = ap.parse_args()

    exe = Path(args.exe)
    if not exe.is_file():
        print("BLOCKED original exe missing: %s" % exe)
        return 2
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    check(
        "exe_identity",
        sha == EXPECTED_SHA256 and len(data) == EXPECTED_SIZE,
        "size=%d sha256=%s" % (len(data), sha),
    )
    if sha != EXPECTED_SHA256:
        return 2

    try:
        import capstone
        import pefile
    except ImportError as exc:  # pragma: no cover
        print("BLOCKED pip install capstone pefile: %s" % exc)
        return 2

    pe = pefile.PE(str(exe), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    pe.parse_data_directories(
        directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        ]
    )
    pdata = sorted(
        (
            entry.struct.BeginAddress + image_base,
            entry.struct.EndAddress + image_base,
        )
        for entry in pe.DIRECTORY_ENTRY_EXCEPTION
    )
    imports = {}
    for desc in pe.DIRECTORY_ENTRY_IMPORT:
        for imp in desc.imports:
            if imp.name is not None:
                imports[imp.address] = imp.name.decode("ascii", "ignore")

    def read_bytes(va: int, n: int) -> bytes:
        off = pe.get_offset_from_rva(va - image_base)
        return pe.__data__[off : off + n]

    def u32(va: int) -> int:
        return struct.unpack("<I", read_bytes(va, 4))[0]

    def function_start(va: int):
        for begin, end in pdata:
            if begin <= va < end:
                return begin
        return None

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    def disasm(va: int, size: int):
        return list(md.disasm(read_bytes(va, size), va))

    def rip_target(insn):
        for op in insn.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                return insn.address + insn.size + op.mem.disp
        return None

    def find(insns, mnemonic, op_substr, address=None):
        for insn in insns:
            if insn.mnemonic == mnemonic and op_substr in insn.op_str:
                if address is None or insn.address == address:
                    return insn
        return None

    # ------------------------------------------------------------------ Wait
    wait_raw = read_bytes(0x14448F1F0, 24)
    wait_expected = bytes.fromhex("4883ec28f30f108980000000e80f75ffffb0014883c428c3")
    check("wait_bytes", wait_raw == wait_expected, wait_raw.hex())
    dis_wait = disasm(0x14448F1F0, 24)
    check(
        "wait_shape",
        find(dis_wait, "movss", "xmm1, dword ptr [rcx + 0x80]") is not None
        and any(i.mnemonic == "call" and i.op_str == "0x144486710" for i in dis_wait)
        and find(dis_wait, "mov", "al, 1") is not None,
        "; ".join("%x: %s %s" % (i.address, i.mnemonic, i.op_str) for i in dis_wait),
    )
    wh = disasm(0x144486710, 623)
    wh_checks = {
        "cmd_init_call_144486310": any(
            i.mnemonic == "call" and i.op_str == "0x144486310" for i in wh
        ),
        "cmd4d_set": find(wh, "mov", "byte ptr [rbx + 0x4d], 1", 0x144486733) is not None,
        "weakctx_141504aa0": find(wh, "call", "0x141504aa0", 0x144486737) is not None,
        "ctx135_check": find(wh, "cmp", "byte ptr [rax + 0x135], 0", 0x144486744) is not None,
        "abort_xorps_zero": find(wh, "xorps", "xmm6, xmm6", 0x14448674D) is not None,
        "vtable170_call": find(wh, "call", "qword ptr [rax + 0x170]", 0x14448675E) is not None,
        "cb_144486980_lea": any(
            i.mnemonic == "lea" and rip_target(i) == 0x144486980 for i in wh
        ),
        "immediate_path_144485fc0": any(
            i.mnemonic == "call" and i.op_str == "0x144485fc0" for i in wh
        ),
        "delayed_path_144485d00": any(
            i.mnemonic == "call" and i.op_str == "0x144485d00" for i in wh
        ),
        "handle_plus50": find(wh, "mov", "qword ptr [rbx + 0x50], rcx", 0x1444867C4) is not None,
        "maxss_delay_zero": find(wh, "maxss", "xmm6, xmm7", 0x144486820) is not None,
        "alloc_0x28": find(wh, "mov", "ecx, 0x28", 0x144486811) is not None
        and any(i.mnemonic == "call" and i.op_str == "0x141166460" for i in wh),
        "fallback_cb_144486cf0": any(
            i.mnemonic == "lea" and i.address == 0x144486890 and rip_target(i) == 0x144486CF0
            for i in wh
        ),
        "fallback_handle_plus58": find(wh, "lea", "r8, [rbx + 0x58]", 0x1444868B8) is not None,
    }
    check("wait_helper_markers", all(wh_checks.values()), json.dumps(wh_checks, sort_keys=True))
    cb = disasm(0x144486980, 110)
    cb_checks = {
        "cmd4c_zero": find(cb, "cmp", "byte ptr [rcx + 0x4c], 0") is not None,
        "weakctx_141504aa0": any(i.mnemonic == "call" and i.op_str == "0x141504aa0" for i in cb),
        "gen_cmp": find(cb, "cmp", "dword ptr [rax + 0x114], r8d") is not None,
        "seq_cmp": find(cb, "cmp", "dword ptr [rax + 0x118], r9d") is not None,
        "current_cmd_cmp": find(cb, "cmp", "qword ptr [rax + 0xc8], rbx") is not None,
        "state2": find(cb, "cmp", "cl, 2") is not None,
        "state1": find(cb, "cmp", "cl, 1") is not None,
        "set_cmd4c": find(cb, "mov", "byte ptr [rbx + 0x4c], 1") is not None,
        "tail_resume_14448a680": any(
            i.mnemonic == "jmp" and i.op_str == "0x14448a680" for i in cb
        ),
    }
    check("wait_callback_markers", all(cb_checks.values()), json.dumps(cb_checks, sort_keys=True))

    # ------------------------------------------------------------------ Jump
    dis_jump = disasm(0x14448E4D0, 42)
    jump_calls = [i for i in dis_jump if i.mnemonic == "call"]
    jump_xor = find(dis_jump, "xor", "al, al")
    check(
        "jump_execute_shape",
        any(i.op_str == "0x141504aa0" for i in jump_calls)
        and any(i.op_str == "0x14448aa80" for i in jump_calls)
        and jump_xor is not None
        and jump_xor.address == 0x14448E4F2,
        "; ".join("%x: %s %s" % (i.address, i.mnemonic, i.op_str) for i in dis_jump),
    )
    jr = disasm(0x14448AA80, 115)
    jr_checks = {
        "current_cmd_plus_c8": find(jr, "mov", "qword ptr [rcx + 0xc8]") is not None,
        "cmp_rax_rdx": find(jr, "cmp", "rax, rdx") is not None,
        "gen_cmp": find(jr, "cmp", "dword ptr [rcx + 0x114], eax") is not None,
        "state3": find(jr, "cmp", "al, 3") is not None,
        "state4": find(jr, "cmp", "al, 4") is not None,
        "seq_cmp": find(jr, "cmp", "dword ptr [rdx + 0x44], eax") is not None,
        "store_ctx_b8": find(jr, "mov", "qword ptr [rdi + 0xb8], rbx") is not None,
    }
    check("jump_register_markers", all(jr_checks.values()), json.dumps(jr_checks, sort_keys=True))
    e7a0_start = function_start(0x14448E7A0)
    e7a0_is_pdata_begin = any(begin == 0x14448E7A0 for begin, _ in pdata)
    check(
        "e7a0_not_function_start",
        (not e7a0_is_pdata_begin) and e7a0_start is not None
        and 0x14448E6B0 <= e7a0_start < 0x14448EA24
        and find(disasm(0x14448E7A0, 16), "mov", "r8d, eax") is not None,
        "pdata_begin=%s enclosing_function_start=%s" % (e7a0_is_pdata_begin, hex(e7a0_start) if e7a0_start else None),
    )
    jh = disasm(0x144488C50, 200)
    jh_checks = {
        "load_ctx_b8": find(jh, "mov", "r15, qword ptr [rcx + 0xb8]") is not None,
        "clear_ctx_b8": find(jh, "mov", "qword ptr [rcx + 0xb8], 0") is not None,
        "gen_cmp": find(jh, "cmp", "dword ptr [rcx + 0x114], edx") is not None,
        "state3": find(jh, "cmp", "al, 3") is not None,
        "state4": find(jh, "cmp", "al, 4") is not None,
        "vtable_global_14891bb00": any(
            i.mnemonic == "mov" and rip_target(i) == 0x14891BB00 for i in jh
        )
        or any(i.mnemonic == "mov" and rip_target(i) == 0x14891BB08 for i in jh),
    }
    check("jump_handler_entry_markers", all(jh_checks.values()), json.dumps(jh_checks, sort_keys=True))

    # ------------------------------------------------------------------ Random
    dis_rand = disasm(0x14448E6B0, 884)
    rand_import_slot = 0x1468F2E28
    finite_import_slot = 0x1468F2910
    check(
        "random_iat_slots",
        imports.get(rand_import_slot) == "rand" and imports.get(finite_import_slot) == "_finite",
        "rand@0x1468f2e28=%r finite@0x1468f2910=%r"
        % (imports.get(rand_import_slot), imports.get(finite_import_slot)),
    )
    scale_bits = u32(0x146952CB4)
    one_bits = u32(0x146926338)
    check(
        "random_constants",
        scale_bits == 0x38000100 and one_bits == 0x3F800000,
        "scale@0x146952cb4=0x%08x one@0x146926338=0x%08x" % (scale_bits, one_bits),
    )
    rand_calls = [
        i for i in dis_rand if i.mnemonic == "call" and rip_target(i) == rand_import_slot
    ]
    finite_calls = [
        i for i in dis_rand if i.mnemonic == "call" and rip_target(i) == finite_import_slot
    ]
    check(
        "random_single_rand_call",
        len(rand_calls) == 1 and rand_calls[0].address == 0x14448E7E8,
        "rand_calls=%s" % [hex(i.address) for i in rand_calls],
    )
    check(
        "random_finite_calls",
        [i.address for i in finite_calls] == [0x14448E7D2, 0x14448E845, 0x14448E8A5],
        "finite_calls=%s" % [hex(i.address) for i in finite_calls],
    )
    order_checks = {
        "cache_weights_loop_range": find(dis_rand, "movss", "xmm6, dword ptr [rax + 0x80]", 0x14448E778) is not None
        and find(dis_rand, "movaps", "xmm6, xmm9", 0x14448E782) is not None,
        "rand_at_e7e8": len(rand_calls) == 1 and rand_calls[0].address == 0x14448E7E8,
        "mask_7fff": find(dis_rand, "and", "eax, 0x7fff", 0x14448E7FC) is not None,
        "cvtdq2ps": find(dis_rand, "cvtdq2ps", "xmm10, xmm10", 0x14448E81D) is not None,
        "mulss_scale": find(dis_rand, "mulss", "xmm10, dword ptr [rip", 0x14448E821) is not None
        and rip_target(find(dis_rand, "mulss", "xmm10, dword ptr [rip", 0x14448E821)) == 0x146952CB4,
        "count_check_after_rand": find(dis_rand, "test", "ebp, ebp", 0x14448E82A) is not None
        and find(dis_rand, "jle", "0x14448e9a3", 0x14448E82C) is not None,
        "sum_loop_addsd_e84f": find(dis_rand, "addsd", "xmm8, xmm6", 0x14448E84F) is not None,
        "last_positive_e854": find(dis_rand, "mov", "r14d, ebx", 0x14448E854) is not None,
        "total_fail_e866": find(dis_rand, "jbe", "0x14448e99e", 0x14448E866) is not None,
        "last_fail_e870": find(dis_rand, "je", "0x14448e99e", 0x14448E870) is not None,
        "minss_after_validation_e879": find(dis_rand, "minss", "xmm10, dword ptr [rip", 0x14448E879) is not None
        and rip_target(find(dis_rand, "minss", "xmm10, dword ptr [rip", 0x14448E879)) == 0x146926338,
        "maxss_e882": find(dis_rand, "maxss", "xmm10, xmm9", 0x14448E882) is not None,
        "cvtss2sd_e887": find(dis_rand, "cvtss2sd", "xmm10, xmm10", 0x14448E887) is not None,
        "threshold_mulsd_e88c": find(dis_rand, "mulsd", "xmm10, xmm8", 0x14448E88C) is not None,
        "cumulative_comisd_ja_e8b8": find(dis_rand, "comisd", "xmm7, xmm10", 0x14448E8B3) is not None
        and find(dis_rand, "ja", "0x14448e8c7", 0x14448E8B8) is not None,
        "fallback_last_positive_e8c4": find(dis_rand, "mov", "ebx, r14d", 0x14448E8C4) is not None,
        "selected_candidate_append": find(dis_rand, "lea", "rbx, [r15 + 0x90]", 0x14448E8F3) is not None,
        "fname_selected_candidate_14755f980": any(
            i.mnemonic == "lea" and i.address == 0x14448E974 and rip_target(i) == 0x14755F980
            for i in dis_rand
        ),
        "frame_push_144486e60": any(
            i.mnemonic == "call" and i.op_str == "0x144486e60" for i in dis_rand
        ),
        "success_bl1": find(dis_rand, "mov", "bl, 1", 0x14448E99A) is not None,
        "fail_xor_bl": find(dis_rand, "xor", "bl, bl", 0x14448E9A3) is not None,
    }
    check("random_order_and_markers", all(order_checks.values()), json.dumps(order_checks, sort_keys=True))

    # Condition Random + ctor.
    dis_cond = disasm(0x14448F6A0, 67)
    cond_checks = {
        "rand_call_first_e6a9": any(
            i.mnemonic == "call" and i.address == 0x14448F6A9 and rip_target(i) == rand_import_slot
            for i in dis_cond
        ),
        "load_prob_plus38": find(dis_cond, "movss", "xmm1, dword ptr [rbx + 0x38]", 0x14448F6AF) is not None,
        "minss_one": find(dis_cond, "minss", "xmm1, dword ptr [rip + 0x2496c79]", 0x14448F6B7) is not None
        and (0x14448F6B7 + 8 + 0x2496C79) == 0x146926338,
        "and_7fff": find(dis_cond, "and", "eax, 0x7fff", 0x14448F6BF) is not None,
        "maxss_zero": find(dis_cond, "maxss", "xmm1, xmm0", 0x14448F6C8) is not None,
        "cvtdq2ps": find(dis_cond, "cvtdq2ps", "xmm2, xmm2", 0x14448F6CC) is not None,
        "mulss_scale": find(dis_cond, "mulss", "xmm2, dword ptr [rip + 0x24c35dd]", 0x14448F6CF) is not None
        and (0x14448F6CF + 8 + 0x24C35DD) == 0x146952CB4,
        "comiss_prob_roll": find(dis_cond, "comiss", "xmm1, xmm2", 0x14448F6D7) is not None,
        "seta_strict_above": find(dis_cond, "seta", "al", 0x14448F6DA) is not None,
    }
    check("cond_random_markers", all(cond_checks.values()), json.dumps(cond_checks, sort_keys=True))
    ctor = disasm(0x14448F660, 64)
    check(
        "cond_random_ctor_default_0_5f",
        find(ctor, "mov", "dword ptr [rbx + 0x38], 0x3f000000") is not None,
        "; ".join("%x: %s %s" % (i.address, i.mnemonic, i.op_str) for i in ctor),
    )

    # ------------------------------------------------------ Emulation checks
    roll_max = native_roll(32767)
    old_roll_max = old_double_roll(32767)
    check(
        "float32_roll_r32767_is_1_0",
        roll_max == 1.0 and old_roll_max != 1.0,
        "native=%.17g bits=0x%08x old_double=%.17g" % (roll_max, f32_bits(roll_max), old_roll_max),
    )
    roll_4000 = native_roll(0x4000)
    check(
        "float32_roll_r16384",
        roll_4000 == 0.5000152587890625,
        "native=%.17g bits=0x%08x" % (roll_4000, f32_bits(roll_4000)),
    )
    w_tiny = f32(1e-10)  # 1.000000013351432e-10
    orig = native_random([1.0, w_tiny], [0x7FFF])
    check(
        "random_tiny_weight_counterexample",
        orig["pick"] == 1 and old_roll_max * (1.0 + w_tiny) < 1.0,
        "weights=[1.0, %.17g] total=%.17g native_roll=%.17g old_roll=%.17g old_pick=0 native_pick=%s"
        % (w_tiny, 1.0 + w_tiny, roll_max, old_roll_max, orig["pick"]),
    )
    cond_cases = {
        "prob1_0_r32767_strict_false": native_condition_random(1.0, 32767) is False,
        "prob0_5_r16384_false": native_condition_random(0.5, 16384) is False,
        "prob0_6_r16384_true": native_condition_random(0.6, 16384) is True,
        "prob0_5_r16383_true": native_condition_random(0.5, 16383) is True,
        "prob_nan_minss_1_0_r32767_false": native_condition_random(float("nan"), 32767) is False,
        "prob_neg_inf_clamped_0_false": native_condition_random(float("-inf"), 0) is False,
        "prob_pos_inf_clamped_1_r0_true": native_condition_random(float("inf"), 0) is True,
        "prob_1_0_r0_true": native_condition_random(1.0, 0) is True,
    }
    check("condition_random_counterexamples", all(cond_cases.values()), json.dumps(cond_cases, sort_keys=True))

    # rand() consumption ordering counterexample: a failed Random (all-zero
    # weights) still consumes one rand() value in the original, so a following
    # Condition_Random(1.0) observes the SECOND value.  A model that validates
    # before calling rand() observes the first value instead.
    failed = native_random([0.0, 0.0], [32767, 0])
    cond_after_native = native_condition_random(1.0, 0)  # second value 0
    cond_after_wip = native_condition_random(1.0, 32767)  # first value 32767
    check(
        "random_failed_still_consumes_rand",
        failed["pick"] is None and failed["rand_left"] == [0]
        and cond_after_native is True and cond_after_wip is False,
        "failed_random consumed first rand=32767 -> next value 0 -> Condition_Random(1.0)=%s; "
        "WIP order would see 32767 -> Condition_Random(1.0)=%s"
        % (cond_after_native, cond_after_wip),
    )
    empty = native_random([], [32767])
    check(
        "random_empty_candidates_consumes_rand",
        empty["pick"] is None and empty["rand_left"] == [],
        "empty candidates still consumed rand: %s" % empty,
    )

    # Wait float32 precision counterexample (runtime Seconds field is float32).
    seconds_double = 0.1
    seconds_native = f32(seconds_double)
    check(
        "wait_seconds_float32_precision",
        seconds_native != seconds_double,
        "property 0.1 -> native float32 %.17g (bits 0x%08x) vs double %.17g"
        % (seconds_native, f32_bits(seconds_native), seconds_double),
    )

    failed_checks = [c for c in CHECKS if not c["ok"]]
    for c in CHECKS:
        print("%-5s %-42s %s" % ("PASS" if c["ok"] else "FAIL", c["check"], c["detail"]))
    print(
        "SUMMARY checks=%d pass=%d fail=%d"
        % (len(CHECKS), len(CHECKS) - len(failed_checks), len(failed_checks))
    )
    if args.json:
        Path(args.json).write_text(
            json.dumps(
                {
                    "exe_sha256": sha,
                    "exe_size": len(data),
                    "checks": CHECKS,
                    "summary": {
                        "checks": len(CHECKS),
                        "pass": len(CHECKS) - len(failed_checks),
                        "fail": len(failed_checks),
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0 if not failed_checks else 1


if __name__ == "__main__":
    sys.exit(main())
