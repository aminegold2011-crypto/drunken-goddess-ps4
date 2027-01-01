#!/usr/bin/env python3
"""Agent-26 round-3 independent original-exe anchors for the IsFamOverkill
player-busted (+0x120) gate and overkill coin term.

Disassembles the original shipping executable at fixed virtual addresses with
capstone and asserts concrete instruction anchors:
  * IsFamOverkill   0x144df26b0 reads playerStatus.byte[+0x120] and returns
                    false when it is non-zero.
  * CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill 0x144df26b0.
  * Bust            0x144da9860 writes byte[+0x120] = 1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import capstone
import pefile

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
IS_FAM_OVERKILL = 0x144DF26B0
CALC_VICTORY_COIN = 0x144DED2B0
BUST = 0x144DA9860


def disasm_from(md, text_va, text_bytes, va, max_insns=260):
    off = va - text_va
    if off < 0 or off >= len(text_bytes):
        return []
    out = []
    for insn in md.disasm(text_bytes[off : off + max_insns * 15], va):
        out.append(insn)
        if len(out) >= max_insns:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    exe = Path(args.exe)
    raw = exe.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    text = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b".text")
    text_va = image_base + text.VirtualAddress
    text_bytes = text.get_data()

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    results = []
    ok = True

    def check(name, cond, detail):
        nonlocal ok
        results.append({"name": name, "ok": bool(cond), "detail": detail})
        ok = ok and bool(cond)

    # --- IsFamOverkill -----------------------------------------------------
    ins = disasm_from(md, text_va, text_bytes, IS_FAM_OVERKILL, 140)
    cmp_120 = None
    jne_after = None
    mov_dl_1 = None
    for idx, i in enumerate(ins):
        if (i.mnemonic == "cmp" and "byte ptr" in i.op_str and
                "[rdx + 0x120]" in i.op_str and i.op_str.endswith(", 0")):
            cmp_120 = i
        if cmp_120 is not None and idx > ins.index(cmp_120):
            if mov_dl_1 is None and i.mnemonic == "mov" and i.op_str == "dl, 1":
                mov_dl_1 = i
            if jne_after is None and mov_dl_1 is not None and i.mnemonic in ("jne", "je"):
                jne_after = i
    check("isfamoverkill_cmp_playerstatus_0x120_zero", cmp_120 is not None,
          f"{hex(cmp_120.address)}: {cmp_120.mnemonic} {cmp_120.op_str}" if cmp_120 else "missing")
    check("isfamoverkill_sets_busted_flag_dl", mov_dl_1 is not None,
          f"{hex(mov_dl_1.address)}: {mov_dl_1.mnemonic} {mov_dl_1.op_str}" if mov_dl_1 else "missing")
    check("isfamoverkill_branch_on_busted_flag", jne_after is not None,
          f"{hex(jne_after.address)}: {jne_after.mnemonic} {jne_after.op_str}" if jne_after else "missing")

    # --- CalcVictoryCoinReward calls IsFamOverkill -------------------------
    coin_ins = disasm_from(md, text_va, text_bytes, CALC_VICTORY_COIN, 260)
    call_site = None
    for i in coin_ins:
        if i.mnemonic == "call" and i.op_str.startswith("0x"):
            try:
                target = int(i.op_str, 16)
            except ValueError:
                continue
            if target == IS_FAM_OVERKILL:
                call_site = i
                break
    check("calcvictorycoinreward_calls_isfamoverkill", call_site is not None,
          f"{hex(call_site.address)}: {call_site.mnemonic} {call_site.op_str}" if call_site else "missing")

    # --- Bust writes byte[+0x120] = 1 --------------------------------------
    bust_ins = disasm_from(md, text_va, text_bytes, BUST, 220)
    write_120 = None
    for i in bust_ins:
        if (i.mnemonic == "mov" and "byte ptr" in i.op_str and
                "[rcx + 0x120]" in i.op_str and i.op_str.endswith(", 1")):
            write_120 = i
            break
    check("bust_writes_playerstatus_byte_0x120_1", write_120 is not None,
          f"{hex(write_120.address)}: {write_120.mnemonic} {write_120.op_str}" if write_120 else "missing")

    payload = {
        "exe": str(exe),
        "sha256": sha,
        "bytes": len(raw),
        "image_base": hex(image_base),
        "is_fam_overkill_fn": hex(IS_FAM_OVERKILL),
        "calc_victory_coin_fn": hex(CALC_VICTORY_COIN),
        "bust_fn": hex(BUST),
        "checks": results,
        "all_ok": ok,
    }
    text = json.dumps(payload, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(f"exe sha256={sha}")
    for r in results:
        print(f"[{'PASS' if r['ok'] else 'FAIL'}] {r['name']}: {r['detail']}")
    print(f"Summary: {sum(1 for r in results if r['ok'])}/{len(results)} anchors PASS -> {'OVERALL PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
