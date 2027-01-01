#!/usr/bin/env python3
"""Agent-54 independent verification of the fix03 exe anchors in the original
shipping executable (no exe bytes are embedded in committed evidence; this
script emits only small derived byte/disasm facts).

Checks:
  * exe sha256 / size / image base;
  * import entry at IAT VA 0x1468F2910 (expected api-ms-win-crt-math _finite);
  * raw bytes + Capstone disassembly at the reopened anchors:
      - 0x144E07F00 GetEffectiveTotalXP: 0x144E07F17 movzx ebx,dl (uint8 diff),
        0x144E07F57 call [rip+0x1AEA9B3] -> 0x1468F2910 (_finite),
        0x144E07F5D test eax,eax; je fallback, 0x144E07F61 xorps/comiss/jae,
        fallback constant 1.0f at 0x146926338, clamp double INT_MAX at
        0x14695A190 (2147483647.0).
      - 0x144E12810 SetCoin wrapper mov r8b,1 -> jmp AddCoinHelper
      - 0x144E128B5 lea rdx,[COIN_ZERO UTF-16 FName]; 0x144E128C6 mov r8d,1;
        0x144E128D2 call AddSaveStat (0x144DD9DE0).
      - 0x144DECEB6 cmp byte ptr [rsi+0x48],0; je +3; inc dword ptr [r15].
Outputs JSON to stdout.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = Path(r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
EXPECTED_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"


def main() -> int:
    raw = EXE.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=False)
    base = pe.OPTIONAL_HEADER.ImageBase
    out = {
        "exe_path": str(EXE),
        "size": len(raw),
        "sha256": sha,
        "sha256_expected_ok": sha == EXPECTED_SHA,
        "image_base": hex(base),
        "checks": [],
    }

    def read_va(va: int, n: int) -> bytes:
        off = pe.get_offset_from_rva(va - base)
        return raw[off:off + n]

    def dis(va: int, n: int):
        md = Cs(CS_ARCH_X86, CS_MODE_64)
        return [f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}".strip()
                for ins in md.disasm(read_va(va, n), va)]

    # --- import at IAT 0x1468F2910 ---
    iat_va = 0x1468F2910
    found = None
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll = entry.dll.decode("utf-8", "replace")
        for imp in entry.imports:
            if imp.address == iat_va:
                found = {"dll": dll, "name": imp.name.decode() if imp.name else None}
    out["iat_0x1468F2910"] = found

    # --- 0x144E07F57 call site + rip target resolution ---
    call_bytes = read_va(0x144E07F57, 6)
    disp = struct.unpack("<i", call_bytes[2:6])[0]
    target = 0x144E07F57 + 6 + disp
    out["call_0x144E07F57"] = {
        "bytes": call_bytes.hex(" "),
        "disasm": dis(0x144E07F57, 6),
        "rip_target": hex(target),
        "rip_target_matches_iat": target == iat_va,
    }

    # --- disassembly windows ---
    out["get_effective_total_xp_0x144E07F00"] = dis(0x144E07F00, 0xAD)
    out["set_coin_wrapper_0x144E12810"] = dis(0x144E12810, 0x10)
    out["add_coin_helper_0x144E12890"] = dis(0x144E12890, 0x70)
    out["calc_drink_deck_bonus_0x144DECE90"] = dis(0x144DECE90, 0x60)

    def check(name, va, expected_hex, note):
        b = read_va(va, len(bytes.fromhex(expected_hex)))
        ok = b == bytes.fromhex(expected_hex)
        out["checks"].append({"name": name, "va": hex(va), "bytes": b.hex(" "),
                              "expected": expected_hex, "ok": ok, "note": note})
        return ok

    check("diff_byte_load_movzx_ebx_dl", 0x144E07F17, "0fb6da",
          "movzx ebx, dl -> difficulty is uint8 low byte")
    check("finite_call", 0x144E07F57, "ff15b3a9ae01",
          "call qword [rip+0x1aea9b3] -> IAT 0x1468F2910 = _finite")
    check("finite_test_je", 0x144E07F5D, "85c07408",
          "test eax,eax; je 0x144E07F69 -> non-finite uses 1.0f fallback")
    check("finite_comiss_jae", 0x144E07F61, "0f57c00f2ff07308",
          "xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144E07F71")
    check("fallback_1_0f", 0x146926338, "0000803f", "1.0f fallback constant")
    check("clamp_intmax_double", 0x14695A190, "0000c0ffffffdf41",
          "double 2147483647.0 (minsd clamp)")
    check("set_coin_wrapper_mov_r8b_1", 0x144E12810, "41b001e9",
          "mov r8b,1; jmp AddCoinHelper 0x144E12820")
    check("coin_zero_fname_lea_rdx", 0x144E128B5, "488d151ca3b202",
          "lea rdx,[rip+0x2b2a31c] -> 0x14793CBD8 = UTF-16 'COIN_ZERO'")
    check("coin_zero_mov_r8d_1", 0x144E128C6, "41b801000000",
          "mov r8d,1 -> AddSaveStat(COIN_ZERO, 1)")
    check("coin_zero_addsavestat_call", 0x144E128D2, "e80975fcff",
          "call 0x144DD9DE0 (AddSaveStat) with r8d=1")
    check("is_special_cmp_byte", 0x144DECEB6, "807e48007403",
          "cmp byte ptr [rsi+0x48],0; je +3 (low-byte is_special gate)")
    check("is_special_inc_count", 0x144DECEBC, "41ff07",
          "inc dword ptr [r15] -> special count")

    # resolved pointer operands
    out["resolved"] = {
        "fallback_1_0f_va": hex(0x144E07F71 + 0x1B1E3C7),
        "fallback_1_0f_bits": struct.unpack("<f", read_va(0x146926338, 4))[0],
        "clamp_intmax_va": hex(0x144E07F9F + 0x1B521F1),
        "clamp_intmax_double": struct.unpack("<d", read_va(0x14695A190, 8))[0],
        "coin_zero_fname_va": hex(0x144E128BC + 0x2B2A31C),
        "coin_zero_fname_utf16": read_va(0x14793CBD8, 22).decode("utf-16-le").rstrip("\x00"),
        "addsavestat_call_target": hex(0x144E128D7 + struct.unpack("<i", read_va(0x144E128D3, 4))[0]),
    }
    out["all_checks_ok"] = (
        all(c["ok"] for c in out["checks"])
        and bool(found) and found.get("name") == "_finite"
        and out["call_0x144E07F57"]["rip_target_matches_iat"]
        and out["resolved"]["fallback_1_0f_bits"] == 1.0
        and out["resolved"]["clamp_intmax_double"] == 2147483647.0
        and out["resolved"]["coin_zero_fname_utf16"] == "COIN_ZERO"
        and out["resolved"]["addsavestat_call_target"] == "0x144dd9de0"
        and out["sha256_expected_ok"]
    )
    print(json.dumps(out, indent=1))
    return 0 if out["all_checks_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
