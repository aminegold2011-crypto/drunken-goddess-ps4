#!/usr/bin/env python3
"""fix12 helper agent-21: re-derive the IsFamOverkill player-busted gate from
the ORIGINAL shipping executable bytes (sha256 pinned below).

Original code recovered:
  IsFamOverkill 0x144df26b0:
    [rcx+0xb8]->[..+0x340] Fam status; excess = GetExcessAlcohol 0x144daa4d0
    [rcx+0x2d0] rule ? max(1, rule[+0xec]) : 10  (OverkillAlcoholMargin CDO 10)
    [rcx+0xb0]->[..+0x340] player status:
      0x144df273c cmp byte ptr [rdx+0x120], 0
      0x144df2743 je 0x144df2749 ; 0x144df2745 mov dl,1
      0x144df2763 test dl,dl ; 0x144df2765 jne 0x144df2779 (return false)
  CalcVictoryCoinReward 0x144ded2b0:
    base = level_multiplier(default 2) * (fam_alcohol + player_alcohol)
    0x144ded350 call 0x144df26b0 (IsFamOverkill)
    0x144ded355 test al,al ; 0x144ded357 je 0x144ded3a1 (skip bonus)
    0x144ded367 call 0x144daa4d0 (GetExcessAlcohol) then reward += per*excess
    where per = rule[+0xf0] clamped >= 0 or default 5.

This script independently parses the PE, disassembles both functions with
Capstone and scans .text for direct E8 callers of IsFamOverkill, then writes
a deterministic JSON evidence file.

Usage:
  python extract_overkill_exe_evidence.py [--exe PATH] [--out PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
IS_FAM_OVERKILL = 0x144DF26B0
CALC_VICTORY_COIN_REWARD = 0x144DED2B0
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=os.environ.get("DG_ORIGINAL_EXE", DEFAULT_EXE))
    ap.add_argument(
        "--out",
        default=str(Path(__file__).with_name("original_exe_overkill_player_busted_evidence.json")),
    )
    args = ap.parse_args()
    exe = Path(args.exe)
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if sha != EXPECTED_SHA256 or len(data) != EXPECTED_SIZE:
        raise SystemExit(
            f"unexpected original exe sha256={sha} size={len(data)}"
        )
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    text = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b".text")
    text_va = base + text.VirtualAddress
    text_data = text.get_data()
    md = Cs(CS_ARCH_X86, CS_MODE_64)

    def disasm(va: int, max_insns: int) -> dict:
        off = va - text_va
        insns = []
        for ins in md.disasm(text_data[off : off + 2048], va):
            insns.append(
                {
                    "va": f"0x{ins.address:x}",
                    "bytes": ins.bytes.hex(),
                    "mnemonic": ins.mnemonic,
                    "op_str": ins.op_str,
                }
            )
            if ins.mnemonic.startswith("ret") and len(insns) >= 8:
                break
            if len(insns) >= max_insns:
                break
        return {
            "va": f"0x{va:x}",
            "file_offset": f"0x{text.PointerToRawData + off:x}",
            "instruction_count": len(insns),
            "instructions": insns,
        }

    def bytes_at(va: int, n: int) -> str:
        off = va - text_va
        return text_data[off : off + n].hex()

    callers = []
    for i in range(len(text_data) - 5):
        if text_data[i] != 0xE8:
            continue
        va = text_va + i
        rel = struct.unpack_from("<i", text_data, i + 1)[0]
        target = va + 5 + rel
        if target == IS_FAM_OVERKILL:
            callers.append(
                {
                    "call_va": f"0x{va:x}",
                    "target": f"0x{target:x}",
                    "bytes": text_data[i : i + 5].hex(),
                }
            )

    is_fam = disasm(IS_FAM_OVERKILL, 220)
    calc = disasm(CALC_VICTORY_COIN_REWARD, 220)
    by_va = {x["va"]: x for x in is_fam["instructions"]}
    calc_by_va = {x["va"]: x for x in calc["instructions"]}

    def has(va: str, mnemonic: str, op_str: str) -> bool:
        x = by_va.get(va) or calc_by_va.get(va)
        return bool(x and x["mnemonic"] == mnemonic and x["op_str"] == op_str)

    checks = {
        "is_fam_player_status_load": has("0x144df2730", "mov", "rdx, qword ptr [rcx + 0x340]"),
        "is_fam_cmp_byte_0x120": bytes_at(0x144DF273C, 7) == "80ba2001000000",
        "is_fam_cmp_instruction": has("0x144df273c", "cmp", "byte ptr [rdx + 0x120], 0"),
        "is_fam_set_dl": has("0x144df2745", "mov", "dl, 1"),
        "is_fam_test_dl": has("0x144df2763", "test", "dl, dl"),
        "is_fam_jne_false": has("0x144df2765", "jne", "0x144df2779"),
        "is_fam_call_get_excess_alcohol": has("0x144df26f5", "call", "0x144daa4d0"),
        "calc_calls_is_fam_overkill_at_0x144ded350": has("0x144ded350", "call", "0x144df26b0"),
        "calc_calls_is_fam_overkill_in_caller_scan": any(
            c["call_va"] == "0x144ded350" for c in callers
        ),
        "calc_test_al": has("0x144ded355", "test", "al, al"),
        "calc_je_skip_bonus": has("0x144ded357", "je", "0x144ded3a1"),
        "calc_call_get_excess_after_overkill": has("0x144ded367", "call", "0x144daa4d0"),
        "calc_default_coin_per_alcohol_5": has("0x144ded386", "mov", "ecx, 5"),
    }
    out = {
        "schema": "fix12.agent21.overkill_player_busted_exe_evidence.v1",
        "source_exe": exe.name,
        "source_sha256": sha,
        "source_size": len(data),
        "image_base": f"0x{base:x}",
        "text_va": f"0x{text_va:x}",
        "is_fam_overkill": is_fam,
        "calc_victory_coin_reward": calc,
        "direct_e8_callers_of_is_fam_overkill": callers,
        "checks": checks,
        "checks_passed": sum(1 for v in checks.values() if v),
        "checks_total": len(checks),
        "verdict": "PASS" if all(checks.values()) else "FAIL",
    }
    out_path = Path(args.out)
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"overkill player-busted exe evidence: verdict={out['verdict']} "
        f"{out['checks_passed']}/{out['checks_total']} checks, "
        f"callers={len(callers)} [{', '.join(c['call_va'] for c in callers)}], "
        f"out={out_path} sha256={hashlib.sha256(out_path.read_bytes()).hexdigest()}"
    )
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
