#!/usr/bin/env python3
"""agent-18 round-4 independent original-exe disassembly anchors for the
IsFamOverkill / CalcVictoryCoinReward player-busted (+0x120) gate.

Independent of other agents' scripts: uses pefile + capstone directly on
C:\\dgps4-cache\\original\\...\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe.

Anchors checked (all must be found in the original shipping executable):
  IsFamOverkill 0x144df26b0:
    - player status pointer load (rcx=[rdi+0xb0] -> rdx=[rcx+0x340])
    - cmp byte ptr [rdx+0x120], 0      (player DinkerStatus bBusted byte)
    - call GetExcessAlcohol 0x144daa4d0
    - rule + 0xec margin read/compare
  CalcVictoryCoinReward 0x144ded2b0:
    - call IsFamOverkill 0x144df26b0 at 0x144ded350
    - call GetExcessAlcohol 0x144daa4d0
    - rule + 0xf0 overkill coin-per-alcohol read
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXPECTED_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ISFAMOVERKILL_VA = 0x144DF26B0
CALCVICTORY_VA = 0x144DED2B0
GETEXCESSALCOHOL_VA = 0x144DAA4D0


def disasm(pe: pefile.PE, md: Cs, va: int, max_insns: int = 220):
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    data = pe.get_data(rva, 0x600)
    out = []
    for ins in md.disasm(data, va):
        out.append(ins)
        if len(out) >= max_insns:
            break
    return out


def fmt(ins) -> str:
    return f"{ins.address:#x}: {ins.mnemonic} {ins.op_str}".rstrip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    exe = Path(args.exe)
    raw = exe.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    pe = pefile.PE(data=raw, fast_load=True)
    res = {
        "exe": str(exe),
        "sha256": sha,
        "bytes": len(raw),
        "expected_sha256": EXPECTED_SHA,
        "sha_match": sha == EXPECTED_SHA,
        "image_base": hex(pe.OPTIONAL_HEADER.ImageBase),
        "functions": {},
        "anchors": {},
        "verdict": "FAIL",
    }
    isfam = disasm(pe, md, ISFAMOVERKILL_VA)
    calc = disasm(pe, md, CALCVICTORY_VA)
    res["functions"]["IsFamOverkill"] = {
        "va": hex(ISFAMOVERKILL_VA),
        "insn_count": len(isfam),
        "text": [fmt(i) for i in isfam],
    }
    res["functions"]["CalcVictoryCoinReward"] = {
        "va": hex(CALCVICTORY_VA),
        "insn_count": len(calc),
        "text": [fmt(i) for i in calc],
    }

    def find(insns, pred):
        for i in insns:
            if pred(i):
                return i
        return None

    a = res["anchors"]
    # IsFamOverkill anchors
    i_cmp120 = find(isfam, lambda i: i.mnemonic == "cmp" and "[rdx + 0x120]" in i.op_str and i.op_str.endswith(", 0"))
    i_call_excess_isfam = find(isfam, lambda i: i.mnemonic == "call" and hex(GETEXCESSALCOHOL_VA) in i.op_str)
    i_status_load_stack = find(isfam, lambda i: i.mnemonic == "mov" and "[rdi + 0xb0]" in i.op_str)
    i_status_load_340 = find(isfam, lambda i: i.mnemonic == "mov" and "[rcx + 0x340]" in i.op_str)
    i_rule_ec = find(isfam, lambda i: ("+ 0xec]" in i.op_str or ", 0xec]" in i.op_str or "0xec]" in i.op_str))
    i_margin_cmp = find(isfam, lambda i: i.mnemonic in ("cmp", "cmovl", "cmovg", "cmovb", "cmova") and i.address > (i_call_excess_isfam.address if i_call_excess_isfam else 0))
    a["IsFamOverkill"] = {
        "status_ptr_stack_load": fmt(i_status_load_stack) if i_status_load_stack else None,
        "status_ptr_0x340_load": fmt(i_status_load_340) if i_status_load_340 else None,
        "player_busted_cmp_0x120": fmt(i_cmp120) if i_cmp120 else None,
        "call_GetExcessAlcohol_0x144daa4d0": fmt(i_call_excess_isfam) if i_call_excess_isfam else None,
        "rule_margin_0xec": fmt(i_rule_ec) if i_rule_ec else None,
    }
    # CalcVictoryCoinReward anchors
    i_call_isfam = find(calc, lambda i: i.mnemonic == "call" and hex(ISFAMOVERKILL_VA) in i.op_str)
    i_call_excess_calc = find(calc, lambda i: i.mnemonic == "call" and hex(GETEXCESSALCOHOL_VA) in i.op_str)
    i_rule_f0 = find(calc, lambda i: "0xf0]" in i.op_str)
    a["CalcVictoryCoinReward"] = {
        "call_IsFamOverkill_0x144df26b0": fmt(i_call_isfam) if i_call_isfam else None,
        "call_GetExcessAlcohol_0x144daa4d0": fmt(i_call_excess_calc) if i_call_excess_calc else None,
        "rule_overkill_coin_per_alcohol_0xf0": fmt(i_rule_f0) if i_rule_f0 else None,
    }
    # the branch after cmp byte [rdx+0x120],0 / je -> return false
    if i_cmp120:
        idx = isfam.index(i_cmp120)
        a["IsFamOverkill"]["window_around_0x120"] = [fmt(i) for i in isfam[max(0, idx - 4): idx + 18]]
    if i_call_isfam:
        idx = calc.index(i_call_isfam)
        a["CalcVictoryCoinReward"]["window_around_call_IsFamOverkill"] = [fmt(i) for i in calc[max(0, idx - 10): idx + 26]]

    done = all([
        res["sha_match"],
        a["IsFamOverkill"]["status_ptr_0x340_load"] is not None,
        a["IsFamOverkill"]["player_busted_cmp_0x120"] is not None,
        a["IsFamOverkill"]["call_GetExcessAlcohol_0x144daa4d0"] is not None,
        a["CalcVictoryCoinReward"]["call_IsFamOverkill_0x144df26b0"] is not None,
        a["CalcVictoryCoinReward"]["rule_overkill_coin_per_alcohol_0xf0"] is not None,
        i_call_isfam is not None and i_call_isfam.address == 0x144DED350,
    ])
    # verify the branch: instruction after cmp is je/jne; if je/jne is "je" it means
    # jump when byte==0 (not busted) -> fall-through is busted path returning false.
    branch_ok = False
    if i_cmp120:
        idx = isfam.index(i_cmp120)
        nxt = isfam[idx + 1]
        a["IsFamOverkill"]["branch_after_cmp"] = fmt(nxt)
        branch_ok = nxt.mnemonic in ("je", "jne")
    res["verdict"] = "PASS" if (done and branch_ok) else "FAIL"
    res["anchors"]["IsFamOverkill"]["branch_ok"] = branch_ok
    Path(args.out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"exe sha256 {sha} bytes {len(raw)} sha_match={res['sha_match']}")
    for k, v in a.items():
        print(f"[{k}]")
        for kk, vv in v.items():
            if isinstance(vv, list):
                print(f"  {kk}:")
                for line in vv:
                    print(f"    {line}")
            else:
                print(f"  {kk}: {vv}")
    print("VERDICT:", res["verdict"])
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
