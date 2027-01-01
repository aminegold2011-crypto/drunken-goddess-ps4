#!/usr/bin/env python3
"""p16 U10 CanAdvanceChallenge static probe against the shipping original exe (agent-19).

Reads the original Windows shipping executable
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (size 151,393,064, sha256
9c657b78...a082), maps the `.text` RVA range 0x144e08212..0x144e08241 and
proves from raw machine code that the native U10 gate is:

    eax = win_count (32-bit)          ; mov eax, [rdi+0x274]
    eax = (eax + 1) mod 2^32          ; inc eax   (32-bit wrap)
    if (int32)eax < 1: return false   ; cmp eax, 1 ; jl
    if (int32)rounds <= 0: false      ; test ebx, ebx ; jle   (ebx = movsxd rounds)
    if (int32)coins < cost: false     ; cmp [rdi+0x238], ecx ; jl
    if (int32)required_wins <= 0: false ; movsxd rdx,[rsi+0xa8] ; test edx,edx ; jle
    win_sum = (int64)(int32)eax + (int64)(int32)rounds ; movsxd rcx,eax ; add rcx,rbx
    if win_sum > (int64)(int32)required_wins: false    ; cmp rcx,rdx ; jg
    return true

The pre-fix candidate expression `(win + 1) + rounds > required_wins` in C++
performs the comparison in 32-bit int (and has signed-overflow UB in `win+1`),
which diverges from the shipping exe's 32-bit-wrap + 64-bit-sum gate.

Usage:
  python tools/rev/p16_agent19_u10_can_advance_exe_probe.py --exe <path> [--check] [--json]
  python tools/rev/p16_agent19_u10_can_advance_exe_probe.py --exe <path> --expect-json <file>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# Function start and the U10 gate byte range (inclusive) in VA space.
FUNC_VA = 0x144E08170
GATE_START_VA = 0x144E08212
GATE_END_VA = 0x144E08241  # 'jle' ending the required-wins check is at 0x144e0823f, mov al,1 at 0x144e08246

# Raw byte anchors inside the shipping exe (VA, bytes, mnemonic text).
ANCHORS = [
    (0x144E08212, "8b8774020000", "mov eax, dword ptr [rdi + 0x274]   ; win_count"),
    (0x144E08218, "ffc0", "inc eax                             ; 32-bit wrap of win+1"),
    (0x144E0821A, "83f801", "cmp eax, 1"),
    (0x144E0821D, "7cd1", "jl fail                             ; signed win+1 < 1"),
    (0x144E0821F, "85db", "test ebx, ebx                       ; rounds (movsxd at 0x144e0817f)"),
    (0x144E08221, "7ecd", "jle fail                            ; rounds <= 0"),
    (0x144E08223, "398f38020000", "cmp dword ptr [rdi + 0x238], ecx    ; coins vs cost"),
    (0x144E08229, "7cc5", "jl fail                             ; coins < cost"),
    (0x144E0822B, "486396a8000000", "movsxd rdx, dword ptr [rsi + 0xa8]  ; required_wins"),
    (0x144E08232, "85d2", "test edx, edx"),
    (0x144E08234, "7eba", "jle fail                            ; required_wins <= 0"),
    (0x144E08236, "4863c8", "movsxd rcx, eax                     ; sign-extend wrapped win+1"),
    (0x144E08239, "4803cb", "add rcx, rbx                        ; + sign-extended rounds (i64)"),
    (0x144E0823C, "483bca", "cmp rcx, rdx                        ; vs sign-extended required_wins"),
    (0x144E0823F, "7faf", "jg fail                             ; signed 64-bit compare"),
    (0x144E08241, "488b5c2430", "mov rbx, qword ptr [rsp + 0x30]     ; success epilogue"),
    (0x144E08246, "b001", "mov al, 1"),
]

# Prologue anchors proving rbx = movsxd(rounds) and rdi = rcx (player/facade).
PROLOGUE_ANCHORS = [
    (0x144E0817F, "4863da", "movsxd rbx, edx                     ; 64-bit sign-extended rounds"),
    (0x144E08182, "488bf9", "mov rdi, rcx"),
]


def load_pe(path: Path):
    data = path.read_bytes()
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off : pe_off + 4] != b"PE\x00\x00":
        raise ValueError("not a PE file")
    nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic != 0x20B:
        raise ValueError(f"expected PE32+ (0x20B), got {magic:#x}")
    image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
    sec_off = opt_off + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + 40 * i
        name = data[o : o + 8].rstrip(b"\x00").decode("ascii", "replace")
        vsize, va, raw_size, raw_off = struct.unpack_from("<IIII", data, o + 8)
        sections.append({"name": name, "va": va, "vsize": vsize, "raw_size": raw_size, "raw_off": raw_off})
    return data, image_base, sections


def va_to_off(sections, image_base, va):
    rva = va - image_base
    for s in sections:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["raw_size"]):
            return s["raw_off"] + (rva - s["va"]), s["name"]
    raise ValueError(f"VA {va:#x} not mapped by any section")


def native_can_advance(win_count, rounds, coins, cost, required_wins, enabled=True):
    """Bit-exact model of the shipping exe 0x144e08170..0x144e08252 (U10 gate)."""
    if not enabled:
        return False
    eax = (win_count & 0xFFFFFFFF) + 1 & 0xFFFFFFFF
    win_plus_one = struct.unpack("<i", struct.pack("<I", eax))[0]
    if win_plus_one < 1:
        return False
    if rounds <= 0:
        return False
    if coins < cost:
        return False
    if required_wins <= 0:
        return False
    win_sum = win_plus_one + rounds
    if win_sum > required_wins:
        return False
    return True


def prefix_can_advance(win_count, rounds, coins, cost, required_wins, enabled=True):
    """Pre-fix candidate C++ expression: 32-bit sum, `win + 1 < 1` (UB)."""
    if not enabled:
        return False
    win = win_count
    # emulate x86-64 gcc overflow wrap for the 32-bit addition
    def i32(v):
        return struct.unpack("<i", struct.pack("<I", v & 0xFFFFFFFF))[0]
    win_plus_one = i32(win + 1)
    if win_plus_one < 1:
        return False
    if rounds <= 0:
        return False
    if coins < cost:
        return False
    if required_wins <= 0:
        return False
    win_sum = i32(win_plus_one + rounds)  # old expression compares in 32-bit int
    if win_sum > required_wins:
        return False
    return True


def boundary_cases():
    I32_MAX = 0x7FFFFFFF
    I32_MIN = -0x80000000
    cases = []
    # win_count wrap: INT32_MAX + 1 -> INT32_MIN -> fail
    cases.append({"name": "win_i32_max_wrap", "win_count": I32_MAX, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 3, "expected_exe": False})
    # win=INT32_MAX-1: wrapped win+1 = INT32_MAX >= 1, sum in i64 = 2147483647+2 > 3 -> fail
    cases.append({"name": "win_i32_max_minus1_i64_sum", "win_count": I32_MAX - 1, "rounds": 2, "coins": 1000, "cost": 100, "required_wins": 3, "expected_exe": False})
    # win_sum overflow in 32-bit: win+1=INT32_MAX, rounds=2 -> i64 sum 2147483649 > req (fails);
    # old 32-bit sum wraps to negative -> passes incorrectly with negative required? keep required>0 so fails either way.
    # 32-bit sum wrap to <= required: win=INT32_MAX-1 (win+1=INT32_MAX), rounds=2 gives negative;
    # a positive required_wins still fails. To make old expression pass vs exe fail:
    # win+1 = 0x7FFFFFFE, rounds = 5 -> i32 sum wraps negative -> old check `> required` false -> passes;
    # exe i64 sum 2147483655 > required -> fails.
    cases.append({"name": "i32_sum_wrap_old_pass_exe_fail", "win_count": 0x7FFFFFFD, "rounds": 5, "coins": 1000, "cost": 100, "required_wins": 10, "expected_exe": False})
    cases.append({"name": "win_0_rounds_1_req_2_pass", "win_count": 0, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 2, "expected_exe": True})
    cases.append({"name": "win_0_rounds_1_req_1_fail", "win_count": 0, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 1, "expected_exe": False})
    cases.append({"name": "win_neg1_win_plus_one_0_fail", "win_count": -1, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "win_i32_min_plus_one_neg_fail", "win_count": I32_MIN, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "rounds_0_fail", "win_count": 0, "rounds": 0, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "rounds_neg_fail", "win_count": 0, "rounds": -3, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "coins_lt_cost_fail", "win_count": 0, "rounds": 1, "coins": 99, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "coins_eq_cost_pass", "win_count": 0, "rounds": 1, "coins": 100, "cost": 100, "required_wins": 5, "expected_exe": True})
    cases.append({"name": "required_wins_0_fail", "win_count": 0, "rounds": 1, "coins": 1000, "cost": 100, "required_wins": 0, "expected_exe": False})
    cases.append({"name": "sum_eq_required_pass", "win_count": 2, "rounds": 2, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": True})
    cases.append({"name": "sum_gt_required_fail", "win_count": 2, "rounds": 2, "coins": 1000, "cost": 100, "required_wins": 4, "expected_exe": False})
    cases.append({"name": "rounds_i32_max_i64_sum", "win_count": 0, "rounds": I32_MAX, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    cases.append({"name": "rounds_neg_i32_min_fail", "win_count": 0, "rounds": I32_MIN, "coins": 1000, "cost": 100, "required_wins": 5, "expected_exe": False})
    return cases


def run(exe_path: Path):
    data, image_base, sections = load_pe(exe_path)
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    sha = hashlib.sha256(data).hexdigest()
    check("exe_size", len(data) == EXE_SIZE, f"{len(data)} == {EXE_SIZE}")
    check("exe_sha256", sha == EXE_SHA256, sha)
    check("image_base", image_base == IMAGE_BASE, hex(image_base))

    anchor_results = []
    for va, hexbytes, text in PROLOGUE_ANCHORS + ANCHORS:
        off, sec = va_to_off(sections, image_base, va)
        raw = data[off : off + len(hexbytes) // 2]
        ok = raw.hex() == hexbytes
        anchor_results.append({"va": hex(va), "section": sec, "file_offset": off, "expected_hex": hexbytes, "actual_hex": raw.hex(), "ok": ok, "asm": text})
        check(f"anchor_{va:#x}", ok, f"{raw.hex()} == {hexbytes} ({text})")

    gate_off, gate_sec = va_to_off(sections, image_base, GATE_START_VA)
    gate_len = GATE_END_VA - GATE_START_VA + 4  # include mov rbx,[rsp+0x30] at 0x144e08241
    gate_bytes = data[gate_off : gate_off + gate_len]

    cases = []
    for c in boundary_cases():
        got = native_can_advance(c["win_count"], c["rounds"], c["coins"], c["cost"], c["required_wins"])
        old = prefix_can_advance(c["win_count"], c["rounds"], c["coins"], c["cost"], c["required_wins"])
        cases.append({**c, "model": got, "prefix_model": old, "model_ok": got == c["expected_exe"]})
        check(f"case_{c['name']}", got == c["expected_exe"], f"model={got} prefix={old} expected={c['expected_exe']}")

    divergences = [c["name"] for c in cases if c["model"] != c["prefix_model"]]
    check("prefix_diverges_on_overflow", len(divergences) >= 1, ",".join(divergences))

    # Optional capstone disassembly (if installed) for human-readable evidence.
    disasm = []
    try:
        import capstone  # type: ignore

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        start_off, _ = va_to_off(sections, image_base, 0x144E08212)
        end_off, _ = va_to_off(sections, image_base, 0x144E08253)
        for ins in md.disasm(data[start_off:end_off], 0x144E08212):
            disasm.append({"va": hex(ins.address), "bytes": ins.bytes.hex(), "mnemonic": ins.mnemonic, "op_str": ins.op_str})
    except Exception as exc:  # pragma: no cover - optional
        disasm = [{"error": f"capstone unavailable: {exc}"}]

    passed = sum(1 for c in checks if c["ok"])
    result = {
        "schema": "p16_agent19_u10_can_advance_exe_probe_v1",
        "exe": {"path": str(exe_path), "size": len(data), "sha256": sha, "image_base": hex(image_base)},
        "function_va": hex(FUNC_VA),
        "gate": {"start_va": hex(GATE_START_VA), "end_va": hex(GATE_END_VA), "section": gate_sec, "file_offset": gate_off, "hex": gate_bytes.hex()},
        "anchors": anchor_results,
        "cases": cases,
        "prefix_divergences": divergences,
        "disassembly_0x144e08212": disasm,
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": len(checks) - passed,
        "checks": checks,
        "result": "PASS" if passed == len(checks) else "FAIL",
    }
    return result


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--expect-json", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    res = run(Path(args.exe))
    text = json.dumps(res, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.expect_json:
        exp = Path(args.expect_json).read_text(encoding="utf-8")
        if exp != text:
            print("[FAIL] evidence JSON differs from --expect-json", file=sys.stderr)
            return 1
        print(f"[PASS] byte-identical to {args.expect_json}")
    if args.json:
        print(text, end="")
    elif not args.check and not args.expect_json:
        print(f"result={res['result']} checks={res['checks_passed']}/{res['checks_total']} divergences={res['prefix_divergences']}")
    if res["result"] != "PASS":
        for c in res["checks"]:
            if not c["ok"]:
                print(f"[FAIL] {c['name']}: {c['detail']}", file=sys.stderr)
        return 1
    if args.check:
        print(f"U10 exe probe: {res['checks_passed']}/{res['checks_total']} checks passed; prefix divergences={res['prefix_divergences']}; result={res['result']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
