#!/usr/bin/env python3
"""agent-50 P06-C independent original-exe gate verification.

Disassembles the two original shipping-exe gates that decide which side of the
stale p16 synthetic corpus (golden vs recovered model/C++ runtime) is faithful:

  * AdvanceChallengeRounds 0x144e13590: inline gate at 0x144e1364f
    `(int64)(win+1) + (int64)N <= (int64)required_wins` (reject -> 0x144e136a7
    `xor al,al; ret` before any mutation).
  * GetRerollCost 0x144df0c30: `jge 0x144df0c87` at 0x144df0c77 skips both cache
    stores (+0x66c/+0x670), so `new_cached_max` stays `cached_max` on the
    same-epoch `count >= cachedMax` path.

Usage:
  python orig_gate_disasm_agent50.py --exe <original shipping exe> --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import capstone
import pefile

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_BYTES = 151393064

WINDOWS = {
    "advance_challenge_rounds": (0x144e135f0, 0x144e136b8),
    "get_reroll_cost": (0x144df0c30, 0x144df0d24),
}


def disasm_window(pe, data: bytes, base: int, start: int, end: int) -> list:
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    off = pe.get_offset_from_rva(start - base)
    rows = []
    for ins in md.disasm(data[off:off + (end - start)], start):
        rows.append(
            {
                "addr": f"{ins.address:#x}",
                "bytes": ins.bytes.hex(),
                "insn": f"{ins.mnemonic} {ins.op_str}".strip(),
            }
        )
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    exe = Path(args.exe)
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    windows = {
        name: disasm_window(pe, data, base, a, b) for name, (a, b) in WINDOWS.items()
    }
    by_addr = {w["addr"]: w for rows in windows.values() for w in rows}
    checks = {
        "exe_sha256_matches": sha == EXPECTED_EXE_SHA256,
        "exe_bytes_matches": len(data) == EXPECTED_EXE_BYTES,
        # 0x144e13628 inc r9d ; 0x144e1362b cmp r9d,1 ; jl reject
        "win_plus_one_32bit_inc": by_addr.get("0x144e13628", {}).get("bytes")
        == "41ffc1",
        # 0x144e1364f cmp rcx, rdx ; 0x144e13652 jg reject
        "required_wins_cmp_rcx_rdx": by_addr.get("0x144e1364f", {}).get("bytes")
        == "483bca",
        "required_wins_jg_reject": by_addr.get("0x144e13652", {}).get("bytes")
        == "7f53",
        # reject: 0x144e136a7 xor al,al -> shared epilogue; success: 0x144e136a3 mov al,1
        "reject_xor_al_al": by_addr.get("0x144e136a7", {}).get("bytes") == "32c0",
        "success_mov_al_1": by_addr.get("0x144e136a3", {}).get("bytes") == "b001",
        "reject_into_epilogue": by_addr.get("0x144e136a9", {}).get("bytes")
        == "488b5c2430",
        # coins store only after the required_wins gate (0x144e1365d)
        "coins_store_0x238": by_addr.get("0x144e1365d", {}).get("bytes")
        == "898338020000",
        # 0x144df0c67 cmp epoch ; jne store ; mov eax,cached_max ; cmp ; jge skip
        "reroll_epoch_cmp": by_addr.get("0x144df0c67", {}).get("bytes")
        == "39976c060000",
        "reroll_jne_store": by_addr.get("0x144df0c6d", {}).get("bytes") == "750a",
        "reroll_load_cached_max": by_addr.get("0x144df0c6f", {}).get("bytes")
        == "8b8770060000",
        "reroll_cmp_count_cached": by_addr.get("0x144df0c75", {}).get("bytes")
        == "3bd8",
        "reroll_jge_skips_stores": by_addr.get("0x144df0c77", {}).get("bytes")
        == "7d0e",
        "reroll_store_cached_max_at_0c81": by_addr.get(
            "0x144df0c81", {}
        ).get("bytes")
        == "899f70060000",
    }
    report = {
        "schema": "dgps4.par06.agent50.orig_gate_disasm/1",
        "exe": str(exe),
        "exe_bytes": len(data),
        "exe_sha256": sha,
        "image_base": hex(base),
        "capstone": capstone.__version__,
        "pefile": pefile.__version__,
        "windows": windows,
        "checks": checks,
        "all_checks_pass": all(checks.values()),
        "native_semantics": {
            "advance_challenge_rounds": (
                "win_plus_one=(int32)(win+1); reject unless win_plus_one>=1, "
                "N>0, cost_arg>=0, coins>=cost_arg, required_wins>0 and "
                "(int64)win_plus_one + (int64)N <= (int64)required_wins; "
                "fixture win=5,N=5,required_wins=10 -> 11>10 reject "
                "exceeds_required_wins (no coins/win mutation)."
            ),
            "get_reroll_cost": (
                "if cache_epoch==current_epoch and count>=cached_max: jge skips "
                "the +0x66c/+0x670 stores; eax holds cached_max, delta=count-"
                "cached_max; returned new_cached_max stays cached_max (0 for "
                "cached_max=0,count=1/2), not count."
            ),
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "all_checks_pass": report["all_checks_pass"],
                      "exe_sha256": sha, "checks": checks}, indent=2))
    return 0 if report["all_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
