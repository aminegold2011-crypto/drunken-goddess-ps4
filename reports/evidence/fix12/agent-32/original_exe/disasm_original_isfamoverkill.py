#!/usr/bin/env python3
"""agent-32 independent original-exe disassembly evidence for fix12 F2 overkill gate.

Reads the original shipping executable (never committed) and disassembles:
  - IsFamOverkill 0x144df26b0 (expect player DrinkerStatus byte[+0x120] gate)
  - CalcVictoryCoinReward 0x144ded2b0 (expect call to IsFamOverkill + overkill coin add)
Outputs a JSON evidence file plus a readable text listing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import capstone
import pefile

BASE_EXPECTED = 0x140000000


def va_to_off(pe: pefile.PE, va: int) -> int:
    return pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)


def disasm(pe: pefile.PE, md: capstone.Cs, va: int, size: int):
    data = pe.get_data(va - pe.OPTIONAL_HEADER.ImageBase, size)
    rows = []
    for ins in md.disasm(data, va):
        rows.append(
            {
                "va": f"0x{ins.address:x}",
                "bytes": ins.bytes.hex(),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
            }
        )
    return rows


def find_anchors(rows, patterns):
    hits = []
    for name, needle in patterns.items():
        for i, r in enumerate(rows):
            text = f"{r['mnemonic']} {r['op_str']}"
            if needle in text:
                hits.append({"anchor": name, "row": i, **r})
                break
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--txt-out", required=True)
    args = ap.parse_args()

    exe = Path(args.exe)
    raw = exe.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pe = pefile.PE(data=raw, fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    assert image_base == BASE_EXPECTED, hex(image_base)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = False

    isfam_va = 0x144DF26B0
    calc_va = 0x144DED2B0
    isfam_rows = disasm(pe, md, isfam_va, 0xC8)
    calc_rows = disasm(pe, md, calc_va, 0x118)

    isfam_patterns = {
        "cmp_byte_rdx_plus_0x120_zero": "byte ptr [rdx + 0x120], 0",
        "mov_dl_1": "dl, 1",
        "xor_edx_edx": "edx, edx",
        "test_dl_dl": "dl, dl",
        "call_getexcess": "call",
    }
    calc_patterns = {
        "call_isfamoverkill": "0x144df26b0",
        "call_getexcess": "0x144daa4d0",
        "imul_or_mul_bonus": "imul",
    }

    isfam_anchors = find_anchors(isfam_rows, isfam_patterns)
    calc_anchors = find_anchors(calc_rows, calc_patterns)

    # Control-flow anchor: find the conditional branch after `test dl, dl`
    # and record its target.
    isfam_branch = None
    for i, r in enumerate(isfam_rows):
        if r["mnemonic"] == "test" and r["op_str"].strip() == "dl, dl":
            for j in range(i + 1, min(i + 4, len(isfam_rows))):
                if isfam_rows[j]["mnemonic"].startswith("j"):
                    isfam_branch = {
                        "test_row": i,
                        "branch": isfam_rows[j],
                    }
                    break
            break

    # Confirm the CalcVictoryCoinReward call target is IsFamOverkill and the
    # follow-on GetExcessAlcohol call exists.
    text = []
    text.append(f"exe sha256={sha} bytes={len(raw)} image_base=0x{image_base:x}")
    text.append("")
    text.append("== IsFamOverkill 0x144df26b0 ==")
    for i, r in enumerate(isfam_rows):
        text.append(f"{i:3d} {r['va']}  {r['bytes']:24s} {r['mnemonic']:8s} {r['op_str']}")
    text.append("")
    text.append("== CalcVictoryCoinReward 0x144ded2b0 ==")
    for i, r in enumerate(calc_rows):
        text.append(f"{i:3d} {r['va']}  {r['bytes']:24s} {r['mnemonic']:8s} {r['op_str']}")

    result = {
        "exe": str(exe),
        "exe_sha256": sha,
        "exe_bytes": len(raw),
        "image_base": hex(image_base),
        "isfamoverkill": {
            "va": hex(isfam_va),
            "file_offset": hex(va_to_off(pe, isfam_va)),
            "instruction_count": len(isfam_rows),
            "anchors": isfam_anchors,
            "test_dl_branch": isfam_branch,
            "instructions": isfam_rows,
        },
        "calcvictorycoinreward": {
            "va": hex(calc_va),
            "file_offset": hex(va_to_off(pe, calc_va)),
            "instruction_count": len(calc_rows),
            "anchors": calc_anchors,
            "instructions": calc_rows,
        },
    }
    Path(args.json_out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    Path(args.txt_out).write_text("\n".join(text) + "\n", encoding="utf-8")
    print("isfam anchors:", [(a["anchor"], a["va"], a["mnemonic"], a["op_str"]) for a in isfam_anchors])
    print("calc anchors:", [(a["anchor"], a["va"], a["mnemonic"], a["op_str"]) for a in calc_anchors])
    print("test_dl_branch:", isfam_branch)
    return 0


if __name__ == "__main__":
    sys.exit(main())
